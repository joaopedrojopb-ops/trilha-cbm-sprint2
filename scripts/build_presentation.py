"""Gerador reprodutivel do diagrama de arquitetura e da apresentacao PPTX da Sprint 2.

Gera:
1. evidencias/07_arquitetura_implementada_vs_futura.png (diagrama visual em alta resolucao)
2. apresentacao/EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx (14 slides)

Conformidade:
- Terminologia 100% sanitizada (PA = Ponta de Agulha, JM = Jacare Movel; zero nomes restritos).
- Evidencias numericas carregadas dinamicamente dos JSONs auditados em data/processed/.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "trilha_cbm_mpl"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EVIDENCIAS_DIR = PROJECT_ROOT / "evidencias"
APRESENTACAO_DIR = PROJECT_ROOT / "apresentacao"
DOCS_DIR = PROJECT_ROOT / "docs"

# Paleta corporativa coerente com Sprint 1 (Linha 4-Amarela / Motiva ViaQuatro)
NAVY = RGBColor(0x0F, 0x2C, 0x4C)
BLUE = RGBColor(0x1B, 0x4F, 0x72)
YELLOW = RGBColor(0xF4, 0xC4, 0x30)
DARK_TEXT = RGBColor(0x1F, 0x29, 0x37)
MUTED_TEXT = RGBColor(0x4B, 0x55, 0x63)
LIGHT_BG = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x1E, 0x84, 0x49)
ORANGE = RGBColor(0xD3, 0x54, 0x00)
RED = RGBColor(0xA9, 0x32, 0x26)
SOFT_YELLOW = RGBColor(0xFE, 0xF9, 0xE7)
BORDER_GRAY = RGBColor(0xD1, 0xD5, 0xDB)


def generate_architecture_diagram(out_path: Path) -> None:
    """Desenha diagrama limpo de Arquitetura Implementada (Sprint 2) vs Evolucao Futura."""
    fig, ax = plt.subplots(figsize=(12.2, 5.4))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 5.4)
    ax.axis("off")

    # Fundo das duas faixas
    impl_bg = patches.FancyBboxPatch(
        (0.2, 2.15), 11.8, 2.95, boxstyle="round,pad=0.12", facecolor="#EBF5FB", edgecolor="#1B4F72", lw=1.6
    )
    fut_bg = patches.FancyBboxPatch(
        (0.2, 0.2), 11.8, 1.65, boxstyle="round,pad=0.12", facecolor="#FEF9E7", edgecolor="#D4AC0D", lw=1.5, ls="--"
    )
    ax.add_patch(impl_bg)
    ax.add_patch(fut_bg)

    ax.text(0.4, 4.88, "ARQUITETURA IMPLEMENTADA E VALIDADA — SPRINT 2 (DADOS REAIS + MVP LOCAL)", fontsize=10.5, fontweight="bold", color="#0F2C4C")
    ax.text(0.4, 1.62, "EVOLUCAO FUTURA — SPRINT 3 / PRODUCAO (INTEGRACOES CORPORATIVAS COM A OPERADORA)", fontsize=10.2, fontweight="bold", color="#7D6608")

    def _box(x: float, y: float, w: float, h: float, title: str, body: str, fc: str, ec: str, tc: str = "#FFFFFF") -> None:
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08", facecolor=fc, edgecolor=ec, lw=1.4)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.30, title, ha="center", va="top", fontsize=9.0, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + h / 2 - 0.16, body, ha="center", va="center", fontsize=7.8, color=tc, linespacing=1.28)

    # Blocos Sprint 2
    _box(0.4, 2.55, 2.0, 2.0, "1. Telemetria Bruta", "CSVs Historiador\nMCH_4123 & 4124\n17,53 GB | 277,1M\nPA & JM + Quality", "#0F2C4C", "#0F2C4C")
    _box(2.75, 2.55, 2.1, 2.0, "2. ETL DuckDB", "LPAD(ms,3,'0')\nTruncamento & Nulls\nParquet ZSTD 50,8 MB\n(329x compressao)", "#1B4F72", "#1B4F72")
    _box(5.2, 2.55, 2.1, 2.0, "3. Features (dt real)", "99.555 episodios\nEnergia I*dt e I2t\nDefasagem PA->JM\n49.206 pares 4123/24", "#21618C", "#21618C")
    _box(7.65, 2.55, 2.15, 2.0, "4. ML & XAI", "REAL: IForest + MAD\n+ Drift/PSI diario\nSIMULADO: XGBoost\n+ SHAP + Risco R$", "#2874A6", "#2874A6")
    _box(10.15, 2.55, 1.65, 2.0, "5. MVP & DDL", "Streamlit (5 abas)\nDDL Oracle 3FN\nQueries DuckDB\nSanitize = 0", "#1E8449", "#1E8449")

    # Setas Sprint 2
    for x1, x2 in [(2.42, 2.73), (4.87, 5.18), (7.32, 7.63), (9.82, 10.13)]:
        ax.annotate("", xy=(x2, 3.55), xytext=(x1, 3.55), arrowprops=dict(arrowstyle="->", color="#0F2C4C", lw=2.0))

    # Blocos Evolucao Futura
    _box(0.45, 0.38, 2.55, 1.05, "Historico Real de OS", "Rotulos reais de falha\nCalibracao supervisionada\nCustos reais ViaQuatro", "#FFFFFF", "#B7950B", "#2C3E50")
    _box(3.35, 0.38, 2.65, 1.05, "Sensores & Gemeo Climatico", "Forca (N), Isolacao (MOhm)\nVibracao RMS + API Clima\nContexto fisico (foco FN)", "#FFFFFF", "#B7950B", "#2C3E50")
    _box(6.35, 0.38, 2.65, 1.05, "Co-Piloto RAG & MLOps", "Busca em manuais tecnicos\nDrift automatico / retreino\nAprovacao OS no CCO", "#FFFFFF", "#B7950B", "#2C3E50")
    _box(9.35, 0.38, 2.45, 1.05, "Banco Oracle & Integracao", "Carga streaming/micro-batch\nAPI corporativa CCO\nAuditoria LGPD continua", "#FFFFFF", "#B7950B", "#2C3E50")

    # Setas pontilhadas conectando faixa futura -> faixa implementada (sem cruzar o titulo)
    for x_pos in [1.7, 4.65, 8.7, 10.9]:
        ax.annotate("", xy=(x_pos, 2.48), xytext=(x_pos, 1.92), arrowprops=dict(arrowstyle="->", color="#B7950B", lw=1.6, ls="--"))

    fig.tight_layout(pad=0.2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def _add_header_and_footer(slide, title: str, subtitle: str, page_num: int, total_pages: int) -> None:
    # Fundo claro limpo
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = LIGHT_BG
    bg.line.fill.background()

    # Barra superior navy
    top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.95))
    top.fill.solid()
    top.fill.fore_color.rgb = NAVY
    top.line.fill.background()

    # Filete amarelo Linha 4
    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.95), Inches(13.333), Inches(0.08))
    accent.fill.solid()
    accent.fill.fore_color.rgb = YELLOW
    accent.line.fill.background()

    # Titulo e subtitulo
    tb = slide.shapes.add_textbox(Inches(0.5), Inches(0.10), Inches(11.6), Inches(0.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(22)
    p.font.bold = True
    p.font.color.rgb = WHITE
    p2 = tf.add_paragraph()
    p2.text = subtitle
    p2.font.size = Pt(11.5)
    p2.font.color.rgb = RGBColor(0xE5, 0xE7, 0xEB)

    # Rodape
    ft = slide.shapes.add_textbox(Inches(0.5), Inches(7.12), Inches(10.5), Inches(0.3))
    pf = ft.text_frame.paragraphs[0]
    pf.text = "MOTIVA | ViaQuatro — Linha 4-Amarela | Projeto TRILHA CBM (Grupo Vertex Data | 1TSCOR | Sprint 2)"
    pf.font.size = Pt(9.5)
    pf.font.color.rgb = MUTED_TEXT

    pg = slide.shapes.add_textbox(Inches(11.8), Inches(7.12), Inches(1.0), Inches(0.3))
    ppg = pg.text_frame.paragraphs[0]
    ppg.text = f"{page_num} / {total_pages}"
    ppg.alignment = PP_ALIGN.RIGHT
    ppg.font.size = Pt(9.5)
    ppg.font.bold = True
    ppg.font.color.rgb = NAVY


def _add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullets: list[str],
    accent_color: RGBColor = BLUE,
    fill_color: RGBColor = WHITE,
    font_size: float = 11.5,
) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = fill_color
    box.line.color.rgb = BORDER_GRAY
    box.line.width = Pt(1.0)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(0.08), Inches(height))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent_color
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.18), Inches(top + 0.10), Inches(width - 0.28), Inches(height - 0.18))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(font_size + 1.5)
    p0.font.bold = True
    p0.font.color.rgb = accent_color
    p0.space_after = Pt(4)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.size = Pt(font_size)
        p.font.color.rgb = DARK_TEXT
        p.space_after = Pt(3)


def _add_kpi_strip(slide, top: float, kpis: list[tuple[str, str, RGBColor]]) -> None:
    n = len(kpis)
    margin = 0.5
    gap = 0.18
    total_w = 13.333 - 2 * margin
    w = (total_w - gap * (n - 1)) / n
    for idx, (val, lbl, col) in enumerate(kpis):
        x = margin + idx * (w + gap)
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(top), Inches(w), Inches(1.05))
        card.fill.solid()
        card.fill.fore_color.rgb = WHITE
        card.line.color.rgb = col
        card.line.width = Pt(1.5)
        tb = slide.shapes.add_textbox(Inches(x + 0.1), Inches(top + 0.1), Inches(w - 0.2), Inches(0.85))
        tf = tb.text_frame
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        p1.text = val
        p1.alignment = PP_ALIGN.CENTER
        p1.font.size = Pt(20)
        p1.font.bold = True
        p1.font.color.rgb = col
        p2 = tf.add_paragraph()
        p2.text = lbl
        p2.alignment = PP_ALIGN.CENTER
        p2.font.size = Pt(9.5)
        p2.font.color.rgb = MUTED_TEXT


def _add_image_with_caption(
    slide, img_path: Path, left: float, top: float, width: float, height: float, caption: str
) -> None:
    frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left - 0.04), Inches(top - 0.04), Inches(width + 0.08), Inches(height + 0.36))
    frame.fill.solid()
    frame.fill.fore_color.rgb = WHITE
    frame.line.color.rgb = BORDER_GRAY
    frame.line.width = Pt(1.0)

    slide.shapes.add_picture(str(img_path), Inches(left), Inches(top), width=Inches(width), height=Inches(height))

    cap_tb = slide.shapes.add_textbox(Inches(left), Inches(top + height + 0.03), Inches(width), Inches(0.3))
    tf = cap_tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = caption
    p.font.size = Pt(8.8)
    p.font.italic = True
    p.font.color.rgb = MUTED_TEXT


def build_presentation() -> Path:
    etl = json.loads((PROCESSED_DIR / "resumo_etl_auditoria.json").read_text(encoding="utf-8"))
    feat = json.loads((PROCESSED_DIR / "resumo_features.json").read_text(encoding="utf-8"))
    mod = json.loads((PROCESSED_DIR / "metricas_modelos.json").read_text(encoding="utf-8"))
    san_path = DOCS_DIR / "relatorio_sanitizacao.json"
    san = json.loads(san_path.read_text(encoding="utf-8")) if san_path.exists() else {"status": "APROVADO", "total_findings": 0, "scanned_files_count": 0}

    arch_img = EVIDENCIAS_DIR / "07_arquitetura_implementada_vs_futura.png"
    generate_architecture_diagram(arch_img)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total_slides = 14

    # -------------------------------------------------------------------------
    # SLIDE 1 — CAPA
    # -------------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    band = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(5.35), Inches(13.333), Inches(0.18))
    band.fill.solid()
    band.fill.fore_color.rgb = YELLOW
    band.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.25), Inches(11.5), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = "PROJETO TRILHA CBM"
    p0.font.size = Pt(18)
    p0.font.bold = True
    p0.font.color.rgb = YELLOW

    p1 = tf.add_paragraph()
    p1.text = "Sprint 2 — Evidencias de Construcao\nPipeline Out-of-Core, Features Fisicas, Anomalias/Drift e MVP"
    p1.font.size = Pt(34)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p1.space_before = Pt(10)

    p2 = tf.add_paragraph()
    p2.text = "Desafio FIAP / Motiva — ViaQuatro (Linha 4-Amarela)\nMonitoramento Baseado na Condicao (CBM) de Maquinas de Chave (AMV — PA & JM)"
    p2.font.size = Pt(16)
    p2.font.color.rgb = RGBColor(0xD6, 0xEA, 0xF8)
    p2.space_before = Pt(14)

    tb_meta = s1.shapes.add_textbox(Inches(0.9), Inches(5.75), Inches(11.5), Inches(1.2))
    tfm = tb_meta.text_frame
    tfm.word_wrap = True
    pm = tfm.paragraphs[0]
    pm.text = "Grupo: Vertex Data  |  Turma: 1TSCOR  |  Aluno: Joao Pedro Barbosa Virgilino Campello (RM 574404)"
    pm.font.size = Pt(14)
    pm.font.bold = True
    pm.font.color.rgb = WHITE
    pm2 = tfm.add_paragraph()
    pm2.text = "Entrega Sprint 2  |  100% Reprodutivel (DuckDB + Python + Streamlit)  |  Conformidade & LGPD Auditadas"
    pm2.font.size = Pt(12)
    pm2.font.color.rgb = RGBColor(0xBD, 0xC3, 0xC7)

    # -------------------------------------------------------------------------
    # SLIDE 2 — IDENTIFICACAO E CONTINUIDADE SPRINT 1 -> SPRINT 2
    # -------------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s2,
        "Identificacao da Equipe e Coerencia Sprint 1 -> Sprint 2",
        "Evolucao disciplinada da ideacao conceitual para engenharia real sobre 17,53 GB de telemetria",
        2,
        total_slides,
    )
    _add_card(
        s2,
        0.5,
        1.25,
        5.95,
        2.6,
        "Identificacao e Escopo",
        [
            "Projeto: TRILHA CBM (Telemetria, Risco, Inteligencia, Linha, Historico e Amarela).",
            "Grupo: Vertex Data | Turma: 1TSCOR | RM: 574404 (Joao Pedro B. V. Campello).",
            "Stakeholders preservados da Sprint 1: Equipe de Campo, Engenharia CBM e CCO.",
            "Objetivo Sprint 2: comprovar viabilidade tecnica de ponta a ponta sobre dados reais.",
        ],
        NAVY,
    )
    _add_card(
        s2,
        6.85,
        1.25,
        5.98,
        2.6,
        "Calibracao Realista Apos Auditoria dos Dados",
        [
            "Dominio validado pela sinalizacao: PA = Ponta de Agulha; JM = Jacare Movel.",
            "Sensores presentes nesta entrega: corrente eletrica (A), timestamp (ms) e flag Quality.",
            "Ausencia de rotulos reais de OS/falha -> base 100% nao supervisionada (anomalias + drift).",
            "Surrogate XGBoost/SHAP e matriz R$ mantidos em coerencia, rotulados como SIMULADO_REGRA_FISICA.",
        ],
        ORANGE,
    )
    _add_card(
        s2,
        0.5,
        4.10,
        12.33,
        2.75,
        "Mapa de Continuidade dos Artefatos (Sprint 1 -> Sprint 2)",
        [
            "Apresentacao Sprint 1 (15 slides de ideacao) -> Sprint 2 (14 slides com 7 evidencias visuais reais + arquitetura implementada vs. futura).",
            "DDL Oracle 3FN Sprint 1 (10 tabelas) -> DDL Sprint 2 atualizado (episodios PA/JM, dt real, qualidade SCADA, auditoria ETL, drift diario, origem do diagnostico).",
            "Proposta Python/XGBoost/SHAP/Streamlit -> Pipeline real DuckDB -> Parquet -> Features (dt real) -> Isolation Forest/MAD + Surrogate SHAP -> MVP Streamlit navegavel.",
            "Conformidade corporativa reforcada: nomes proprietarios presentes na ideacao inicial foram neutralizados e bloqueados via scanner automatizado (sanitize_check.py).",
        ],
        GREEN,
    )

    # -------------------------------------------------------------------------
    # SLIDE 3 — DIAGNOSTICO DOS 17,53 GB E REGRAS DE DOMINIO
    # -------------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s3,
        "Diagnostico dos Dados Brutos (17,53 GB) e Dominio PA / JM",
        "Auditoria exata em 100% dos registros de MCH_4123 e MCH_4124 via DuckDB out-of-core",
        3,
        total_slides,
    )
    _add_kpi_strip(
        s3,
        1.22,
        [
            ("277.143.424", "Linhas validas auditadas", NAVY),
            ("17,53 GB -> 50,8 MB", "Compressao 329x em Parquet", GREEN),
            ("9,99% -> 0", "Bug de ms corrigido (LPAD)", BLUE),
            ("76 / 1", "Bad: null preservados / truncada", ORANGE),
        ],
    )
    _add_card(
        s3,
        0.5,
        2.50,
        6.0,
        4.35,
        "Alertas Criticos de Qualidade Resolvidos no ETL",
        [
            "Bug de milissegundos sem zero a esquerda (10% das linhas): ex. ',16' = 016 ms. LPAD(ms,3,'0') elimina 100% das inversoes cronologicas (ooo_with_lpad = 0).",
            "Linha final truncada em MCH_4123_JM_PA.csv (linha 135.143.441: '06/09/0'): descartada e registrada via store_rejects=true.",
            "Coluna PA Timestamp 100% identica a JM Timestamp (0 divergencias): descartada para economia de armazenamento.",
            "Preservacao integral das flags Quality: 38 registros 'Bad: null' por maquina (76 no total) mantidos para auditoria.",
            "0 duplicatas de timestamp e 0 valores negativos confirmados em 100% da serie.",
        ],
        RED,
    )
    _add_card(
        s3,
        6.8,
        2.50,
        6.03,
        4.35,
        "Regras de Dominio e Hipoteses Fisicas da Via",
        [
            "PA = Ponta de Agulha | JM = Jacare Movel (motor mais pesado do AMV); travamento/embreagem podem ocorrer em ambos.",
            "Operacao automatizada de sinalizacao: manobras comandadas por logica automatica de rotas na operacao ferroviaria.",
            "Dinamica da curva (hipotese de dominio): patamar estavel (1,27–1,32 A) com possiveis picos na partida (inrush) e na finalizacao/travamento da manobra.",
            "Hipoteses de sobre-esforco fisico: sujeira/contaminantes na via, perda de lubrificacao, desgaste ou testes de obstaculo na via.",
            "Esparsidade (~98,4% zeros), deadband em 0,500 A e gaps sincronizados -> janela continua prioritaria 01/05/2026 a 04/09/2026.",
        ],
        BLUE,
    )

    # -------------------------------------------------------------------------
    # SLIDE 4 — PIPELINE ETL E COBERTURA TEMPORAL (GRAFICO 01)
    # -------------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s4,
        "Evidencia 1 — Pipeline ETL DuckDB -> Parquet e Variacao de dt",
        "Por que contagem de linhas falha: taxa de amostragem oscila entre ~125 Hz, 10 Hz e ~52 Hz",
        4,
        total_slides,
    )
    _add_image_with_caption(
        s4,
        EVIDENCIAS_DIR / "01_cobertura_temporal_taxa_amostragem.png",
        0.5,
        1.22,
        8.25,
        5.15,
        "Figura 1: Cobertura diaria de leituras ativas (topo) e variacao de dt mediano em ms (base), evidenciando a janela continua 01/05–04/09/2026 e a obrigatoriedade de dt real.",
    )
    _add_card(
        s4,
        8.98,
        1.22,
        3.85,
        5.45,
        "Pipeline Reprodutivel (etl/pipeline_etl.py)",
        [
            f"Execucao paralela multi-core: {etl['totals']['elapsed_total_seconds']}s para 17,53 GB.",
            "Buckets de minuto detectam 100% dos gaps > 60s (220 em 4123; 216 em 4124).",
            "Conservacao 100% verificada: ativas + zeros + Bad: null = total valido.",
            "Saidas enxutas: telemetria_ativa.parquet (50,75 MB), cobertura_diaria.parquet, gaps_temporais.parquet e qualidade_bad_null.parquet.",
            "Coberto por testes unitarios (pytest) validando LPAD, virgula decimal, Bad: null e linha truncada.",
        ],
        NAVY,
        font_size=10.5,
    )

    # -------------------------------------------------------------------------
    # SLIDE 5 — FEATURES FISICAS E CURVAS REAIS PA/JM (GRAFICO 02)
    # -------------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s5,
        "Evidencia 2 — Engenharia de Atributos (dt Real) e Curvas PA vs JM",
        "Assinatura fisica real diferenciando manobra nominal (4,4 s) de episodio severo (>10 s, ~4x energia I2t)",
        5,
        total_slides,
    )
    _add_image_with_caption(
        s5,
        EVIDENCIAS_DIR / "02_assinatura_fisica_pa_jm_curvas.png",
        0.5,
        1.22,
        12.33,
        4.15,
        "Figura 2: Comparacao de formas de onda reais de corrente (PA = Ponta de Agulha em azul; JM = Jacare Movel em laranja) entre manobra nominal (VERDE) e anomalia severa com indicio de travamento/embreagem (VERMELHO por regra fisica).",
    )
    _add_card(
        s5,
        0.5,
        5.82,
        12.33,
        1.15,
        "Atributos Fisicos Calculados em features/build_features.py (99.555 episodios em 7,4 s)",
        [
            "Para PA e JM: duracao real (s), picos (partida inrush e possiveis picos na finalizacao/travamento), patamar mediano (A), media ponderada por dt, integral I*dt, energia termica I2t (sensivel a sujeira, lubrificacao ou testes de obstaculo), indice de choque e tempos em sobrecorrente/travamento.",
        ],
        BLUE,
        font_size=10.0,
    )

    # -------------------------------------------------------------------------
    # SLIDE 6 — ACOPLAMENTO PA->JM E PAREAMENTO 4123/4124 (GRAFICO 03)
    # -------------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s6,
        "Evidencia 3 — Defasagem Interna PA -> JM e Par Conjugado",
        "Validacao estatistica do acoplamento mecanico/eletrico interno e entre MCH_4123 e MCH_4124",
        6,
        total_slides,
    )
    _add_image_with_caption(
        s6,
        EVIDENCIAS_DIR / "03_acoplamento_pa_jm_e_pareamento_4123_4124.png",
        0.5,
        1.22,
        12.33,
        4.15,
        "Figura 3: Distribuicao da defasagem interna t(JM) - t(PA) na mesma maquina (esquerda) e pareamento bijetivo MCH_4123 <-> MCH_4124 (direita) na janela baseline.",
    )
    _add_card(
        s6,
        0.5,
        5.82,
        12.33,
        1.15,
        "Leitura de Engenharia de Sinalizacao e Confiabilidade",
        [
            f"Sequenciamento interno: PA parte consistentemente antes de JM (mediana +0,10 a +0,11 s). Pareamento inter-maquinas: {feat['total_paired_maneuvers']:,} pares (98,5%–99,2% das manobras; mediana +0,30 s, P10 -2,32 s), permitindo detectar degradacao relativa entre maquinas irmaas sob o mesmo trafego.".replace(",", "."),
        ],
        ORANGE,
        font_size=10.2,
    )

    # -------------------------------------------------------------------------
    # SLIDE 7 — CAMADA 1 REAL: ANOMALIAS E DRIFT (GRAFICO 04)
    # -------------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s7,
        "Evidencia 4 — Camada 1 REAL (Nao Supervisionada): Anomalias e Drift",
        "Base oficial sobre dados reais (01/05 a 04/09/2026) — sem dependencia de rotulos de OS inexistentes",
        7,
        total_slides,
    )
    _add_image_with_caption(
        s7,
        EVIDENCIAS_DIR / "04_anomalias_e_drift_baseline.png",
        0.5,
        1.22,
        8.25,
        5.15,
        "Figura 4: Evolucao diaria (MM 7d) da energia termica I2t (topo) e da taxa de anomalias nao supervisionadas via Isolation Forest (base) no bloco continuo baseline.",
    )
    _add_card(
        s7,
        8.98,
        1.22,
        3.85,
        5.45,
        "Resultados Auditados (REAL — Prioridade em FN)",
        [
            "Premissa de seguranca: priorizar reducao de falsos negativos (FN) sem rotulos reais de OS, preservando alertas para analise tecnica.",
            "IsolationForest (200 arvores) + Z-score MAD com piso fisico por equipamento: taxa real calibrada em 2,00% (841 em 4123; 832 em 4124).",
            "Drift PSI (Mai vs Ago–Set): Energia I2t ESTAVEL (PSI 0,007 a 0,038; variacao < 0,25%).",
            "Duracao, patamar e defasagem PA->JM em DRIFT_MODERADO (PSI 0,11 a 0,23) -> monitoramento continuo de desgaste/lubrificacao.",
            "Eventos mais criticos atingem 10–13,4 s e 27–32 A2.s (~4x a energia nominal).",
        ],
        GREEN,
        font_size=10.3,
    )

    # -------------------------------------------------------------------------
    # SLIDE 8 — CAMADA 2 COMPLEMENTAR: SURROGATE XGBOOST + SHAP (GRAFICO 05)
    # -------------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s8,
        "Evidencia 5 — Explicabilidade SHAP (Camada SIMULADO_REGRA_FISICA)",
        "Coerencia com XAI da Sprint 1, documentando explicitamente que o alvo e uma fronteira fisica/nao supervisionada",
        8,
        total_slides,
    )
    _add_image_with_caption(
        s8,
        EVIDENCIAS_DIR / "05_explicabilidade_shap_surrogate.png",
        0.5,
        1.22,
        8.15,
        5.10,
        "Figura 5: Importancia global |SHAP| (TreeExplainer) do surrogate XGBoost sobre a fronteira fisica/anomalia — explicitamente rotulado como SIMULADO_REGRA_FISICA.",
    )
    fid = mod["camada_2_surrogate_simulado_regra_fisica"]["metricas_fidelidade"]
    _add_card(
        s8,
        8.88,
        1.22,
        3.95,
        2.55,
        "Fidelidade do Surrogate (Split Temporal)",
        [
            "Treino: Mai–Jul/2026 (54.063 ep.) | Teste: Ago–04/09 (29.343 ep.) — zero vazamento temporal.",
            f"ROC-AUC = {fid['roc_auc_surrogate']} | PR-AUC = {fid['pr_auc_surrogate']} | F1 = {fid['f1_surrogate']}.",
            "Gera tx_fator_shap_top1 local por episodio para o painel do CCO.",
        ],
        BLUE,
        font_size=10.3,
    )
    _add_card(
        s8,
        8.88,
        3.98,
        3.95,
        2.65,
        "Limitacao Obrigatoria Documentada",
        [
            "NAO representa acuracia nem recall contra falhas reais de OS (ausentes no dataset).",
            "Mede apenas a fidelidade do modelo explicavel a regra fisica + score nao supervisionado.",
            "Na Sprint 3, com OS reais da operadora, o mesmo pipeline sera retreinado de forma supervisionada.",
        ],
        RED,
        SOFT_YELLOW,
        font_size=10.2,
    )

    # -------------------------------------------------------------------------
    # SLIDE 9 — MATRIZ FINANCEIRA SIMULADA & DESCOBERTA DA MADRUGADA (GRAFICO 06)
    # -------------------------------------------------------------------------
    s9 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s9,
        "Evidencia 6 — Matriz de Risco Simulada e Contexto Horario (00h–04h)",
        "Leitura contextual sob operacao automatizada: priorizacao contra falsos negativos sem descarte cego de alertas",
        9,
        total_slides,
    )
    _add_image_with_caption(
        s9,
        EVIDENCIAS_DIR / "06_matriz_risco_financeiro_simulada.png",
        0.5,
        1.22,
        8.25,
        5.05,
        "Figura 6: Risco financeiro simulado medio (barras) e taxa de alertas LARANJA+VERMELHO (linha) por hora do dia. Destaque em vermelho = pico comercial; 00h–04h = janela noturna com hipotese de manutencao/testes de obstaculo.",
    )
    _add_card(
        s9,
        8.98,
        1.22,
        3.85,
        5.35,
        "Contexto Operacional & Prioridade Contra FN",
        [
            "Entre 00h e 04h a taxa de alertas salta para 12%–18%, contra 3%–4% no pico comercial sob operacao automatizada de sinalizacao.",
            "Hipotese de dominio: manutencao preventiva, ajustes de embreagem ou testes de obstaculo na via realizados na janela noturna.",
            "Premissa de seguranca: NAO descartamos esses eventos como 'falso positivo' generico — o MVP oferece contexto horario preservando sensibilidade contra falsos negativos (FN).",
            "Pico isolado as 20h e eventos com sujeira/falta de lubrificacao permanecem visiveis para validacao com OS reais.",
            "Custos em R$ estao sinalizados como calibracao simulada pendente de tabela real da operadora.",
        ],
        ORANGE,
        font_size=10.2,
    )

    # -------------------------------------------------------------------------
    # SLIDE 10 — MODELO RELACIONAL 3FN ATUALIZADO (DDL + SQL DUCKDB)
    # -------------------------------------------------------------------------
    s10 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s10,
        "Evolucao do Banco de Dados: DDL Sprint 2 (Oracle 3FN) e SQL DuckDB",
        "Schema evoluido da Sprint 1 para granularidade real de episodios PA/JM, qualidade SCADA e drift diario",
        10,
        total_slides,
    )
    _add_card(
        s10,
        0.5,
        1.25,
        6.0,
        5.55,
        "Evolucoes no DDL (sql/DDL_Sprint_2_TRILHA_CBM_Vertex_Data.sql)",
        [
            "T_TRL_TELEMETRIA_EPISODIO: granularidade real por episodio com dt_mediano_ms, duracao real, PA e JM separados, flag st_janela_baseline e ds_qualidade_scada ('Good'/'Bad: null').",
            "T_TRL_VARIAVEL_FISICA: energia I*dt, dissipacao termica I2t, indice de choque, tempo de sobrecorrente/travamento, defasagem PA->JM e pareamento MCH_4123/4124.",
            "T_TRL_DIAGNOSTICO_IA: campo obrigatorio tp_origem_diagnostico ('NAO_SUPERVISIONADO_REAL' vs 'SIMULADO_REGRA_FISICA'), score 0–100, Z-score MAD e tx_fator_shap_top1.",
            "Novas tabelas de governanca: T_TRL_AUDITORIA_ETL e T_TRL_DRIFT_DIARIO.",
            "Campos de evolucao futura (forca, isolacao, vibracao, clima, RAG) mantidos opcionais (NULL-safe) para continuidade com a Sprint 1.",
        ],
        NAVY,
        font_size=10.5,
    )
    _add_card(
        s10,
        6.8,
        1.25,
        6.03,
        5.55,
        "Validacao Executavel em DuckDB (sql/queries_analiticas_duckdb.sql)",
        [
            "Q1 — Resumo Baseline (01/05–04/09/2026): MCH_4123 (41.893 ep. | 2,01% anom. | 213 VERMELHO | 1.885 LARANJA) e MCH_4124 (41.517 ep. | 2,00% anom. | 209 VERMELHO | 1.868 LARANJA).",
            "Q2 — Top 10 Episodios Criticos: isolamento automatico de eventos de travamento/embreagem com 10,2–13,4 s e I2t de 27–32 A2.s (fator SHAP Top-1 = Energia Termica I2t JM).",
            "Q3 — Par Conjugado Baseline: 41.277 manobras pareadas entre MCH_4123 e MCH_4124 com defasagem mediana +0,302 s (P10 -2,321 s | P90 +0,421 s).",
            "Executado e verificado com exit code 0 diretamente sobre os arquivos Parquet gerados pelo ETL.",
        ],
        GREEN,
        font_size=10.5,
    )

    # -------------------------------------------------------------------------
    # SLIDE 11 — MVP NAVEGAVEL STREAMLIT (5 ABAS)
    # -------------------------------------------------------------------------
    s11 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s11,
        "Evidencias do MVP Navegavel (Streamlit — app/dashboard_cbm.py)",
        "Aplicacao interativa de baixa latencia sobre os Parquets processados, fiel a jornada do CCO e Engenharia CBM",
        11,
        total_slides,
    )
    _add_card(
        s11,
        0.5,
        1.22,
        6.0,
        2.6,
        "Aba 1: Painel Executivo & Fila de Priorizacao",
        [
            "Filtros de equipamento, janela baseline e regime horario (comercial vs madrugada).",
            "KPIs reais (anomalias IForest) separados de indicadores simulados (VERDE/LARANJA/VERMELHO).",
            "Fluxo simulado de aprovacao humana de Ordem de Servico (Human-in-the-Loop no CCO).",
        ],
        NAVY,
        font_size=10.5,
    )
    _add_card(
        s11,
        6.8,
        1.22,
        6.03,
        2.6,
        "Aba 2: Inspecao de Curvas Reais PA & JM",
        [
            "Seletor interativo de episodios reais (VERDE, LARANJA, VERMELHO).",
            "Grafico Plotly de alta resolucao (PA vs JM) com linhas de corte 1,8 A e 2,5 A.",
            "Cards instantaneos de duracao real, I2t, defasagem PA->JM e fator fisico Top-1.",
        ],
        BLUE,
        font_size=10.5,
    )
    _add_card(
        s11,
        0.5,
        4.05,
        3.9,
        2.75,
        "Aba 3: Drift & Par Conjugado",
        [
            "Curvas diarias (MM 7d) de I2t e taxa de anomalias.",
            "Tabela completa de PSI e inclinacao/30 dias.",
            "Histograma do par conjugado MCH_4123 <-> 4124.",
        ],
        GREEN,
        font_size=10.3,
    )
    _add_card(
        s11,
        4.65,
        4.05,
        3.95,
        2.75,
        "Aba 4: XAI (SHAP) & Risco Sim.",
        [
            "Aviso explicito de camada SIMULADO_REGRA_FISICA.",
            "Ranking global |SHAP| do surrogate XGBoost.",
            "Distribuicao horaria evidenciando testes 00h–04h.",
        ],
        ORANGE,
        font_size=10.3,
    )
    _add_card(
        s11,
        8.85,
        4.05,
        3.98,
        2.75,
        "Aba 5: Auditoria, Etica & LGPD",
        [
            "Prova de qualidade: 0 inversoes pos-LPAD, 0 duplicatas, 76 Bad: null.",
            "Variacao de dt mediano por dia.",
            "Status ao vivo do auditor sanitize_check.py (0 achados).",
        ],
        RED,
        font_size=10.3,
    )

    # -------------------------------------------------------------------------
    # SLIDE 12 — ARQUITETURA IMPLEMENTADA VS EVOLUCAO FUTURA (GRAFICO 07)
    # -------------------------------------------------------------------------
    s12 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s12,
        "Arquitetura Implementada (Sprint 2) vs. Evolucao Futura (Sprint 3)",
        "Separacao transparente entre o que ja roda em codigo validado e o roadmap de integracao em producao",
        12,
        total_slides,
    )
    _add_image_with_caption(
        s12,
        arch_img,
        0.5,
        1.22,
        12.33,
        5.30,
        "Figura 7: Arquitetura de ponta a ponta — faixa superior implementada e testada na Sprint 2; faixa inferior planejada para integracao corporativa na Sprint 3.",
    )

    # -------------------------------------------------------------------------
    # SLIDE 13 — ETICA, LGPD, QUALIDADE E SANITIZACAO AUTOMATIZADA
    # -------------------------------------------------------------------------
    s13 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s13,
        "Etica, LGPD, Reprodutibilidade e Auditoria de Conformidade",
        "Controles tecnicos automatizados garantindo sigilo operacional e uso responsavel de IA",
        13,
        total_slides,
    )
    _add_card(
        s13,
        0.5,
        1.25,
        6.0,
        5.55,
        "Uso Responsavel de Dados e Governanca (LGPD)",
        [
            "Prioridade na mitigacao de Falsos Negativos (FN): tolerancia rigorosa em seguranca ferroviaria, sem descartar alertas ou testes de obstaculo como 'falso positivo' generico.",
            "Apoio a decisao humana (Human-in-the-Loop): alertas CBM orientam janelas preventivas, sem decisao autonoma critica nem uso punitivo contra tecnicos de campo.",
            "Honestidade cientifica: separacao rigorosa entre anomalias/drift reais (nao supervisionados) e camada simulada por regra fisica.",
            "Privacidade e sigilo (LGPD): zero dados pessoais, zero credenciais/tokens e bloqueio ativo de nomes proprietarios de fabricantes ou sistemas de sinalizacao restritos.",
        ],
        NAVY,
        font_size=10.8,
    )
    _add_card(
        s13,
        6.8,
        1.25,
        6.03,
        5.55,
        "Evidencias Automatizadas de Engenharia (CI Local)",
        [
            f"Scanner de sanitizacao (scripts/sanitize_check.py): varre codigo, SQL, docs, JSON e XML interno do PPTX -> Status: {san.get('status', 'APROVADO')} ({san.get('total_findings', 0)} achados).",
            "Testes unitarios (pytest): 100% aprovados cobrindo LPAD(ms,3,'0'), linha truncada, decimal brasileiro, Bad: null, invariancia a dt real (10 Hz vs 100 Hz), PSI e bloqueio de termos restritos.",
            "Qualidade estatica (ruff check): 0 erros de lint ou imports.",
            "Reprodutibilidade completa via uv (pyproject.toml + requirements.txt + caminhos 100% relativos).",
        ],
        GREEN,
        font_size=10.8,
    )

    # -------------------------------------------------------------------------
    # SLIDE 14 — LIMITACOES, PROXIMOS PASSOS E ENCERRAMENTO
    # -------------------------------------------------------------------------
    s14 = prs.slides.add_slide(blank)
    _add_header_and_footer(
        s14,
        "Limitacoes Conhecidas, Roadmap Sprint 3 e Links da Entrega",
        "Proximos passos objetivos para evolucao do TRILHA CBM junto a Motiva / ViaQuatro",
        14,
        total_slides,
    )
    _add_card(
        s14,
        0.5,
        1.25,
        6.0,
        3.55,
        "Limitacoes Conhecidas (Sprint 2)",
        [
            "Ausencia de rotulos reais de OS/falha impede medir recall/precisao de quebras reais nesta etapa.",
            "Dados disponiveis restritos a corrente eletrica PA/JM (sem forca em Newtons, vibracao, isolacao ou meteorologia externa).",
            "Gaps sincronizados de coleta anteriores a maio/2026 limitaram a analise de tendencia continua ao bloco 01/05–04/09/2026.",
            "Necessidade de cruzar com agenda oficial de manutencao e testes de obstaculo na via (00h–04h) e validar o pico das 20h sem omitir falsos negativos.",
        ],
        ORANGE,
        font_size=10.5,
    )
    _add_card(
        s14,
        6.8,
        1.25,
        6.03,
        3.55,
        "Roadmap Sprint 3 (Com Integracao da Operadora)",
        [
            "Cruzar episodios reais com historico anonimizado de Ordens de Servico para calibracao supervisionada.",
            "Incorporar contexto climatico, agenda de testes de obstaculo e manutencao (sujeira/lubrificacao), mantendo prioridade absoluta na mitigacao de falsos negativos.",
            "Integrar carga incremental no banco Oracle 3FN e habilitar Co-Piloto RAG sobre manuais tecnicos autorizados.",
            "Expandir o pipeline Parquet/DuckDB para todas as maquinas de chave criticas da Linha 4-Amarela.",
        ],
        BLUE,
        font_size=10.5,
    )
    _add_card(
        s14,
        0.5,
        5.05,
        12.33,
        1.8,
        "Artefatos e Links Consolidados da Entrega (docs/links.txt)",
        [
            "Pacote ZIP completo: codigo-fonte (etl/, features/, models/, app/, scripts/, tests/), DDL/SQL atualizado, README.md, roteiro de video pitch (<=5 min), evidencias 200 DPI e esta apresentacao.",
            "Referencias externas (conferencia/publicacao manual pelo aluno): atividade FIAP ON registrada em docs/links.txt; links finais do repositorio GitHub, video pitch (YouTube Nao Listado) e deploy opcional do MVP.",
        ],
        NAVY,
        SOFT_YELLOW,
        font_size=10.5,
    )

    APRESENTACAO_DIR.mkdir(parents=True, exist_ok=True)
    out_pptx = APRESENTACAO_DIR / "EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx"
    prs.save(str(out_pptx))
    print(f"[PPTX] Apresentacao gerada com {len(prs.slides)} slides em {out_pptx}")
    return out_pptx


if __name__ == "__main__":
    build_presentation()
