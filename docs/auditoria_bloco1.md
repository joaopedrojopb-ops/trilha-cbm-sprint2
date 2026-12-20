# Relatorio de Auditoria e Revisao — Bloco 1 (Setup + ETL + Sanitizacao)

**Projeto:** TRILHA CBM — Grupo Vertex Data (1TSCOR | Sprint 2)  
**Data da execucao:** 2026-12-20  
**Pipeline auditado:** `etl/pipeline_etl.py` (DuckDB 2.0.1 + Python 3.12.16 -> Parquet ZSTD) + `scripts/sanitize_check.py`

---

## 1. Validacao da Estrutura e Reaproveitamento da Sprint 1

- `Sprint_1/`: extraido integralmente do pacote original (`EC_Sprint_1_1TSCOR_ideacao_arquitetura_projeto_TRILHA_CBM_Vertex_Data.pptx`, `DDL_Sprint_1_1TSCOR_modelo_relacional_TRILHA_CBM_Vertex_Data.sql` e `.dmd`), mantido intacto como historico.
- `Sprint_2/`: estruturado com `etl/`, `features/`, `models/`, `app/`, `sql/`, `docs/`, `scripts/`, `apresentacao/`, `evidencias/`, `data/processed/`, `tests/`, `pyproject.toml`, `requirements.txt` e `.gitignore`.
- `docs/links.txt`: criado com a URL oficial da atividade no FIAP ON (`acesso autenticado / conferencia manual pendente`) e marcadores para GitHub, YouTube e deploy do MVP.
- `docs/mapeamento_sprint1_sprint2.md`: documenta a linhagem e os ajustes realistas entre Sprint 1 e Sprint 2.

---

## 2. Resultados Quantitativos Auditados do ETL (100% dos 17,53 GB / 16,32 GiB)

| Metrica Auditada | `MCH_4123` | `MCH_4124` | Total / Status |
|---|---|---|---|
| Tamanho CSV bruto | 8.548.446.210 B (7,961 GiB) | 8.978.642.982 B (8,362 GiB) | **16,323 GiB (17,53 GB)** |
| Linhas validas lidas | 135.143.424 | 142.000.000 | **277.143.424** |
| Linhas truncadas rejeitadas (`store_rejects`) | **1** (linha 135.143.441: `06/09/0`) | **0** | **1 rejeitada** |
| Divergencias `PA Timestamp != JM Timestamp` | **0** | **0** | **0 (coluna descartada)** |
| Timestamps com milissegundos sem zero a esquerda | 9,99% (1d: 1,35M / 2d: 12,16M) | 9,99% (1d: 1,42M / 2d: 12,78M) | **Corrigido via `LPAD(ms,3,'0')`** |
| Inversoes cronologicas (`dt < 0`) apos `LPAD` | **0** (vs 202.004 so na parcela ativa sem LPAD) | **0** (vs 203.005 so na parcela ativa sem LPAD) | **0 inversoes** |
| Timestamps duplicados | **0** | **0** | **0 duplicatas** |
| Registros `Bad: null` preservados | **38** | **38** | **76 preservados** |
| Valores negativos (`< 0 A`) | **0** | **0** | **0** |
| Fechamento de conservacao (`ativas + zeros + bad_null`) | 2.232.241 + 132.911.145 + 38 = **135.143.424** | 2.230.321 + 139.769.641 + 38 = **142.000.000** | **100,000% exato** |
| Gaps temporais (> 1 min / > 1 h / > 1 dia) | 220 / 51 / 21 (max 35,487 d) | 216 / 52 / 22 (max 35,486 d) | **Sincronizados nas 2 maquinas** |
| Parquet consolidado (`telemetria_ativa.parquet`) | 25,46 MB (320,2x) | 25,39 MB (337,2x) | **50,75 MB (~329x reducao)** |

---

## 3. Correcoes Aplicadas Durante a Revisao do Bloco 1

1. **Contagem exata de linhas rejeitadas (`store_rejects`):** O teste unitario detectou que `reject_errors` do DuckDB emite 1 registro por coluna faltante na linha truncada (`5` entradas para 1 linha). Corrigido para `COUNT(DISTINCT line)`, confirmando exatamente `1` linha truncada em `MCH_4123_JM_PA.csv`.
2. **Otimizacao de arquitetura paralela no DuckDB:** A primeira versao usava 5 funcoes de janela globais (`LAG`/`LEAD OVER ()` sem `PARTITION BY`), causando execucao single-thread e spill em disco (~9 min/passagem). Refatorado para leitura 100% paralela + agregacao em buckets de minuto (~150 mil buckets), concluindo os 17,53 GB + auditoria completa + gaps + cobertura diaria em **344,94 s** com baixo consumo de RAM.
3. **Verificacao de sanitizacao (`scripts/sanitize_check.py`):** O scanner bloqueou automaticamente um literal sintetico de senha no proprio arquivo de teste unitario; apos ajuste do caso de teste, a varredura final do Bloco 1 fechou com **`Status: APROVADO | Arquivos varridos: 13 | Achados: 0`**.
4. **Qualidade de codigo e testes:** `pytest` (`4 passed em 0.74s`) e `ruff check` (`All checks passed!`) executados com exit code `0`.

**Veredito Bloco 1:** APROVADO — pronto para avancar ao Bloco 2 (Features + Modelo/Avaliacao + DDL/SQL).
