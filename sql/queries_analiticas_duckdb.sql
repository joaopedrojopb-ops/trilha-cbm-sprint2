-- =============================================================================
-- Queries Analiticas Executaveis em DuckDB sobre os Parquets da Sprint 2
-- Executar a partir da raiz de Sprint_2/ via script Python/DuckDB (ex.: scripts/run_sql_queries.py)
-- =============================================================================

-- Q1. Resumo de episodios, alertas simulados e anomalias reais na janela baseline (01/05 a 04/09/2026)
SELECT
    equipamento,
    COUNT(*) AS total_episodios_baseline,
    SUM(CASE WHEN anomalia_iforest THEN 1 ELSE 0 END) AS anomalias_iforest_reais,
    ROUND(AVG(CASE WHEN anomalia_iforest THEN 100.0 ELSE 0.0 END), 2) AS taxa_anomalia_pct,
    SUM(CASE WHEN ds_nivel_alerta_simulado = 'VERMELHO' THEN 1 ELSE 0 END) AS alertas_vermelho_sim,
    SUM(CASE WHEN ds_nivel_alerta_simulado = 'LARANJA' THEN 1 ELSE 0 END) AS alertas_laranja_sim,
    ROUND(MEDIAN(pa_energia_i2t_a2s), 3) AS pa_i2t_mediano,
    ROUND(MEDIAN(jm_energia_i2t_a2s), 3) AS jm_i2t_mediano,
    ROUND(MEDIAN(defasagem_pa_jm_inicio_s), 3) AS defasagem_pa_jm_mediana_s
FROM read_parquet('data/processed/diagnosticos_episodios.parquet')
WHERE in_baseline_window AND pa_ativo AND jm_ativo
GROUP BY equipamento
ORDER BY equipamento;

-- Q2. Top 10 episodios com maior score de anomalia real + fator fisico dominante
SELECT
    equipamento,
    episode_id,
    ts_inicio,
    score_anomalia_0_100,
    max_z_robusto_mad,
    ds_nivel_alerta_simulado,
    modo_falha_simulado,
    tx_fator_shap_top1_pt,
    pa_duracao_s,
    jm_duracao_s,
    pa_energia_i2t_a2s,
    jm_energia_i2t_a2s
FROM read_parquet('data/processed/diagnosticos_episodios.parquet')
WHERE in_baseline_window AND pa_ativo AND jm_ativo
ORDER BY score_anomalia_0_100 DESC, max_z_robusto_mad DESC
LIMIT 10;

-- Q3. Validacao do par conjugado MCH_4123 <-> MCH_4124 no baseline
SELECT
    COUNT(*) AS manobras_pareadas_baseline,
    ROUND(QUANTILE_CONT(defasagem_par_4123_4124_s, 0.1), 3) AS lag_p10_s,
    ROUND(MEDIAN(defasagem_par_4123_4124_s), 3) AS lag_p50_s,
    ROUND(QUANTILE_CONT(defasagem_par_4123_4124_s, 0.9), 3) AS lag_p90_s,
    ROUND(MEDIAN(delta_energia_i2t_par_jm), 3) AS delta_i2t_jm_mediano,
    ROUND(MEDIAN(delta_energia_i2t_par_pa), 3) AS delta_i2t_pa_mediano
FROM read_parquet('data/processed/pareamento_4123_4124.parquet')
WHERE in_baseline_window;
