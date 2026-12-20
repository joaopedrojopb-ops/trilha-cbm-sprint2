"""Empacotador e validador de integridade/sigilo do ZIP final — TRILHA CBM (Sprint 2).

Gera na raiz de Projeto Motiva:
    1TSCOR_Sprint_2_Entrega_Final_TRILHA_CBM_Vertex_Data.zip

Verificacoes obrigatorias antes e apos o empacotamento:
1. Auditoria de sanitizacao (scripts/sanitize_check.py) com 0 achados em Sprint_2/.
2. Exclusao de .venv, caches, CSVs brutos e telemetria_ativa.parquet (50,75 MB intermediario).
3. Inclusao de todos os codigos, SQL/DDL, docs, evidencias, PPTX, modelos, testes e
   Parquets analiticos enxutos necessarios para rodar o MVP Streamlit e pytest out-of-the-box.
4. Validacao CRC (ZipFile.testzip() is None), extracao limpa em diretorio temporario e
   re-auditoria de sanitizacao sobre o conteudo extraido do ZIP.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.sanitize_check import scan_directory  # noqa: E402

ZIP_FILENAME = "1TSCOR_Sprint_2_Entrega_Final_TRILHA_CBM_Vertex_Data.zip"

EXCLUDED_DIRS = {
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".git",
}

# Exclui apenas arquivos grandes regeneraveis pelo ETL/features (diagnosticos_episodios.parquet ja e superconjunto)
EXCLUDED_FILES = {
    "telemetria_ativa.parquet",
    "features_episodios.parquet",
    "uv.lock",
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_and_verify_zip(sprint2_dir: Path = PROJECT_ROOT) -> dict:
    # 1. Pre-check de conformidade em Sprint_2/
    scanned_pre, findings_pre = scan_directory(sprint2_dir)
    if findings_pre:
        raise RuntimeError(
            f"Empacotamento bloqueado: {len(findings_pre)} achados de sanitizacao em {sprint2_dir}."
        )

    zip_path = sprint2_dir.parent / ZIP_FILENAME
    entries: list[tuple[Path, str]] = []

    for path in sorted(sprint2_dir.rglob("*")):
        if path.is_dir():
            continue
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        if path.name in EXCLUDED_FILES:
            continue
        if path.suffix.lower() in {".csv", ".duckdb", ".wal", ".pyc"}:
            continue

        rel = path.relative_to(sprint2_dir).as_posix()
        entries.append((path, rel))

    # Tambem promove copia na raiz do ZIP dos dois arquivos de entrada imediata da banca
    # (PPTX oficial e links.txt) preservando a estrutura completa em subpastas.
    pptx_src = sprint2_dir / "apresentacao" / "EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx"
    links_src = sprint2_dir / "docs" / "links.txt"
    if not pptx_src.exists() or not links_src.exists():
        raise FileNotFoundError("PPTX ou docs/links.txt ausente antes do empacotamento.")

    added_arcnames: set[str] = set()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for extra_src, extra_arc in [
            (pptx_src, pptx_src.name),
            (links_src, "links.txt"),
        ]:
            zf.write(extra_src, extra_arc)
            added_arcnames.add(extra_arc)

        for src, rel in entries:
            if rel not in added_arcnames:
                zf.write(src, rel)
                added_arcnames.add(rel)

    # 2. Validacao de integridade (CRC + extracao completa + re-scan de sanitizacao)
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            raise RuntimeError(f"ZIP corrompido no membro: {bad_member}")
        namelist = zf.namelist()
        uncompressed_bytes = sum(info.file_size for info in zf.infolist())

        with tempfile.TemporaryDirectory(prefix="trilha_cbm_zip_verify_") as tmp:
            tmp_path = Path(tmp)
            zf.extractall(tmp_path)

            mandatory = [
                "EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx",
                "README.md",
                "links.txt",
                "docs/links.txt",
                "docs/roteiro_video_pitch.md",
                "etl/pipeline_etl.py",
                "features/build_features.py",
                "models/train_anomaly_and_drift.py",
                "app/dashboard_cbm.py",
                "sql/DDL_Sprint_2_TRILHA_CBM_Vertex_Data.sql",
                "sql/queries_analiticas_duckdb.sql",
                "scripts/sanitize_check.py",
                "data/processed/diagnosticos_episodios.parquet",
                "data/processed/amostra_curvas_mvp.parquet",
            ]
            for req in mandatory:
                p = tmp_path / req
                if not p.exists() or p.stat().st_size == 0:
                    raise RuntimeError(f"Arquivo obrigatorio ausente ou vazio apos extracao: {req}")

            scanned_zip, findings_zip = scan_directory(tmp_path)
            if findings_zip:
                raise RuntimeError(
                    f"Re-auditoria de sanitizacao no ZIP extraido falhou com {len(findings_zip)} achados!"
                )

    zip_bytes = zip_path.stat().st_size
    manifest = {
        "package_name": ZIP_FILENAME,
        "generated_at_iso": datetime.now().isoformat(timespec="seconds"),
        "zip_size_bytes": zip_bytes,
        "zip_size_mb": round(zip_bytes / (1024**2), 2),
        "uncompressed_size_mb": round(uncompressed_bytes / (1024**2), 2),
        "total_files": len(namelist),
        "sha256": _sha256_file(zip_path),
        "crc_testzip_ok": True,
        "extract_verify_ok": True,
        "sanitize_pre_files": scanned_pre,
        "sanitize_zip_files": scanned_zip,
        "sanitize_findings": 0,
        "status": "APROVADO",
    }

    manifest_path = sprint2_dir / "docs" / "manifesto_entrega_zip.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[ZIP] {ZIP_FILENAME} OK | {manifest['total_files']} arquivos | "
        f"{manifest['zip_size_mb']} MB (descomprimido: {manifest['uncompressed_size_mb']} MB) | "
        f"CRC=OK | Extracao=OK | Sanitize=0 achados"
    )
    return manifest


if __name__ == "__main__":
    build_and_verify_zip()
