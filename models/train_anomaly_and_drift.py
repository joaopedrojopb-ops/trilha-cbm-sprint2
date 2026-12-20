"""Modelagem de anomalias/drift nao supervisionada + Surrogate XGBoost/SHAP (simulado).

Transparencia metodologica obrigatoria:
- NAO existem rotulos reais de Ordens de Servico (OS) ou falhas no pacote de dados.
- Camada 1 (BASE OFICIAL REAL): Deteccao de anomalias nao supervisionada (IsolationForest +
  Z-score robusto via MAD) por equipamento e monitoramento de drift/degradacao temporal
  priorizando a janela continua 01/05/2026 a 04/09/2026.
- Camada 2 (COMPLEMENTAR SIMULADA / REGRA FISICA): Classificacao de severidade (VERDE/LARANJA/
  VERMELHO), modo de falha fisico hipotetico, surrogate XGBoost + SHAP (TreeExplainer) e matriz
  de risco financeiro simulada — explicitamente rotulados como SIMULADO_REGRA_FISICA.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "trilha_cbm_mpl"))

import duckdb
import joblib
import matplotlib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score
from sklearn.preprocessing import RobustScaler
from xgboost import XGBClassifier

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FEATURE_COLS = [
    "pa_duracao_s",
    "jm_duracao_s",
    "pa_corrente_pico_a",
    "jm_corrente_pico_a",
    "pa_corrente_mediana_a",
    "jm_corrente_mediana_a",
    "pa_energia_i2t_a2s",
    "jm_energia_i2t_a2s",
    "pa_indice_choque",
    "jm_indice_choque",
    "pa_tempo_sobrecorrente_s",
    "jm_tempo_sobrecorrente_s",
    "defasagem_pa_jm_inicio_s",
    "delta_patamar_jm_pa_a",
]

FEATURE_LABELS_PT = {
    "pa_duracao_s": "Duracao PA (s)",
    "jm_duracao_s": "Duracao JM (s)",
    "pa_corrente_pico_a": "Pico Inrush PA (A)",
    "jm_corrente_pico_a": "Pico Inrush JM (A)",
    "pa_corrente_mediana_a": "Patamar Mediano PA (A)",
    "jm_corrente_mediana_a": "Patamar Mediano JM (A)",
    "pa_energia_i2t_a2s": "Energia Termica I2t PA (A2.s)",
    "jm_energia_i2t_a2s": "Energia Termica I2t JM (A2.s)",
    "pa_indice_choque": "Indice de Choque PA",
    "jm_indice_choque": "Indice de Choque JM",
    "pa_tempo_sobrecorrente_s": "Tempo Sobrecorrente PA (s)",
    "jm_tempo_sobrecorrente_s": "Tempo Sobrecorrente JM (s)",
    "defasagem_pa_jm_inicio_s": "Defasagem PA->JM (s)",
    "delta_patamar_jm_pa_a": "Delta Patamar JM-PA (A)",
}

# Parametros simulados de custo por modo (alinhados a matriz conceitual da Sprint 1)
SIMULATED_MODE_COSTS_BRL = {
    "OPERACAO_NOMINAL": 0.0,
    "SOBREESFORCO_ATRITO_PA": 18500.0,
    "SOBREESFORCO_ATRITO_JM": 24000.0,
    "ATRASO_SINCRONISMO_PA_JM": 21000.0,
    "INDICIO_TRAVAMENTO_EMBREAGEM": 65000.0,
}

PEAK_HOURS = {6, 7, 8, 9, 17, 18, 19, 20}


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index (PSI) para quantificar drift entre inicio e fim do baseline."""
    expected = expected[np.isfinite(expected)]
    actual = actual[np.isfinite(actual)]
    if len(expected) < 20 or len(actual) < 20:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, bins + 1)
    edges = np.unique(np.quantile(expected, quantiles))
    if len(edges) < 3:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf
    exp_pct = np.histogram(expected, bins=edges)[0] / len(expected)
    act_pct = np.histogram(actual, bins=edges)[0] / len(actual)
    eps = 1e-6
    exp_pct = np.clip(exp_pct, eps, None)
    act_pct = np.clip(act_pct, eps, None)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def _fit_unsupervised_per_equipment(
    df: pd.DataFrame, artifacts_dir: Path
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Camada 1 (REAL): IsolationForest + Z-score robusto (MAD) por equipamento no baseline."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    stats_by_eq: dict[str, Any] = {}

    for equip, grp in df.groupby("equipamento"):
        g = grp.copy().reset_index(drop=True)
        base_mask = g["in_baseline_window"] & g["pa_ativo"] & g["jm_ativo"] & (g["duracao_total_s"] > 0.2)
        base_df = g.loc[base_mask, FEATURE_COLS]

        medians = base_df.median()
        mads = (base_df - medians).abs().median()
        q75 = base_df.quantile(0.75)
        q25 = base_df.quantile(0.25)
        iqr_scale = (q75 - q25) / 1.349
        stds = base_df.std().replace(0.0, 1.0)
        # Piso fisico/estatistico evita explosao de Z-score em sinais quantizados a 10 Hz
        min_phys_floor = pd.Series(
            {
                "pa_duracao_s": 0.15,
                "jm_duracao_s": 0.15,
                "pa_corrente_pico_a": 0.15,
                "jm_corrente_pico_a": 0.15,
                "pa_corrente_mediana_a": 0.03,
                "jm_corrente_mediana_a": 0.03,
                "pa_energia_i2t_a2s": 0.40,
                "jm_energia_i2t_a2s": 0.40,
                "pa_indice_choque": 0.12,
                "jm_indice_choque": 0.12,
                "pa_tempo_sobrecorrente_s": 0.10,
                "jm_tempo_sobrecorrente_s": 0.10,
                "defasagem_pa_jm_inicio_s": 0.10,
                "delta_patamar_jm_pa_a": 0.03,
            }
        )
        scales = pd.concat(
            [1.4826 * mads, iqr_scale, 0.5 * stds, min_phys_floor], axis=1
        ).max(axis=1).replace(0.0, 1.0)

        x_full = g[FEATURE_COLS].fillna(medians)
        x_base = base_df.fillna(medians)

        scaler = RobustScaler()
        x_base_scaled = scaler.fit_transform(x_base)
        x_full_scaled = scaler.transform(x_full)

        iso = IsolationForest(
            n_estimators=200,
            max_samples=min(2048, len(x_base_scaled)),
            contamination=0.02,
            random_state=42,
            n_jobs=-1,
        )
        iso.fit(x_base_scaled)

        # decision_function: maior = normal, menor = anomalo; invertemos para score_anomalia (maior = pior)
        raw_score = -iso.decision_function(x_full_scaled)
        base_scores = raw_score[base_mask.to_numpy()]
        p95 = float(np.quantile(base_scores, 0.95))
        p98 = float(np.quantile(base_scores, 0.98))
        p995 = float(np.quantile(base_scores, 0.995))

        # Normaliza score para faixa interpretavel [0, 100] baseado no baseline
        s_min = float(np.quantile(base_scores, 0.01))
        s_max = float(np.quantile(base_scores, 0.999))
        score_0_100 = np.clip((raw_score - s_min) / max(s_max - s_min, 1e-6) * 100.0, 0.0, 100.0)

        # Z-score robusto (MAD) por atributo fisico
        z_mat = ((x_full - medians) / scales).abs()
        max_z = z_mat.max(axis=1)
        top_feat_idx = z_mat.to_numpy().argmax(axis=1)
        top_feat_names = [FEATURE_COLS[i] for i in top_feat_idx]

        g["score_anomalia_iforest"] = np.round(raw_score, 5)
        g["score_anomalia_0_100"] = np.round(score_0_100, 2)
        g["anomalia_iforest"] = (raw_score >= p98)
        g["max_z_robusto_mad"] = np.round(max_z.to_numpy(), 3)
        g["fator_fisico_dominante_unsup"] = top_feat_names
        g["fator_fisico_dominante_pt"] = [FEATURE_LABELS_PT[c] for c in top_feat_names]

        # Regras fisicas transparentes + score nao supervisionado -> niveis simulados Sprint 1
        # Explicitamente marcados como SIMULADO_REGRA_FISICA (sem rotulos reais de OS)
        cond_vermelho = (
            (raw_score >= p995)
            | (g["pa_tempo_travamento_s"] >= 0.6)
            | (g["jm_tempo_travamento_s"] >= 0.6)
            | (g["pa_duracao_s"] >= 8.0)
            | (g["jm_duracao_s"] >= 8.0)
        )
        cond_laranja = (
            (~cond_vermelho)
            & (
                (raw_score >= p95)
                | (g["pa_tempo_sobrecorrente_s"] >= 0.8)
                | (g["jm_tempo_sobrecorrente_s"] >= 0.8)
                | (g["max_z_robusto_mad"] >= 7.0)
            )
        )
        g["ds_nivel_alerta_simulado"] = np.where(
            cond_vermelho, "VERMELHO", np.where(cond_laranja, "LARANJA", "VERDE")
        )

        # Classificacao do modo fisico hipotetico (regra fisica explicavel)
        modes = []
        for row in g.itertuples(index=False):
            if row.ds_nivel_alerta_simulado == "VERDE":
                modes.append("OPERACAO_NOMINAL")
            elif row.pa_tempo_travamento_s >= 0.5 or row.jm_tempo_travamento_s >= 0.5:
                modes.append("INDICIO_TRAVAMENTO_EMBREAGEM")
            elif row.fator_fisico_dominante_unsup in ("defasagem_pa_jm_inicio_s", "delta_patamar_jm_pa_a"):
                modes.append("ATRASO_SINCRONISMO_PA_JM")
            elif row.fator_fisico_dominante_unsup.startswith("jm_"):
                modes.append("SOBREESFORCO_ATRITO_JM")
            else:
                modes.append("SOBREESFORCO_ATRITO_PA")
        g["modo_falha_simulado"] = modes
        g["origem_rotulo"] = "SIMULADO_REGRA_FISICA"

        # Risco financeiro simulado (alinhado a matriz da Sprint 1)
        base_costs = np.array([SIMULATED_MODE_COSTS_BRL[m] for m in modes], dtype=np.float64)
        peak_mult = np.where(g["hora"].isin(PEAK_HOURS), 1.45, 1.0)
        prob_sim = np.clip(g["score_anomalia_0_100"].to_numpy() / 100.0, 0.01, 0.99)
        prob_sim = np.where(g["ds_nivel_alerta_simulado"] == "VERDE", prob_sim * 0.15, prob_sim)
        g["probabilidade_risco_simulada_pct"] = np.round(prob_sim * 100.0, 2)
        g["risco_financeiro_simulado_brl"] = np.round(prob_sim * base_costs * peak_mult, 2)

        joblib.dump(
            {"scaler": scaler, "model": iso, "medians": medians.to_dict(), "scales": scales.to_dict(), "p95": p95, "p98": p98, "p995": p995},
            artifacts_dir / f"isolation_forest_{equip.lower()}.joblib",
        )

        g_base = g[base_mask]
        stats_by_eq[equip] = {
            "baseline_episodes_trained": int(len(g_base)),
            "total_episodes_scored": int(len(g)),
            "threshold_p95": round(p95, 5),
            "threshold_p98_anomaly": round(p98, 5),
            "threshold_p995_critical": round(p995, 5),
            "baseline_anomaly_rate_pct": round(float(g_base["anomalia_iforest"].mean() * 100.0), 2),
            "alert_counts_baseline_simulado": g_base["ds_nivel_alerta_simulado"].value_counts().to_dict(),
            "mode_counts_baseline_simulado": g_base["modo_falha_simulado"].value_counts().to_dict(),
        }
        parts.append(g)

    return pd.concat(parts, ignore_index=True).sort_values(["equipamento", "ts_inicio"]), stats_by_eq


def _compute_drift_analysis(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Monitora degradacao/drift diario e PSI na janela continua 01/05/2026 a 04/09/2026."""
    df_complete = df[df["pa_ativo"] & df["jm_ativo"] & (df["duracao_total_s"] > 0.2)].copy()
    daily = (
        df_complete.groupby(["equipamento", "data_dia", "in_baseline_window"], as_index=False)
        .agg(
            episodios=("episode_id", "count"),
            pa_energia_i2t_med=("pa_energia_i2t_a2s", "median"),
            jm_energia_i2t_med=("jm_energia_i2t_a2s", "median"),
            pa_patamar_med=("pa_corrente_mediana_a", "median"),
            jm_patamar_med=("jm_corrente_mediana_a", "median"),
            pa_duracao_med=("pa_duracao_s", "median"),
            jm_duracao_med=("jm_duracao_s", "median"),
            defasagem_pa_jm_med=("defasagem_pa_jm_inicio_s", "median"),
            taxa_anomalia_pct=("anomalia_iforest", lambda s: round(float(s.mean() * 100.0), 2)),
            alertas_laranja_vermelho=(
                "ds_nivel_alerta_simulado",
                lambda s: int((s != "VERDE").sum()),
            ),
            score_medio_0_100=("score_anomalia_0_100", "mean"),
        )
        .sort_values(["equipamento", "data_dia"])
    )

    for col in ("pa_energia_i2t_med", "jm_energia_i2t_med", "taxa_anomalia_pct", "defasagem_pa_jm_med"):
        daily[f"{col}_mm7d"] = (
            daily.groupby("equipamento")[col]
            .transform(lambda s: s.rolling(7, min_periods=1).mean())
            .round(4)
        )

    drift_summary: dict[str, Any] = {}
    drift_features = [
        "pa_energia_i2t_a2s",
        "jm_energia_i2t_a2s",
        "pa_corrente_mediana_a",
        "jm_corrente_mediana_a",
        "pa_duracao_s",
        "jm_duracao_s",
        "defasagem_pa_jm_inicio_s",
    ]
    for equip, grp in df_complete[df_complete["in_baseline_window"]].groupby("equipamento"):
        early = grp[grp["ts_inicio"] < pd.Timestamp("2026-06-01")]
        late = grp[grp["ts_inicio"] >= pd.Timestamp("2026-08-01")]
        eq_drift = {}
        day_num = (grp["ts_inicio"] - pd.Timestamp("2026-05-01")).dt.total_seconds() / 86400.0

        for col in drift_features:
            psi = compute_psi(early[col].to_numpy(), late[col].to_numpy())
            valid = grp[col].notna()
            slope_30d = 0.0
            if valid.sum() > 10:
                slope_per_day = float(np.polyfit(day_num[valid], grp.loc[valid, col], 1)[0])
                slope_30d = slope_per_day * 30.0
            psi_status = "ESTAVEL" if psi < 0.10 else ("DRIFT_MODERADO" if psi < 0.25 else "DRIFT_ALTO")
            eq_drift[col] = {
                "early_may_median": round(float(early[col].median()), 4),
                "late_aug_sep_median": round(float(late[col].median()), 4),
                "delta_pct": round(
                    float(
                        (late[col].median() - early[col].median())
                        / max(abs(float(early[col].median())), 1e-6)
                        * 100.0
                    ),
                    2,
                ),
                "slope_per_30_days": round(slope_30d, 4),
                "psi": round(psi, 4),
                "psi_status": psi_status,
            }
        drift_summary[equip] = eq_drift

    return daily, drift_summary


def _train_xgboost_shap_surrogate(
    df: pd.DataFrame, artifacts_dir: Path
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Camada 2 (SIMULADO_REGRA_FISICA): Surrogate XGBoost + SHAP (TreeExplainer).

    Split estritamente temporal (Mai-Jul treino -> Ago-04/09 validacao) para evitar vazamento.
    """
    base = df[df["in_baseline_window"] & df["pa_ativo"] & df["jm_ativo"] & (df["duracao_total_s"] > 0.2)].copy()
    base["equip_is_4124"] = (base["equipamento"] == "MCH_4124").astype(int)
    model_cols = FEATURE_COLS + ["equip_is_4124"]
    medians = base[model_cols].median()

    x_all = base[model_cols].fillna(medians)
    y_all = (base["ds_nivel_alerta_simulado"] != "VERDE").astype(int)

    split_ts = pd.Timestamp("2026-08-01 00:00:00")
    train_mask = base["ts_inicio"] < split_ts
    test_mask = base["ts_inicio"] >= split_ts

    x_train, y_train = x_all[train_mask], y_all[train_mask]
    x_test, y_test = x_all[test_mask], y_all[test_mask]

    scale_pos = float((y_train == 0).sum() / max(int((y_train == 1).sum()), 1))
    xgb = XGBClassifier(
        n_estimators=160,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=min(scale_pos, 15.0),
        eval_metric="logloss",
        random_state=42,
        n_jobs=-1,
    )
    xgb.fit(x_train, y_train)

    y_prob = xgb.predict_proba(x_test)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)

    metrics = {
        "aviso_metodologico": (
            "METRICAS DE FIDELIDADE DO SURROGATE A REGRA FISICA/ANOMALIA NAO SUPERVISIONADA. "
            "NAO representam acuracia contra falhas reais de Ordem de Servico (ausentes no pacote)."
        ),
        "origem_rotulo": "SIMULADO_REGRA_FISICA",
        "split_temporal": {
            "train_period": "2026-05-01 a 2026-07-31",
            "test_period": "2026-08-01 a 2026-09-04",
            "train_rows": int(len(x_train)),
            "test_rows": int(len(x_test)),
            "positive_rate_train_pct": round(float(y_train.mean() * 100.0), 2),
            "positive_rate_test_pct": round(float(y_test.mean() * 100.0), 2),
        },
        "roc_auc_surrogate": round(float(roc_auc_score(y_test, y_prob)), 4),
        "pr_auc_surrogate": round(float(average_precision_score(y_test, y_prob)), 4),
        "f1_surrogate": round(float(f1_score(y_test, y_pred)), 4),
    }

    # SHAP TreeExplainer em amostra estratificada de 3.000 episodios da validacao + todos alertas
    explainer = shap.TreeExplainer(xgb)
    sample_idx = np.concatenate(
        [
            x_test[y_test == 1].index.to_numpy()[:1500],
            x_test[y_test == 0].sample(n=min(1500, int((y_test == 0).sum())), random_state=42).index.to_numpy(),
        ]
    )
    x_shap = x_all.loc[sample_idx]
    shap_vals = explainer.shap_values(x_shap)
    if isinstance(shap_vals, list):
        shap_vals = shap_vals[-1]

    mean_abs_shap = np.abs(shap_vals).mean(axis=0)
    labels_pt = {**FEATURE_LABELS_PT, "equip_is_4124": "Indicador Maquina MCH_4124"}
    shap_df = (
        pd.DataFrame(
            {
                "feature": model_cols,
                "feature_pt": [labels_pt[c] for c in model_cols],
                "mean_abs_shap": np.round(mean_abs_shap, 5),
                "origem": "SIMULADO_REGRA_FISICA",
            }
        )
        .sort_values("mean_abs_shap", ascending=False)
        .reset_index(drop=True)
    )

    # Top-1 SHAP local para todos os episodios nao-VERDE (alinhado ao tx_fator_shap_top1 da Sprint 1)
    df = df.copy()
    df["tx_fator_shap_top1"] = df["fator_fisico_dominante_unsup"]
    df["tx_fator_shap_top1_pt"] = df["fator_fisico_dominante_pt"]

    flagged_mask = df["ds_nivel_alerta_simulado"] != "VERDE"
    if flagged_mask.any():
        x_flag = df.loc[flagged_mask, FEATURE_COLS].copy()
        x_flag["equip_is_4124"] = (df.loc[flagged_mask, "equipamento"] == "MCH_4124").astype(int)
        x_flag = x_flag.fillna(medians)
        sv_flag = explainer.shap_values(x_flag)
        if isinstance(sv_flag, list):
            sv_flag = sv_flag[-1]
        # Considera apenas features fisicas (ignora dummy de maquina para explicacao fisica)
        top_local_idx = np.abs(sv_flag[:, : len(FEATURE_COLS)]).argmax(axis=1)
        top_local_cols = [FEATURE_COLS[i] for i in top_local_idx]
        df.loc[flagged_mask, "tx_fator_shap_top1"] = top_local_cols
        df.loc[flagged_mask, "tx_fator_shap_top1_pt"] = [FEATURE_LABELS_PT[c] for c in top_local_cols]

    joblib.dump(
        {"model": xgb, "model_cols": model_cols, "medians": medians.to_dict(), "origem": "SIMULADO_REGRA_FISICA"},
        artifacts_dir / "xgboost_surrogate_simulado.joblib",
    )

    return df, shap_df, metrics


def _export_mvp_waveform_samples(df_diag: pd.DataFrame, processed_dir: Path) -> int:
    """Extrai curvas de alta resolucao (~36 episodios representativos) para o MVP e graficos."""
    selected = []
    base = df_diag[df_diag["in_baseline_window"] & df_diag["pa_ativo"] & df_diag["jm_ativo"]]
    for equip, grp in base.groupby("equipamento"):
        normal = grp[grp["ds_nivel_alerta_simulado"] == "VERDE"].sort_values("score_anomalia_0_100").iloc[
            len(grp[grp["ds_nivel_alerta_simulado"] == "VERDE"]) // 2 : len(grp[grp["ds_nivel_alerta_simulado"] == "VERDE"]) // 2 + 6
        ]
        laranja = (
            grp[grp["ds_nivel_alerta_simulado"] == "LARANJA"]
            .sort_values("score_anomalia_0_100", ascending=False)
            .head(6)
        )
        vermelho = (
            grp[grp["ds_nivel_alerta_simulado"] == "VERMELHO"]
            .sort_values("score_anomalia_0_100", ascending=False)
            .head(6)
        )
        selected.extend([normal, laranja, vermelho])

    sel_df = pd.concat(selected, ignore_index=True)[
        [
            "equipamento",
            "episode_id",
            "ts_inicio",
            "ts_fim",
            "ds_nivel_alerta_simulado",
            "modo_falha_simulado",
            "score_anomalia_0_100",
            "tx_fator_shap_top1_pt",
        ]
    ]

    con = duckdb.connect()
    con.register("sel_eps", sel_df)
    act_sql = (processed_dir / "telemetria_ativa.parquet").as_posix().replace("'", "''")
    out_sql = (processed_dir / "amostra_curvas_mvp.parquet").as_posix().replace("'", "''")
    con.execute(
        f"""
        COPY (
            SELECT
                s.equipamento,
                s.episode_id,
                s.ds_nivel_alerta_simulado,
                s.modo_falha_simulado,
                s.score_anomalia_0_100,
                s.tx_fator_shap_top1_pt,
                t.ts,
                ROUND(epoch(t.ts - s.ts_inicio), 4) AS t_rel_s,
                COALESCE(t.pa_corrente_a, 0.0) AS pa_corrente_a,
                COALESCE(t.jm_corrente_a, 0.0) AS jm_corrente_a
            FROM sel_eps s
            JOIN read_parquet('{act_sql}') t
              ON t.equipamento = s.equipamento
             AND t.ts BETWEEN s.ts_inicio AND s.ts_fim
            ORDER BY s.equipamento, s.episode_id, t.ts
        ) TO '{out_sql}' (FORMAT PARQUET, COMPRESSION ZSTD);
        """
    )
    n_rows = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{out_sql}')").fetchone()[0])
    con.close()
    return n_rows


def _generate_evidence_charts(
    processed_dir: Path,
    evidencias_dir: Path,
    df_diag: pd.DataFrame,
    df_daily_drift: pd.DataFrame,
    df_shap: pd.DataFrame,
) -> list[str]:
    """Gera 6 graficos em alta resolucao (200 DPI) em evidencias/ para relatorio e PPTX."""
    evidencias_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FAFAFA",
            "axes.edgecolor": "#CCCCCC",
            "axes.grid": True,
            "grid.alpha": 0.35,
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
        }
    )

    generated: list[str] = []
    colors = {"MCH_4123": "#1B4F72", "MCH_4124": "#D4AC0D"}

    # 1. Cobertura diaria e taxa de amostragem variavel (dt real)
    cov = pd.read_parquet(processed_dir / "cobertura_diaria.parquet")
    cov["data_dia"] = pd.to_datetime(cov["data_dia"])
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True)
    for eq, grp in cov.groupby("equipamento"):
        ax1.plot(grp["data_dia"], grp["linhas_ativas"] / 1000.0, label=eq, color=colors[eq], lw=1.6, alpha=0.9)
        ax2.plot(grp["data_dia"], grp["dt_mediano_ms"], label=eq, color=colors[eq], lw=1.6, marker="o", ms=2.2)
    for ax in (ax1, ax2):
        ax.axvspan(pd.Timestamp("2026-05-01"), pd.Timestamp("2026-09-04"), color="#27AE60", alpha=0.10, label="Baseline continuo (01/05-04/09/2026)")
    ax1.set_title("Cobertura Diaria de Leituras Ativas e Janela Continua Prioritaria (277,1M linhas auditadas)")
    ax1.set_ylabel("Leituras ativas (milhares/dia)")
    ax1.legend(loc="upper left", ncol=3, fontsize=8.5)
    ax2.set_title("Variacao da Taxa de Amostragem (dt mediano em ms) — Prova da Obrigatoriedade de dt Real")
    ax2.set_ylim(0, 260)
    ax2.set_ylabel("dt mediano (ms)")
    ax2.set_xlabel("Data")
    fig.tight_layout()
    p1 = evidencias_dir / "01_cobertura_temporal_taxa_amostragem.png"
    fig.savefig(p1, dpi=200)
    plt.close(fig)
    generated.append(p1.name)

    # 2. Assinatura fisica real PA e JM: Normal vs Anomalia (curvas de corrente)
    waves = pd.read_parquet(processed_dir / "amostra_curvas_mvp.parquet")
    ep_norm = (
        waves[(waves["equipamento"] == "MCH_4124") & (waves["ds_nivel_alerta_simulado"] == "VERDE")]["episode_id"]
        .iloc[0]
    )
    cand_stall = waves[
        (waves["equipamento"] == "MCH_4124")
        & (waves["modo_falha_simulado"] == "INDICIO_TRAVAMENTO_EMBREAGEM")
    ]
    if not cand_stall.empty:
        ep_anom = cand_stall.groupby("episode_id")["t_rel_s"].max().idxmax()
    else:
        ep_anom = (
            waves[(waves["equipamento"] == "MCH_4124") & (waves["ds_nivel_alerta_simulado"] == "VERMELHO")]
            .groupby("episode_id")["t_rel_s"]
            .max()
            .idxmax()
        )
    w_eq = waves[waves["equipamento"] == "MCH_4124"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.6), sharey=True)
    for ax, ep_id, titulo in [
        (ax1, ep_norm, f"Nominal (VERDE) — {ep_norm}"),
        (ax2, ep_anom, f"Anomalia / Travamento* (VERMELHO*) — {ep_anom}"),
    ]:
        sub = w_eq[w_eq["episode_id"] == ep_id]
        ax.plot(sub["t_rel_s"], sub["pa_corrente_a"], label="PA (Ponta de Agulha)", color="#1B4F72", lw=2.0)
        ax.plot(sub["t_rel_s"], sub["jm_corrente_a"], label="JM (Jacare Movel)", color="#E67E22", lw=2.0)
        ax.axhline(1.8, color="#C0392B", ls="--", lw=1.1, label="Sobrecorrente (1,8 A)")
        ax.axhline(2.5, color="#7D3C98", ls=":", lw=1.2, label="Travamento/Embreagem (2,5 A)")
        ax.set_title(titulo, fontsize=10)
        ax.set_xlabel("Tempo relativo no episodio (s)")
        ax.legend(loc="upper right", fontsize=8)
    ax1.set_ylabel("Corrente eletrica (A)")
    fig.suptitle(
        "Assinatura Real de Corrente: Ponta de Agulha (PA) vs Jacare Movel (JM) — *Rotulo por regra fisica",
        fontsize=10.5,
        fontweight="bold",
    )
    fig.tight_layout()
    p2 = evidencias_dir / "02_assinatura_fisica_pa_jm_curvas.png"
    fig.savefig(p2, dpi=200)
    plt.close(fig)
    generated.append(p2.name)

    # 3. Acoplamento PA->JM e Pareamento MCH_4123 <-> MCH_4124
    base = df_diag[df_diag["in_baseline_window"] & df_diag["pa_ativo"] & df_diag["jm_ativo"]]
    pairs = pd.read_parquet(processed_dir / "pareamento_4123_4124.parquet")
    pairs_base = pairs[pairs["in_baseline_window"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.5))
    lag_pa_jm = base["defasagem_pa_jm_inicio_s"].dropna()
    lag_pa_jm = lag_pa_jm[(lag_pa_jm >= -1.0) & (lag_pa_jm <= 3.0)]
    ax1.hist(lag_pa_jm, bins=60, color="#1B4F72", alpha=0.85, edgecolor="white")
    ax1.axvline(lag_pa_jm.median(), color="#C0392B", ls="--", lw=1.8, label=f"Mediana = {lag_pa_jm.median():.2f} s")
    ax1.set_title("Defasagem Interna PA -> JM (Mesma Maquina)")
    ax1.set_xlabel("t_inicio(JM) - t_inicio(PA) [s]")
    ax1.set_ylabel("Episodios (baseline)")
    ax1.legend()

    lag_par = pairs_base["defasagem_par_4123_4124_s"].dropna()
    lag_par = lag_par[(lag_par >= -5.0) & (lag_par <= 5.0)]
    ax2.hist(lag_par, bins=60, color="#D4AC0D", alpha=0.88, edgecolor="white")
    ax2.axvline(lag_par.median(), color="#C0392B", ls="--", lw=1.8, label=f"Mediana = {lag_par.median():.2f} s")
    ax2.set_title("Defasagem de Par Conjugado: MCH_4123 <-> MCH_4124", fontsize=10.5)
    ax2.set_xlabel("t_inicio(MCH_4124) - t_inicio(MCH_4123) [s]")
    ax2.set_ylabel("Manobras pareadas (baseline)")
    ax2.legend()
    fig.tight_layout()
    p3 = evidencias_dir / "03_acoplamento_pa_jm_e_pareamento_4123_4124.png"
    fig.savefig(p3, dpi=200)
    plt.close(fig)
    generated.append(p3.name)

    # 4. Anomalias nao supervisionadas e Drift de Energia I2t na janela 01/05 - 04/09/2026
    dd = df_daily_drift[df_daily_drift["in_baseline_window"]].copy()
    dd["data_dia"] = pd.to_datetime(dd["data_dia"])
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True)
    for eq, grp in dd.groupby("equipamento"):
        ax1.plot(grp["data_dia"], grp["jm_energia_i2t_med_mm7d"], label=f"{eq} JM (MM 7d)", color=colors[eq], lw=2.0)
        ax1.plot(grp["data_dia"], grp["pa_energia_i2t_med_mm7d"], label=f"{eq} PA (MM 7d)", color=colors[eq], lw=1.4, ls="--", alpha=0.8)
        ax2.plot(grp["data_dia"], grp["taxa_anomalia_pct_mm7d"], label=f"{eq} Taxa Anomalia (MM 7d)", color=colors[eq], lw=2.0)
    ax1.set_title("Monitoramento de Drift Fisico — Energia Termica Mediana I2t (01/05/2026 a 04/09/2026)")
    ax1.set_ylabel("Energia I2t (A2.s)")
    ax1.legend(loc="upper right", ncol=2, fontsize=8.5)
    ax2.set_title("Taxa Diaria de Anomalias Nao Supervisionadas (Isolation Forest — Base Real sem Labels de OS)")
    ax2.set_ylabel("Anomalias (%)")
    ax2.set_xlabel("Data")
    ax2.legend(loc="upper right", fontsize=9)
    fig.tight_layout()
    p4 = evidencias_dir / "04_anomalias_e_drift_baseline.png"
    fig.savefig(p4, dpi=200)
    plt.close(fig)
    generated.append(p4.name)

    # 5. Explicabilidade SHAP Global do Surrogate (rotulado como simulado/regra fisica)
    top10 = df_shap.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(11.0, 5.1))
    bars = ax.barh(top10["feature_pt"], top10["mean_abs_shap"], color="#1B4F72", alpha=0.9)
    max_w = float(top10["mean_abs_shap"].max()) if len(top10) else 1.0
    ax.set_xlim(0, max_w * 1.15)
    for b in bars:
        ax.text(b.get_width() + max_w * 0.015, b.get_y() + b.get_height() / 2, f"{b.get_width():.3f}", va="center", fontsize=8.5)
    ax.set_title("Explicabilidade Global SHAP — Surrogate XGBoost sobre Regra Fisica (SIMULADO)", fontsize=10.5)
    ax.set_xlabel("Importancia Media Absoluta |SHAP| (impacto no log-odds do alerta)")
    ax.text(
        0.99,
        0.02,
        "Nota: Rotulos de falha/OS ausentes no dataset; SHAP explica a fronteira fisica/nao supervisionada.",
        transform=ax.transAxes,
        ha="right",
        fontsize=8,
        style="italic",
        color="#555555",
    )
    fig.tight_layout()
    p5 = evidencias_dir / "05_explicabilidade_shap_surrogate.png"
    fig.savefig(p5, dpi=200)
    plt.close(fig)
    generated.append(p5.name)

    # 6. Matriz de Risco Financeiro Simulada por Hora do Dia (coerente com Sprint 1)
    hr = (
        base.groupby("hora", as_index=False)
        .agg(
            risco_medio_brl=("risco_financeiro_simulado_brl", "mean"),
            alertas_pct=("ds_nivel_alerta_simulado", lambda s: (s != "VERDE").mean() * 100.0),
        )
    )
    fig, ax1 = plt.subplots(figsize=(10.5, 4.6))
    bar_colors = ["#C0392B" if h in PEAK_HOURS else "#2E86C1" for h in hr["hora"]]
    ax1.bar(hr["hora"], hr["risco_medio_brl"], color=bar_colors, alpha=0.85, label="Exposicao simulada media/manobra (R$)")
    ax1.set_xlabel("Hora do dia (destaque em vermelho = horario de pico operacional)")
    ax1.set_ylabel("Risco Financeiro Simulado Medio (R$ / manobra)")
    ax1.set_xticks(range(0, 24))
    ax2 = ax1.twinx()
    ax2.plot(hr["hora"], hr["alertas_pct"], color="#1B2631", marker="o", lw=1.8, label="Taxa de alertas LARANJA+VERMELHO (%)")
    ax2.set_ylabel("Alertas LARANJA + VERMELHO (%)")
    ax1.set_title("Matriz Dinamica de Risco Financeiro por Faixa Horaria (CALIBRACAO SIMULADA — Sprint 1 -> 2)")
    fig.tight_layout()
    p6 = evidencias_dir / "06_matriz_risco_financeiro_simulada.png"
    fig.savefig(p6, dpi=200)
    plt.close(fig)
    generated.append(p6.name)

    return generated


def train_pipeline(processed_dir: Path, artifacts_dir: Path, evidencias_dir: Path) -> dict[str, Any]:
    """Executa modelagem completa, drift, SHAP surrogate, amostras de curva e graficos."""
    t0 = time.perf_counter()
    ep_path = processed_dir / "features_episodios.parquet"
    if not ep_path.exists():
        raise FileNotFoundError(f"Tabela de features nao encontrada: {ep_path}")

    df = pd.read_parquet(ep_path)
    df_diag, unsup_stats = _fit_unsupervised_per_equipment(df, artifacts_dir)
    df_daily_drift, drift_summary = _compute_drift_analysis(df_diag)
    df_diag, df_shap, surrogate_metrics = _train_xgboost_shap_surrogate(df_diag, artifacts_dir)

    diag_path = processed_dir / "diagnosticos_episodios.parquet"
    drift_path = processed_dir / "tendencia_drift_diaria.parquet"
    shap_path = processed_dir / "shap_importancia_global.parquet"

    df_diag.to_parquet(diag_path, index=False, compression="zstd")
    df_daily_drift.to_parquet(drift_path, index=False, compression="zstd")
    df_shap.to_parquet(shap_path, index=False, compression="zstd")

    n_wave_rows = _export_mvp_waveform_samples(df_diag, processed_dir)
    charts = _generate_evidence_charts(processed_dir, evidencias_dir, df_diag, df_daily_drift, df_shap)

    summary = {
        "pipeline": "TRILHA_CBM_ANOMALY_DRIFT_AND_SHAP_SURROGATE",
        "executed_at_iso": datetime.now().isoformat(timespec="seconds"),
        "nota_etica_e_dados": (
            "Base de deteccao de anomalias e drift e 100% nao supervisionada sobre dados reais "
            "(sem labels de OS/falha). Classificacao de severidade, surrogate XGBoost/SHAP e "
            "matriz de risco financeiro sao explicitamente rotulados como SIMULADO_REGRA_FISICA."
        ),
        "camada_1_nao_supervisionada_real": {
            "janela_baseline": "2026-05-01 a 2026-09-04",
            "features_fisicas": FEATURE_COLS,
            "por_equipamento": unsup_stats,
            "drift_psi_e_tendencia": drift_summary,
        },
        "camada_2_surrogate_simulado_regra_fisica": {
            "metricas_fidelidade": surrogate_metrics,
            "shap_top5_global": df_shap.head(5).to_dict(orient="records"),
        },
        "outputs": {
            "diagnosticos_episodios_rows": int(len(df_diag)),
            "tendencia_drift_diaria_rows": int(len(df_daily_drift)),
            "amostra_curvas_mvp_rows": n_wave_rows,
            "evidencias_geradas": charts,
        },
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }

    metrics_path = processed_dir / "metricas_modelos.json"
    metrics_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[MODELS] OK em {summary['elapsed_seconds']}s | "
        f"diagnosticos={len(df_diag):,} | ROC-AUC surrogate={surrogate_metrics['roc_auc_surrogate']} | "
        f"graficos={len(charts)}"
    )
    return summary


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Treino de Anomalias/Drift e Surrogate SHAP (TRILHA CBM)")
    parser.add_argument("--processed-dir", type=Path, default=project_root / "data" / "processed")
    parser.add_argument("--artifacts-dir", type=Path, default=project_root / "models" / "artifacts")
    parser.add_argument("--evidencias-dir", type=Path, default=project_root / "evidencias")
    args = parser.parse_args()
    train_pipeline(args.processed_dir, args.artifacts_dir, args.evidencias_dir)


if __name__ == "__main__":
    main()
