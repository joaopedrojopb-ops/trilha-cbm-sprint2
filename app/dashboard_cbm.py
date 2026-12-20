"""MVP Navegavel Streamlit — Projeto TRILHA CBM (Grupo Vertex Data | Sprint 2).

Execucao local:
    uv run streamlit run app/dashboard_cbm.py

Conformidade e transparencia:
- Dominio validado: PA = Ponta de Agulha | JM = Jacare Movel.
- Camada primaria: deteccao de anomalias (Isolation Forest + Z-score robusto MAD) e
  drift temporal 100% nao supervisionados sobre dados reais (sem rotulos de OS/falha).
- Camada complementar (niveis VERDE/LARANJA/VERMELHO, surrogate XGBoost/SHAP e matriz
  financeira): explicitamente rotulada como SIMULADO_REGRA_FISICA.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DOCS_DIR = PROJECT_ROOT / "docs"

ALERT_COLORS = {
    "VERDE": "#27AE60",
    "LARANJA": "#E67E22",
    "VERMELHO": "#C0392B",
}

PEAK_HOURS = {6, 7, 8, 9, 17, 18, 19, 20}
OVERNIGHT_MAINT_HOURS = {0, 1, 2, 3, 4}


@st.cache_data(show_spinner=False)
def load_dashboard_data(processed_dir: Path = PROCESSED_DIR) -> dict[str, Any]:
    """Carrega todos os Parquets e resumos JSON processados pela Sprint 2."""
    diag = pd.read_parquet(processed_dir / "diagnosticos_episodios.parquet")
    drift = pd.read_parquet(processed_dir / "tendencia_drift_diaria.parquet")
    pairs = pd.read_parquet(processed_dir / "pareamento_4123_4124.parquet")
    shap_df = pd.read_parquet(processed_dir / "shap_importancia_global.parquet")
    waves = pd.read_parquet(processed_dir / "amostra_curvas_mvp.parquet")
    cov = pd.read_parquet(processed_dir / "cobertura_diaria.parquet")
    bad_null = pd.read_parquet(processed_dir / "qualidade_bad_null.parquet")

    etl_audit = json.loads((processed_dir / "resumo_etl_auditoria.json").read_text(encoding="utf-8"))
    feat_summary = json.loads((processed_dir / "resumo_features.json").read_text(encoding="utf-8"))
    model_metrics = json.loads((processed_dir / "metricas_modelos.json").read_text(encoding="utf-8"))

    sanitize_path = DOCS_DIR / "relatorio_sanitizacao.json"
    sanitize_report = (
        json.loads(sanitize_path.read_text(encoding="utf-8")) if sanitize_path.exists() else {}
    )

    return {
        "diag": diag,
        "drift": drift,
        "pairs": pairs,
        "shap": shap_df,
        "waves": waves,
        "cov": cov,
        "bad_null": bad_null,
        "etl_audit": etl_audit,
        "feat_summary": feat_summary,
        "model_metrics": model_metrics,
        "sanitize": sanitize_report,
    }


def _protocol_for_alert(level: str, mode: str) -> str:
    if level == "VERMELHO":
        return "N3 / EMERGENCIA (Inspecao imediata de embreagem/travamento na janela noturna)"
    if level == "LARANJA":
        if "SINCRONISMO" in mode:
            return "N2 (Verificar sincronismo eletrico/mecanico PA -> JM e par conjugado)"
        return "N2 (Inspecao preventiva de atrito/lubrificacao em bancada noturna)"
    return "N1 (Monitoramento continuo CBM — operacao nominal)"


def main() -> None:
    st.set_page_config(
        page_title="TRILHA CBM — Painel Preditivo de AMV (Sprint 2)",
        page_icon="🚆",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
        .trilha-header {
            background: linear-gradient(90deg, #0F2C4C 0%, #1B4F72 72%, #F4C430 100%);
            padding: 1.1rem 1.4rem;
            border-radius: 10px;
            color: #FFFFFF;
            margin-bottom: 0.8rem;
        }
        .trilha-header h1 { margin: 0; font-size: 1.65rem; color: #FFFFFF; }
        .trilha-header p { margin: 0.25rem 0 0 0; font-size: 0.92rem; color: #F8F9FA; }
        .disclaimer-box {
            background-color: #FEF9E7;
            border-left: 5px solid #D4AC0D;
            padding: 0.7rem 1rem;
            border-radius: 6px;
            font-size: 0.88rem;
            color: #2C3E50;
            margin-bottom: 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="trilha-header">
            <h1>TRILHA CBM — Monitoramento Baseado na Condicao de Maquinas de Chave (AMV)</h1>
            <p>Grupo Vertex Data (1TSCOR) | Desafio Motiva / ViaQuatro (Linha 4-Amarela) | MVP Sprint 2 — PA (Ponta de Agulha) &amp; JM (Jacare Movel)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="disclaimer-box">
            <strong>Transparencia Metodologica &amp; Premissa de Seguranca (Foco em Minimizar Falsos Negativos):</strong>
            A deteccao de anomalias (<em>Isolation Forest + Z-score robusto MAD</em>) e o monitoramento de drift/PSI operam de forma
            <strong>100% nao supervisionada sobre dados reais</strong> (277,1M linhas auditadas, sem rotulos reais de OS/falha).
            Pela criticidade ferroviaria, o sistema <strong>prioriza reduzir falsos negativos (FN)</strong> e nao descarta alertas ou testes
            como "falso positivo" generico. A classificacao <code>VERDE / LARANJA / VERMELHO</code>, o surrogate <code>XGBoost + SHAP</code>
            e a matriz financeira (R$) sao <strong>explicitamente rotulados como SIMULADO_REGRA_FISICA</strong>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    data = load_dashboard_data()
    diag: pd.DataFrame = data["diag"]
    drift: pd.DataFrame = data["drift"]
    pairs: pd.DataFrame = data["pairs"]
    shap_df: pd.DataFrame = data["shap"]
    waves: pd.DataFrame = data["waves"]
    cov: pd.DataFrame = data["cov"]
    etl_audit = data["etl_audit"]
    model_metrics = data["model_metrics"]

    # Sidebar — Filtros operacionais
    st.sidebar.header("Filtros Operacionais")
    equips_sel = st.sidebar.multiselect(
        "Equipamentos (AMV)",
        options=["MCH_4123", "MCH_4124"],
        default=["MCH_4123", "MCH_4124"],
    )
    only_baseline = st.sidebar.checkbox(
        "Priorizar janela continua baseline (01/05/2026 a 04/09/2026)",
        value=True,
    )
    regime_horario = st.sidebar.radio(
        "Contexto de Janela Horaria (Sem Descarte Cego de Alertas)",
        options=[
            "Todas as horas (00h–23h) — visao integral (prioridade FN)",
            "Operacao comercial (05h–23h) — sinalizacao automatizada",
            "Janela noturna (00h–04h) — possivel manutencao / testes de obstaculo",
        ],
        index=0,
    )
    niveis_sel = st.sidebar.multiselect(
        "Nivel de Alerta (SIMULADO_REGRA_FISICA)",
        options=["VERMELHO", "LARANJA", "VERDE"],
        default=["VERMELHO", "LARANJA", "VERDE"],
    )

    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Dominio e hipoteses operacionais:\n"
        "• **PA** = Ponta de Agulha | **JM** = Jacare Movel\n"
        "• **Operacao automatizada** de sinalizacao\n"
        "• **dt real** (nunca contagem de linhas)\n"
        "• **Prioridade:** minimizar falsos negativos (FN)"
    )

    # Aplica filtros
    df_f = diag[diag["equipamento"].isin(equips_sel) & diag["pa_ativo"] & diag["jm_ativo"]].copy()
    if only_baseline:
        df_f = df_f[df_f["in_baseline_window"]]
    if regime_horario.startswith("Operacao comercial"):
        df_f = df_f[~df_f["hora"].isin(OVERNIGHT_MAINT_HOURS)]
    elif regime_horario.startswith("Janela noturna"):
        df_f = df_f[df_f["hora"].isin(OVERNIGHT_MAINT_HOURS)]
    df_f = df_f[df_f["ds_nivel_alerta_simulado"].isin(niveis_sel)]

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "1. Painel Executivo & Priorizacao",
            "2. Curvas Reais PA & JM",
            "3. Drift Temporal & Par Conjugado",
            "4. Explicabilidade (SHAP) & Risco Simulado",
            "5. Auditoria ETL, Etica & Conformidade",
        ]
    )

    # -------------------------------------------------------------------------
    # ABA 1 — PAINEL EXECUTIVO & PRIORIZACAO
    # -------------------------------------------------------------------------
    with tab1:
        c1, c2, c3, c4, c5 = st.columns(5)
        total_ep = len(df_f)
        n_anom = int(df_f["anomalia_iforest"].sum()) if total_ep else 0
        taxa_anom = (n_anom / total_ep * 100.0) if total_ep else 0.0
        n_verm = int((df_f["ds_nivel_alerta_simulado"] == "VERMELHO").sum())
        n_lar = int((df_f["ds_nivel_alerta_simulado"] == "LARANJA").sum())
        risco_med = float(df_f["risco_financeiro_simulado_brl"].mean()) if total_ep else 0.0

        c1.metric("Episodios Filtrados", f"{total_ep:,}".replace(",", "."))
        c2.metric("Anomalias Reais (IForest)", f"{n_anom:,}".replace(",", "."), f"{taxa_anom:.2f}%")
        c3.metric("Alertas VERMELHO (Sim.)", f"{n_verm:,}".replace(",", "."))
        c4.metric("Alertas LARANJA (Sim.)", f"{n_lar:,}".replace(",", "."))
        c5.metric("Risco Medio Simulado*", f"R$ {risco_med:,.2f}")

        col_left, col_right = st.columns([1.2, 1.0])
        with col_left:
            st.subheader("Resumo por Maquina de Chave (AMV)")
            if not df_f.empty:
                resumo_eq = (
                    df_f.groupby("equipamento", as_index=False)
                    .agg(
                        episodios=("episode_id", "count"),
                        anomalias_reais=("anomalia_iforest", "sum"),
                        taxa_anomalia_pct=("anomalia_iforest", lambda s: round(float(s.mean() * 100), 2)),
                        vermelho_sim=("ds_nivel_alerta_simulado", lambda s: int((s == "VERMELHO").sum())),
                        laranja_sim=("ds_nivel_alerta_simulado", lambda s: int((s == "LARANJA").sum())),
                        pa_i2t_med=("pa_energia_i2t_a2s", "median"),
                        jm_i2t_med=("jm_energia_i2t_a2s", "median"),
                        lag_pa_jm_med_s=("defasagem_pa_jm_inicio_s", "median"),
                    )
                )
                st.dataframe(resumo_eq, use_container_width=True, hide_index=True)

        with col_right:
            st.subheader("Distribuicao de Hipoteses Fisicas (Simulado)")
            if not df_f.empty:
                mode_counts = (
                    df_f[df_f["modo_falha_simulado"] != "OPERACAO_NOMINAL"]["modo_falha_simulado"]
                    .value_counts()
                    .reset_index()
                )
                mode_counts.columns = ["Hipotese Fisica (Regra)", "Episodios"]
                if not mode_counts.empty:
                    fig_modes = px.bar(
                        mode_counts,
                        x="Episodios",
                        y="Hipotese Fisica (Regra)",
                        orientation="h",
                        color_discrete_sequence=["#1B4F72"],
                    )
                    fig_modes.update_layout(height=250, margin=dict(l=10, r=10, t=10, b=10))
                    st.plotly_chart(fig_modes, use_container_width=True)
                else:
                    st.info("Nenhum episodio nao-nominal no filtro selecionado.")

        st.subheader("Fila de Priorizacao CBM — Top 25 Episodios por Score de Anomalia Real")
        top_df = (
            df_f.sort_values(["score_anomalia_0_100", "max_z_robusto_mad"], ascending=False)
            .head(25)
            .copy()
        )
        if not top_df.empty:
            top_df["protocolo_sugerido"] = [
                _protocol_for_alert(lv, md)
                for lv, md in zip(top_df["ds_nivel_alerta_simulado"], top_df["modo_falha_simulado"])
            ]
            cols_show = [
                "equipamento",
                "episode_id",
                "ts_inicio",
                "score_anomalia_0_100",
                "max_z_robusto_mad",
                "ds_nivel_alerta_simulado",
                "modo_falha_simulado",
                "tx_fator_shap_top1_pt",
                "pa_duracao_s",
                "jm_duracao_s",
                "pa_energia_i2t_a2s",
                "jm_energia_i2t_a2s",
                "risco_financeiro_simulado_brl",
                "protocolo_sugerido",
            ]
            st.dataframe(top_df[cols_show], use_container_width=True, hide_index=True)

            # Simulacao de aprovacao humana pelo Engenheiro do CCO (coerente com Sprint 1)
            with st.expander("Simular Fluxo de Aprovacao de Ordem de Servico (CCO — Human-in-the-Loop)"):
                ep_pick = st.selectbox("Selecionar episodio prioritario:", top_df["episode_id"].tolist())
                ep_row = top_df[top_df["episode_id"] == ep_pick].iloc[0]
                st.write(
                    f"**Equipamento:** `{ep_row['equipamento']}` | **Data/Hora:** `{ep_row['ts_inicio']}` | "
                    f"**Score Real:** `{ep_row['score_anomalia_0_100']}/100` | "
                    f"**Fator Fisico Top-1 (SHAP Sim.):** `{ep_row['tx_fator_shap_top1_pt']}`"
                )
                st.write(f"**Protocolo Sugerido:** {ep_row['protocolo_sugerido']}")
                if st.button("Registrar Validacao Tecnica Simulada (Sem Gravacao em Banco Produtivo)"):
                    st.success(
                        f"Validacao simulada registrada em sessao para {ep_pick}. "
                        "Apoio a decisao CBM: toda intervencao em campo requer aprovacao humana do Engenheiro do CCO."
                    )

    # -------------------------------------------------------------------------
    # ABA 2 — CURVAS REAIS DE CORRENTE PA & JM
    # -------------------------------------------------------------------------
    with tab2:
        st.subheader("Inspecao de Curvas Reais de Corrente: Ponta de Agulha (PA) vs Jacare Movel (JM)")
        st.caption(
            "Contexto fisico (hipoteses de dominio): sob operacao automatizada de sinalizacao, picos eletricos podem "
            "ocorrer tanto na partida (inrush) quanto na finalizacao/travamento de fim de curso; sobrecorrente sustentada "
            "pode indicar sujeira na via, perda de lubrificacao, desgaste ou testes de obstaculo na via."
        )
        c_eq, c_lvl = st.columns(2)
        eq_wave = c_eq.selectbox("Maquina:", options=["MCH_4124", "MCH_4123"])
        lvl_wave = c_lvl.selectbox("Severidade (Regra Fisica):", options=["VERMELHO", "LARANJA", "VERDE"])

        w_sub = waves[(waves["equipamento"] == eq_wave) & (waves["ds_nivel_alerta_simulado"] == lvl_wave)]
        ep_options = w_sub["episode_id"].unique().tolist()
        if ep_options:
            ep_chosen = st.selectbox("Episodio Real:", options=ep_options)
            ep_w = w_sub[w_sub["episode_id"] == ep_chosen]
            ep_meta = diag[diag["episode_id"] == ep_chosen].iloc[0]

            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Score Anomalia Real", f"{ep_meta['score_anomalia_0_100']:.1f} / 100")
            m2.metric("Duracao PA / JM (dt real)", f"{ep_meta['pa_duracao_s']:.2f}s / {ep_meta['jm_duracao_s']:.2f}s")
            m3.metric("Energia I2t PA / JM", f"{ep_meta['pa_energia_i2t_a2s']:.1f} / {ep_meta['jm_energia_i2t_a2s']:.1f}")
            m4.metric("Defasagem PA -> JM", f"{ep_meta['defasagem_pa_jm_inicio_s']:.3f} s")
            m5.metric("Fator Fisico Top-1", str(ep_meta["tx_fator_shap_top1_pt"]))

            fig_w = go.Figure()
            fig_w.add_trace(
                go.Scatter(
                    x=ep_w["t_rel_s"],
                    y=ep_w["pa_corrente_a"],
                    mode="lines+markers",
                    name="PA (Ponta de Agulha)",
                    line=dict(color="#1B4F72", width=2.5),
                    marker=dict(size=4),
                )
            )
            fig_w.add_trace(
                go.Scatter(
                    x=ep_w["t_rel_s"],
                    y=ep_w["jm_corrente_a"],
                    mode="lines+markers",
                    name="JM (Jacare Movel)",
                    line=dict(color="#E67E22", width=2.5),
                    marker=dict(size=4),
                )
            )
            fig_w.add_hline(y=1.8, line_dash="dash", line_color="#C0392B", annotation_text="Sobrecorrente (1,8 A)")
            fig_w.add_hline(y=2.5, line_dash="dot", line_color="#7D3C98", annotation_text="Travamento/Embreagem (2,5 A)")
            fig_w.update_layout(
                title=f"Forma de Onda Real — {ep_chosen} | {ep_meta['modo_falha_simulado']} (Origem: {ep_meta['origem_rotulo']})",
                xaxis_title="Tempo relativo no episodio (segundos reais)",
                yaxis_title="Corrente eletrica (Ampères)",
                height=440,
            )
            st.plotly_chart(fig_w, use_container_width=True)
        else:
            st.info("Sem amostras disponiveis para esta combinacao.")

    # -------------------------------------------------------------------------
    # ABA 3 — DRIFT TEMPORAL & PAR CONJUGADO
    # -------------------------------------------------------------------------
    with tab3:
        st.subheader("Tendencia de Degradacao e Drift Diario (Janela Continua 01/05/2026 a 04/09/2026)")
        drift_f = drift[drift["equipamento"].isin(equips_sel)].copy()
        if only_baseline:
            drift_f = drift_f[drift_f["in_baseline_window"]]

        col_d1, col_d2 = st.columns(2)
        with col_d1:
            fig_i2t = px.line(
                drift_f,
                x="data_dia",
                y="jm_energia_i2t_med_mm7d",
                color="equipamento",
                title="Energia Termica Mediana JM — I2t (Media Movel 7 dias)",
                labels={"data_dia": "Data", "jm_energia_i2t_med_mm7d": "Energia I2t JM (A2.s)"},
                color_discrete_map={"MCH_4123": "#1B4F72", "MCH_4124": "#D4AC0D"},
            )
            fig_i2t.update_layout(height=360)
            st.plotly_chart(fig_i2t, use_container_width=True)

        with col_d2:
            fig_anom = px.line(
                drift_f,
                x="data_dia",
                y="taxa_anomalia_pct_mm7d",
                color="equipamento",
                title="Taxa Diaria de Anomalias Nao Supervisionadas (MM 7 dias)",
                labels={"data_dia": "Data", "taxa_anomalia_pct_mm7d": "Anomalias (%)"},
                color_discrete_map={"MCH_4123": "#1B4F72", "MCH_4124": "#D4AC0D"},
            )
            fig_anom.update_layout(height=360)
            st.plotly_chart(fig_anom, use_container_width=True)

        st.subheader("Tabela de Drift PSI (Mai/2026 vs Ago–04/09/2026)")
        psi_rows = []
        for eq, feats in model_metrics["camada_1_nao_supervisionada_real"]["drift_psi_e_tendencia"].items():
            if eq in equips_sel:
                for fname, vals in feats.items():
                    psi_rows.append({"Equipamento": eq, "Atributo Fisico": fname, **vals})
        st.dataframe(pd.DataFrame(psi_rows), use_container_width=True, hide_index=True)

        st.subheader("Pareamento de Par Conjugado: MCH_4123 <-> MCH_4124")
        p_base = pairs[pairs["in_baseline_window"]] if only_baseline else pairs
        p_clip = p_base[p_base["defasagem_par_4123_4124_s"].between(-5.0, 5.0)]
        fig_pair = px.histogram(
            p_clip,
            x="defasagem_par_4123_4124_s",
            nbins=60,
            title=f"Defasagem de Acionamento MCH_4123 -> MCH_4124 ({len(p_base):,} manobras pareadas)",
            labels={"defasagem_par_4123_4124_s": "t_inicio(MCH_4124) - t_inicio(MCH_4123) [s]"},
            color_discrete_sequence=["#D4AC0D"],
        )
        fig_pair.update_layout(height=330)
        st.plotly_chart(fig_pair, use_container_width=True)

    # -------------------------------------------------------------------------
    # ABA 4 — EXPLICABILIDADE (SHAP) & RISCO FINANCEIRO SIMULADO
    # -------------------------------------------------------------------------
    with tab4:
        st.warning(
            "CAMADA COMPLEMENTAR (SIMULADO_REGRA_FISICA): O surrogate XGBoost + SHAP explica a fronteira "
            "de decisao da anomalia nao supervisionada / regra fisica; NAO representa recall sobre falhas reais de OS."
        )
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            fig_shap = px.bar(
                shap_df.head(10).iloc[::-1],
                x="mean_abs_shap",
                y="feature_pt",
                orientation="h",
                title="Importancia Global |SHAP| — Surrogate XGBoost (SIMULADO)",
                labels={"mean_abs_shap": "Media |SHAP|", "feature_pt": "Atributo Fisico"},
                color_discrete_sequence=["#1B4F72"],
            )
            fig_shap.update_layout(height=400)
            st.plotly_chart(fig_shap, use_container_width=True)

        with col_s2:
            hr = (
                df_f.groupby("hora", as_index=False)
                .agg(
                    risco_medio_brl=("risco_financeiro_simulado_brl", "mean"),
                    taxa_alertas_pct=("ds_nivel_alerta_simulado", lambda s: (s != "VERDE").mean() * 100.0),
                )
            )
            hr["faixa"] = [
                "Madrugada (Possivel Manut./Testes Obstaculo)"
                if h in OVERNIGHT_MAINT_HOURS
                else ("Pico Comercial" if h in PEAK_HOURS else "Vale Comercial")
                for h in hr["hora"]
            ]
            fig_hr = px.bar(
                hr,
                x="hora",
                y="risco_medio_brl",
                color="faixa",
                title="Exposicao Simulada por Hora (Contexto 00h–04h — Sem Descarte Cego de Alertas)",
                labels={"hora": "Hora do dia", "risco_medio_brl": "Risco Simulado Medio (R$ / manobra)"},
                color_discrete_map={
                    "Madrugada (Possivel Manut./Testes Obstaculo)": "#7D3C98",
                    "Pico Comercial": "#C0392B",
                    "Vale Comercial": "#2E86C1",
                },
            )
            fig_hr.update_layout(height=400)
            st.plotly_chart(fig_hr, use_container_width=True)

        fid = model_metrics["camada_2_surrogate_simulado_regra_fisica"]["metricas_fidelidade"]
        st.info(
            f"**Fidelidade do Surrogate (Split Temporal {fid['split_temporal']['train_period']} -> "
            f"{fid['split_temporal']['test_period']}):** ROC-AUC = `{fid['roc_auc_surrogate']}` | "
            f"PR-AUC = `{fid['pr_auc_surrogate']}` | F1 = `{fid['f1_surrogate']}`."
        )

    # -------------------------------------------------------------------------
    # ABA 5 — AUDITORIA ETL, ETICA & CONFORMIDADE
    # -------------------------------------------------------------------------
    with tab5:
        st.subheader("Auditoria de Qualidade de Dados (17,53 GB -> 50,75 MB Parquet ZSTD)")
        tot = etl_audit["totals"]
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Linhas Validas Auditadas", f"{tot['valid_rows']:,}".replace(",", "."))
        a2.metric("Inversoes apos LPAD(ms,3,'0')", f"{tot['ooo_with_lpad']}")
        a3.metric("Duplicatas / Diverg. PA TS", f"{tot['duplicate_ts']} / {tot['pa_ts_divergences']}")
        a4.metric("Bad: null Preservados / Truncadas", f"{tot['bad_null_rows']} / {tot['rejected_rows']}")

        fig_dt = px.line(
            cov[cov["equipamento"].isin(equips_sel)],
            x="data_dia",
            y="dt_mediano_ms",
            color="equipamento",
            title="Taxa de Amostragem Variavel (dt mediano em ms) — Prova da Obrigatoriedade de dt Real",
            labels={"data_dia": "Data", "dt_mediano_ms": "dt mediano (ms)"},
            color_discrete_map={"MCH_4123": "#1B4F72", "MCH_4124": "#D4AC0D"},
        )
        fig_dt.update_yaxes(range=[0, 260])
        fig_dt.update_layout(height=340)
        st.plotly_chart(fig_dt, use_container_width=True)

        st.subheader("Governanca, Etica/LGPD e Sanitizacao Automatizada")
        san = data.get("sanitize", {})
        st.write(
            f"- **Status do Auditor Automatizado (`scripts/sanitize_check.py`):** "
            f"`{san.get('status', 'EXECUTAR')}` (`{san.get('total_findings', 0)}` achados em `{san.get('scanned_files_count', 0)}` arquivos).\n"
            "- **Premissa de Seguranca (Foco em Falsos Negativos):** O sistema prioriza sensibilidade (*recall*) para nao omitir sinais de degradacao real (sujeira, falta de lubrificacao, travamento) e evita classificar alertas ou testes de obstaculo como 'falso positivo' generico sem validacao de OS.\n"
            "- **Etica & Uso Responsavel:** Sistema concebido como **apoio a decisao CBM** para equipes de campo e CCO — sem carater punitivo individual e sem automacao cega de intervencoes de seguranca.\n"
            "- **LGPD & Sigilo Corporativo:** Zero dados pessoais, zero credenciais/tokens, zero nomes tecnicos proprietarios de fabricantes ou sistemas de sinalizacao restritos."
        )


if __name__ == "__main__":
    main()
