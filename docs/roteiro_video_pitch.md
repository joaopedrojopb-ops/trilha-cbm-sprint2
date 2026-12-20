# Roteiro do Video Pitch — TRILHA CBM (Sprint 2)

**Grupo:** Vertex Data | **Integrante:** Joao Pedro Barbosa Virgilino Campello (RM 574404) | **Turma:** 1TSCOR  
**Desafio:** FIAP / Motiva — ViaQuatro (Linha 4-Amarela)  
**Duracao alvo:** **4 min 45 s** (limite maximo obrigatorio: **5 min 00 s**)  
**Formato de entrega:** YouTube como **Nao Listado** (inserir URL final em `docs/links.txt`)  
**Regra de conformidade:** Zero nomes tecnicos restritos de fabricantes/modelos/sistemas proprietarios, zero credenciais/senhas e zero dados pessoais na fala ou nas telas gravadas.

---

## Estrutura em 6 Partes

### Parte 1 — Abertura, Problema CBM e Coerencia com a Sprint 1 (`0:00 – 0:40` | 40 s)
- **Tela sugerida:** Slides 1 e 2 da apresentacao (`EC_Sprint_2_...pptx`).
- **Fala:**
  > "Ola! Sou Joao Pedro Campello, do grupo Vertex Data, turma 1TSCOR, apresentando a entrega da Sprint 2 do projeto **TRILHA CBM** para o desafio Motiva / ViaQuatro na Linha 4-Amarela.
  > Na Sprint 1, desenhamos a arquitetura e o modelo relacional 3FN para evoluir a manutencao de Maquinas de Chave (AMV) do modelo baseado em calendario para a **Manutencao Baseada na Condicao (CBM)**.
  > Na Sprint 2, tiramos a arquitetura do papel sobre **17,53 gigabytes** de telemetria real — mais de **277,1 milhoes de leituras** de corrente eletrica das maquinas `MCH_4123` e `MCH_4124` — mantendo total coerencia tecnica, transparencia metodologica e conformidade corporativa."

### Parte 2 — Auditoria dos Dados Reais e Pipeline ETL DuckDB -> Parquet (`0:40 – 1:35` | 55 s)
- **Tela sugerida:** Slides 3 e 4 (`01_cobertura_temporal_taxa_amostragem.png`) + terminal rodando `etl/pipeline_etl.py` ou `docs/auditoria_bloco1.md`.
- **Fala:**
  > "Antes de modelar, auditamos 100% dos dados com um pipeline paralelo out-of-core em **DuckDB + Python**. Essa auditoria revelou quatro pontos criticos que quebrariam qualquer modelo ingenuo:
  > Primeiro, o dominio validado pela sinalizacao: **`PA` e Ponta de Agulha** e **`JM` e Jacare Movel**, um segundo motor mais pesado do AMV — travamento ou embreagem podem ocorrer nos dois.
  > Segundo, **9,99% dos timestamps** vinham sem zero a esquerda nos milissegundos — por exemplo, `,16` significando `016 ms`, e nao `160 ms`. Aplicando **`LPAD(ms, 3, '0')`**, zeramos completamente as inversoes cronologicas e confirmamos **zero duplicatas**.
  > Terceiro, descartamos de forma auditada a ultima linha truncada de `MCH_4123`, removemos a coluna `PA Timestamp` 100% redundante e preservamos os **76 registros `Bad: null`**.
  > Quarto, a taxa de amostragem varia entre ~125 Hz, 10 Hz e ~52 Hz, com grandes gaps antes de maio. Por isso, comprimimos os 17,53 GB para apenas **50,75 MB em Parquet ZSTD** — reducao de **329 vezes** — e priorizamos a janela continua de **01/05/2026 a 04/09/2026**."

### Parte 3 — Features Fisicas com `dt` Real, Curvas PA/JM e Par Conjugado (`1:35 – 2:25` | 50 s)
- **Tela sugerida:** Slides 5 e 6 (`02_assinatura_fisica_pa_jm_curvas.png` e `03_acoplamento_pa_jm_e_pareamento_4123_4124.png`).
- **Fala:**
  > "Como a taxa de amostragem varia, **nunca usamos contagem de linhas** como proxy de duracao ou energia. Na operacao automatizada de sinalizacao, segmentamos **99.555 episodios de manobra** usando `dt` real em segundos e calculamos atributos fisicos de termodinamica e cinematica para `PA` e `JM`: duracao real, picos de corrente — que podem surgir tanto na partida (*inrush*) quanto na finalizacao e travamento da manobra —, patamar mediano em torno de `1,28 A`, integral trapezoidal, **energia termica $I^2 t$**, indice de choque e tempo em sobrecorrente ou travamento, capturando hipoteses fisicas como sujeira na via, perda de lubrificacao ou testes de obstaculo.
  > Alem disso, medimos a **defasagem interna `PA -> JM`** na mesma maquina — confirmando que a PA parte ~`0,10 s` antes do JM — e pareamos **49.206 manobras** entre `MCH_4123` e `MCH_4124` (mais de 98% de pareamento), comprovando que operam como **par conjugado**."

### Parte 4 — Modelagem Honesta: Anomalias/Drift Reais + Surrogate SHAP Simulado (`2:25 – 3:20` | 55 s)
- **Tela sugerida:** Slides 7, 8 e 9 (`04_anomalias_e_drift_baseline.png`, `05_explicabilidade_shap_surrogate.png` e `06_matriz_risco_financeiro_simulada.png`).
- **Fala:**
  > "Um pilar etico e tecnico da nossa entrega e assumir com clareza a **ausencia de rotulos reais de Ordens de Servico ou falhas** neste pacote de dados — mantendo nossa premissa de seguranca ferroviaria de **priorizar a mitigacao de falsos negativos**, sem mascarar anomalias reais.
  > Por isso, construimos nossa **Camada 1 oficial 100% nao supervisionada sobre dados reais**: `Isolation Forest` por equipamento + Z-score robusto (`MAD` com piso fisico) e monitoramento de **drift diario via PSI** entre maio e setembro. O resultado mostrou energia $I^2 t$ estavel (`PSI <= 0,038`), sem degradacao generalizada, mas isolou eventos reais severos com duracao acima de **10 segundos** e energia quase **4 vezes o nominal**.
  > Na **Camada 2**, explicitamente rotulada como **`SIMULADO_REGRA_FISICA`**, mantivemos a coerencia com a Sprint 1 usando um surrogate `XGBoost + SHAP` (com split temporal estrito) e matriz de risco financeiro simulada, destacando **Duracao JM**, **Energia $I^2 t$ JM** e **Patamar JM** como principais fatores explicativos."

### Parte 5 — Demonstracao do MVP Navegavel e Descoberta Operacional (`3:20 – 4:15` | 55 s)
- **Tela sugerida:** Gravacao ao vivo do MVP Streamlit (`uv run streamlit run app/dashboard_cbm.py`) navegando rapidamente pelas 5 abas.
- **Fala:**
  > "Aqui vemos o nosso **MVP navegavel em Streamlit** rodando direto sobre os Parquets processados.
  > Logo no topo, exibimos o banner permanente de transparencia metodologica. Na aba 1, o engenheiro do CCO filtra maquina, janela baseline e regime horario, visualiza a fila de priorizacao CBM e simula a aprovacao humana da Ordem de Servico.
  > Na aba 2, inspecionamos curvas reais de corrente lado a lado — comparando uma manobra nominal de `4,4 segundos` com uma manobra anomala de mais de `10 segundos` com indicio de travamento/embreagem.
  > E na aba 4 surge um **contexto operacional valioso**: os maiores picos de anomalia concentram-se entre **00h e 04h da madrugada**, hipotese compativel com manutencao programada ou **testes de obstaculo na via**. Pela nossa premissa de **priorizar a mitigacao de falsos negativos**, nao tratamos esses eventos como 'falso positivo' generico nem os descartamos cegamente — o MVP permite alternar o contexto horario para apoiar a engenharia sem perder nenhum sinal de degradacao real, como sujeira ou falta de lubrificacao."

### Parte 6 — DDL Atualizado, Etica/LGPD, Sanitizacao e Encerramento (`4:15 – 4:45` | 30 s)
- **Tela sugerida:** Slides 10, 12, 13 e 14 (DDL atualizado, arquitetura implementada vs futura e resultado `sanitize_check.py = 0 achados`).
- **Fala:**
  > "Tambem evoluimos o **DDL relacional 3FN** da Sprint 1 para incorporar episodios PA/JM, auditoria de ETL e drift diario, validado com consultas executadas em DuckDB e testes unitarios em `pytest`.
  > Todo o repositorio, SQL, graficos e apresentacao passam pelo nosso auditor automatizado **`sanitize_check.py`** — com **zero achados** de termos tecnicos restritos, credenciais ou dados pessoais, seguindo LGPD e uso responsavel de IA como apoio humano.
  > Na Sprint 3, com o historico real de Ordens de Servico e variaveis climaticas, calibraremos o modelo supervisionado em producao. Obrigado!"

---

## Checklist Rapido Antes de Gravar
- [ ] Fechar abas pessoais/notificacoes do navegador e conferir que nenhum caminho pessoal ou dado sensivel aparece na tela.
- [ ] Conferir se o banner `SIMULADO_REGRA_FISICA` esta visivel nas telas do MVP durante a demonstracao.
- [ ] Validar duracao final abaixo de **5:00** e subir no YouTube como **Nao Listado**.
- [ ] Atualizar `docs/links.txt` com a URL final do YouTube antes do envio no FIAP ON.
