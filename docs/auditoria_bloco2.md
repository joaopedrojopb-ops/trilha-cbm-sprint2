# Relatorio de Auditoria e Revisao — Bloco 2 (Features + Modelo/Avaliacao + DDL/SQL)

**Projeto:** TRILHA CBM — Grupo Vertex Data (1TSCOR | Sprint 2)  
**Data da execucao:** 2026-12-20  
**Modulos auditados:** `features/build_features.py`, `models/train_anomaly_and_drift.py`, `sql/DDL_Sprint_2_TRILHA_CBM_Vertex_Data.sql`, `sql/queries_analiticas_duckdb.sql`

---

## 1. Engenharia de Atributos com `dt` Real (`features/build_features.py`)

- **Total de episodios segmentados (`dt_s > 2,5 s`):** **99.555 episodios** (`49.971` em `MCH_4123` e `49.584` em `MCH_4124`), sendo **83.410 episodios completos na janela baseline** (`01/05/2026` a `04/09/2026`).
- **Tempo de execucao:** `7,41 s` (Parquet resultante: `10,20 MB` para `features_episodios.parquet` e `2,33 MB` para `pareamento_4123_4124.parquet`).
- **Assinatura fisica validada (mediana no baseline):**
  - `MCH_4123`: Duracao total `4,479 s` | PA duracao `4,280 s`, patamar `1,2921 A`, pico P50 `3,7627 A`, energia $I^2 t$ `8,4644 A2.s` | JM duracao `4,370 s`, patamar `1,2753 A`, pico P50 `3,5174 A`, energia $I^2 t$ `8,1897 A2.s`.
  - `MCH_4124`: Duracao total `4,482 s` | PA duracao `4,278 s`, patamar `1,2804 A`, pico P50 `3,7263 A`, energia $I^2 t$ `8,2577 A2.s` | JM duracao `4,379 s`, patamar `1,2831 A`, pico P50 `3,7282 A`, energia $I^2 t$ `8,4303 A2.s`.
- **Defasagem interna `PA -> JM` (mesma maquina):** `PA` inicia sistematicamente antes de `JM` — mediana `+0,111 s` (`P10=0,070 s`, `P90=0,210 s`) em `MCH_4123` e `+0,102 s` (`P10=0,000 s`, `P90=0,203 s`) em `MCH_4124`.
- **Pareamento de par conjugado (`MCH_4123 <-> MCH_4124`):** **49.206 manobras pareadas** (`98,47%` de `MCH_4123` e `99,24%` de `MCH_4124`; `41.277` pares no baseline), com mediana `+0,302 s` (`P10=-2,321 s`, `P90=+0,421 s`, caracterizando operacao conjugada bidirecional).

---

## 2. Modelagem, Drift e Explicabilidade (`models/train_anomaly_and_drift.py`)

### Camada 1 — Base Oficial Real (Nao Supervisionada, sem rotulos de OS/falha)
- **Isolation Forest (por equipamento no baseline `01/05–04/09/2026`):** taxa calibrada de anomalias reais em **`2,00%`** (`841` episodios em `MCH_4123` e `832` em `MCH_4124`).
- **Drift Temporal (PSI `Mai/2026` vs `Ago–04/09/2026`):**
  - Energia termica $I^2 t$ permaneceu **ESTAVEL** (`PSI` entre `0,0072` e `0,0384`, variacao `< 0,25%`), descartando degradacao catastrofica generalizada no periodo.
  - Duracao, patamar mediano e defasagem `PA -> JM` apresentaram **DRIFT_MODERADO** (`PSI` entre `0,1063` e `0,2255`), justificando monitoramento continuo em janela movel.
- **Achado operacional critico:** os eventos de maior severidade (`VERMELHO`, duracao `10,1–13,4 s`, energia $I^2 t$ `27–32 A2.s`, ~4x o nominal) concentram-se fortemente na faixa da madrugada (`00:00–04:00`), sugerindo testes de manutencao preventiva/ajuste de embreagem fora do horario comercial — achado essencial para evitar falsos positivos no CCO.

### Camada 2 — Complementar (`SIMULADO_REGRA_FISICA`)
- **Alertas simulados (baseline):** `MCH_4123` (`39.795 VERDE`, `1.885 LARANJA [4,5%]`, `210 VERMELHO [0,5%]`) | `MCH_4124` (`39.440 VERDE`, `1.868 LARANJA [4,5%]`, `208 VERMELHO [0,5%]`).
- **Surrogate XGBoost + SHAP (split temporal `Mai–Jul` -> `Ago–04/09`):** `ROC-AUC = 0,9942`, `PR-AUC = 0,9160`, `F1 = 0,7596` — **fidelidade a fronteira fisica/nao supervisionada (NAO mede acuracia contra OS reais)**.
- **Top-5 fatores SHAP globais (surrogate):** (1) `Duracao JM (s)` (`0,728`), (2) `Energia Termica I2t JM` (`0,570`), (3) `Patamar Mediano JM` (`0,494`), (4) `Delta Patamar JM-PA` (`0,474`), (5) `Energia Termica I2t PA` (`0,397`).

---

## 3. Correcoes Aplicadas Durante a Revisao do Bloco 2

1. **Calibracao do piso de escala do Z-score robusto (`MAD`):** Na primeira execucao, sinais quantizados a 10 Hz (`0,1 s`) geraram `MAD` proximo de zero, inflando alertas `LARANJA` para `28,5%` em `MCH_4124`. Aplicado piso fisico/estatistico (`max(1.4826*MAD, IQR/1.349, 0.5*std, piso_fisico)`), normalizando `LARANJA` para exatos `4,5%` e `VERMELHO` para `0,5%` em ambas as maquinas.
2. **Inspecao visual das 6 imagens de evidencia (`evidencias/01..06*.png`):** Ajustados limites do eixo `dt` (`0–260 ms`) no grafico 01, selecao de episodio real de travamento/embreagem (>10 s) no grafico 02 e espacamento de titulos nos graficos 03 e 05 para zero corte de texto.
3. **Validacao SQL, testes e conformidade:** As 3 queries de `sql/queries_analiticas_duckdb.sql` executaram com sucesso sobre os Parquets; `pytest` (`6 passed`), `ruff check` (`All checks passed!`) e `sanitize_check.py` (`Status: APROVADO | 21 arquivos | 0 achados`).

**Veredito Bloco 2:** APROVADO — pronto para avancar ao Bloco 3 (MVP + Documentacao + Apresentacao).
