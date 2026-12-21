"""Gerador reprodutivel do Video Pitch oficial (1920x1080, H.264 + AAC pt-BR) — TRILHA CBM Sprint 2.

Saida final:
    apresentacao/TRILHA_CBM_Sprint2_Video_Pitch_Vertex_Data.mp4
Legendas SRT sincronizadas (auditadas pelo sanitize_check.py):
    docs/legenda_video_pitch.srt

Execucao em estagios (permite rodar TTS neural com rede e render 100% offline):
    uv run python scripts/build_video_pitch.py --stage tts
    uv run python scripts/build_video_pitch.py --stage frames
    uv run python scripts/build_video_pitch.py --stage render
    uv run python scripts/build_video_pitch.py --stage all

Conformidade obrigatoria:
- Zero termos tecnicos restritos, zero credenciais/tokens, zero dados pessoais.
- PA = Ponta de Agulha | JM = Jacare Movel.
- Prioridade na mitigacao de Falsos Negativos (FN), sem descarte cego de alertas.
- Valores financeiros e surrogate XGBoost/SHAP explicitamente rotulados como SIMULACAO / REGRA FISICA.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "trilha_cbm_mpl"))

import av  # noqa: E402
import edge_tts  # noqa: E402
import imageio_ffmpeg  # noqa: E402
import pandas as pd  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EVIDENCIAS_DIR = PROJECT_ROOT / "evidencias"
APRESENTACAO_DIR = PROJECT_ROOT / "apresentacao"
DOCS_DIR = PROJECT_ROOT / "docs"
BUILD_DIR = Path(tempfile.gettempdir()) / "trilha_cbm_video_build"

OUTPUT_MP4 = APRESENTACAO_DIR / "TRILHA_CBM_Sprint2_Video_Pitch_Vertex_Data.mp4"
OUTPUT_SRT = DOCS_DIR / "legenda_video_pitch.srt"

WIDTH, HEIGHT = 1920, 1080
FPS = 30
VOICE_PT_BR = "pt-BR-AntonioNeural"
VOICE_RATE = "+12%"

# Paleta visual Linha 4-Amarela / Motiva ViaQuatro (RGB)
C_NAVY = (15, 44, 76)
C_BLUE = (27, 79, 114)
C_YELLOW = (244, 196, 48)
C_GOLD_DARK = (183, 149, 11)
C_BG = (245, 247, 250)
C_WHITE = (255, 255, 255)
C_DARK = (25, 35, 48)
C_MUTED = (85, 98, 115)
C_BORDER = (210, 218, 226)
C_GREEN = (30, 132, 73)
C_ORANGE = (211, 84, 0)
C_RED = (169, 50, 38)
C_SOFT_YELLOW = (254, 249, 231)
C_SOFT_BLUE = (235, 245, 251)
C_SUB_BG = (12, 24, 40)


@dataclass
class SceneSpec:
    scene_id: int
    part_num: int
    part_label: str
    title: str
    subtitle: str
    narration_tts: str
    captions: list[str]
    layout: str
    image_name: str | None = None


def _get_font(size: int, bold: bool = False, italic: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = Path("C:/Windows/Fonts")
    candidates: list[str] = []
    if bold:
        candidates.extend(["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf"])
    elif italic:
        candidates.extend(["segoeuii.ttf", "ariali.ttf", "calibrii.ttf"])
    else:
        candidates.extend(["segoeui.ttf", "arial.ttf", "calibri.ttf"])
    for name in candidates:
        fp = win_fonts / name
        if fp.exists():
            return ImageFont.truetype(str(fp), size=size)
    return ImageFont.load_default()


def build_scenes() -> list[SceneSpec]:
    """Roteiro em 12 cenas (6 partes) calibrado para ~4 min 20 s a 4 min 40 s."""
    return [
        # --- PARTE 1 ---
        SceneSpec(
            scene_id=1,
            part_num=1,
            part_label="PARTE 1/6 — ABERTURA E PROBLEMA CBM",
            title="TRILHA CBM — Sprint 2: Evidências de Construção",
            subtitle="Grupo Vertex Data | Turma 1TSCOR | RM 574404 | FIAP / Motiva - ViaQuatro (Linha 4-Amarela)",
            narration_tts=(
                "Olá! Sou João Pedro Campêlo, do grupo Vértex Dâta, turma um Tê Ésse Cê Ó Érre, "
                "apresentando a Sprint dois do TRILHA Cê Bê Ême para o desafio Motiva e Via Quatro na Linha Quatro Amarela. "
                "Evoluímos a arquitetura da Sprint um para Manutenção Baseada na Condição de Máquinas de Chave, "
                "validando o pipeline ponta a ponta sobre dezessete vírgula cinco gigabytes de telemetria real."
            ),
            captions=[
                "Projeto TRILHA CBM — Grupo Vertex Data (1TSCOR | RM 574404) | Desafio FIAP / Motiva - ViaQuatro.",
                "Evolução da manutenção por calendário para Manutenção Baseada na Condição (CBM) em Máquinas de Chave (AMV).",
                "Pipeline completo validado sobre 17,53 GB e 277,1 milhões de leituras reais da Linha 4-Amarela.",
            ],
            layout="cover",
        ),
        SceneSpec(
            scene_id=2,
            part_num=1,
            part_label="PARTE 1/6 — GLOSSÁRIO AMV / MCH_4123 / MCH_4124 E FOCO EM FN",
            title="Glossário Técnico (AMV, PA, JM) e Mitigação de Falsos Negativos",
            subtitle="MCH_4123 e MCH_4124 sob operação automatizada de sinalização com prioridade absoluta em segurança",
            narration_tts=(
                "Começamos pelo glossário validado com a sinalização. "
                "A-M-V é o Aparelho de Mudança de Via; M-C-H quatro um dois três e M-C-H quatro um dois quatro "
                "são as duas máquinas de chave monitoradas; P-A é Ponta de Agulha e J-M é Jacaré Móvel, "
                "ambos sujeitos a travamento ou embreagem. "
                "Sob operação automatizada de sinalização, nossa prioridade de segurança é mitigar Falsos Negativos, "
                "sem nunca descartar alertas cegamente."
            ),
            captions=[
                "Glossário validado: AMV = Aparelho de Mudança de Via | MCH_4123 e MCH_4124 = Máquinas de Chave monitoradas.",
                "PA = Ponta de Agulha | JM = Jacaré Móvel (motor mais pesado; travamento/embreagem ocorrem em ambos).",
                "Operação automatizada de sinalização com prioridade máxima em mitigar Falsos Negativos (FN).",
            ],
            layout="domain_continuity",
        ),
        # --- PARTE 2 ---
        SceneSpec(
            scene_id=3,
            part_num=2,
            part_label="PARTE 2/6 — AUDITORIA E ETL DUCKDB -> PARQUET",
            title="Pipeline ETL Out-of-Core: 17,53 GB -> 50,75 MB (329x)",
            subtitle="Auditoria em 100% dos 277,1 milhões de registros de MCH_4123 e MCH_4124",
            narration_tts=(
                "Nosso E-T-L paralelo em Dâque Dê Bê e Páiton auditou duzentos e setenta e sete vírgula um milhões "
                "de linhas das máquinas M-C-H quatro um dois três e M-C-H quatro um dois quatro. "
                "Aplicamos L-P-A-D de três dígitos nos milissegundos, zerando inversões cronológicas e duplicatas. "
                "Descartamos a linha final truncada, preservamos os setenta e seis registros béd nûl "
                "e comprimimos os dados em trezentas e vinte e nove vezes, para cinquenta vírgula setenta e cinco megabytes em Parquê."
            ),
            captions=[
                "ETL DuckDB + Python: 277.143.424 linhas válidas de MCH_4123 e MCH_4124 comprimidas em 329x (50,75 MB Parquet).",
                "Correção crítica LPAD(ms, 3, '0'): 9,99% sem zero à esquerda corrigidos -> 0 inversões cronológicas e 0 duplicatas.",
                "Integridade total: 1 linha final truncada rejeitada, PA Timestamp redundante descartada e 76 Bad: null preservados.",
            ],
            layout="etl_audit",
        ),
        SceneSpec(
            scene_id=4,
            part_num=2,
            part_label="PARTE 2/6 — COBERTURA TEMPORAL E TAXA VARIÁVEL",
            title="Por que Contagem de Linhas Falha: dt Real e Janela Baseline",
            subtitle="Taxa de amostragem oscila entre ~125 Hz, 10 Hz e ~52 Hz; gaps sincronizados antes de maio/2026",
            narration_tts=(
                "A taxa de amostragem varia entre cento e vinte e cinco, dez e cinquenta e dois hertz: "
                "usar contagem de linhas distorceria duração e energia em até doze vezes. "
                "Também detectamos lacunas sincronizadas de até trinta e cinco dias antes de maio. "
                "Por isso, calculamos tudo com dê tê real em segundos — garantindo medições físicas corretas — "
                "e priorizamos o bloco contínuo de primeiro de maio a quatro de setembro como linha de base, o beis-láine."
            ),
            captions=[
                "Taxa de amostragem variável (~125 Hz, 10 Hz, ~52 Hz): duração e energia exigem dt real em segundos.",
                "Gaps sincronizados de até 35,49 dias antes de maio -> janela contínua baseline definida em 01/05 a 04/09/2026.",
            ],
            layout="chart_side",
            image_name="01_cobertura_temporal_taxa_amostragem.png",
        ),
        # --- PARTE 3 ---
        SceneSpec(
            scene_id=5,
            part_num=3,
            part_label="PARTE 3/6 — O QUE O SISTEMA ANALISA (CURVAS PA & JM)",
            title="Assinatura Física Real: Partida, Patamar, Finalização e Esforço",
            subtitle="99.555 episódios segmentados com dt real: nominal (4,4 s) vs evento severo (>10 s, ~4x I²t)",
            narration_tts=(
                "Segmentamos noventa e nove mil, quinhentos e cinquenta e cinco episódios com dê tê real. "
                "Analisamos na Ponta de Agulha e no Jacaré Móvel picos de partida e possíveis picos "
                "na finalização e travamento da manobra, patamar em um vírgula vinte e oito ampères, "
                "energia térmica I ao quadrado t e sobrecorrente — capturando sujeira na via, "
                "perda de lubrificação ou travamentos acima de dez segundos."
            ),
            captions=[
                "99.555 episódios segmentados com dt real (PA e JM separados): pico, patamar, I*dt, energia térmica I²t e choque.",
                "O sistema analisa picos na partida (inrush) e na finalização/travamento, além de sujeira, lubrificação e embreagem.",
                "Curva real à direita (VERMELHO por regra física): reacionamento >10 s com quase 4x a energia térmica nominal.",
            ],
            layout="chart_wide",
            image_name="02_assinatura_fisica_pa_jm_curvas.png",
        ),
        SceneSpec(
            scene_id=6,
            part_num=3,
            part_label="PARTE 3/6 — ACOPLAMENTO PA->JM E PAR CONJUGADO",
            title="Defasagem Interna PA -> JM e Par Conjugado MCH_4123 / MCH_4124",
            subtitle="Validação estatística do sequenciamento interno e de 49.206 manobras conjugadas (>98%)",
            narration_tts=(
                "Medimos ainda dois acoplamentos críticos. "
                "Na mesma máquina, a Ponta de Agulha parte zero vírgula dez segundos antes do Jacaré Móvel. "
                "Entre máquinas, pareamos quarenta e nove mil, duzentas e seis manobras — mais de noventa e oito por cento — "
                "confirmando M-C-H quatro um dois três e M-C-H quatro um dois quatro como par conjugado "
                "sob o mesmo tráfego."
            ),
            captions=[
                "Acoplamento interno: Ponta de Agulha (PA) parte ~0,10–0,11 s antes do Jacaré Móvel (JM).",
                "Par conjugado MCH_4123 <-> MCH_4124: 49.206 manobras pareadas (98,5%–99,2%), mediana +0,30 s.",
            ],
            layout="chart_wide",
            image_name="03_acoplamento_pa_jm_e_pareamento_4123_4124.png",
        ),
        # --- PARTE 4 ---
        SceneSpec(
            scene_id=7,
            part_num=4,
            part_label="PARTE 4/6 — MODELAGEM REAL NÃO SUPERVISIONADA & DRIFT",
            title="Camada 1 REAL: Isolation Forest, Z-Score MAD e Drift PSI",
            subtitle="Sem rótulos reais de OS -> base 100% não supervisionada priorizando redução de Falsos Negativos",
            narration_tts=(
                "Como não existem rótulos reais de Ordens de Serviço neste pacote, "
                "nossa Camada um oficial é cem por cento não supervisionada: "
                "Aizolêichon Fórest por equipamento, Zê-score M-A-D com piso físico e drift diário P-S-I. "
                "A energia I ao quadrado t manteve-se estável, com P-S-I abaixo de zero vírgula zero quatro, "
                "enquanto duração e patamar indicaram drift moderado para vigilância contínua."
            ),
            captions=[
                "Sem rótulos reais de OS/falha -> Camada 1 oficial 100% não supervisionada (Isolation Forest + MAD + PSI).",
                "Taxa real calibrada em 2,00%/máquina; energia I²t ESTÁVEL (PSI <= 0,038) e duração/patamar em DRIFT MODERADO.",
                "Foco em mitigar Falsos Negativos (FN): eventos extremos ficam destacados para análise da confiabilidade.",
            ],
            layout="chart_side",
            image_name="04_anomalias_e_drift_baseline.png",
        ),
        SceneSpec(
            scene_id=8,
            part_num=4,
            part_label="PARTE 4/6 — EXPLICABILIDADE SHAP (CAMADA SIMULADA)",
            title="Camada 2 (SIMULADO_REGRA_FISICA): Surrogate XGBoost + SHAP",
            subtitle="Explicabilidade coerente com a Sprint 1 — fidelidade à fronteira física (NÃO é recall de OS real)",
            narration_tts=(
                "Na Camada dois, explicitamente rotulada como simulação por regra física, "
                "um surrogate Équis-Gê-Búst com divisão temporal estrita atingiu zero vírgula noventa e nove de Róque A U C "
                "em fidelidade à fronteira física. "
                "Com explicabilidade Chép, Duração e Energia I ao quadrado t do Jacaré Móvel lideram o diagnóstico dos desvios, "
                "entregando o fator principal por episódio — sem confundir isso com recall de Ordens de Serviço reais."
            ),
            captions=[
                "Camada 2 rotulada como SIMULADO_REGRA_FISICA: surrogate XGBoost + SHAP (split temporal Mai–Jul -> Ago–Set).",
                "ROC-AUC 0,9942 mede fidelidade à fronteira física/anomalia — NÃO representa recall de falhas reais de OS.",
                "Top fatores SHAP: Duração JM, Energia I²t JM, Patamar JM e Delta JM-PA.",
            ],
            layout="chart_side",
            image_name="05_explicabilidade_shap_surrogate.png",
        ),
        SceneSpec(
            scene_id=9,
            part_num=4,
            part_label="PARTE 4/6 — CENÁRIOS DE ECONOMIA & JANELA 00h–04h",
            title="Projeção Simulada de Valor Econômico e Contexto 00h–04h",
            subtitle="ATENÇÃO: valores em R$ são SIMULAÇÃO / PROJEÇÃO DE CENÁRIO por regra física (sem OS reais)",
            narration_tts=(
                "Para ilustrar o valor econômico, criamos uma projeção de cenário totalmente simulada "
                "por regras físicas, com custos hipotéticos entre dezoito vírgula cinco e sessenta e cinco mil reais "
                "e peso de um vírgula quarenta e cinco no pico — evitando paradas emergenciais via ajuste noturno. "
                "Picos entre zero e quatro horas sugerem manutenção ou testes de obstáculos na via, "
                "contextualizados no painel sem nunca descartar alertas, priorizando Falsos Negativos."
            ),
            captions=[
                "SIMULAÇÃO / PROJEÇÃO DE CENÁRIO (sem labels reais de OS): ajuste noturno preventivo vs parada emergencial em pico.",
                "Custos hipotéticos (R$ 18,5 mil a R$ 65 mil; fator 1,45x no pico) ilustram o ROI potencial do CBM.",
                "Janela 00h–04h: hipótese de manutenção/testes de obstáculos — leitura contextual sem descarte cego (prioridade FN).",
            ],
            layout="economy_scenario",
            image_name="06_matriz_risco_financeiro_simulada.png",
        ),
        # --- PARTE 5 ---
        SceneSpec(
            scene_id=10,
            part_num=5,
            part_label="PARTE 5/6 — DEMONSTRAÇÃO DO MVP NAVEGÁVEL (5 ABAS)",
            title="MVP Navegável em Streamlit: 5 Abas e Apoio Human-in-the-Loop",
            subtitle="Execução instantânea sobre Parquets processados para Engenharia CBM, Campo e CCO",
            narration_tts=(
                "No nosso M-V-P navegável em Strim-lít, organizado em cinco abas com banner permanente de transparência, "
                "o engenheiro alterna o contexto horário sem suprimir alertas, prioriza episódios críticos "
                "e simula a aprovação humana de Ordens de Serviço no C-C-O. "
                "O painel também exibe curvas reais de Ponta de Agulha e Jacaré Móvel, "
                "drift P-S-I, par conjugado, Chép simulado e auditoria de conformidade."
            ),
            captions=[
                "MVP Streamlit (app/dashboard_cbm.py): 5 abas interativas sobre os Parquets com banner de transparência permanente.",
                "Filtro de contexto horário (sem descarte cego), fila de priorização CBM e aprovação Human-in-the-Loop no CCO.",
                "Inspeção de curvas PA/JM, drift PSI, par conjugado, SHAP simulado e auditoria ETL/conformidade ao vivo.",
            ],
            layout="mvp_showcase",
        ),
        # --- PARTE 6 ---
        SceneSpec(
            scene_id=11,
            part_num=6,
            part_label="PARTE 6/6 — ARQUITETURA IMPLEMENTADA VS FUTURA & DDL",
            title="Arquitetura Implementada (Sprint 2) vs. Evolução Futura (Sprint 3)",
            subtitle="Modelo relacional 3NF atualizado (DDL Oracle + SQL DuckDB) e roadmap corporativo",
            narration_tts=(
                "Separamos claramente a arquitetura já implementada na Sprint dois "
                "— E-T-L em Dâque Dê Bê, features com dê tê real, anomalias, M-V-P e D-D-L relacional três N F com S-Q-L validado — "
                "da evolução futura na Sprint três: histórico real de Ordens de Serviço, "
                "sensores adicionais, gêmeo climático e co-piloto R-A-G em manuais autorizados."
            ),
            captions=[
                "Faixa superior (Sprint 2): ETL DuckDB, features dt real, Isolation Forest/MAD, Surrogate SHAP, MVP e DDL 3NF.",
                "Faixa inferior (Sprint 3): OS reais para treino supervisionado, sensores extras/clima, Co-Piloto RAG e Oracle.",
            ],
            layout="chart_wide",
            image_name="07_arquitetura_implementada_vs_futura.png",
        ),
        SceneSpec(
            scene_id=12,
            part_num=6,
            part_label="PARTE 6/6 — CONFORMIDADE, ÉTICA/LGPD E ENCERRAMENTO",
            title="Governança, Ética/LGPD, Qualidade e Próximos Passos",
            subtitle="sanitize_check.py = 0 achados | 8/8 testes pytest | 0 erros ruff | Pacote pronto para Sprint 3",
            narration_tts=(
                "Encerramos com governança auditada: testes unitários e análise estática aprovados, "
                "e o auditor de sanitização varreu código, S-Q-L, slides e legendas com zero achados "
                "de termos restritos, credenciais ou dados pessoais, em conformidade com a L-G-P-D. "
                "Todo o projeto está publicado no GitHub em: github ponto com, barra, joão pedro, jota pê bê, hífen, ópis, "
                "barra, trilha, hífen, cê bê ême, hífen, sprint dois. Muito obrigado!"
            ),
            captions=[
                "Auditoria: sanitize_check.py = 0 achados (código, SQL, slides e legendas) | 8/8 pytest | 0 erros ruff.",
                "Ética e LGPD: apoio humano (Human-in-the-Loop), zero dados pessoais, foco em mitigar Falsos Negativos.",
                "Repositório público: https://github.com/joaopedrojpb-ops/trilha-cbm-sprint2 | Grupo Vertex Data — Obrigado!",
            ],
            layout="closing",
        ),
    ]


def _format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    h = ms_total // 3_600_000
    m = (ms_total % 3_600_000) // 60_000
    s = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _probe_audio_duration(audio_path: Path) -> float:
    with av.open(str(audio_path)) as container:
        if container.duration is not None:
            return float(container.duration) / 1_000_000.0
        stream = container.streams.audio[0]
        if stream.duration is not None and stream.time_base is not None:
            return float(stream.duration * stream.time_base)
    return 15.0


async def _synthesize_edge_tts(scenes: list[SceneSpec], out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for sc in scenes:
        mp3_path = out_dir / f"scene_{sc.scene_id:02d}.mp3"
        last_err: Exception | None = None
        for attempt in range(1, 5):
            try:
                comm = edge_tts.Communicate(text=sc.narration_tts, voice=VOICE_PT_BR, rate=VOICE_RATE)
                await comm.save(str(mp3_path))
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                print(f"[TTS] Cena {sc.scene_id:02d} tentativa {attempt}/4 falhou ({type(exc).__name__}); aguardando retry...")
                await asyncio.sleep(2.0 * attempt)
        if last_err is not None:
            raise last_err
        dur = _probe_audio_duration(mp3_path)
        records.append(
            {
                "scene_id": sc.scene_id,
                "mp3_file": mp3_path.name,
                "duration_s": round(dur, 3),
                "word_count": len(sc.narration_tts.split()),
            }
        )
        print(f"[TTS] Cena {sc.scene_id:02d} OK | {dur:.2f}s | {len(sc.narration_tts.split())} palavras")
        await asyncio.sleep(0.6)

    total_audio = sum(r["duration_s"] for r in records)
    manifest = {
        "engine": f"edge-tts ({VOICE_PT_BR}, rate={VOICE_RATE})",
        "total_audio_seconds": round(total_audio, 2),
        "scenes": records,
    }
    (out_dir / "audio_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[TTS] Total audio bruto: {total_audio:.2f}s ({total_audio/60:.2f} min)")
    return manifest


def _write_srt(scenes: list[SceneSpec], audio_manifest: dict[str, Any], pause_s: float = 0.35) -> None:
    srt_lines: list[str] = []
    idx = 1
    cursor = 0.0
    dur_map = {r["scene_id"]: r["duration_s"] for r in audio_manifest["scenes"]}
    for sc in scenes:
        dur = dur_map[sc.scene_id]
        weights = [max(len(c), 15) for c in sc.captions]
        w_sum = sum(weights)
        sub_cursor = cursor
        for c_i, cap in enumerate(sc.captions):
            seg_d = dur * (weights[c_i] / w_sum)
            t0 = sub_cursor
            t1 = min(cursor + dur, sub_cursor + seg_d)
            srt_lines.append(f"{idx}\n{_format_srt_ts(t0)} --> {_format_srt_ts(t1)}\n{cap}\n")
            idx += 1
            sub_cursor = t1
        cursor += dur + pause_s
    OUTPUT_SRT.write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"[SRT] Legendas salvas em {OUTPUT_SRT} ({idx - 1} blocos)")


# -----------------------------------------------------------------------------
# RENDERIZACAO DE FRAMES 1920x1080 (PIL + GRAFICOS REAIS)
# -----------------------------------------------------------------------------

def _draw_rounded_rect(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int, int, int],
    radius: int,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] | None = None,
    width: int = 2,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def _draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_width: int,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int],
    line_spacing: int = 8,
) -> int:
    lines: list[str] = []
    for para in text.split("\n"):
        words = para.split()
        cur = ""
        for w in words:
            test = f"{cur} {w}".strip()
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= max_width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    cur_y = y
    for line in lines:
        draw.text((x, cur_y), line, font=font, fill=fill)
        bbox = draw.textbbox((0, 0), line, font=font)
        cur_y += (bbox[3] - bbox[1]) + line_spacing
    return cur_y


def _draw_card(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    w: int,
    h: int,
    title: str,
    bullets: list[str],
    accent: tuple[int, int, int] = C_BLUE,
    fill: tuple[int, int, int] = C_WHITE,
    body_size: int = 22,
) -> None:
    _draw_rounded_rect(draw, (x, y, x + w, y + h), radius=14, fill=fill, outline=C_BORDER, width=2)
    draw.rectangle((x, y + 10, x + 10, y + h - 10), fill=accent)
    f_title = _get_font(body_size + 5, bold=True)
    f_body = _get_font(body_size, bold=False)
    cy = _draw_wrapped_text(draw, title, x + 28, y + 20, w - 48, f_title, accent, line_spacing=6)
    cy += 10
    for b in bullets:
        cy = _draw_wrapped_text(draw, f"• {b}", x + 28, cy, w - 48, f_body, C_DARK, line_spacing=6)
        cy += 8


def _paste_fitted_image(base: Image.Image, img_path: Path, x: int, y: int, w: int, h: int) -> None:
    draw = ImageDraw.Draw(base)
    _draw_rounded_rect(draw, (x - 6, y - 6, x + w + 6, y + h + 6), radius=12, fill=C_WHITE, outline=C_BORDER, width=2)
    im = Image.open(img_path).convert("RGB")
    iw, ih = im.size
    scale = min(w / iw, h / ih)
    nw, nh = int(iw * scale), int(ih * scale)
    im_resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    px = x + (w - nw) // 2
    py = y + (h - nh) // 2
    base.paste(im_resized, (px, py))


def _base_frame(sc: SceneSpec, total_scenes: int) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), C_BG)
    draw = ImageDraw.Draw(img)

    if sc.layout == "cover":
        draw.rectangle((0, 0, WIDTH, HEIGHT), fill=C_NAVY)
        draw.rectangle((0, 740, WIDTH, 762), fill=C_YELLOW)
        return img

    # Barra superior
    draw.rectangle((0, 0, WIDTH, 132), fill=C_NAVY)
    draw.rectangle((0, 132, WIDTH, 142), fill=C_YELLOW)

    # Pill da parte (largura dinamica pelo texto)
    f_part = _get_font(18, bold=True)
    pb = draw.textbbox((0, 0), sc.part_label, font=f_part)
    pill_right = max(560, 56 + (pb[2] - pb[0]) + 34)
    _draw_rounded_rect(draw, (56, 16, pill_right, 48), radius=8, fill=C_BLUE)
    draw.text((72, 20), sc.part_label, font=f_part, fill=C_YELLOW)

    # Indicador de progresso no canto superior direito
    f_prog = _get_font(18, bold=True)
    prog_txt = f"TRILHA CBM | Sprint 2  •  Cena {sc.scene_id:02d}/{total_scenes:02d}"
    bbox = draw.textbbox((0, 0), prog_txt, font=f_prog)
    draw.text((WIDTH - 56 - (bbox[2] - bbox[0]), 22), prog_txt, font=f_prog, fill=(210, 224, 240))

    # Titulo e subtitulo
    draw.text((56, 52), sc.title, font=_get_font(34, bold=True), fill=C_WHITE)
    draw.text((56, 98), sc.subtitle, font=_get_font(20, bold=False), fill=(214, 234, 248))

    # Barra fina de progresso total acima das legendas
    pct = sc.scene_id / total_scenes
    draw.rectangle((0, 962, WIDTH, 970), fill=(215, 222, 230))
    draw.rectangle((0, 962, int(WIDTH * pct), 970), fill=C_YELLOW)

    return img


def _apply_caption_bar(base_img: Image.Image, caption_text: str) -> Image.Image:
    img = base_img.copy()
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 970, WIDTH, HEIGHT), fill=C_SUB_BG)
    f_cap = _get_font(26, bold=False)
    wrapped = textwrap.wrap(caption_text, width=92)[:2]
    total_h = len(wrapped) * 34
    start_y = 970 + (110 - total_h) // 2 - 4
    for i, line in enumerate(wrapped):
        bbox = draw.textbbox((0, 0), line, font=f_cap)
        tw = bbox[2] - bbox[0]
        draw.text(((WIDTH - tw) // 2, start_y + i * 36), line, font=f_cap, fill=C_WHITE)
    return img


def _render_scene_base(
    sc: SceneSpec,
    total_scenes: int,
    etl: dict[str, Any],
    feat: dict[str, Any],
    mod: dict[str, Any],
    diag_top: pd.DataFrame,
) -> Image.Image:
    img = _base_frame(sc, total_scenes)
    draw = ImageDraw.Draw(img)

    if sc.layout == "cover":
        draw.text((110, 120), "PROJETO TRILHA CBM  •  FIAP / MOTIVA — VIAQUATRO", font=_get_font(26, bold=True), fill=C_YELLOW)
        _draw_wrapped_text(
            draw,
            "Sprint 2 — Evidências de Construção\nMonitoramento Baseado na Condição (CBM) de Máquinas de Chave (AMV)",
            110,
            180,
            1700,
            _get_font(54, bold=True),
            C_WHITE,
            line_spacing=16,
        )
        draw.text(
            (110, 420),
            "Pipeline Out-of-Core (DuckDB -> Parquet)  •  Features com dt Real  •  Anomalias/Drift + XAI  •  MVP Streamlit",
            font=_get_font(26, bold=False),
            fill=(214, 234, 248),
        )
        # KPI Strip na capa
        kpis = [
            ("277,1M", "Linhas reais auditadas", C_YELLOW),
            ("329x", "17,53 GB -> 50,75 MB", C_YELLOW),
            ("99.555", "Episódios PA & JM (dt real)", C_YELLOW),
            ("0 achados", "Conformidade & LGPD", C_YELLOW),
        ]
        for idx, (val, lbl, col) in enumerate(kpis):
            kx = 110 + idx * 435
            _draw_rounded_rect(draw, (kx, 520, kx + 405, 680), radius=16, fill=C_BLUE, outline=col, width=3)
            bbox = draw.textbbox((0, 0), val, font=_get_font(44, bold=True))
            draw.text((kx + (405 - (bbox[2] - bbox[0])) // 2, 545), val, font=_get_font(44, bold=True), fill=col)
            bbox2 = draw.textbbox((0, 0), lbl, font=_get_font(21, bold=False))
            draw.text((kx + (405 - (bbox2[2] - bbox2[0])) // 2, 620), lbl, font=_get_font(21, bold=False), fill=C_WHITE)

        draw.text(
            (110, 800),
            "Grupo: Vertex Data   |   Turma: 1TSCOR   |   João Pedro Barbosa Virgilino Campello (RM 574404)",
            font=_get_font(28, bold=True),
            fill=C_WHITE,
        )
        draw.text(
            (110, 855),
            "Linha 4-Amarela  •  PA (Ponta de Agulha) & JM (Jacaré Móvel)  •  Foco em Mitigar Falsos Negativos",
            font=_get_font(22, bold=False),
            fill=(195, 212, 230),
        )
        return img

    if sc.layout == "domain_continuity":
        _draw_card(
            draw,
            60,
            175,
            875,
            375,
            "Glossário Técnico Validado (AMV / MCH / PA / JM)",
            [
                "AMV = Aparelho de Mudança de Via; MCH_4123 e MCH_4124 = Máquinas de Chave monitoradas.",
                "PA = Ponta de Agulha | JM = Jacaré Móvel (motor mais pesado; travamento/embreagem ocorrem em ambos).",
                "Operação automatizada de sinalização: manobras acionadas por lógica automática de rotas.",
                "Curva de corrente pode apresentar picos na partida (inrush) e na finalização/travamento.",
            ],
            accent=C_NAVY,
            body_size=22,
        )
        _draw_card(
            draw,
            985,
            175,
            875,
            375,
            "Premissa de Segurança: Mitigar Falsos Negativos (FN)",
            [
                "Em operação ferroviária crítica, omitir uma falha real (FN) tem risco severo à segurança.",
                "Sensibilidade (recall) priorizada: nenhum alerta ou teste é descartado como 'falso positivo' genérico.",
                "Transparência metodológica: ausência de labels reais de OS assumida explicitamente.",
                "Base real não supervisionada + camada explicável rotulada como SIMULADO_REGRA_FISICA.",
            ],
            accent=C_RED,
            fill=C_SOFT_YELLOW,
            body_size=23,
        )
        _draw_card(
            draw,
            60,
            585,
            1800,
            345,
            "Coerência e Evolução Disciplinada: Sprint 1 (Ideação) -> Sprint 2 (Evidências Reais)",
            [
                "Sprint 1: Arquitetura conceitual, stakeholders (Campo, Engenharia CBM, CCO), DDL Oracle 3NF e proposta XGBoost/SHAP/Streamlit.",
                "Sprint 2: Execução real sobre 17,53 GB (MCH_4123 e MCH_4124), ETL DuckDB -> Parquet, 99.555 episódios com dt real, Isolation Forest + drift PSI, surrogate SHAP simulado e MVP Streamlit navegável.",
                "Conformidade reforçada: nomes técnicos proprietários neutralizados e bloqueados continuamente por sanitize_check.py.",
            ],
            accent=C_GREEN,
            body_size=23,
        )
        return img

    if sc.layout == "etl_audit":
        tot = etl["totals"]
        kpis = [
            (f"{tot['valid_rows']:,}".replace(",", "."), "Linhas válidas (100% auditadas)", C_NAVY),
            ("17,53 GB -> 50,75 MB", "Compressão 329x em Parquet ZSTD", C_GREEN),
            ("9,99% -> 0", "LPAD(ms,3,'0'): 0 inversões", C_BLUE),
            ("0 / 76 / 1", "Duplicatas / Bad: null / Truncada", C_ORANGE),
        ]
        for idx, (val, lbl, col) in enumerate(kpis):
            kx = 60 + idx * 455
            _draw_rounded_rect(draw, (kx, 172, kx + 430, 315), radius=14, fill=C_WHITE, outline=col, width=3)
            bbox = draw.textbbox((0, 0), val, font=_get_font(34, bold=True))
            draw.text((kx + (430 - (bbox[2] - bbox[0])) // 2, 198), val, font=_get_font(34, bold=True), fill=col)
            bbox2 = draw.textbbox((0, 0), lbl, font=_get_font(19, bold=False))
            draw.text((kx + (430 - (bbox2[2] - bbox2[0])) // 2, 260), lbl, font=_get_font(19, bold=False), fill=C_MUTED)

        _draw_card(
            draw,
            60,
            345,
            875,
            585,
            "Bugs Críticos Resolvidos no ETL (etl/pipeline_etl.py)",
            [
                "Bug de milissegundos sem zero à esquerda (ex.: ',16' = 016 ms, não 160 ms): afetava 9,99% das linhas. Com LPAD(ms, 3, '0'), inversões cronológicas caíram para 0.",
                "Linha final truncada em MCH_4123_JM_PA.csv (linha 135.143.441: '06/09/0'): descartada e registrada via store_rejects=true.",
                "PA Timestamp 100% idêntica a JM Timestamp (0 divergências): descartada para ganho de armazenamento.",
                "Preservação integral das flags Quality: 38 registros 'Bad: null' por máquina (76 no total) e 0 negativos.",
            ],
            accent=C_RED,
            body_size=22,
        )
        _draw_card(
            draw,
            985,
            345,
            875,
            585,
            "Desempenho Paralelo e Conservação de Dados",
            [
                f"Processamento multi-core out-of-core em DuckDB 2.0: {tot['elapsed_total_seconds']} s para 17,53 GB sem estourar RAM.",
                "MCH_4123: 135.143.424 linhas -> 25,46 MB Parquet (320,2x). Conservação: ativas + zeros + Bad: null = 100,000%.",
                "MCH_4124: 142.000.000 linhas -> 25,39 MB Parquet (337,2x). Conservação: ativas + zeros + Bad: null = 100,000%.",
                "Buckets de minuto detectam 100% dos gaps > 60 s (220 em 4123; 216 em 4124) e a taxa real dt por dia.",
            ],
            accent=C_BLUE,
            body_size=22,
        )
        return img

    if sc.layout == "chart_side" and sc.image_name:
        _paste_fitted_image(img, EVIDENCIAS_DIR / sc.image_name, 60, 175, 1180, 755)
        if sc.scene_id == 4:
            _draw_card(
                draw,
                1275,
                175,
                585,
                755,
                "Evidências de Cobertura e dt Real",
                [
                    "Taxa de amostragem varia entre ~125 Hz (8–9 ms), 10 Hz (100 ms) e ~52 Hz (18–19 ms).",
                    "Usar contagem de linhas distorceria duração e energia em até 12x!",
                    "Gaps sincronizados nas duas máquinas (maior lacuna: 35,49 dias em jan–fev/2026).",
                    "Janela contínua prioritária: 01/05/2026 a 04/09/2026 (bloco mais estável para baseline e drift).",
                    "Invariância a dt real validada em teste unitário (10 Hz vs 100 Hz).",
                ],
                accent=C_NAVY,
                body_size=22,
            )
        elif sc.scene_id == 7:
            _draw_card(
                draw,
                1275,
                175,
                585,
                755,
                "Camada 1 REAL (Sem Labels de OS)",
                [
                    "Isolation Forest (200 árvores) + Z-score MAD com piso físico por máquina no baseline.",
                    "Taxa real calibrada em 2,00%: 841 anomalias em MCH_4123 e 832 em MCH_4124.",
                    "Drift PSI (Mai vs Ago–04/09): Energia I²t ESTÁVEL (PSI 0,007 a 0,038; delta < 0,25%).",
                    "Duração, patamar e defasagem PA->JM em DRIFT MODERADO (PSI 0,11 a 0,23).",
                    "Prioridade operacional: mitigar Falsos Negativos sem mascarar eventos extremos (>10 s).",
                ],
                accent=C_GREEN,
                body_size=22,
            )
        elif sc.scene_id == 8:
            fid = mod["camada_2_surrogate_simulado_regra_fisica"]["metricas_fidelidade"]
            _draw_card(
                draw,
                1275,
                175,
                585,
                365,
                "Surrogate XGBoost + SHAP (Split Temporal)",
                [
                    "Treino: Mai–Jul (54.063 ep.) | Teste: Ago–04/09 (29.343 ep.).",
                    f"Fidelidade à fronteira física: ROC-AUC = {fid['roc_auc_surrogate']} | PR-AUC = {fid['pr_auc_surrogate']}.",
                    "Top-1 SHAP local gerado por episódio para explicar cada alerta no MVP.",
                ],
                accent=C_BLUE,
                body_size=21,
            )
            _draw_card(
                draw,
                1275,
                565,
                585,
                365,
                "AVISO: SIMULADO_REGRA_FISICA",
                [
                    "NÃO representa acurácia nem recall contra falhas reais de OS (ausentes no pacote).",
                    "Serve para transparência XAI da regra física + anomalia não supervisionada.",
                    "Sprint 3: retreino supervisionado sobre OS reais da ViaQuatro.",
                ],
                accent=C_RED,
                fill=C_SOFT_YELLOW,
                body_size=21,
            )
        return img

    if sc.layout == "chart_wide" and sc.image_name:
        _paste_fitted_image(img, EVIDENCIAS_DIR / sc.image_name, 60, 168, 1800, 560)
        if sc.scene_id == 5:
            _draw_card(
                draw,
                60,
                752,
                1800,
                185,
                "O Que o Sistema Analisa (features/build_features.py — 99.555 episódios em 7,4 s)",
                [
                    "Picos na partida (inrush) e possíveis picos na finalização/travamento de fim de curso; patamar mediano (~1,28 A), integral I*dt e energia térmica I²t (A².s).",
                    "Hipóteses físicas monitoradas: acúmulo de sujeira/contaminantes na via, perda de lubrificação, desgaste mecânico, atuação de embreagem e testes de obstáculos.",
                ],
                accent=C_BLUE,
                body_size=21,
            )
        elif sc.scene_id == 6:
            _draw_card(
                draw,
                60,
                752,
                1800,
                185,
                "Acoplamento Mecânico/Elétrico Validado em Escala Real",
                [
                    "Interno (mesma máquina): PA inicia +0,10 a +0,11 s antes de JM — atrasos fora do padrão sinalizam desbalanceamento ou resistência localizada.",
                    f"Inter-máquinas: {feat['total_paired_maneuvers']:,} manobras pareadas entre MCH_4123 e MCH_4124 (98,5%–99,2%), mediana +0,30 s (P10 -2,32 s).".replace(",", "."),
                ],
                accent=C_ORANGE,
                body_size=21,
            )
        elif sc.scene_id == 11:
            _draw_card(
                draw,
                60,
                752,
                1800,
                185,
                "Banco de Dados & Engenharia Reprodutível",
                [
                    "DDL Oracle 3NF evoluído (T_TRL_TELEMETRIA_EPISODIO, T_TRL_VARIAVEL_FISICA, T_TRL_DIAGNOSTICO_IA, T_TRL_AUDITORIA_ETL, T_TRL_DRIFT_DIARIO) + SQL DuckDB validado.",
                    "Separação transparente entre o que já executa na Sprint 2 (faixa azul) e integrações corporativas da Sprint 3 (faixa amarela).",
                ],
                accent=C_NAVY,
                body_size=21,
            )
        return img

    if sc.layout == "economy_scenario" and sc.image_name:
        _paste_fitted_image(img, EVIDENCIAS_DIR / sc.image_name, 60, 175, 1140, 755)
        _draw_card(
            draw,
            1235,
            175,
            625,
            370,
            "PROJEÇÃO DE ECONOMIA (SIMULAÇÃO DE CENÁRIO)",
            [
                "AVISO: Valores financeiros são SIMULAÇÃO paramétrica baseada em regras físicas (sem labels reais de OS).",
                "Custo hipotético de incidente em operação: R$ 18,5 mil (atrito PA) a R$ 65 mil (travamento/embreagem), x1,45 no pico.",
                "Valor do CBM: migrar de parada emergencial em horário comercial para ajuste preventivo programado na madrugada.",
            ],
            accent=C_RED,
            fill=C_SOFT_YELLOW,
            body_size=20,
        )
        _draw_card(
            draw,
            1235,
            568,
            625,
            362,
            "Contexto 00h–04h e Foco em Falsos Negativos",
            [
                "Taxa de alertas salta para 12%–18% entre 00h e 04h vs 3%–4% no pico comercial automatizado.",
                "Hipótese: manutenção programada ou testes de obstáculos na via na janela noturna.",
                "NÃO descartamos como 'falso positivo' genérico: o MVP preserva sensibilidade (foco FN) com leitura contextual.",
            ],
            accent=C_BLUE,
            body_size=20,
        )
        return img

    if sc.layout == "mvp_showcase":
        # Quadro fiel de alta definicao das 5 abas do MVP Streamlit (com dados reais de diag_top)
        # Moldura de navegador
        _draw_rounded_rect(draw, (60, 168, 1860, 938), radius=16, fill=C_WHITE, outline=C_NAVY, width=3)
        draw.rectangle((60, 168, 1860, 212), fill=(230, 236, 244))
        for ci, ccol in enumerate([(231, 76, 60), (241, 196, 15), (46, 204, 113)]):
            draw.ellipse((82 + ci * 26, 182, 98 + ci * 26, 198), fill=ccol)
        draw.text((185, 179), "MVP Streamlit — http://localhost:8501  |  app/dashboard_cbm.py (Execução local validada HTTP 200)", font=_get_font(18, bold=True), fill=C_NAVY)

        # Sidebar simulada fiel
        draw.rectangle((64, 212, 410, 934), fill=(242, 245, 249))
        draw.line((410, 212, 410, 934), fill=C_BORDER, width=2)
        draw.text((84, 232), "Filtros Operacionais", font=_get_font(22, bold=True), fill=C_NAVY)
        _draw_card(
            draw,
            80,
            274,
            314,
            235,
            "Janela & Contexto",
            [
                "AMV: MCH_4123, MCH_4124",
                "Baseline: 01/05–04/09/2026",
                "Contexto horário (sem descarte cego de alertas)",
            ],
            accent=C_BLUE,
            body_size=17,
        )
        _draw_card(
            draw,
            80,
            528,
            314,
            380,
            "5 Abas do MVP",
            [
                "1. Painel Executivo & CCO",
                "2. Curvas Reais PA & JM",
                "3. Drift PSI & Par Conjugado",
                "4. SHAP & Risco Simulado",
                "5. Auditoria, Ética & LGPD",
            ],
            accent=C_GOLD_DARK,
            fill=C_SOFT_YELLOW,
            body_size=18,
        )

        # Conteudo principal do MVP
        _draw_rounded_rect(draw, (434, 226, 1838, 294), radius=10, fill=C_SOFT_YELLOW, outline=C_YELLOW, width=2)
        draw.text(
            (452, 238),
            "TRANSPARÊNCIA METODOLÓGICA: Camada 1 (Isolation Forest + MAD + PSI) = 100% REAL não supervisionada | Prioridade: minimizar Falsos Negativos (FN).",
            font=_get_font(17, bold=True),
            fill=C_DARK,
        )
        draw.text(
            (452, 264),
            "Níveis VERDE/LARANJA/VERMELHO, surrogate XGBoost+SHAP e matriz R$ = explicitamente rotulados como SIMULADO_REGRA_FISICA.",
            font=_get_font(16, bold=False),
            fill=C_MUTED,
        )

        # KPIs reais do baseline
        mvp_kpis = [
            ("83.410", "Episódios Baseline", C_NAVY),
            ("1.673 (2,00%)", "Anomalias Reais IForest", C_BLUE),
            ("422", "VERMELHO (Sim.)", C_RED),
            ("3.753", "LARANJA (Sim.)", C_ORANGE),
            ("Human-in-Loop", "Aprovação OS no CCO", C_GREEN),
        ]
        for idx, (mv, ml, mc) in enumerate(mvp_kpis):
            mx = 434 + idx * 283
            _draw_rounded_rect(draw, (mx, 310, mx + 268, 405), radius=10, fill=C_WHITE, outline=mc, width=2)
            draw.text((mx + 14, 322), mv, font=_get_font(24, bold=True), fill=mc)
            draw.text((mx + 14, 362), ml, font=_get_font(15, bold=False), fill=C_MUTED)

        # Tabela real dos Top episodios criticos (dados reais de diagnosticos_episodios.parquet)
        draw.text((434, 424), "Fila Real de Priorização CBM — Top Episódios por Score de Anomalia (Dados Reais)", font=_get_font(21, bold=True), fill=C_NAVY)
        draw.rectangle((434, 458, 1838, 496), fill=C_NAVY)
        headers = [("Máquina", 446), ("Episódio", 585), ("Data/Hora", 805), ("Score", 1045), ("Dur. PA/JM", 1145), ("I²t PA/JM", 1300), ("Modo (Sim.) / Fator SHAP", 1475)]
        for htxt, hx in headers:
            draw.text((hx, 466), htxt, font=_get_font(17, bold=True), fill=C_WHITE)

        for r_i, row in enumerate(diag_top.head(7).itertuples(index=False)):
            ry = 502 + r_i * 44
            bg_r = C_WHITE if r_i % 2 == 0 else C_SOFT_BLUE
            draw.rectangle((434, ry, 1838, ry + 42), fill=bg_r, outline=C_BORDER, width=1)
            f_row = _get_font(16, bold=False)
            draw.text((446, ry + 11), str(row.equipamento), font=_get_font(16, bold=True), fill=C_NAVY)
            draw.text((585, ry + 11), str(row.episode_id), font=f_row, fill=C_DARK)
            draw.text((805, ry + 11), str(row.ts_inicio)[:19], font=f_row, fill=C_DARK)
            draw.text((1045, ry + 11), f"{row.score_anomalia_0_100:.0f}/100", font=_get_font(16, bold=True), fill=C_RED)
            draw.text((1145, ry + 11), f"{row.pa_duracao_s:.1f}s / {row.jm_duracao_s:.1f}s", font=f_row, fill=C_DARK)
            draw.text((1300, ry + 11), f"{row.pa_energia_i2t_a2s:.1f} / {row.jm_energia_i2t_a2s:.1f}", font=f_row, fill=C_DARK)
            modo_short = str(row.modo_falha_simulado).replace("INDICIO_", "")
            shap_short = str(row.tx_fator_shap_top1_pt).replace("Energia Termica ", "")
            draw.text((1475, ry + 11), f"{modo_short[:20]} | {shap_short[:16]}", font=f_row, fill=C_MUTED)

        # Caixa Human-in-the-Loop no rodape do MVP
        _draw_rounded_rect(draw, (434, 822, 1838, 918), radius=10, fill=(234, 248, 240), outline=C_GREEN, width=2)
        draw.text(
            (454, 836),
            "Fluxo Human-in-the-Loop (CCO): Engenheiro revisa curva real PA/JM + fator físico dominante + contexto horário antes de aprovar a OS preventiva.",
            font=_get_font(18, bold=True),
            fill=C_GREEN,
        )
        draw.text(
            (454, 872),
            "Apoio à decisão CBM: sem automação cega de intervenções críticas de segurança e sem caráter punitivo às equipes de campo.",
            font=_get_font(17, bold=False),
            fill=C_DARK,
        )
        return img

    if sc.layout == "closing":
        _draw_card(
            draw,
            60,
            175,
            875,
            420,
            "Qualidade, Ética/LGPD e Conformidade Validada",
            [
                "sanitize_check.py: Status APROVADO (0 achados) em código, SQL, docs, slides e legendas.",
                "Zero termos técnicos restritos, zero credenciais/tokens e zero dados pessoais (LGPD).",
                "Testes automatizados: pytest (8/8 aprovados) e ruff check (0 erros).",
                "Uso responsável: apoio humano à decisão (Human-in-the-Loop) com foco em mitigar Falsos Negativos.",
            ],
            accent=C_GREEN,
            body_size=23,
        )
        _draw_card(
            draw,
            985,
            175,
            875,
            420,
            "Próximos Passos — Roadmap Sprint 3",
            [
                "Integrar histórico anonimizado de Ordens de Serviço reais para calibração supervisionada.",
                "Incorporar agenda de manutenção/testes de obstáculos, sujeira/lubrificação e dados climáticos.",
                "Conectar carga incremental no banco Oracle 3FN e habilitar Co-Piloto RAG sobre manuais autorizados.",
                "Expandir o pipeline Parquet/DuckDB para outras Máquinas de Chave críticas da Linha 4-Amarela.",
            ],
            accent=C_BLUE,
            body_size=23,
        )
        _draw_rounded_rect(draw, (60, 630, 1860, 925), radius=18, fill=C_NAVY, outline=C_YELLOW, width=4)
        draw.text((110, 665), "TRILHA CBM — Entrega Completa da Sprint 2", font=_get_font(42, bold=True), fill=C_YELLOW)
        draw.text(
            (110, 735),
            "Grupo Vertex Data  |  Turma 1TSCOR  |  João Pedro Barbosa Virgilino Campello (RM 574404)",
            font=_get_font(28, bold=True),
            fill=C_WHITE,
        )
        draw.text(
            (110, 795),
            "Repositório GitHub: https://github.com/joaopedrojpb-ops/trilha-cbm-sprint2",
            font=_get_font(26, bold=True),
            fill=C_YELLOW,
        )
        draw.text(
            (110, 850),
            "Desafio FIAP / Motiva — ViaQuatro (Linha 4-Amarela)   •   Obrigado pela atenção!",
            font=_get_font(24, bold=False),
            fill=(214, 234, 248),
        )
        return img

    return img


def generate_frames(scenes: list[SceneSpec], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    etl = json.loads((PROCESSED_DIR / "resumo_etl_auditoria.json").read_text(encoding="utf-8"))
    feat = json.loads((PROCESSED_DIR / "resumo_features.json").read_text(encoding="utf-8"))
    mod = json.loads((PROCESSED_DIR / "metricas_modelos.json").read_text(encoding="utf-8"))
    diag = pd.read_parquet(PROCESSED_DIR / "diagnosticos_episodios.parquet")
    diag_top = (
        diag[diag["in_baseline_window"] & diag["pa_ativo"] & diag["jm_ativo"] & (diag["pa_duracao_s"] > 5.0)]
        .sort_values(["score_anomalia_0_100", "max_z_robusto_mad"], ascending=False)
        .head(10)
    )

    total = len(scenes)
    for sc in scenes:
        base = _render_scene_base(sc, total, etl, feat, mod, diag_top)
        for ci, cap in enumerate(sc.captions):
            framed = _apply_caption_bar(base, cap)
            framed.save(out_dir / f"scene_{sc.scene_id:02d}_cap_{ci:02d}.png", optimize=True)
    print(f"[FRAMES] {total} cenas (1920x1080) renderizadas em {out_dir}")


def render_mp4(scenes: list[SceneSpec], build_dir: Path) -> dict[str, Any]:
    manifest_path = build_dir / "audio_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Audio manifest nao encontrado: {manifest_path}. Execute --stage tts primeiro.")
    audio_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dur_map = {r["scene_id"]: float(r["duration_s"]) for r in audio_manifest["scenes"]}
    pause_s = 0.25

    _write_srt(scenes, audio_manifest, pause_s=pause_s)
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    # 1. Monta clipe individual por cena (video com legendas sincronizadas + audio + 0.35s pausa limpa)
    clip_paths: list[Path] = []
    for sc in scenes:
        dur = dur_map[sc.scene_id]
        scene_dur = dur + pause_s
        weights = [max(len(c), 15) for c in sc.captions]
        w_sum = sum(weights)

        concat_txt = build_dir / f"scene_{sc.scene_id:02d}_frames.txt"
        lines = []
        last_img = None
        for ci in range(len(sc.captions)):
            img_p = (build_dir / f"scene_{sc.scene_id:02d}_cap_{ci:02d}.png").resolve()
            seg_d = scene_dur * (weights[ci] / w_sum)
            lines.append(f"file '{img_p.as_posix()}'")
            lines.append(f"duration {seg_d:.4f}")
            last_img = img_p
        if last_img is not None:
            lines.append(f"file '{last_img.as_posix()}'")
        concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

        mp3_path = (build_dir / f"scene_{sc.scene_id:02d}.mp3").resolve()
        clip_out = (build_dir / f"clip_{sc.scene_id:02d}.mp4").resolve()
        fade_out_start = max(0.0, scene_dur - 0.30)

        vf = f"scale={WIDTH}:{HEIGHT},fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out_start:.3f}:d=0.28"
        af = f"apad=pad_dur={pause_s:.3f},atrim=0:{scene_dur:.3f},aresample=48000"

        cmd = [
            ffmpeg_exe,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-i",
            str(mp3_path),
            "-vf",
            vf,
            "-af",
            af,
            "-t",
            f"{scene_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(clip_out),
        ]
        subprocess.run(cmd, check=True)
        clip_paths.append(clip_out)

    # 2. Concatena os 12 clipes em um unico MP4 otimizado para YouTube (+faststart)
    all_list = build_dir / "all_clips.txt"
    all_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in clip_paths) + "\n", encoding="utf-8"
    )

    APRESENTACAO_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg_exe,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(all_list),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(OUTPUT_MP4),
        ],
        check=True,
    )

    # 3. Validacao estrutural com PyAV (equivalente a ffprobe)
    info = validate_mp4(OUTPUT_MP4, audio_manifest["engine"])
    print(
        f"[VIDEO] MP4 OK: {OUTPUT_MP4.name} | {info['size_mb']} MB | "
        f"{info['duration_formatted']} ({info['duration_s']}s) | "
        f"{info['width']}x{info['height']} {info['video_codec']} + {info['audio_codec']}"
    )
    return info


def validate_mp4(mp4_path: Path, tts_engine: str) -> dict[str, Any]:
    if not mp4_path.exists() or mp4_path.stat().st_size == 0:
        raise RuntimeError(f"MP4 ausente ou vazio: {mp4_path}")

    with av.open(str(mp4_path)) as container:
        v_streams = [s for s in container.streams if s.type == "video"]
        a_streams = [s for s in container.streams if s.type == "audio"]
        if not v_streams or not a_streams:
            raise RuntimeError("MP4 invalido: exige faixa de video e faixa de audio.")

        vs = v_streams[0]
        as_ = a_streams[0]
        dur_s = float(container.duration) / 1_000_000.0 if container.duration else 0.0

        # Decodifica 1 quadro para confirmar integridade de decodificacao
        first_frame = next(container.decode(video=0))
        if first_frame.width != 1920 or first_frame.height != 1080:
            raise RuntimeError(f"Resolucao incorreta: {first_frame.width}x{first_frame.height}")

        if dur_s >= 300.0 or dur_s < 240.0:
            raise RuntimeError(f"Duracao fora da janela obrigatoria (4:00 a 4:50): {dur_s:.2f}s")

        mins = int(dur_s // 60)
        secs = dur_s - mins * 60
        info = {
            "file_name": mp4_path.name,
            "size_bytes": mp4_path.stat().st_size,
            "size_mb": round(mp4_path.stat().st_size / (1024**2), 2),
            "duration_s": round(dur_s, 2),
            "duration_formatted": f"{mins:02d}:{secs:05.2f}",
            "width": vs.codec_context.width,
            "height": vs.codec_context.height,
            "fps": float(vs.average_rate) if vs.average_rate else FPS,
            "video_codec": vs.codec_context.name,
            "audio_codec": as_.codec_context.name,
            "audio_sample_rate": as_.codec_context.sample_rate,
            "audio_channels": as_.codec_context.channels,
            "tts_engine": tts_engine,
            "status": "APROVADO",
        }

    meta_out = DOCS_DIR / "relatorio_video_pitch.json"
    meta_out.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description="Gerador do Video Pitch 1080p — TRILHA CBM Sprint 2")
    parser.add_argument(
        "--stage",
        choices=["tts", "frames", "render", "all"],
        default="all",
        help="Estagio a executar",
    )
    args = parser.parse_args()

    scenes = build_scenes()
    if args.stage in ("tts", "all"):
        asyncio.run(_synthesize_edge_tts(scenes, BUILD_DIR))
    if args.stage in ("frames", "all"):
        generate_frames(scenes, BUILD_DIR)
    if args.stage in ("render", "all"):
        render_mp4(scenes, BUILD_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
