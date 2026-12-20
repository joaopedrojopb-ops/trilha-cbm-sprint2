"""Testes de integracao leve do MVP Streamlit e existencia de artefatos da Sprint 2."""

from __future__ import annotations

from pathlib import Path

from app.dashboard_cbm import _protocol_for_alert, load_dashboard_data

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_mvp_data_loader_and_protocols() -> None:
    data = load_dashboard_data.__wrapped__(PROJECT_ROOT / "data" / "processed")
    assert len(data["diag"]) > 90000
    assert len(data["pairs"]) > 40000
    assert len(data["shap"]) >= 10
    assert len(data["waves"]) > 1000
    assert data["etl_audit"]["totals"]["ooo_with_lpad"] == 0
    assert data["etl_audit"]["totals"]["duplicate_ts"] == 0

    assert "N3" in _protocol_for_alert("VERMELHO", "INDICIO_TRAVAMENTO_EMBREAGEM")
    assert "N2" in _protocol_for_alert("LARANJA", "ATRASO_SINCRONISMO_PA_JM")
    assert "N1" in _protocol_for_alert("VERDE", "OPERACAO_NOMINAL")


def test_required_sprint2_deliverables_exist() -> None:
    required = [
        "README.md",
        "docs/links.txt",
        "docs/roteiro_video_pitch.md",
        "docs/mapeamento_sprint1_sprint2.md",
        "sql/DDL_Sprint_2_TRILHA_CBM_Vertex_Data.sql",
        "sql/queries_analiticas_duckdb.sql",
        "apresentacao/EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx",
        "evidencias/01_cobertura_temporal_taxa_amostragem.png",
        "evidencias/02_assinatura_fisica_pa_jm_curvas.png",
        "evidencias/03_acoplamento_pa_jm_e_pareamento_4123_4124.png",
        "evidencias/04_anomalias_e_drift_baseline.png",
        "evidencias/05_explicabilidade_shap_surrogate.png",
        "evidencias/06_matriz_risco_financeiro_simulada.png",
        "evidencias/07_arquitetura_implementada_vs_futura.png",
    ]
    for rel in required:
        p = PROJECT_ROOT / rel
        assert p.exists() and p.stat().st_size > 0, f"Artefato ausente ou vazio: {rel}"
