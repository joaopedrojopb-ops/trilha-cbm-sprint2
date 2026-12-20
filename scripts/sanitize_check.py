"""Auditor automatizado de conformidade, sigilo e sanitizacao — TRILHA CBM (Sprint 2).

Varre arquivos de texto, codigo, SQL, docs, JSON e apresentacoes (.pptx) dentro de Sprint_2/
para bloquear:
1. Termos tecnicos restritos (fabricantes, modelos proprietarios de AMV, sistemas de sinalizacao).
2. Rotulacao incorreta de dominio (JM associado a termo incorreto em ingles).
3. Credenciais, tokens, chaves privadas, senhas hardcoded, strings de conexao e dados pessoais (LGPD).
4. Vazamento de caminhos absolutos locais com nome de usuario.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

TEXT_EXTENSIONS = {
    ".py",
    ".sql",
    ".md",
    ".txt",
    ".srt",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".ini",
    ".cfg",
    ".csv",
    ".html",
    ".css",
    ".js",
    ".sh",
    ".ps1",
}

IGNORED_DIRS = {
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".git",
}

IGNORED_FILES = {
    "relatorio_sanitizacao.json",
    "uv.lock",
}


@dataclass
class Finding:
    file: str
    line: int
    category: str
    rule: str
    severity: str
    snippet: str


def _build_rules() -> list[tuple[str, str, str, re.Pattern[str]]]:
    """Constroi regras sem expor termos restritos como texto corrido literal."""
    vendor_terms = [
        "sie" + "mens",
        "s700" + "k",
        "cb" + "tc",
        "osi" + "soft",
        "ave" + "va",
        "als" + "tom",
        "tha" + "les",
        "hit" + "achi",
        "bombar" + "dier",
        "ansa" + "ldo",
    ]
    domain_forbidden = [
        "jam" + "ming",
    ]

    rules: list[tuple[str, str, str, re.Pattern[str]]] = [
        (
            "TERMO_TECNICO_RESTRITO",
            "restricted_vendor_or_signaling",
            "CRITICO",
            re.compile(r"\b(?:" + "|".join(vendor_terms) + r")\b", re.IGNORECASE),
        ),
        (
            "ERRO_DOMINIO_JM",
            "forbidden_jm_mislabel",
            "CRITICO",
            re.compile(r"\b(?:" + "|".join(domain_forbidden) + r")\b", re.IGNORECASE),
        ),
        (
            "SEGREDO_CREDENCIAL",
            "private_key_header",
            "CRITICO",
            re.compile(r"-----BEGIN\s+[A-Z ]*PRIVATE KEY-----"),
        ),
        (
            "SEGREDO_CREDENCIAL",
            "hardcoded_secret_assignment",
            "CRITICO",
            re.compile(
                r"""(?i)\b(?:api_key|apikey|secret_key|access_token|auth_token|password|passwd|db_pass)\b\s*[:=]\s*['"][^'"]{4,}['"]"""
            ),
        ),
        (
            "SEGREDO_CREDENCIAL",
            "known_token_prefix",
            "CRITICO",
            re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"),
        ),
        (
            "SEGREDO_CREDENCIAL",
            "db_connection_string_with_creds",
            "CRITICO",
            re.compile(r"(?i)\b(?:oracle|postgres|postgresql|mysql|mongodb)://[^/\s:@]+:[^/\s@]+@"),
        ),
        (
            "LGPD_DADO_PESSOAL",
            "hardcoded_personal_email",
            "ALTO",
            re.compile(r"\b[A-Za-z0-9._%+-]+@(?:gmail|hotmail|outlook|yahoo|live|icloud)\.[A-Za-z]{2,}\b", re.IGNORECASE),
        ),
        (
            "LGPD_DADO_PESSOAL",
            "cpf_pattern",
            "ALTO",
            re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"),
        ),
        (
            "VAZAMENTO_AMBIENTE_LOCAL",
            "local_windows_user_path",
            "ALTO",
            re.compile(r"(?i)[A-Z]:\\Users\\[^\\\s\"']+"),
        ),
    ]
    return rules


def scan_text(text: str, rel_path: str, rules: list[tuple[str, str, str, re.Pattern[str]]]) -> list[Finding]:
    """Varre um bloco de texto linha a linha contra todas as regras de conformidade."""
    findings: list[Finding] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        for category, rule_name, severity, pattern in rules:
            if pattern.search(line):
                snippet = line.strip()[:140]
                findings.append(
                    Finding(
                        file=rel_path,
                        line=idx,
                        category=category,
                        rule=rule_name,
                        severity=severity,
                        snippet=snippet,
                    )
                )
    return findings


def scan_pptx(pptx_path: Path, rel_path: str, rules: list[tuple[str, str, str, re.Pattern[str]]]) -> list[Finding]:
    """Extrai e varre todo texto de slides e notas dentro de um arquivo .pptx."""
    findings: list[Finding] = []
    with zipfile.ZipFile(pptx_path, "r") as zf:
        xml_targets = [
            name
            for name in sorted(zf.namelist())
            if (name.startswith("ppt/slides/slide") or name.startswith("ppt/notesSlides/notesSlide"))
            and name.endswith(".xml")
        ]
        for xml_name in xml_targets:
            root = ET.fromstring(zf.read(xml_name))
            slide_text = " ".join(
                elem.text.strip() for elem in root.iter() if elem.tag.endswith("}t") and elem.text
            )
            if slide_text:
                findings.extend(scan_text(slide_text, f"{rel_path}::{xml_name}", rules))
    return findings


def scan_directory(root_dir: Path) -> tuple[int, list[Finding]]:
    """Varre recursivamente o diretorio alvo retornando contagem de arquivos e achados."""
    rules = _build_rules()
    scanned_files = 0
    findings: list[Finding] = []

    for path in sorted(root_dir.rglob("*")):
        if path.is_dir():
            continue
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        if path.name in IGNORED_FILES:
            continue

        rel = path.relative_to(root_dir).as_posix()
        suffix = path.suffix.lower()

        if suffix in TEXT_EXTENSIONS:
            scanned_files += 1
            try:
                content = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            findings.extend(scan_text(content, rel, rules))
        elif suffix == ".pptx":
            scanned_files += 1
            try:
                findings.extend(scan_pptx(path, rel, rules))
            except (zipfile.BadZipFile, ET.ParseError, OSError) as exc:
                findings.append(
                    Finding(
                        file=rel,
                        line=0,
                        category="INTEGRIDADE",
                        rule="pptx_unreadable",
                        severity="CRITICO",
                        snippet=str(exc),
                    )
                )

    return scanned_files, findings


def main() -> int:
    default_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Auditoria de sanitizacao e conformidade (TRILHA CBM)")
    parser.add_argument("--root", type=Path, default=default_root, help="Diretorio raiz a varrer")
    parser.add_argument(
        "--report",
        type=Path,
        default=default_root / "docs" / "relatorio_sanitizacao.json",
        help="Caminho do relatorio JSON",
    )
    args = parser.parse_args()

    scanned_files, findings = scan_directory(args.root)
    report = {
        "scanner": "TRILHA_CBM_SANITIZE_CHECK",
        "executed_at_iso": datetime.now().isoformat(timespec="seconds"),
        "scanned_root_name": args.root.name,
        "scanned_files_count": scanned_files,
        "total_findings": len(findings),
        "status": "APROVADO" if len(findings) == 0 else "REPROVADO",
        "findings": [asdict(f) for f in findings],
    }

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"[SANITIZE] Status: {report['status']} | "
        f"Arquivos varridos: {scanned_files} | Achados: {len(findings)}"
    )
    for f in findings[:25]:
        print(f"  - [{f.severity}] {f.file}:{f.line} ({f.category}/{f.rule}): {f.snippet}")

    return 0 if len(findings) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
