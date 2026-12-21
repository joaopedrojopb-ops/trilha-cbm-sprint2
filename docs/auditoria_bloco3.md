# Relatorio de Auditoria e Revisao — Bloco 3 (MVP + Documentacao + Apresentacao)

**Projeto:** TRILHA CBM — Grupo Vertex Data (1TSCOR | Sprint 2)  
**Data da execucao:** 2026-12-20

---

## 1. Artefatos Construidos e Revisados no Bloco 3

- **MVP Navegavel (`app/dashboard_cbm.py`):** Aplicacao Streamlit com 5 abas interativas sobre os Parquets processados (Painel Executivo + simulacao Human-in-the-Loop CCO, Curvas Reais PA vs JM, Drift Temporal & Par Conjugado, Explicabilidade SHAP & Matriz Financeira Simulada, Auditoria ETL/Etica/Conformidade). Banner permanente diferencia camada real nao supervisionada de camada `SIMULADO_REGRA_FISICA`.
- **Documentacao Completa (`README.md`):** Objetivo, glossario PA/JM, diagrama Mermaid `flowchart LR` (implementado vs evolucao futura), estrutura de pastas, evidencias numericas auditadas, stack tecnologica, passos exatos de instalacao/execucao via `uv`, limitacoes conhecidas e diretrizes de etica/LGPD.
- **Roteiro de Video Pitch (`docs/roteiro_video_pitch.md`):** Cronometrado em 4 min 45 s (limite 5 min), estruturado em 6 partes com indicacoes de telas/graficos e zero termos tecnicos restritos.
- **Links Consolidados (`docs/links.txt` e `linkvideo.txt`):** Registra o repositorio oficial publicado no GitHub (`https://github.com/joaopedrojpb-ops/trilha-cbm-sprint2`), o video pitch publicado no YouTube (`https://youtu.be/kvcWn8qH73w`), a URL da atividade no FIAP ON (`acesso autenticado / conferencia manual pendente`) e referencia para deploy opcional do MVP.
- **Apresentacao PPTX (`apresentacao/EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx`):** 14 slides widescreen gerados de forma reprodutivel (`scripts/build_presentation.py`) incorporando 7 evidencias visuais legendadas em 200–220 DPI (incluindo diagrama dedicado de Arquitetura Implementada vs. Evolucao Futura).

---

## 2. Revisoes e Validacoes Aplicadas

1. **Inspecao visual do diagrama de arquitetura (`07_arquitetura_implementada_vs_futura.png`):** Ajustadas as setas pontilhadas de evolucao futura para nao cruzarem o titulo da faixa amarela; PPTX reconstruido com visual limpo.
2. **Validacao de execucao do MVP:** Carregador de dados validado via `pytest` (`test_mvp_data_loader_and_protocols`) e servidor Streamlit verificado respondendo HTTP 200 em `/_stcore/health`.
3. **Coerencia cruzada e sanitizacao:** Numeros consistentes entre ETL, features, modelos, SQL DuckDB, README, roteiro e slides; `scripts/sanitize_check.py` (incluindo varredura XML dos 14 slides do `.pptx`) aprovado com **0 achados**.

**Veredito Bloco 3:** APROVADO — pronto para o Bloco 4 (Revisao Final + Empacotamento ZIP).
