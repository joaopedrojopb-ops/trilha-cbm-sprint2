-- =============================================================================
-- DDL Sprint 2 — Projeto TRILHA CBM (Grupo Vertex Data | Turma 1TSCOR)
-- Evolucao coerente do modelo relacional 3FN da Sprint 1 (Oracle 12c+)
--
-- Atualizacoes da Sprint 2 (baseadas na auditoria real de 277,1M linhas):
-- 1. Terminologia corporativa sanitizada (sem marcas/modelos proprietarios).
-- 2. Dominio corrigido pela equipe de sinalizacao:
--    PA = Ponta de Agulha | JM = Jacare Movel.
-- 3. Granularidade por episodio de manobra com dt real em segundos (nunca
--    contagem de linhas), flags de qualidade SCADA ('Good' / 'Bad: null'),
--    defasagem interna PA->JM e pareamento de par conjugado (MCH_4123/4124).
-- 4. Separacao explicita entre diagnostico real nao supervisionado e camada
--    simulada por regra fisica (ausencia de rotulos reais de OS/falha).
-- 5. Novas tabelas de rastreabilidade: T_TRL_AUDITORIA_ETL e T_TRL_DRIFT_DIARIO.
-- =============================================================================

CREATE TABLE T_TRL_MAQUINA (
    id_maquina          NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    cd_tag_equipamento  VARCHAR2(20) NOT NULL,
    tp_maquina          VARCHAR2(20) NOT NULL,
    cd_par_conjugado    VARCHAR2(20),
    ds_estacao_proxima  VARCHAR2(50) NOT NULL,
    ds_localizacao      VARCHAR2(100) NOT NULL,
    dt_instalacao       DATE NOT NULL,
    st_operacional      NUMBER(1) DEFAULT 1 NOT NULL,
    vl_limite_forca_N   NUMBER(8,2),
    vl_limite_isol_MOhm NUMBER(8,2),
    CONSTRAINT PK_TRL_MAQUINA PRIMARY KEY (id_maquina),
    CONSTRAINT UK_TRL_MAQUINA_TAG UNIQUE (cd_tag_equipamento),
    CONSTRAINT CK_TRL_MAQ_STATUS CHECK (st_operacional IN (0, 1)),
    CONSTRAINT CK_TRL_MAQ_TIPO CHECK (tp_maquina IN ('AMV_PA_JM', 'AGULHA', 'JACARE'))
);

COMMENT ON TABLE T_TRL_MAQUINA IS
    'Cadastro dos Aparelhos de Mudanca de Via (AMV) monitorados na Linha 4-Amarela (motores PA e JM).';

CREATE TABLE T_TRL_METEOROLOGIA (
    id_clima         NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    dt_hr_medicao    TIMESTAMP NOT NULL,
    vl_temperatura_c NUMBER(4,1) NOT NULL,
    vl_humidade_pct  NUMBER(4,1) NOT NULL,
    st_chuva         NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT PK_TRL_CLIMA PRIMARY KEY (id_clima),
    CONSTRAINT UK_TRL_CLIMA_DATA UNIQUE (dt_hr_medicao),
    CONSTRAINT CK_TRL_CLIMA_CHUVA CHECK (st_chuva IN (0, 1))
);

COMMENT ON TABLE T_TRL_METEOROLOGIA IS
    'Evolucao futura (Gemeo Digital Climatico): contexto termico e pluvial para reducao de falsos positivos.';

CREATE TABLE T_TRL_AUDITORIA_ETL (
    id_execucao_etl       NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    dt_hr_execucao        TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    cd_tag_equipamento    VARCHAR2(20) NOT NULL,
    nm_arquivo_origem     VARCHAR2(120) NOT NULL,
    qt_linhas_validas     NUMBER(12) NOT NULL,
    qt_linhas_rejeitadas  NUMBER(8) DEFAULT 0 NOT NULL,
    qt_inversoes_pos_lpad NUMBER(8) DEFAULT 0 NOT NULL,
    qt_duplicatas_ts      NUMBER(8) DEFAULT 0 NOT NULL,
    qt_registros_bad_null NUMBER(8) DEFAULT 0 NOT NULL,
    vl_compressao_parquet NUMBER(8,2),
    ds_status_validacao   VARCHAR2(20) NOT NULL,
    CONSTRAINT PK_TRL_AUDITORIA_ETL PRIMARY KEY (id_execucao_etl),
    CONSTRAINT CK_TRL_ETL_STATUS CHECK (ds_status_validacao IN ('APROVADO', 'ALERTA', 'REPROVADO'))
);

COMMENT ON TABLE T_TRL_AUDITORIA_ETL IS
    'Linhagem e auditoria de qualidade de cada carga do pipeline DuckDB -> Parquet (LPAD ms, truncamento e Bad: null).';

CREATE TABLE T_TRL_TELEMETRIA_EPISODIO (
    id_telemetria          NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    cd_episodio            VARCHAR2(30) NOT NULL,
    id_maquina             NUMBER NOT NULL,
    id_clima               NUMBER,
    dt_hr_inicio           TIMESTAMP(3) NOT NULL,
    dt_hr_fim              TIMESTAMP(3) NOT NULL,
    st_janela_baseline     NUMBER(1) DEFAULT 0 NOT NULL,
    qt_amostras_episodio   NUMBER(8) NOT NULL,
    vl_dt_mediano_ms       NUMBER(8,2) NOT NULL,
    vl_duracao_total_s     NUMBER(8,4) NOT NULL,
    -- Canal PA (Ponta de Agulha)
    st_pa_ativo            NUMBER(1) DEFAULT 1 NOT NULL,
    vl_pa_duracao_s        NUMBER(8,4) NOT NULL,
    vl_pa_corrente_pico_a  NUMBER(6,4) NOT NULL,
    vl_pa_corrente_med_a   NUMBER(6,4) NOT NULL,
    -- Canal JM (Jacare Movel)
    st_jm_ativo            NUMBER(1) DEFAULT 1 NOT NULL,
    vl_jm_duracao_s        NUMBER(8,4) NOT NULL,
    vl_jm_corrente_pico_a  NUMBER(6,4) NOT NULL,
    vl_jm_corrente_med_a   NUMBER(6,4) NOT NULL,
    -- Qualidade SCADA e sensores de evolucao futura (opcionais)
    ds_qualidade_scada     VARCHAR2(20) DEFAULT 'Good' NOT NULL,
    st_bad_null_proximo    NUMBER(1) DEFAULT 0 NOT NULL,
    vl_forca_manobra_n     NUMBER(8,2),
    vl_resist_isolam_mohm  NUMBER(8,2),
    vl_vibracao_rms        NUMBER(6,2),
    CONSTRAINT PK_TRL_TELEMETRIA PRIMARY KEY (id_telemetria),
    CONSTRAINT UK_TRL_EPISODIO UNIQUE (cd_episodio),
    CONSTRAINT FK_TRL_TEL_MAQ FOREIGN KEY (id_maquina) REFERENCES T_TRL_MAQUINA (id_maquina),
    CONSTRAINT FK_TRL_TEL_CLI FOREIGN KEY (id_clima) REFERENCES T_TRL_METEOROLOGIA (id_clima),
    CONSTRAINT CK_TRL_TEL_BASE CHECK (st_janela_baseline IN (0, 1)),
    CONSTRAINT CK_TRL_TEL_PA_AT CHECK (st_pa_ativo IN (0, 1)),
    CONSTRAINT CK_TRL_TEL_JM_AT CHECK (st_jm_ativo IN (0, 1)),
    CONSTRAINT CK_TRL_TEL_BAD CHECK (st_bad_null_proximo IN (0, 1)),
    CONSTRAINT CK_TRL_TEL_QUAL CHECK (ds_qualidade_scada IN ('Good', 'Bad: null', 'Parcial'))
);

CREATE INDEX IDX_TRL_TEL_MAQ_DATA ON T_TRL_TELEMETRIA_EPISODIO (id_maquina, dt_hr_inicio ASC);

COMMENT ON TABLE T_TRL_TELEMETRIA_EPISODIO IS
    'Episodios reais de manobra segmentados por dt real (PA = Ponta de Agulha; JM = Jacare Movel).';

CREATE TABLE T_TRL_VARIAVEL_FISICA (
    id_variavel              NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    id_telemetria            NUMBER NOT NULL,
    vl_pa_energia_as         NUMBER(10,4) NOT NULL,
    vl_pa_energia_i2t_a2s    NUMBER(10,4) NOT NULL,
    vl_pa_indice_choque      NUMBER(8,4) NOT NULL,
    vl_pa_tempo_sobrecorr_s  NUMBER(8,4) NOT NULL,
    vl_pa_tempo_travamento_s NUMBER(8,4) NOT NULL,
    vl_jm_energia_as         NUMBER(10,4) NOT NULL,
    vl_jm_energia_i2t_a2s    NUMBER(10,4) NOT NULL,
    vl_jm_indice_choque      NUMBER(8,4) NOT NULL,
    vl_jm_tempo_sobrecorr_s  NUMBER(8,4) NOT NULL,
    vl_jm_tempo_travamento_s NUMBER(8,4) NOT NULL,
    vl_defasagem_pa_jm_s     NUMBER(8,4),
    vl_delta_patamar_jm_pa_a NUMBER(8,4),
    vl_razao_energia_jm_pa   NUMBER(8,4),
    st_pareado_conjugado     NUMBER(1) DEFAULT 0 NOT NULL,
    cd_episodio_par          VARCHAR2(30),
    vl_defasagem_par_s       NUMBER(8,4),
    vl_delta_i2t_par_jm      NUMBER(10,4),
    CONSTRAINT PK_TRL_VAR_FISICA PRIMARY KEY (id_variavel),
    CONSTRAINT UK_TRL_VAR_TEL UNIQUE (id_telemetria),
    CONSTRAINT FK_TRL_VAR_TEL FOREIGN KEY (id_telemetria) REFERENCES T_TRL_TELEMETRIA_EPISODIO (id_telemetria) ON DELETE CASCADE,
    CONSTRAINT CK_TRL_VAR_PAR CHECK (st_pareado_conjugado IN (0, 1))
);

COMMENT ON TABLE T_TRL_VARIAVEL_FISICA IS
    'Atributos fisicos por episodio calculados com dt real: integral trapezoidal I*dt, dissipacao termica I2t, choque, sobrecorrente, defasagem PA->JM e pareamento MCH_4123/4124.';

CREATE TABLE T_TRL_MODO_FALHA (
    id_modo_falha      NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    nm_falha           VARCHAR2(50) NOT NULL,
    ds_criticidade     VARCHAR2(20) NOT NULL,
    vl_custo_simulado  NUMBER(10,2) NOT NULL,
    ds_acao_mitigadora VARCHAR2(255) NOT NULL,
    CONSTRAINT PK_TRL_MODO_FALHA PRIMARY KEY (id_modo_falha),
    CONSTRAINT UK_TRL_NOME_FALHA UNIQUE (nm_falha),
    CONSTRAINT CK_TRL_CRIT CHECK (ds_criticidade IN ('BAIXA', 'MEDIA', 'ALTA', 'CRITICA'))
);

COMMENT ON TABLE T_TRL_MODO_FALHA IS
    'Catalogo de hipoteses fisicas de degradacao do AMV (custos simulados pendentes de calibracao com a operadora).';

CREATE TABLE T_TRL_DIAGNOSTICO_IA (
    id_diagnostico         NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    id_telemetria          NUMBER NOT NULL,
    id_modo_falha          NUMBER NOT NULL,
    dt_hr_inferencia       TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    tp_origem_diagnostico  VARCHAR2(30) NOT NULL,
    vl_score_anomalia_0100 NUMBER(5,2) NOT NULL,
    st_anomalia_iforest    NUMBER(1) DEFAULT 0 NOT NULL,
    vl_max_z_robusto_mad   NUMBER(8,3) NOT NULL,
    vl_prob_simulada_pct   NUMBER(5,2) NOT NULL,
    ds_nivel_alerta        VARCHAR2(15) NOT NULL,
    tx_fator_shap_top1     VARCHAR2(60) NOT NULL,
    vl_risco_simulado_brl  NUMBER(10,2) NOT NULL,
    CONSTRAINT PK_TRL_DIAGNOSTICO PRIMARY KEY (id_diagnostico),
    CONSTRAINT FK_TRL_DIAG_TEL FOREIGN KEY (id_telemetria) REFERENCES T_TRL_TELEMETRIA_EPISODIO (id_telemetria) ON DELETE CASCADE,
    CONSTRAINT FK_TRL_DIAG_FALHA FOREIGN KEY (id_modo_falha) REFERENCES T_TRL_MODO_FALHA (id_modo_falha),
    CONSTRAINT CK_TRL_DIAG_ORIG CHECK (tp_origem_diagnostico IN ('NAO_SUPERVISIONADO_REAL', 'SIMULADO_REGRA_FISICA')),
    CONSTRAINT CK_TRL_DIAG_NIVEL CHECK (ds_nivel_alerta IN ('VERDE', 'LARANJA', 'VERMELHO')),
    CONSTRAINT CK_TRL_DIAG_ANOM CHECK (st_anomalia_iforest IN (0, 1)),
    CONSTRAINT CK_TRL_DIAG_SCORE CHECK (vl_score_anomalia_0100 BETWEEN 0 AND 100),
    CONSTRAINT CK_TRL_DIAG_PROBA CHECK (vl_prob_simulada_pct BETWEEN 0 AND 100)
);

CREATE INDEX IDX_TRL_DIAG_RISCO ON T_TRL_DIAGNOSTICO_IA (vl_risco_simulado_brl DESC);

COMMENT ON TABLE T_TRL_DIAGNOSTICO_IA IS
    'Saida consolidada do motor de anomalias (real nao supervisionado) + camada surrogate explicavel (SHAP) e risco simulado.';

CREATE TABLE T_TRL_DRIFT_DIARIO (
    id_drift                NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    id_maquina              NUMBER NOT NULL,
    dt_referencia           DATE NOT NULL,
    st_janela_baseline      NUMBER(1) DEFAULT 1 NOT NULL,
    qt_episodios            NUMBER(8) NOT NULL,
    vl_pa_i2t_mediano       NUMBER(10,4) NOT NULL,
    vl_jm_i2t_mediano       NUMBER(10,4) NOT NULL,
    vl_defasagem_pa_jm_med  NUMBER(8,4),
    vl_taxa_anomalia_pct    NUMBER(5,2) NOT NULL,
    vl_psi_referencia       NUMBER(8,4),
    ds_status_drift         VARCHAR2(20),
    CONSTRAINT PK_TRL_DRIFT_DIARIO PRIMARY KEY (id_drift),
    CONSTRAINT UK_TRL_DRIFT_MAQ_DT UNIQUE (id_maquina, dt_referencia),
    CONSTRAINT FK_TRL_DRIFT_MAQ FOREIGN KEY (id_maquina) REFERENCES T_TRL_MAQUINA (id_maquina),
    CONSTRAINT CK_TRL_DRIFT_BASE CHECK (st_janela_baseline IN (0, 1)),
    CONSTRAINT CK_TRL_DRIFT_ST CHECK (ds_status_drift IN ('ESTAVEL', 'DRIFT_MODERADO', 'DRIFT_ALTO'))
);

CREATE TABLE T_TRL_USUARIO (
    id_usuario         NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    nm_usuario         VARCHAR2(100) NOT NULL,
    ds_email_corp_hash VARCHAR2(128) NOT NULL,
    ds_senha_hash      VARCHAR2(255) NOT NULL,
    ds_perfil          VARCHAR2(30) NOT NULL,
    st_ativo           NUMBER(1) DEFAULT 1 NOT NULL,
    CONSTRAINT PK_TRL_USUARIO PRIMARY KEY (id_usuario),
    CONSTRAINT UK_TRL_USUARIO_EMAIL UNIQUE (ds_email_corp_hash),
    CONSTRAINT CK_TRL_USUARIO_ATIVO CHECK (st_ativo IN (0, 1)),
    CONSTRAINT CK_TRL_USUARIO_PERFIL CHECK (ds_perfil IN ('ENGENHEIRO_CBM', 'TECNICO_CAMPO', 'OPERADOR_CCO', 'ADMINISTRADOR'))
);

CREATE TABLE T_TRL_TECNICO (
    id_tecnico       NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    id_usuario       NUMBER NOT NULL,
    nm_tecnico       VARCHAR2(100) NOT NULL,
    nr_matricula     VARCHAR2(20) NOT NULL,
    ds_especialidade VARCHAR2(50) NOT NULL,
    CONSTRAINT PK_TRL_TECNICO PRIMARY KEY (id_tecnico),
    CONSTRAINT UK_TRL_MATRICULA UNIQUE (nr_matricula),
    CONSTRAINT UK_TRL_TEC_USUARIO UNIQUE (id_usuario),
    CONSTRAINT FK_TRL_TEC_USUARIO FOREIGN KEY (id_usuario) REFERENCES T_TRL_USUARIO (id_usuario)
);

CREATE TABLE T_TRL_ORDEM_SERVICO (
    id_ordem             NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    id_diagnostico       NUMBER NOT NULL,
    id_maquina           NUMBER NOT NULL,
    id_tecnico           NUMBER,
    id_usuario_aprovador NUMBER,
    ds_protocolo_cbm     VARCHAR2(12) NOT NULL,
    dt_agendamento       DATE NOT NULL,
    st_ordem             VARCHAR2(25) DEFAULT 'AGUARDANDO_APROVACAO' NOT NULL,
    tx_observacao        VARCHAR2(255),
    CONSTRAINT PK_TRL_ORDEM PRIMARY KEY (id_ordem),
    CONSTRAINT FK_TRL_OS_DIAG FOREIGN KEY (id_diagnostico) REFERENCES T_TRL_DIAGNOSTICO_IA (id_diagnostico),
    CONSTRAINT FK_TRL_OS_MAQ FOREIGN KEY (id_maquina) REFERENCES T_TRL_MAQUINA (id_maquina),
    CONSTRAINT FK_TRL_OS_TEC FOREIGN KEY (id_tecnico) REFERENCES T_TRL_TECNICO (id_tecnico),
    CONSTRAINT FK_TRL_OS_APROVADOR FOREIGN KEY (id_usuario_aprovador) REFERENCES T_TRL_USUARIO (id_usuario),
    CONSTRAINT CK_TRL_OS_PROT CHECK (ds_protocolo_cbm IN ('N1', 'N2', 'N3', 'EMERGENCIA')),
    CONSTRAINT CK_TRL_OS_STATUS CHECK (st_ordem IN ('AGUARDANDO_APROVACAO', 'ABERTA', 'EM_ANDAMENTO', 'CONCLUIDA', 'CANCELADA'))
);

CREATE INDEX IDX_TRL_OS_STATUS ON T_TRL_ORDEM_SERVICO (st_ordem ASC, dt_agendamento ASC);

CREATE TABLE T_TRL_GENAI_INTERACAO (
    id_interacao       NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 1 NOCACHE) NOT NULL,
    id_diagnostico     NUMBER NOT NULL,
    tx_prompt_contexto CLOB NOT NULL,
    tx_resposta_llm    CLOB NOT NULL,
    dt_hr_geracao      TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT PK_TRL_GENAI PRIMARY KEY (id_interacao),
    CONSTRAINT FK_TRL_GENAI_DIAG FOREIGN KEY (id_diagnostico) REFERENCES T_TRL_DIAGNOSTICO_IA (id_diagnostico) ON DELETE CASCADE
);

COMMENT ON TABLE T_TRL_GENAI_INTERACAO IS
    'Evolucao futura (Co-Piloto RAG): historico de consultas aos manuais tecnicos do fabricante com supervisao humana.';

CREATE OR REPLACE VIEW VW_TRL_DASHBOARD_EXECUTIVO AS
SELECT
    m.cd_tag_equipamento        AS MAQUINA,
    t.cd_episodio               AS EPISODIO,
    t.dt_hr_inicio              AS DATA_HORA_MANOBRA,
    f.nm_falha                  AS HIPOTESE_MODO_FALHA,
    d.tp_origem_diagnostico     AS ORIGEM_DIAGNOSTICO,
    d.vl_score_anomalia_0100    AS SCORE_ANOMALIA_REAL,
    d.ds_nivel_alerta           AS NIVEL_ALERTA_SIMULADO,
    d.tx_fator_shap_top1        AS EVIDENCIA_FISICA_SHAP,
    d.vl_risco_simulado_brl     AS RISCO_FINANCEIRO_SIMULADO_RS,
    v.vl_pa_energia_i2t_a2s     AS ENERGIA_I2T_PA,
    v.vl_jm_energia_i2t_a2s     AS ENERGIA_I2T_JM,
    v.vl_defasagem_pa_jm_s      AS DEFASAGEM_PA_JM_S,
    os.ds_protocolo_cbm         AS PROTOCOLO_SUGERIDO,
    os.st_ordem                 AS STATUS_OS
FROM T_TRL_DIAGNOSTICO_IA d
JOIN T_TRL_TELEMETRIA_EPISODIO t ON d.id_telemetria = t.id_telemetria
JOIN T_TRL_VARIAVEL_FISICA v ON t.id_telemetria = v.id_telemetria
JOIN T_TRL_MAQUINA m ON t.id_maquina = m.id_maquina
JOIN T_TRL_MODO_FALHA f ON d.id_modo_falha = f.id_modo_falha
LEFT JOIN T_TRL_ORDEM_SERVICO os ON d.id_diagnostico = os.id_diagnostico
WHERE d.ds_nivel_alerta IN ('LARANJA', 'VERMELHO')
ORDER BY d.vl_score_anomalia_0100 DESC, d.vl_risco_simulado_brl DESC;
