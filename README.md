# TRILHA CBM — Sprint 2 (Evidencias de Construcao)

**Projeto:** TRILHA CBM (*Telemetria, Risco, Inteligencia, Linha, Historico e Amarela — Condition-Based Maintenance*)  
**Grupo:** Vertex Data | **Turma:** 1TSCOR | **Aluno:** Joao Pedro Barbosa Virgilino Campello (RM 574404)  
**Desafio:** FIAP / Motiva — ViaQuatro (Linha 4-Amarela) | **Entrega:** Sprint 2  
**Repositorio Oficial (GitHub):** https://github.com/joaopedrojpb-ops/trilha-cbm-sprint2  
**Video Pitch (YouTube Nao Listado):** https://youtu.be/kvcWn8qH73w

---

## 1. Objetivo do Projeto

Construir e validar, sobre dados reais de telemetria eletrica de Maquinas de Chave (AMV — `MCH_4123` e `MCH_4124`), um pipeline reprodutivel de **engenharia de dados out-of-core**, **engenharia de atributos fisicos com `dt` real**, **deteccao nao supervisionada de anomalias e drift**, **explicabilidade (XAI)** e **MVP navegavel (Streamlit)** para apoiar a transicao da manutencao baseada em calendario para a **Manutencao Baseada na Condicao (CBM)**.

### Glossario de Dominio Validado pela Equipe de Sinalizacao
- **`AMV` = Aparelho de Mudanca de Via** (conjunto eletromecanico que realiza a mudanca de rota ferroviaria).
- **`MCH_4123` e `MCH_4124`** = Maquinas de Chave (AMVs) monitoradas nesta entrega, operando como **par conjugado** na via.
- **`PA` = Ponta de Agulha** (motor de acionamento das agulhas do AMV).
- **`JM` = Jacare Movel** (motor adicional do AMV, mecanicamente mais pesado que a PA).
- Travamento ou atuacao de embreagem podem ocorrer em **ambos os motores (`PA` e `JM`)** e sao identificados pela assinatura fisica da curva de corrente eletrica (Ampères) ao longo do tempo real (`dt`).

### Premissa Operacional e Contexto de Dominio (Hipoteses Tecnicas)
- **Prioridade na mitigacao de Falsos Negativos (FN):** Em operacao ferroviaria critica de seguranca, deixar de detectar uma degradacao ou travamento real (falso negativo) representa risco muito superior a uma inspecao adicional. Por isso, a modelagem prioriza sensibilidade (*recall*) e **nao descarta alertas ou eventos noturnos como "falso positivo" generico**, mantendo transparencia de que nao ha rotulos reais de OS neste pacote.
- **Operacao automatizada de sinalizacao:** Na operacao comercial da via, as manobras dos AMVs sao acionadas majoritariamente pela logica automatizada do sistema de sinalizacao ferroviaria conforme a definicao de rotas, sem intervencao manual a cada ciclo.
- **Dinamica fisica da curva de corrente (hipoteses de dominio):** Alem do pico inicial de partida (*inrush*), podem ocorrer **picos secundarios na finalizacao/travamento de fim de curso da manobra**. Elevacoes de corrente, duracao ou energia termica ($I^2 t$) podem refletir **acumulo de sujeira/contaminantes na via**, **perda de lubrificacao** nas placas de deslizamento, desgaste mecanico ou **testes operacionais de obstaculo na via** (ex.: verificacao programada de deteccao de obstrucao na janela noturna).

---

## 2. Arquitetura Implementada (Sprint 2) vs. Evolucao Futura (Sprint 3 / Producao)

```mermaid
flowchart LR
    A["CSVs Brutos Historiador<br/>17,53 GB / 277,1M linhas"] --> B["ETL DuckDB + Python<br/>LPAD ms, truncamento, Bad: null"]
    B --> C["Camada Parquet ZSTD<br/>50,75 MB (329x reducao)"]
    C --> D["Feature Engineering (dt real)<br/>99.555 episodios PA/JM + 49.206 pares"]
    D --> E["Camada 1 REAL (Nao Supervisionada)<br/>Isolation Forest + Z-Score MAD + Drift PSI"]
    D --> F["Camada 2 SIMULADA (Regra Fisica)<br/>Surrogate XGBoost + SHAP + Risco R$"]
    E --> G["MVP Streamlit (5 Abas)<br/>CCO / Engenharia CBM / Campo"]
    F --> G
    H["Evolucao Futura (Sprint 3)<br/>OS Reais + Clima + Forca/Isolacao + RAG"] -.-> E
    H -.-> F
```

---

## 3. Estrutura do Repositorio (`Sprint_2/`)

```text
Sprint_2/
├── README.md                          # Documentacao tecnica principal
├── pyproject.toml                     # Projeto Python/uv, dependencias, pytest e ruff
├── requirements.txt                   # Dependencias fixadas para reproducao via pip/uv
├── .gitignore                         # Higiene de dados brutos, caches e segredos
├── etl/
│   └── pipeline_etl.py                # ETL paralelo DuckDB -> Parquet + auditoria JSON
├── features/
│   └── build_features.py              # Segmentacao de episodios, features dt real, PA->JM e pareamento
├── models/
│   ├── train_anomaly_and_drift.py     # Isolation Forest, MAD, PSI/drift, Surrogate XGBoost/SHAP e graficos
│   └── artifacts/                     # Modelos serializados (.joblib)
├── app/
│   └── dashboard_cbm.py               # MVP navegavel Streamlit (5 abas interativas)
├── sql/
│   ├── DDL_Sprint_2_TRILHA_CBM_Vertex_Data.sql  # Modelo relacional 3FN atualizado (Oracle 12c+)
│   └── queries_analiticas_duckdb.sql            # Consultas analiticas executaveis sobre os Parquets
├── scripts/
│   ├── sanitize_check.py              # Auditor automatizado de conformidade, sigilo e LGPD
│   ├── build_presentation.py          # Gerador reprodutivel do diagrama e PPTX da Sprint 2
│   ├── build_video_pitch.py           # Gerador reprodutivel do video pitch 1080p e legendas SRT
│   └── package_delivery.py            # Empacotador e validador de integridade do ZIP final
├── docs/
│   ├── mapeamento_sprint1_sprint2.md  # Coerencia e evolucao Sprint 1 -> Sprint 2
│   ├── auditoria_bloco1.md            # Relatorio auditado do Bloco 1 (ETL + Sanitizacao)
│   ├── auditoria_bloco2.md            # Relatorio auditado do Bloco 2 (Features + Modelos + SQL)
│   ├── auditoria_bloco3.md            # Relatorio auditado do Bloco 3 (MVP + Docs + PPTX)
│   ├── roteiro_video_pitch.md         # Roteiro cronometrado (ate 5 min, 6 partes)
│   ├── legenda_video_pitch.srt        # Legendas sincronizadas em pt-BR do video pitch
│   ├── relatorio_video_pitch.json     # Metadados validados (resolucao, codecs, duracao) do MP4
│   ├── links.txt                      # URLs oficiais (GitHub, FIAP ON, marcador YouTube e MVP)
│   └── relatorio_sanitizacao.json     # Evidencia da varredura automatizada (0 achados)
├── apresentacao/
│   └── EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx
├── evidencias/                        # Graficos 200 DPI e diagrama de arquitetura legendados
├── data/processed/                    # Parquets analiticos enxutos, resumos JSON e amostras de curva
└── tests/                             # Testes unitarios (LPAD, truncamento, dt real, PSI, sanitizacao)
```

---

## 4. Principais Achados de Engenharia de Dados e Modelagem

| Eixo | Evidencia Quantificada (100% dos dados reais) |
|---|---|
| **Volume & Compressao** | `277.143.424` linhas validas (`17,53 GB` / `16,32 GiB`) comprimidas para `50,75 MB` em Parquet ZSTD (**~329x**). |
| **Bug Critico de Milissegundos** | `9,99%` das linhas sem zero a esquerda (ex.: `,16` = `016 ms`). Com `LPAD(ms, 3, '0')`, inversoes cronologicas caem para **`0`** e duplicatas = **`0`**. |
| **Integridade & Qualidade** | `1` linha final truncada rejeitada em `MCH_4123_JM_PA.csv` (`06/09/0`), `0` divergencias em `PA Timestamp` (descartada), **`76` registros `Bad: null`** preservados (`38`/maquina), `0` negativos. |
| **Taxa de Amostragem Variavel** | `dt` mediano varia entre `~8–9 ms`, `100 ms` e `~18–19 ms` — toda duracao e energia ($I \cdot dt$ e $I^2 \cdot dt$) usa **`dt` real** (comprovado em teste unitario). |
| **Janela Baseline Continua** | Priorizada a janela **`01/05/2026` a `04/09/2026`** devido a 51–52 gaps > 1 h e 21–22 gaps > 1 dia (max `35,49` dias) sincronizados antes de maio/2026. |
| **Episodios & Par Conjugado** | **`99.555` episodios** (`83.410` completos no baseline); `PA` parte antes de `JM` (mediana `+0,10–0,11 s`); **`49.206` manobras pareadas** entre `MCH_4123` e `MCH_4124` (`98,5%–99,2%`). |
| **Anomalias & Drift (REAL)** | Isolation Forest (`2,00%` anomalias reais/maquina no baseline) + MAD com piso fisico; energia $I^2 t$ **ESTAVEL** (`PSI <= 0,038`), duracao/patamar/defasagem em **DRIFT_MODERADO** (`PSI 0,11–0,23`). |
| **Contexto Horario (Madrugada)** | Eventos extremos (`10–13,4 s`, $I^2 t$ `27–32 A2.s`, ~4x nominal) concentram-se entre **`00h–04h`** — hipotese de manutencao programada ou **testes de obstaculo na via**, exigindo leitura contextual sem descarte cego (prioridade contra falsos negativos). |
| **Surrogate SHAP (SIMULADO)** | Split temporal `Mai–Jul` -> `Ago–04/09`: `ROC-AUC = 0,9942`, `PR-AUC = 0,9160` (fidelidade a fronteira fisica/anomalia; **NAO** e recall de OS real). Top fatores: `Duracao JM`, `Energia I2t JM`, `Patamar JM`. |

---

## 5. Tecnologias e Pre-requisitos

- **Python `3.12+`** (gerenciado preferencialmente via **`uv`**)
- **Engenharia de Dados:** `duckdb>=1.2`, `pyarrow>=18.0`, `pandas>=2.2`, `numpy>=2.0`
- **Machine Learning & XAI:** `scikit-learn>=1.5`, `xgboost>=2.1`, `shap>=0.46`
- **Visualizacao, MVP & Apresentacao:** `streamlit>=1.40`, `plotly>=5.24`, `matplotlib>=3.9`, `python-pptx>=1.0`
- **Qualidade & Testes:** `pytest>=8.3`, `ruff>=0.8`

---

## 6. Configuracao e Execucao Passo a Passo

Execute os comandos dentro da pasta `Sprint_2/`:

```powershell
# 1. Instalar dependencias em ambiente virtual isolado (.venv)
uv sync --all-groups

# 2. (Opcional — requer os 17,53 GB de CSVs brutos) Rodar o ETL completo DuckDB -> Parquet
uv run python etl/pipeline_etl.py --raw-dir "../OneDrive_1_03-12-2026/100 - Analise de dados"

# 3. Gerar tabela de features por episodio (dt real, defasagem PA->JM e pareamento 4123/4124)
uv run python features/build_features.py

# 4. Treinar anomalias/drift (real) + surrogate XGBoost/SHAP (simulado) e gerar graficos
uv run python models/train_anomaly_and_drift.py

# 5. Rodar testes unitarios, analise estatica e auditoria de sanitizacao
uv run pytest -v
uv run ruff check .
uv run python scripts/sanitize_check.py

# 6. Iniciar o MVP navegavel (Streamlit)
uv run streamlit run app/dashboard_cbm.py
```

> **Reproducao leve sem os 17,53 GB brutos:** os arquivos agregados em `data/processed/` (`diagnosticos_episodios.parquet`, `tendencia_drift_diaria.parquet`, `pareamento_4123_4124.parquet`, `shap_importancia_global.parquet`, `amostra_curvas_mvp.parquet`, `cobertura_diaria.parquet` e JSONs de auditoria) permitem executar o MVP Streamlit (`passo 6`), as consultas SQL DuckDB e todos os testes unitarios imediatamente.

---

## 7. Limitacoes Conhecidas, Etica e Uso Responsavel dos Dados

1. **Ausencia de rotulos reais de OS/falha:** Nao ha historico de Ordens de Servico no pacote de dados. Toda classificacao de severidade (`VERDE/LARANJA/VERMELHO`), o surrogate `XGBoost + SHAP` e a matriz financeira em Reais estao **explicitamente rotulados como `SIMULADO_REGRA_FISICA`** e aguardam calibracao com OS reais da operadora na Sprint 3.
2. **Escopo de sensores na Sprint 2:** Apenas corrente eletrica (`PA` e `JM`), timestamp e flag `Quality` estavam disponiveis; sensores adicionais previstos na arquitetura conceitual da Sprint 1 (forca mecanica, vibracao, isolacao eletrica e meteorologia externa) foram mantidos na camada de evolucao futura sem fabricacao de dados sinteticos.
3. **Contexto operacional e janela noturna (`00h–04h`):** Sob operacao automatizada de sinalizacao, eventos de alto esforco podem decorrer tanto de degradacao real (sujeira, perda de lubrificacao, picos na partida ou finalizacao da manobra) quanto de **testes de obstaculo na via** ou ajustes programados na madrugada. Seguindo a premissa de **priorizar a mitigacao de falsos negativos (FN)**, nenhum alerta e descartado automaticamente como "falso positivo" generico — o MVP oferece apenas visao contextual por faixa horaria ate o cruzamento com registros reais de OS e agenda de testes.
4. **Etica, LGPD e Conformidade Corporativa:**
   - O sistema atua como **apoio a decisao CBM** com aprovacao humana obrigatoria no CCO (**nao** automatiza acoes criticas de seguranca nem atribui avaliacao punitiva individual a tecnicos).
   - Zero dados pessoais, zero credenciais/chaves/senhas e zero nomes tecnicos restritos de fabricantes ou sistemas proprietarios de sinalizacao — auditado continuamente por `scripts/sanitize_check.py`.
