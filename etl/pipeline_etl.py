"""Pipeline ETL out-of-core (DuckDB -> Parquet) para telemetria de Maquinas de Chave (AMV).

Arquitetura paralela (multi-core, baixo consumo de RAM) sobre os 17,53 GB de CSVs brutos:
- Dominio validado: PA = Ponta de Agulha; JM = Jacare Movel.
- Correcao de milissegundos sem zero a esquerda com LPAD(ms, 3, '0') antes do parse.
- Descarte auditado de linha final truncada (MCH_4123_JM_PA.csv) via store_rejects=true.
- Validacao e descarte da coluna redundante PA Timestamp (100% identica a JM Timestamp).
- Conversao de decimal brasileiro (',') para DOUBLE preservando nulos e flags Quality ('Good' / 'Bad: null').
- Calculo de dt real em segundos (nunca contagem de linhas) e deteccao completa de gaps > 60s via buckets de minuto.
- Marcacao explicita da janela continua prioritaria de baseline/tendencia (01/05/2026 a 04/09/2026).
"""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

BASELINE_START = "2026-05-01 00:00:00"
BASELINE_END_EXCLUSIVE = "2026-09-05 00:00:00"
EQUIPMENTS = ("MCH_4123", "MCH_4124")


def parse_timestamp_br_lpad(ts_str: str) -> datetime:
    """Converte timestamp 'dd/MM/yyyy HH:mm:ss,ms' aplicando LPAD(ms, 3, '0').

    Exemplo: '01/11/2025 01:44:27,16' -> 2025-11-01 01:44:27.016000 (nao .160000).
    """
    text = ts_str.strip()
    if "," in text:
        base, ms = text.split(",", 1)
        ms_padded = ms.strip().zfill(3)[:3]
        return datetime.strptime(f"{base}.{ms_padded}000", "%d/%m/%Y %H:%M:%S.%f")
    return datetime.strptime(text, "%d/%m/%Y %H:%M:%S")


def parse_decimal_br(val_str: str | None) -> float | None:
    """Converte string numerica com separador decimal ',' para float, preservando nulos."""
    if val_str is None:
        return None
    cleaned = val_str.strip()
    if not cleaned:
        return None
    return float(cleaned.replace(",", "."))


def _build_read_csv_sql(csv_path: Path, equip: str, with_rejects: bool = True) -> str:
    """Monta expressao read_csv segura para os arquivos brutos das maquinas de chave."""
    path_sql = csv_path.as_posix().replace("'", "''")
    cols = (
        f"'{equip}_JM Timestamp': 'VARCHAR', "
        f"'{equip}_JM Value': 'VARCHAR', "
        f"'{equip}_JM Quality': 'VARCHAR', "
        f"'{equip}_PA Timestamp': 'VARCHAR', "
        f"'{equip}_PA Value': 'VARCHAR', "
        f"'{equip}_PA Quality': 'VARCHAR'"
    )
    reject_clause = ", ignore_errors=true, store_rejects=true" if with_rejects else ", ignore_errors=true"
    return (
        f"read_csv('{path_sql}', delim=';', header=true, columns={{{cols}}}, "
        f"auto_detect=false, strict_mode=true{reject_clause})"
    )


def _ts_fixed_expr(col_expr: str) -> str:
    return (
        f"CASE WHEN strpos({col_expr}, ',') > 0 THEN "
        f"strptime(split_part({col_expr}, ',', 1) || '.' || lpad(split_part({col_expr}, ',', 2), 3, '0') || '000', "
        f"'%d/%m/%Y %H:%M:%S.%f') "
        f"ELSE strptime({col_expr}, '%d/%m/%Y %H:%M:%S') END"
    )


def _ts_naive_expr(col_expr: str) -> str:
    return (
        f"CASE WHEN strpos({col_expr}, ',') > 0 THEN "
        f"strptime(split_part({col_expr}, ',', 1) || '.' || rpad(split_part({col_expr}, ',', 2), 6, '0'), "
        f"'%d/%m/%Y %H:%M:%S.%f') "
        f"ELSE strptime({col_expr}, '%d/%m/%Y %H:%M:%S') END"
    )


def process_equipment_csv(
    con: duckdb.DuckDBPyConnection,
    csv_path: Path,
    equip: str,
    out_dir: Path,
) -> dict[str, Any]:
    """Processa um CSV bruto em DuckDB paralelo out-of-core gerando Parquets e auditoria."""
    t0 = time.perf_counter()
    if not csv_path.exists():
        raise FileNotFoundError(f"Arquivo bruto nao encontrado: {csv_path}")

    jm_ts_col = f'"{equip}_JM Timestamp"'
    jm_val_col = f'"{equip}_JM Value"'
    jm_q_col = f'"{equip}_JM Quality"'
    pa_ts_col = f'"{equip}_PA Timestamp"'
    pa_val_col = f'"{equip}_PA Value"'
    pa_q_col = f'"{equip}_PA Quality"'

    ts_fixed = _ts_fixed_expr(jm_ts_col)
    ts_naive = _ts_naive_expr(jm_ts_col)
    jm_val_num = f"TRY_CAST(REPLACE(NULLIF(TRIM({jm_val_col}), ''), ',', '.') AS DOUBLE)"
    pa_val_num = f"TRY_CAST(REPLACE(NULLIF(TRIM({pa_val_col}), ''), ',', '.') AS DOUBLE)"

    read_sql_rejects = _build_read_csv_sql(csv_path, equip, with_rejects=True)
    read_sql_fast = _build_read_csv_sql(csv_path, equip, with_rejects=False)

    con.execute("DROP TABLE IF EXISTS reject_errors;")
    con.execute("DROP TABLE IF EXISTS reject_scans;")
    con.execute("DROP TABLE IF EXISTS _tmp_minute_agg;")

    # Passo 1 (paralelo): Extracao dos registros ativos (JM > 0 ou PA > 0) e Bad: null,
    # ordenados por timestamp corrigido com LPAD e dt real calculado em segundos.
    active_parquet = out_dir / f"telemetria_ativa_{equip}.parquet"
    active_parquet_sql = active_parquet.as_posix().replace("'", "''")

    con.execute(
        f"""
        COPY (
            WITH filtered AS (
                SELECT
                    '{equip}' AS equipamento,
                    {ts_fixed} AS ts,
                    {ts_naive} AS ts_naive,
                    {jm_val_num} AS jm_corrente_a,
                    {jm_q_col} AS jm_quality,
                    {pa_val_num} AS pa_corrente_a,
                    {pa_q_col} AS pa_quality,
                    (
                        COALESCE({jm_val_num}, 0.0) > 0.0
                        OR COALESCE({pa_val_num}, 0.0) > 0.0
                    ) AS is_active,
                    (
                        {jm_q_col} <> 'Good'
                        OR {pa_q_col} <> 'Good'
                        OR {jm_val_num} IS NULL
                        OR {pa_val_num} IS NULL
                    ) AS is_bad_quality
                FROM {read_sql_rejects}
                WHERE
                    COALESCE({jm_val_num}, 0.0) > 0.0
                    OR COALESCE({pa_val_num}, 0.0) > 0.0
                    OR {jm_q_col} <> 'Good'
                    OR {pa_q_col} <> 'Good'
                    OR {jm_val_num} IS NULL
                    OR {pa_val_num} IS NULL
            ),
            ordered AS (
                SELECT
                    equipamento,
                    ts,
                    ts_naive,
                    epoch(ts - lag(ts, 1) OVER (ORDER BY ts)) AS dt_s,
                    epoch(ts_naive - lag(ts_naive, 1) OVER (ORDER BY ts)) AS dt_naive_s,
                    jm_corrente_a,
                    jm_quality,
                    pa_corrente_a,
                    pa_quality,
                    is_active,
                    is_bad_quality,
                    (ts >= TIMESTAMP '{BASELINE_START}' AND ts < TIMESTAMP '{BASELINE_END_EXCLUSIVE}') AS in_baseline_window
                FROM filtered
            )
            SELECT
                equipamento,
                ts,
                dt_s,
                jm_corrente_a,
                jm_quality,
                pa_corrente_a,
                pa_quality,
                is_active,
                is_bad_quality,
                in_baseline_window,
                (dt_naive_s < 0) AS naive_ts_inverted
            FROM ordered
            ORDER BY ts
        ) TO '{active_parquet_sql}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 250000);
        """
    )

    reject_count = 0
    reject_samples: list[dict[str, Any]] = []
    tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    if "reject_errors" in tables:
        reject_count = int(
            con.execute("SELECT COUNT(DISTINCT line) FROM reject_errors").fetchone()[0]
        )
        if reject_count > 0:
            rows = con.execute(
                "SELECT line, FIRST(column_name), FIRST(error_message), FIRST(csv_line) "
                "FROM reject_errors GROUP BY line ORDER BY line LIMIT 5"
            ).fetchall()
            reject_samples = [
                {
                    "line": int(r[0]) if r[0] is not None else None,
                    "column_name": r[1],
                    "error_message": r[2],
                    "csv_line_preview": (r[3][:80] if isinstance(r[3], str) else None),
                }
                for r in rows
            ]

    # Passo 2 (paralelo): Agregacao por minuto em passagem unica sobre 100% das linhas validas
    # (~150 mil buckets), permitindo auditoria exata de duplicatas, gaps > 60s, cobertura diaria e dt.
    con.execute(
        f"""
        CREATE TEMP TABLE _tmp_minute_agg AS
        WITH base AS (
            SELECT
                {ts_fixed} AS ts,
                length(split_part({jm_ts_col}, ',', 2)) AS ms_digits,
                ({jm_ts_col} <> {pa_ts_col}) AS ts_div,
                {jm_val_num} AS jm_val,
                {pa_val_num} AS pa_val,
                {jm_q_col} AS jm_q,
                {pa_q_col} AS pa_q
            FROM {read_sql_fast}
        )
        SELECT
            date_trunc('minute', ts) AS minuto,
            MIN(ts) AS min_ts,
            MAX(ts) AS max_ts,
            COUNT(*) AS total_linhas,
            COUNT(DISTINCT ts) AS distinct_ts,
            SUM(CASE WHEN ms_digits = 1 THEN 1 ELSE 0 END) AS ms_1d,
            SUM(CASE WHEN ms_digits = 2 THEN 1 ELSE 0 END) AS ms_2d,
            SUM(CASE WHEN ms_digits = 3 THEN 1 ELSE 0 END) AS ms_3d,
            SUM(CASE WHEN ts_div THEN 1 ELSE 0 END) AS pa_ts_div,
            SUM(CASE WHEN jm_q <> 'Good' OR pa_q <> 'Good' OR jm_val IS NULL OR pa_val IS NULL THEN 1 ELSE 0 END) AS bad_null,
            SUM(CASE WHEN jm_val < 0 OR pa_val < 0 THEN 1 ELSE 0 END) AS neg_rows,
            SUM(CASE WHEN jm_val > 0 THEN 1 ELSE 0 END) AS jm_active,
            SUM(CASE WHEN pa_val > 0 THEN 1 ELSE 0 END) AS pa_active,
            SUM(CASE WHEN COALESCE(jm_val, 0) > 0 OR COALESCE(pa_val, 0) > 0 THEN 1 ELSE 0 END) AS any_active,
            SUM(CASE WHEN jm_val = 0 AND pa_val = 0 THEN 1 ELSE 0 END) AS both_zero,
            SUM(CASE WHEN ts >= TIMESTAMP '{BASELINE_START}' AND ts < TIMESTAMP '{BASELINE_END_EXCLUSIVE}' THEN 1 ELSE 0 END) AS baseline_rows,
            SUM(CASE WHEN jm_val > 0 THEN jm_val ELSE 0.0 END) AS jm_sum,
            SUM(CASE WHEN jm_val > 0 THEN jm_val * jm_val ELSE 0.0 END) AS jm_sq_sum,
            MAX(jm_val) AS jm_max,
            SUM(CASE WHEN pa_val > 0 THEN pa_val ELSE 0.0 END) AS pa_sum,
            SUM(CASE WHEN pa_val > 0 THEN pa_val * pa_val ELSE 0.0 END) AS pa_sq_sum,
            MAX(pa_val) AS pa_max,
            CASE
                WHEN COUNT(*) > 1 THEN (epoch(MAX(ts) - MIN(ts)) * 1000.0) / (COUNT(*) - 1)
                ELSE NULL
            END AS dt_med_minuto_ms
        FROM base
        GROUP BY date_trunc('minute', ts);
        """
    )

    # Exporta cobertura diaria e gaps > 60s diretamente dos ~150k buckets de minuto (<0.1s)
    daily_parquet = out_dir / f"cobertura_diaria_{equip}.parquet"
    daily_parquet_sql = daily_parquet.as_posix().replace("'", "''")
    gaps_parquet = out_dir / f"gaps_temporais_{equip}.parquet"
    gaps_parquet_sql = gaps_parquet.as_posix().replace("'", "''")

    con.execute(
        f"""
        COPY (
            WITH ordered_min AS (
                SELECT
                    *,
                    epoch(min_ts - lag(max_ts, 1) OVER (ORDER BY min_ts)) AS gap_s
                FROM _tmp_minute_agg
            )
            SELECT
                '{equip}' AS equipamento,
                CAST(minuto AS DATE) AS data_dia,
                SUM(total_linhas) AS total_linhas,
                SUM(any_active) AS linhas_ativas,
                SUM(jm_active) AS jm_linhas_ativas,
                SUM(pa_active) AS pa_linhas_ativas,
                SUM(bad_null) AS linhas_bad_null,
                MEDIAN(CASE WHEN dt_med_minuto_ms > 0 AND dt_med_minuto_ms < 5000 THEN dt_med_minuto_ms END) AS dt_mediano_ms,
                SUM(CASE WHEN gap_s > 60.0 THEN 1 ELSE 0 END) AS gaps_gt_1min,
                MAX(COALESCE(gap_s, 0.0)) AS max_gap_s,
                CASE WHEN SUM(jm_active) > 0 THEN SUM(jm_sum) / SUM(jm_active) ELSE NULL END AS jm_corrente_media_a,
                MAX(jm_max) AS jm_corrente_max_a,
                CASE WHEN SUM(pa_active) > 0 THEN SUM(pa_sum) / SUM(pa_active) ELSE NULL END AS pa_corrente_media_a,
                MAX(pa_max) AS pa_corrente_max_a,
                (CAST(minuto AS DATE) >= DATE '2026-05-01' AND CAST(minuto AS DATE) <= DATE '2026-09-04') AS in_baseline_window
            FROM ordered_min
            GROUP BY CAST(minuto AS DATE)
            ORDER BY data_dia
        ) TO '{daily_parquet_sql}' (FORMAT PARQUET, COMPRESSION ZSTD);
        """
    )

    con.execute(
        f"""
        COPY (
            WITH ordered_min AS (
                SELECT
                    lag(max_ts, 1) OVER (ORDER BY min_ts) AS gap_inicio,
                    min_ts AS gap_fim,
                    epoch(min_ts - lag(max_ts, 1) OVER (ORDER BY min_ts)) AS gap_segundos
                FROM _tmp_minute_agg
            )
            SELECT
                '{equip}' AS equipamento,
                gap_inicio,
                gap_fim,
                gap_segundos,
                ROUND(gap_segundos / 3600.0, 3) AS gap_horas,
                ROUND(gap_segundos / 86400.0, 3) AS gap_dias
            FROM ordered_min
            WHERE gap_segundos > 60.0
            ORDER BY gap_segundos DESC
        ) TO '{gaps_parquet_sql}' (FORMAT PARQUET, COMPRESSION ZSTD);
        """
    )

    agg = con.execute(
        """
        WITH ordered_min AS (
            SELECT
                *,
                epoch(min_ts - lag(max_ts, 1) OVER (ORDER BY min_ts)) AS gap_s
            FROM _tmp_minute_agg
        )
        SELECT
            SUM(total_linhas) AS valid_rows,
            SUM(total_linhas - distinct_ts) AS dup_ts,
            MIN(min_ts) AS min_ts,
            MAX(max_ts) AS max_ts,
            COUNT(DISTINCT CAST(minuto AS DATE)) AS distinct_days,
            COUNT(DISTINCT CASE WHEN any_active > 0 THEN CAST(minuto AS DATE) END) AS active_days,
            SUM(pa_ts_div) AS pa_ts_divergences,
            SUM(ms_1d) AS ms_1d,
            SUM(ms_2d) AS ms_2d,
            SUM(ms_3d) AS ms_3d,
            SUM(bad_null) AS bad_null_rows,
            SUM(neg_rows) AS negative_rows,
            SUM(jm_active) AS jm_active_rows,
            SUM(pa_active) AS pa_active_rows,
            SUM(any_active) AS any_active_rows,
            SUM(both_zero) AS both_zero_rows,
            SUM(baseline_rows) AS baseline_window_rows,
            SUM(CASE WHEN gap_s > 60.0 THEN 1 ELSE 0 END) AS gaps_gt_1min,
            SUM(CASE WHEN gap_s > 3600.0 THEN 1 ELSE 0 END) AS gaps_gt_1h,
            SUM(CASE WHEN gap_s > 86400.0 THEN 1 ELSE 0 END) AS gaps_gt_1day,
            MAX(gap_s) AS max_gap_s,
            SUM(jm_sum) AS jm_sum,
            SUM(jm_sq_sum) AS jm_sq_sum,
            MAX(jm_max) AS jm_max,
            SUM(pa_sum) AS pa_sum,
            SUM(pa_sq_sum) AS pa_sq_sum,
            MAX(pa_max) AS pa_max
        FROM ordered_min
        """
    ).fetchone()

    active_stats = con.execute(
        f"""
        SELECT
            COUNT(*) AS parquet_rows,
            SUM(CASE WHEN naive_ts_inverted THEN 1 ELSE 0 END) AS ooo_without_lpad_active,
            SUM(CASE WHEN dt_s < 0 THEN 1 ELSE 0 END) AS ooo_with_lpad_active,
            QUANTILE_CONT(jm_corrente_a, [0.1, 0.5, 0.9, 0.95, 0.99]) FILTER (WHERE jm_corrente_a > 0) AS jm_q,
            QUANTILE_CONT(pa_corrente_a, [0.1, 0.5, 0.9, 0.95, 0.99]) FILTER (WHERE pa_corrente_a > 0) AS pa_q
        FROM read_parquet('{active_parquet_sql}')
        """
    ).fetchone()

    valid_rows = int(agg[0] or 0)
    jm_n = int(agg[12] or 0)
    pa_n = int(agg[13] or 0)
    jm_mean = float(agg[21]) / jm_n if jm_n > 0 else None
    pa_mean = float(agg[24]) / pa_n if pa_n > 0 else None
    jm_std = (
        math.sqrt(max(0.0, (float(agg[22]) - jm_n * (jm_mean**2)) / max(jm_n - 1, 1)))
        if jm_n > 1 and jm_mean is not None
        else None
    )
    pa_std = (
        math.sqrt(max(0.0, (float(agg[25]) - pa_n * (pa_mean**2)) / max(pa_n - 1, 1)))
        if pa_n > 1 and pa_mean is not None
        else None
    )

    parquet_rows = int(active_stats[0] or 0)
    raw_bytes = csv_path.stat().st_size
    parquet_bytes = active_parquet.stat().st_size
    elapsed_s = round(time.perf_counter() - t0, 2)

    ms_1d = int(agg[7] or 0)
    ms_2d = int(agg[8] or 0)
    ms_3d = int(agg[9] or 0)
    ms_short_pct = round(((ms_1d + ms_2d) / max(valid_rows, 1)) * 100.0, 2)

    return {
        "equipamento": equip,
        "arquivo_origem": csv_path.name,
        "raw_size_bytes": raw_bytes,
        "raw_size_gb": round(raw_bytes / (1024**3), 3),
        "valid_rows": valid_rows,
        "rejected_rows": reject_count,
        "rejected_samples": reject_samples,
        "min_ts": str(agg[2]),
        "max_ts": str(agg[3]),
        "distinct_days": int(agg[4] or 0),
        "active_days": int(agg[5] or 0),
        "pa_ts_divergences": int(agg[6] or 0),
        "ms_digits_distribution": {
            "1_digit": ms_1d,
            "2_digits": ms_2d,
            "3_digits": ms_3d,
            "unpadded_pct": ms_short_pct,
        },
        "ooo_without_lpad_active": int(active_stats[1] or 0),
        "ooo_with_lpad": int(active_stats[2] or 0),
        "duplicate_ts": int(agg[1] or 0),
        "bad_null_rows": int(agg[10] or 0),
        "negative_rows": int(agg[11] or 0),
        "jm_active_rows": jm_n,
        "pa_active_rows": pa_n,
        "any_active_rows": int(agg[14] or 0),
        "both_zero_rows": int(agg[15] or 0),
        "baseline_window_rows": int(agg[16] or 0),
        "gaps_gt_1min": int(agg[17] or 0),
        "gaps_gt_1h": int(agg[18] or 0),
        "gaps_gt_1day": int(agg[19] or 0),
        "max_gap_days": round(float(agg[20]) / 86400.0, 3) if agg[20] else 0.0,
        "jm_active_mean_a": round(jm_mean, 4) if jm_mean is not None else None,
        "jm_active_std_a": round(jm_std, 4) if jm_std is not None else None,
        "jm_max_a": round(float(agg[23]), 4) if agg[23] is not None else None,
        "jm_quantiles_p10_p50_p90_p95_p99": [round(float(x), 4) for x in active_stats[3]]
        if active_stats[3]
        else None,
        "pa_active_mean_a": round(pa_mean, 4) if pa_mean is not None else None,
        "pa_active_std_a": round(pa_std, 4) if pa_std is not None else None,
        "pa_max_a": round(float(agg[26]), 4) if agg[26] is not None else None,
        "pa_quantiles_p10_p50_p90_p95_p99": [round(float(x), 4) for x in active_stats[4]]
        if active_stats[4]
        else None,
        "active_parquet_file": active_parquet.name,
        "active_parquet_rows": parquet_rows,
        "active_parquet_size_mb": round(parquet_bytes / (1024**2), 2),
        "compression_ratio_x": round(raw_bytes / max(parquet_bytes, 1), 1),
        "elapsed_seconds": elapsed_s,
    }


def consolidate_outputs(
    con: duckdb.DuckDBPyConnection, out_dir: Path, equips: tuple[str, ...]
) -> dict[str, Any]:
    """Consolida Parquets unificados (telemetria ativa, cobertura diaria, gaps e Bad: null)."""
    active_files = [
        (out_dir / f"telemetria_ativa_{e}.parquet").as_posix().replace("'", "''") for e in equips
    ]
    daily_files = [
        (out_dir / f"cobertura_diaria_{e}.parquet").as_posix().replace("'", "''") for e in equips
    ]
    gap_files = [
        (out_dir / f"gaps_temporais_{e}.parquet").as_posix().replace("'", "''") for e in equips
    ]

    unified_active = out_dir / "telemetria_ativa.parquet"
    unified_daily = out_dir / "cobertura_diaria.parquet"
    unified_gaps = out_dir / "gaps_temporais.parquet"
    unified_bad = out_dir / "qualidade_bad_null.parquet"

    active_list_sql = ", ".join(f"'{p}'" for p in active_files)
    daily_list_sql = ", ".join(f"'{p}'" for p in daily_files)
    gap_list_sql = ", ".join(f"'{p}'" for p in gap_files)

    q = "'"
    con.execute(
        f"COPY (SELECT equipamento, ts, dt_s, jm_corrente_a, jm_quality, pa_corrente_a, "
        f"pa_quality, is_active, is_bad_quality, in_baseline_window "
        f"FROM read_parquet([{active_list_sql}]) ORDER BY equipamento, ts) "
        f"TO '{unified_active.as_posix().replace(q, q * 2)}' "
        f"(FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 250000);"
    )
    con.execute(
        f"COPY (SELECT * FROM read_parquet([{daily_list_sql}]) ORDER BY equipamento, data_dia) "
        f"TO '{unified_daily.as_posix().replace(q, q * 2)}' "
        f"(FORMAT PARQUET, COMPRESSION ZSTD);"
    )
    con.execute(
        f"COPY (SELECT * FROM read_parquet([{gap_list_sql}]) ORDER BY gap_segundos DESC) "
        f"TO '{unified_gaps.as_posix().replace(q, q * 2)}' "
        f"(FORMAT PARQUET, COMPRESSION ZSTD);"
    )
    con.execute(
        f"COPY (SELECT * FROM read_parquet('{unified_active.as_posix().replace(q, q * 2)}') "
        f"WHERE is_bad_quality ORDER BY equipamento, ts) "
        f"TO '{unified_bad.as_posix().replace(q, q * 2)}' "
        f"(FORMAT PARQUET, COMPRESSION ZSTD);"
    )

    for e in equips:
        for prefix in ("telemetria_ativa", "cobertura_diaria", "gaps_temporais"):
            p = out_dir / f"{prefix}_{e}.parquet"
            if p.exists():
                p.unlink()

    bad_count = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{unified_bad.as_posix().replace(q, q * 2)}')"
        ).fetchone()[0]
    )
    return {
        "telemetria_ativa_mb": round(unified_active.stat().st_size / (1024**2), 2),
        "cobertura_diaria_kb": round(unified_daily.stat().st_size / 1024.0, 2),
        "gaps_temporais_kb": round(unified_gaps.stat().st_size / 1024.0, 2),
        "qualidade_bad_null_rows": bad_count,
    }


def run_etl(
    raw_dir: Path, out_dir: Path, equipments: tuple[str, ...] = EQUIPMENTS
) -> dict[str, Any]:
    """Executa o pipeline ETL paralelo completo e grava resumo de auditoria em JSON."""
    out_dir.mkdir(parents=True, exist_ok=True)
    t_total = time.perf_counter()

    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false;")
    con.execute("SET memory_limit = '4GB';")

    per_equip = []
    for equip in equipments:
        csv_path = raw_dir / f"{equip}_JM_PA.csv"
        print(f"[ETL] Processando {csv_path.name} ...")
        stats = process_equipment_csv(con, csv_path, equip, out_dir)
        print(
            f"[ETL] {equip} OK em {stats['elapsed_seconds']}s | "
            f"valid={stats['valid_rows']:,} | rejected={stats['rejected_rows']} | "
            f"unpadded_ms={stats['ms_digits_distribution']['unpadded_pct']}% | "
            f"ooo_lpad={stats['ooo_with_lpad']} | dup_ts={stats['duplicate_ts']} | "
            f"bad_null={stats['bad_null_rows']} | parquet={stats['active_parquet_size_mb']} MB"
        )
        per_equip.append(stats)

    consolidated = consolidate_outputs(con, out_dir, equipments)
    con.close()

    summary = {
        "pipeline": "TRILHA_CBM_ETL_DUCKDB_PARQUET",
        "executed_at_iso": datetime.now().isoformat(timespec="seconds"),
        "baseline_window": {
            "start": BASELINE_START,
            "end_inclusive": "2026-09-04 23:59:59.999",
        },
        "domain_glossary": {
            "PA": "Ponta de Agulha",
            "JM": "Jacare Movel",
        },
        "equipments": per_equip,
        "totals": {
            "valid_rows": sum(x["valid_rows"] for x in per_equip),
            "rejected_rows": sum(x["rejected_rows"] for x in per_equip),
            "ooo_without_lpad_active": sum(x["ooo_without_lpad_active"] for x in per_equip),
            "ooo_with_lpad": sum(x["ooo_with_lpad"] for x in per_equip),
            "duplicate_ts": sum(x["duplicate_ts"] for x in per_equip),
            "pa_ts_divergences": sum(x["pa_ts_divergences"] for x in per_equip),
            "bad_null_rows": sum(x["bad_null_rows"] for x in per_equip),
            "negative_rows": sum(x["negative_rows"] for x in per_equip),
            "total_raw_gb": round(sum(x["raw_size_gb"] for x in per_equip), 3),
            "elapsed_total_seconds": round(time.perf_counter() - t_total, 2),
        },
        "consolidated_outputs": consolidated,
    }

    audit_path = out_dir / "resumo_etl_auditoria.json"
    audit_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[ETL] Auditoria salva em {audit_path} ({summary['totals']['elapsed_total_seconds']}s)")
    return summary


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    default_raw = project_root.parent / "OneDrive_1_03-12-2026" / "100 - Analise de dados"
    default_out = project_root / "data" / "processed"

    parser = argparse.ArgumentParser(description="Pipeline ETL DuckDB -> Parquet (TRILHA CBM)")
    parser.add_argument("--raw-dir", type=Path, default=default_raw, help="Diretorio dos CSVs brutos")
    parser.add_argument("--out-dir", type=Path, default=default_out, help="Diretorio de saida Parquet")
    args = parser.parse_args()

    run_etl(args.raw_dir, args.out_dir)


if __name__ == "__main__":
    main()
