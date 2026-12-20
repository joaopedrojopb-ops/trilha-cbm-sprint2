"""Testes unitarios de engenharia de features com dt real e calculo de PSI/drift."""

from __future__ import annotations

import numpy as np
import pandas as pd

from features.build_features import compute_episode_features_from_df
from models.train_anomaly_and_drift import compute_psi


def test_real_dt_invariance_across_sampling_rates() -> None:
    """Garante que duracao e energia I*dt / I2t independem da taxa de amostragem (10 Hz vs 100 Hz)."""
    t_10hz = pd.date_range("2026-05-10 08:00:00", periods=31, freq="100ms")
    df_10hz = pd.DataFrame(
        {
            "ts": t_10hz,
            "pa_corrente_a": [1.30] * 31,
            "jm_corrente_a": [0.0] * 7 + [1.35] * 24,
        }
    )

    t_100hz = pd.date_range("2026-05-10 08:00:00", periods=301, freq="10ms")
    df_100hz = pd.DataFrame(
        {
            "ts": t_100hz,
            "pa_corrente_a": [1.30] * 301,
            "jm_corrente_a": [0.0] * 70 + [1.35] * 231,
        }
    )

    f10 = compute_episode_features_from_df(df_10hz)
    f100 = compute_episode_features_from_df(df_100hz)

    # Mesmo com 10x mais linhas, duracao e energia fisica permanecem coerentes (dentro de ~5%)
    assert abs(f10["pa"]["duracao_s"] - f100["pa"]["duracao_s"]) < 0.15
    assert abs(f10["pa"]["energia_as"] - f100["pa"]["energia_as"]) < 0.20
    assert abs(f10["pa"]["energia_i2t_a2s"] - f100["pa"]["energia_i2t_a2s"]) < 0.25
    # Defasagem PA -> JM exatamente 0.7 s nos dois regimes
    assert abs(f10["defasagem_pa_jm_inicio_s"] - 0.7) < 0.01
    assert abs(f100["defasagem_pa_jm_inicio_s"] - 0.7) < 0.01


def test_psi_detects_distribution_shift() -> None:
    rng = np.random.default_rng(42)
    base = rng.normal(loc=5.0, scale=0.4, size=2000)
    same = rng.normal(loc=5.02, scale=0.4, size=2000)
    shifted = rng.normal(loc=5.9, scale=0.5, size=2000)

    assert compute_psi(base, same) < 0.05
    assert compute_psi(base, shifted) > 0.25
