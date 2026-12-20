"""Engenharia de atributos fisicos por episodio de manobra (PA e JM) com dt real.

Entradas:
- data/processed/telemetria_ativa.parquet
- data/processed/qualidade_bad_null.parquet

Saidas:
- data/processed/features_episodios.parquet
- data/processed/pareamento_4123_4124.parquet
- data/processed/resumo_features.json

Regras fisicas e de dominio:
- PA = Ponta de Agulha; JM = Jacare Movel.
- Duracao, media ponderada, energia (integral I*dt) e energia termica (integral I^2*dt)
  calculadas sempre com dt real em segundos (nunca contagem de linhas).
- Defasagem interna PA -> JM na mesma maquina e pareamento entre MCH_4123 e MCH_4124.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

EPISODE_GAP_S = 2.5
PAIR_MAX_LAG_S = 15.0
OVERCURRENT_THRESHOLD_A = 1.8
STALL_THRESHOLD_A = 2.5


def compute_episode_features_from_df(df_ep: pd.DataFrame) -> dict[str, Any]:
    """Calcula features fisicas de um unico episodio com dt real (funcao pura testavel)."""
    ts = pd.to_datetime(df_ep["ts"]).to_numpy(dtype="datetime64[ns]")
    jm = df_ep["jm_corrente_a"].fillna(0.0).to_numpy(dtype=np.float64)
    pa = df_ep["pa_corrente_a"].fillna(0.0).to_numpy(dtype=np.float64)

    n = len(ts)
    if n > 1:
        diffs = np.diff(ts).astype("timedelta64[ns]").astype(np.float64) / 1e9
        valid_diffs = diffs[(diffs > 0.0) & (diffs <= EPISODE_GAP_S)]
        dt_med = float(np.median(valid_diffs)) if len(valid_diffs) > 0 else 0.1
        dt_steps = np.concatenate([[dt_med], np.where((diffs > 0.0) & (diffs <= EPISODE_GAP_S), diffs, dt_med)])
    else:
        dt_med = 0.1
        dt_steps = np.array([dt_med], dtype=np.float64)

    def _channel_metrics(vals: np.ndarray) -> dict[str, Any]:
        mask = vals > 0.0
        if not np.any(mask):
            return {
                "ativo": False,
                "duracao_s": 0.0,
                "pico_a": 0.0,
                "mediana_a": 0.0,
                "media_dt_a": 0.0,
                "energia_as": 0.0,
                "energia_i2t_a2s": 0.0,
                "indice_choque": 0.0,
                "tempo_sobrecorrente_s": 0.0,
                "tempo_travamento_s": 0.0,
            }
        v_act = vals[mask]
        dt_act = dt_steps[mask]
        ts_act = ts[mask]
        span_s = float((ts_act[-1] - ts_act[0]).astype("timedelta64[ns]").astype(np.float64) / 1e9)
        dur_s = max(span_s + dt_med, dt_med)
        if len(v_act) > 1:
            t_rel = (ts_act - ts_act[0]).astype("timedelta64[ns]").astype(np.float64) / 1e9
            energia_as = float(np.trapezoid(v_act, t_rel)) + float(v_act[0] * dt_med * 0.5)
            energia_i2t = float(np.trapezoid(v_act**2, t_rel)) + float((v_act[0] ** 2) * dt_med * 0.5)
        else:
            energia_as = float(v_act[0] * dt_med)
            energia_i2t = float((v_act[0] ** 2) * dt_med)

        pico = float(np.max(v_act))
        mediana = float(np.median(v_act))
        media_dt = float(np.sum(v_act * dt_act) / max(float(np.sum(dt_act)), 1e-9))
        return {
            "ativo": True,
            "duracao_s": round(dur_s, 4),
            "pico_a": round(pico, 4),
            "mediana_a": round(mediana, 4),
            "media_dt_a": round(media_dt, 4),
            "energia_as": round(energia_as, 4),
            "energia_i2t_a2s": round(energia_i2t, 4),
            "indice_choque": round(pico / max(mediana, 1e-6), 4),
            "tempo_sobrecorrente_s": round(float(np.sum(dt_act[v_act >= OVERCURRENT_THRESHOLD_A])), 4),
            "tempo_travamento_s": round(float(np.sum(dt_act[v_act >= STALL_THRESHOLD_A])), 4),
        }

    pa_m = _channel_metrics(pa)
    jm_m = _channel_metrics(jm)
    defasagem = None
    if pa_m["ativo"] and jm_m["ativo"]:
        pa_t0 = ts[pa > 0.0][0]
        jm_t0 = ts[jm > 0.0][0]
        defasagem = round(float((jm_t0 - pa_t0).astype("timedelta64[ns]").astype(np.float64) / 1e9), 4)

    return {
        "dt_mediano_ms": round(dt_med * 1000.0, 2),
        "duracao_total_s": round(
            float((ts[-1] - ts[0]).astype("timedelta64[ns]").astype(np.float64) / 1e9) + dt_med, 4
        ),
        "pa": pa_m,
        "jm": jm_m,
        "defasagem_pa_jm_inicio_s": defasagem,
    }


def _extract_episodes_duckdb(con: duckdb.DuckDBPyConnection, active_parquet: Path, bad_parquet: Path) -> pd.DataFrame:
    """Segmenta e agrega ~99 mil episodios em SQL DuckDB com integral trapezoidal via dt real."""
    act_sql = active_parquet.as_posix().replace("'", "''")
    bad_sql = bad_parquet.as_posix().replace("'", "''")

    query = f"""
    WITH active_only AS (
        SELECT
            equipamento,
            ts,
            dt_s,
            COALESCE(jm_corrente_a, 0.0) AS jm_a,
            COALESCE(pa_corrente_a, 0.0) AS pa_a,
            in_baseline_window
        FROM read_parquet('{act_sql}')
        WHERE is_active
    ),
    flagged AS (
        SELECT
            *,
            CASE
                WHEN dt_s IS NULL OR dt_s > {EPISODE_GAP_S} THEN 1
                ELSE 0
            END AS new_ep
        FROM active_only
    ),
    numbered AS (
        SELECT
            *,
            SUM(new_ep) OVER (
                PARTITION BY equipamento
                ORDER BY ts
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS ep_seq
        FROM flagged
    ),
    ep_dt AS (
        SELECT
            equipamento,
            ep_seq,
            COALESCE(
                MEDIAN(CASE WHEN new_ep = 0 AND dt_s > 0 AND dt_s <= {EPISODE_GAP_S} THEN dt_s END),
                0.1
            ) AS dt_local_s
        FROM numbered
        GROUP BY equipamento, ep_seq
    ),
    enriched AS (
        SELECT
            n.equipamento,
            n.ep_seq,
            n.ts,
            n.in_baseline_window,
            n.jm_a,
            n.pa_a,
            d.dt_local_s,
            CASE
                WHEN n.new_ep = 0 AND n.dt_s > 0 AND n.dt_s <= {EPISODE_GAP_S} THEN n.dt_s
                ELSE d.dt_local_s
            END AS dt_eff_s,
            CASE
                WHEN n.new_ep = 0 AND n.dt_s > 0 AND n.dt_s <= {EPISODE_GAP_S}
                THEN lag(n.jm_a, 1) OVER (PARTITION BY n.equipamento, n.ep_seq ORDER BY n.ts)
                ELSE 0.0
            END AS prev_jm_a,
            CASE
                WHEN n.new_ep = 0 AND n.dt_s > 0 AND n.dt_s <= {EPISODE_GAP_S}
                THEN lag(n.pa_a, 1) OVER (PARTITION BY n.equipamento, n.ep_seq ORDER BY n.ts)
                ELSE 0.0
            END AS prev_pa_a
        FROM numbered n
        JOIN ep_dt d
          ON n.equipamento = d.equipamento AND n.ep_seq = d.ep_seq
    ),
    ep_agg AS (
        SELECT
            equipamento,
            equipamento || '_EP_' || lpad(CAST(ep_seq AS VARCHAR), 6, '0') AS episode_id,
            ep_seq,
            MIN(ts) AS ts_inicio,
            MAX(ts) AS ts_fim,
            CAST(MIN(ts) AS DATE) AS data_dia,
            EXTRACT('hour' FROM MIN(ts))::INT AS hora,
            BOOL_AND(in_baseline_window) AS in_baseline_window,
            COUNT(*)::INT AS n_amostras_episodio,
            ROUND(FIRST(dt_local_s) * 1000.0, 2) AS dt_mediano_ms,
            ROUND(1.0 / GREATEST(FIRST(dt_local_s), 0.001), 2) AS taxa_amostragem_hz,
            ROUND(epoch(MAX(ts) - MIN(ts)) + FIRST(dt_local_s), 4) AS duracao_total_s,

            -- Ponta de Agulha (PA)
            (SUM(CASE WHEN pa_a > 0 THEN 1 ELSE 0 END) > 0) AS pa_ativo,
            MIN(CASE WHEN pa_a > 0 THEN ts END) AS pa_ts_inicio,
            MAX(CASE WHEN pa_a > 0 THEN ts END) AS pa_ts_fim,
            ROUND(
                COALESCE(
                    epoch(MAX(CASE WHEN pa_a > 0 THEN ts END) - MIN(CASE WHEN pa_a > 0 THEN ts END)) + FIRST(dt_local_s),
                    0.0
                ), 4
            ) AS pa_duracao_s,
            ROUND(COALESCE(MAX(CASE WHEN pa_a > 0 THEN pa_a END), 0.0), 4) AS pa_corrente_pico_a,
            ROUND(COALESCE(MEDIAN(CASE WHEN pa_a > 0 THEN pa_a END), 0.0), 4) AS pa_corrente_mediana_a,
            ROUND(
                COALESCE(
                    SUM(CASE WHEN pa_a > 0 THEN pa_a * dt_eff_s ELSE 0.0 END)
                    / NULLIF(SUM(CASE WHEN pa_a > 0 THEN dt_eff_s ELSE 0.0 END), 0.0),
                    0.0
                ), 4
            ) AS pa_corrente_media_dt_a,
            ROUND(COALESCE(QUANTILE_CONT(pa_a, 0.95) FILTER (WHERE pa_a > 0), 0.0), 4) AS pa_corrente_p95_a,
            ROUND(COALESCE(STDDEV_SAMP(CASE WHEN pa_a > 0 THEN pa_a END), 0.0), 4) AS pa_corrente_std_a,
            ROUND(SUM(0.5 * (pa_a + prev_pa_a) * dt_eff_s), 4) AS pa_energia_as,
            ROUND(SUM(0.5 * (pa_a * pa_a + prev_pa_a * prev_pa_a) * dt_eff_s), 4) AS pa_energia_i2t_a2s,
            ROUND(SUM(CASE WHEN pa_a >= {OVERCURRENT_THRESHOLD_A} THEN dt_eff_s ELSE 0.0 END), 4) AS pa_tempo_sobrecorrente_s,
            ROUND(SUM(CASE WHEN pa_a >= {STALL_THRESHOLD_A} THEN dt_eff_s ELSE 0.0 END), 4) AS pa_tempo_travamento_s,

            -- Jacare Movel (JM)
            (SUM(CASE WHEN jm_a > 0 THEN 1 ELSE 0 END) > 0) AS jm_ativo,
            MIN(CASE WHEN jm_a > 0 THEN ts END) AS jm_ts_inicio,
            MAX(CASE WHEN jm_a > 0 THEN ts END) AS jm_ts_fim,
            ROUND(
                COALESCE(
                    epoch(MAX(CASE WHEN jm_a > 0 THEN ts END) - MIN(CASE WHEN jm_a > 0 THEN ts END)) + FIRST(dt_local_s),
                    0.0
                ), 4
            ) AS jm_duracao_s,
            ROUND(COALESCE(MAX(CASE WHEN jm_a > 0 THEN jm_a END), 0.0), 4) AS jm_corrente_pico_a,
            ROUND(COALESCE(MEDIAN(CASE WHEN jm_a > 0 THEN jm_a END), 0.0), 4) AS jm_corrente_mediana_a,
            ROUND(
                COALESCE(
                    SUM(CASE WHEN jm_a > 0 THEN jm_a * dt_eff_s ELSE 0.0 END)
                    / NULLIF(SUM(CASE WHEN jm_a > 0 THEN dt_eff_s ELSE 0.0 END), 0.0),
                    0.0
                ), 4
            ) AS jm_corrente_media_dt_a,
            ROUND(COALESCE(QUANTILE_CONT(jm_a, 0.95) FILTER (WHERE jm_a > 0), 0.0), 4) AS jm_corrente_p95_a,
            ROUND(COALESCE(STDDEV_SAMP(CASE WHEN jm_a > 0 THEN jm_a END), 0.0), 4) AS jm_corrente_std_a,
            ROUND(SUM(0.5 * (jm_a + prev_jm_a) * dt_eff_s), 4) AS jm_energia_as,
            ROUND(SUM(0.5 * (jm_a * jm_a + prev_jm_a * prev_jm_a) * dt_eff_s), 4) AS jm_energia_i2t_a2s,
            ROUND(SUM(CASE WHEN jm_a >= {OVERCURRENT_THRESHOLD_A} THEN dt_eff_s ELSE 0.0 END), 4) AS jm_tempo_sobrecorrente_s,
            ROUND(SUM(CASE WHEN jm_a >= {STALL_THRESHOLD_A} THEN dt_eff_s ELSE 0.0 END), 4) AS jm_tempo_travamento_s
        FROM enriched
        GROUP BY equipamento, ep_seq
    ),
    bad_q AS (
        SELECT equipamento, ts AS bad_ts FROM read_parquet('{bad_sql}')
    )
    SELECT
        e.*,
        CASE
            WHEN e.pa_corrente_mediana_a > 0 THEN ROUND(e.pa_corrente_pico_a / e.pa_corrente_mediana_a, 4)
            ELSE 0.0
        END AS pa_indice_choque,
        CASE
            WHEN e.jm_corrente_mediana_a > 0 THEN ROUND(e.jm_corrente_pico_a / e.jm_corrente_mediana_a, 4)
            ELSE 0.0
        END AS jm_indice_choque,
        CASE
            WHEN e.pa_ativo AND e.jm_ativo THEN ROUND(epoch(e.jm_ts_inicio - e.pa_ts_inicio), 4)
            ELSE NULL
        END AS defasagem_pa_jm_inicio_s,
        CASE
            WHEN e.pa_ativo AND e.jm_ativo THEN ROUND(epoch(e.jm_ts_fim - e.pa_ts_fim), 4)
            ELSE NULL
        END AS defasagem_pa_jm_fim_s,
        CASE
            WHEN e.pa_energia_i2t_a2s > 0 AND e.jm_energia_i2t_a2s > 0
            THEN ROUND(e.jm_energia_i2t_a2s / e.pa_energia_i2t_a2s, 4)
            ELSE NULL
        END AS razao_energia_jm_pa,
        CASE
            WHEN e.pa_ativo AND e.jm_ativo
            THEN ROUND(e.jm_corrente_mediana_a - e.pa_corrente_mediana_a, 4)
            ELSE NULL
        END AS delta_patamar_jm_pa_a,
        EXISTS (
            SELECT 1 FROM bad_q b
            WHERE b.equipamento = e.equipamento
              AND b.bad_ts BETWEEN e.ts_inicio - INTERVAL 5 SECOND AND e.ts_fim + INTERVAL 5 SECOND
        ) AS teve_bad_null_proximo
    FROM ep_agg e
    ORDER BY e.equipamento, e.ts_inicio;
    """
    return con.execute(query).df()


def _pair_machines(df_ep: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pareia episodios entre MCH_4123 e MCH_4124 (par conjugado / travessao) ate +-15s."""
    e1 = df_ep[df_ep["equipamento"] == "MCH_4123"].sort_values("ts_inicio").reset_index(drop=True)
    e2 = df_ep[df_ep["equipamento"] == "MCH_4124"].sort_values("ts_inicio").reset_index(drop=True)

    df_ep = df_ep.copy()
    df_ep["pareado_ok"] = False
    df_ep["episode_id_par"] = None
    df_ep["defasagem_par_4123_4124_s"] = np.nan
    df_ep["delta_energia_i2t_par_jm"] = np.nan
    df_ep["delta_energia_i2t_par_pa"] = np.nan

    if e1.empty or e2.empty:
        return df_ep, pd.DataFrame()

    merged = pd.merge_asof(
        e1[
            [
                "episode_id",
                "ts_inicio",
                "data_dia",
                "in_baseline_window",
                "duracao_total_s",
                "pa_energia_i2t_a2s",
                "jm_energia_i2t_a2s",
                "pa_corrente_mediana_a",
                "jm_corrente_mediana_a",
            ]
        ],
        e2[
            [
                "episode_id",
                "ts_inicio",
                "duracao_total_s",
                "pa_energia_i2t_a2s",
                "jm_energia_i2t_a2s",
                "pa_corrente_mediana_a",
                "jm_corrente_mediana_a",
            ]
        ],
        on="ts_inicio",
        direction="nearest",
        tolerance=pd.Timedelta(seconds=PAIR_MAX_LAG_S),
        suffixes=("_4123", "_4124"),
    )

    # Recupera ts_inicio exato de MCH_4124 para calcular defasagem com sinal (ts_4124 - ts_4123)
    ts_map_4124 = e2.set_index("episode_id")["ts_inicio"]
    pairs = merged.dropna(subset=["episode_id_4124"]).copy()
    pairs["ts_inicio_4124"] = pairs["episode_id_4124"].map(ts_map_4124)
    pairs["defasagem_par_4123_4124_s"] = (
        (pairs["ts_inicio_4124"] - pairs["ts_inicio"]).dt.total_seconds().round(4)
    )
    pairs["abs_lag"] = pairs["defasagem_par_4123_4124_s"].abs()
    # Garante pareamento bijetivo 1-para-1 (mantem menor defasagem absoluta por episodio 4124)
    pairs = pairs.sort_values("abs_lag").drop_duplicates(subset=["episode_id_4124"], keep="first")
    pairs = pairs.sort_values("ts_inicio").reset_index(drop=True)

    pairs["delta_energia_i2t_par_jm"] = (
        pairs["jm_energia_i2t_a2s_4124"] - pairs["jm_energia_i2t_a2s_4123"]
    ).round(4)
    pairs["delta_energia_i2t_par_pa"] = (
        pairs["pa_energia_i2t_a2s_4124"] - pairs["pa_energia_i2t_a2s_4123"]
    ).round(4)
    pairs["delta_duracao_par_s"] = (
        pairs["duracao_total_s_4124"] - pairs["duracao_total_s_4123"]
    ).round(4)
    pairs = pairs.rename(columns={"ts_inicio": "ts_inicio_4123"}).drop(columns=["abs_lag"])

    # Mapeia de volta para a tabela principal de episodios
    map_4123 = pairs.set_index("episode_id_4123")
    map_4124 = pairs.set_index("episode_id_4124")

    idx_4123 = df_ep["episode_id"].isin(map_4123.index)
    df_ep.loc[idx_4123, "pareado_ok"] = True
    df_ep.loc[idx_4123, "episode_id_par"] = df_ep.loc[idx_4123, "episode_id"].map(map_4123["episode_id_4124"])
    df_ep.loc[idx_4123, "defasagem_par_4123_4124_s"] = df_ep.loc[idx_4123, "episode_id"].map(
        map_4123["defasagem_par_4123_4124_s"]
    )
    df_ep.loc[idx_4123, "delta_energia_i2t_par_jm"] = df_ep.loc[idx_4123, "episode_id"].map(
        map_4123["delta_energia_i2t_par_jm"]
    )
    df_ep.loc[idx_4123, "delta_energia_i2t_par_pa"] = df_ep.loc[idx_4123, "episode_id"].map(
        map_4123["delta_energia_i2t_par_pa"]
    )

    idx_4124 = df_ep["episode_id"].isin(map_4124.index)
    df_ep.loc[idx_4124, "pareado_ok"] = True
    df_ep.loc[idx_4124, "episode_id_par"] = df_ep.loc[idx_4124, "episode_id"].map(map_4124["episode_id_4123"])
    df_ep.loc[idx_4124, "defasagem_par_4123_4124_s"] = df_ep.loc[idx_4124, "episode_id"].map(
        map_4124["defasagem_par_4123_4124_s"]
    )
    df_ep.loc[idx_4124, "delta_energia_i2t_par_jm"] = -df_ep.loc[idx_4124, "episode_id"].map(
        map_4124["delta_energia_i2t_par_jm"]
    )
    df_ep.loc[idx_4124, "delta_energia_i2t_par_pa"] = -df_ep.loc[idx_4124, "episode_id"].map(
        map_4124["delta_energia_i2t_par_pa"]
    )

    return df_ep, pairs


def build_features(processed_dir: Path) -> dict[str, Any]:
    """Executa engenharia de features completa e salva Parquets + resumo JSON."""
    t0 = time.perf_counter()
    active_parquet = processed_dir / "telemetria_ativa.parquet"
    bad_parquet = processed_dir / "qualidade_bad_null.parquet"
    if not active_parquet.exists():
        raise FileNotFoundError(f"Parquet de entrada nao encontrado: {active_parquet}")

    con = duckdb.connect()
    df_ep = _extract_episodes_duckdb(con, active_parquet, bad_parquet)
    con.close()

    df_ep, df_pairs = _pair_machines(df_ep)

    ep_out = processed_dir / "features_episodios.parquet"
    pairs_out = processed_dir / "pareamento_4123_4124.parquet"
    df_ep.to_parquet(ep_out, index=False, compression="zstd")
    df_pairs.to_parquet(pairs_out, index=False, compression="zstd")

    per_equip_summary = []
    for eq, grp in df_ep.groupby("equipamento"):
        base = grp[grp["in_baseline_window"] & grp["pa_ativo"] & grp["jm_ativo"]]
        per_equip_summary.append(
            {
                "equipamento": eq,
                "episodios_totais": int(len(grp)),
                "episodios_baseline_completos": int(len(base)),
                "episodios_pareados": int(grp["pareado_ok"].sum()),
                "taxa_pareamento_pct": round(float(grp["pareado_ok"].mean() * 100.0), 2),
                "duracao_total_mediana_s": round(float(base["duracao_total_s"].median()), 4),
                "pa_duracao_mediana_s": round(float(base["pa_duracao_s"].median()), 4),
                "jm_duracao_mediana_s": round(float(base["jm_duracao_s"].median()), 4),
                "pa_pico_p50_p95_p99_a": [
                    round(float(x), 4) for x in base["pa_corrente_pico_a"].quantile([0.5, 0.95, 0.99])
                ],
                "jm_pico_p50_p95_p99_a": [
                    round(float(x), 4) for x in base["jm_corrente_pico_a"].quantile([0.5, 0.95, 0.99])
                ],
                "pa_patamar_mediana_a": round(float(base["pa_corrente_mediana_a"].median()), 4),
                "jm_patamar_mediana_a": round(float(base["jm_corrente_mediana_a"].median()), 4),
                "pa_energia_i2t_mediana_a2s": round(float(base["pa_energia_i2t_a2s"].median()), 4),
                "jm_energia_i2t_mediana_a2s": round(float(base["jm_energia_i2t_a2s"].median()), 4),
                "defasagem_pa_jm_p10_p50_p90_s": [
                    round(float(x), 4)
                    for x in base["defasagem_pa_jm_inicio_s"].dropna().quantile([0.1, 0.5, 0.9])
                ],
                "episodios_com_bad_null_proximo": int(grp["teve_bad_null_proximo"].sum()),
            }
        )

    pair_base = df_pairs[df_pairs["in_baseline_window"]] if not df_pairs.empty else df_pairs
    summary = {
        "pipeline": "TRILHA_CBM_FEATURE_ENGINEERING_DT_REAL",
        "executed_at_iso": datetime.now().isoformat(timespec="seconds"),
        "parameters": {
            "episode_gap_s": EPISODE_GAP_S,
            "pair_max_lag_s": PAIR_MAX_LAG_S,
            "overcurrent_threshold_a": OVERCURRENT_THRESHOLD_A,
            "stall_threshold_a": STALL_THRESHOLD_A,
        },
        "total_episodes": int(len(df_ep)),
        "total_paired_maneuvers": int(len(df_pairs)),
        "paired_lag_4123_4124_baseline_p10_p50_p90_s": (
            [
                round(float(x), 4)
                for x in pair_base["defasagem_par_4123_4124_s"].quantile([0.1, 0.5, 0.9])
            ]
            if not pair_base.empty
            else []
        ),
        "equipments": per_equip_summary,
        "outputs": {
            "features_episodios_mb": round(ep_out.stat().st_size / (1024**2), 2),
            "pareamento_4123_4124_mb": round(pairs_out.stat().st_size / (1024**2), 2),
        },
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }

    summary_path = processed_dir / "resumo_features.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[FEATURES] OK em {summary['elapsed_seconds']}s | "
        f"episodios={summary['total_episodes']:,} | pares={summary['total_paired_maneuvers']:,} | "
        f"lag_par_p50={summary['paired_lag_4123_4124_baseline_p10_p50_p90_s']}"
    )
    return summary


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Feature Engineering por Episodio (TRILHA CBM)")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=project_root / "data" / "processed",
        help="Diretorio com Parquets processados",
    )
    args = parser.parse_args()
    build_features(args.processed_dir)


if __name__ == "__main__":
    main()
