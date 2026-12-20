"""Testes unitarios de casos de borda do ETL e da auditoria de sanitizacao."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from etl.pipeline_etl import parse_decimal_br, parse_timestamp_br_lpad, run_etl
from scripts.sanitize_check import _build_rules, scan_text


def test_lpad_milliseconds_fixes_chronological_order() -> None:
    t1 = parse_timestamp_br_lpad("01/11/2025 01:44:27,16")
    t2 = parse_timestamp_br_lpad("01/11/2025 01:44:27,124")
    t0 = parse_timestamp_br_lpad("01/11/2025 01:44:27,5")
    assert t0 == datetime(2025, 11, 1, 1, 44, 27, 5000)
    assert t1 == datetime(2025, 11, 1, 1, 44, 27, 16000)
    assert t2 == datetime(2025, 11, 1, 1, 44, 27, 124000)
    assert t0 < t1 < t2


def test_parse_decimal_br_preserves_nulls() -> None:
    assert parse_decimal_br("1,2748") == 1.2748
    assert parse_decimal_br("0") == 0.0
    assert parse_decimal_br("") is None
    assert parse_decimal_br(None) is None


def test_etl_handles_truncated_line_lpad_and_bad_null(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    raw_dir.mkdir()

    csv_4123 = raw_dir / "MCH_4123_JM_PA.csv"
    csv_4123.write_text(
        "MCH_4123_JM Timestamp;MCH_4123_JM Value;MCH_4123_JM Quality;"
        "MCH_4123_PA Timestamp;MCH_4123_PA Value;MCH_4123_PA Quality\n"
        "01/05/2026 08:00:00,5;0;Good;01/05/2026 08:00:00,5;0;Good\n"
        "01/05/2026 08:00:00,16;1,30;Good;01/05/2026 08:00:00,16;1,28;Good\n"
        "01/05/2026 08:00:00,124;1,35;Good;01/05/2026 08:00:00,124;1,29;Good\n"
        "01/05/2026 08:00:00,224;;Bad: null;01/05/2026 08:00:00,224;;Bad: null\n"
        "01/05/2026 08:00:00,324;0;Good;01/05/2026 08:00:00,324;0;Good\n"
        "06/09/0\n",
        encoding="utf-8",
    )

    summary = run_etl(raw_dir, out_dir, equipments=("MCH_4123",))
    eq = summary["equipments"][0]
    assert eq["valid_rows"] == 5
    assert eq["rejected_rows"] == 1
    assert eq["ooo_without_lpad_active"] >= 1
    assert eq["ooo_with_lpad"] == 0
    assert eq["duplicate_ts"] == 0
    assert eq["pa_ts_divergences"] == 0
    assert eq["bad_null_rows"] == 1
    assert summary["consolidated_outputs"]["qualidade_bad_null_rows"] == 1


def test_sanitizer_blocks_restricted_terms_and_secrets() -> None:
    rules = _build_rules()
    bad_text = (
        "Equipamento " + "Sie" + "mens " + "S700" + "K no " + "CB" + "TC\n"
        "Definicao errada: JM = " + "Jam" + "ming\n"
        + "pass" + "word" + " = 'demo_secret_token'\n"
        + "C:" + "\\Users\\alguem\\arquivo.csv\n"
    )
    findings = scan_text(bad_text, "teste.txt", rules)
    categories = {f.category for f in findings}
    assert "TERMO_TECNICO_RESTRITO" in categories
    assert "ERRO_DOMINIO_JM" in categories
    assert "SEGREDO_CREDENCIAL" in categories
    assert "VAZAMENTO_AMBIENTE_LOCAL" in categories

    clean_text = (
        "Maquina de Chave (AMV) com motores de Ponta de Agulha (PA) e Jacare Movel (JM).\n"
        "Sistema de sinalizacao ferroviaria com telemetria anonimizada.\n"
    )
    assert scan_text(clean_text, "limpo.txt", rules) == []
