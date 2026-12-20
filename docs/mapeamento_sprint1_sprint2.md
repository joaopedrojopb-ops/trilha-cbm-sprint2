# Mapeamento de Coerencia: Sprint 1 -> Sprint 2 (TRILHA CBM)

**Grupo:** Vertex Data | **Integrante:** Joao Pedro Barbosa Virgilino Campello (RM 574404) | **Turma:** 1TSCOR  
**Projeto:** TRILHA CBM (Telemetria, Risco, Inteligência, Linha, Histórico e Amarela — *Condition-Based Maintenance*)

---

## 1. Inventario de Artefatos Reaproveitados da Sprint 1

Os artefatos originais da Sprint 1 foram preservados integralmente em `../Sprint_1/` como referencia historica:

| Artefato Sprint 1 | Papel na Sprint 1 | Evolucao / Continuidade na Sprint 2 |
|---|---|---|
| `EC_Sprint_1_1TSCOR_ideacao_arquitetura_projeto_TRILHA_CBM_Vertex_Data.pptx` (15 slides) | Ideacao, recorte do problema, stakeholders (Campo, Engenharia CBM, CCO), proposta de arquitetura, UX conceitual do dashboard, governanca e etica. | Evoluido para `apresentacao/EC_Sprint_2_1TSCOR_EvidenciasConstrucao_TRILHA_CBM_Vertex_Data.pptx` com evidencias reais dos 277,1M registros, arquitetura implementada vs. evolucao futura, resultados do pipeline, MVP funcional e conformidade. |
| `DDL_Sprint_1_1TSCOR_modelo_relacional_TRILHA_CBM_Vertex_Data.sql` (10 tabelas + 1 view Oracle 12c) | Modelo relacional 3FN conceitual (`T_TRL_MAQUINA`, `T_TRL_TELEMETRIA`, `T_TRL_VARIAVEL_FISICA`, `T_TRL_DIAGNOSTICO_IA`, `T_TRL_MODO_FALHA`, `T_TRL_ORDEM_SERVICO`, etc.). | Atualizado em `sql/DDL_Sprint_2_TRILHA_CBM_Vertex_Data.sql` (Oracle + DuckDB analitico) para refletir a granularidade real de episodios PA e JM, qualidade SCADA (`Good`/`Bad: null`), `dt` real, defasagem `PA->JM`, pareamento `MCH_4123`/`MCH_4124`, score nao supervisionado, drift temporal e flag explicita de origem (`REAL_UNSUPERVISED` vs `SIMULADO_REGRA_FISICA`). |
| `DDL_Sprint_1_1TSCOR_modelo_relacional_TRILHA_CBM_Vertex_Data.dmd` | Projeto Oracle SQL Developer Data Modeler da Sprint 1. | Mantido em `Sprint_1/` como linhagem documental. |

---

## 2. Calibracao Realista Baseada na Auditoria dos Dados (17,53 GB)

Ao inspecionar os dados reais recebidos (`MCH_4123_JM_PA.csv` e `MCH_4124_JM_PA.csv`, totalizando 277.143.424 linhas validas), o projeto manteve a visao estrategica da Sprint 1 e aplicou quatro ajustes tecnicos essenciais de engenharia:

1. **Dominio corrigido pela equipe de sinalizacao:** `PA` = **Ponta de Agulha** e `JM` = **Jacare Movel** (motor adicional do AMV, mais pesado que a PA). Travamento ou atuacao de embreagem podem ocorrer em **ambos** os motores.
2. **Escopo real de sensores na Sprint 2:** O dataset disponivel contem series de **corrente eletrica (A)**, **timestamp em milissegundos** e **flag de qualidade (`Good` / `Bad: null`)** para `PA` e `JM`. Sensores adicionais previstos na visao completa da Sprint 1 (forca mecanica direta em Newtons, vibracao RMS, resistencia de isolacao, meteorologia externa e integracao RAG com manuais) foram preservados na **arquitetura de evolucao futura** e no DDL corporativo como campos opcionais (`NULL`-safe), sem fabricar leituras fisicas inexistentes.
3. **Ausencia de rotulos reais de OS/falha:** Como nao ha historico de Ordens de Servico nem rotulos de falha no pacote de dados, a camada primaria de ML na Sprint 2 e **deteccao de anomalias e drift nao supervisionada** (Isolation Forest + Z-score robusto + monitoramento de tendencia no bloco continuo `01/05/2026` a `04/09/2026`). A camada complementar de explicabilidade supervisada (`XGBoost + SHAP`) e a matriz de risco financeiro (coerentes com a Sprint 1) operam sobre **classes de risco derivadas por regra fisica/simulacao** e estao **explicitamente rotuladas** em todo codigo, relatorio, slide e tela do MVP.
4. **Conformidade e Sanitizacao Corporativa:** Nomes tecnicos restritos de fabricantes, modelos proprietarios de maquina de chave e siglas de sistemas proprietarios de sinalizacao presentes na ideacao inicial da Sprint 1 foram **substituidos por terminologia tecnica generica** ("Maquina de Chave / AMV", "sistema de sinalizacao ferroviaria", "historiador de telemetria", "manual tecnico do fabricante") em 100% dos artefatos da Sprint 2, validados por script automatizado (`scripts/sanitize_check.py`).
