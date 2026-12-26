"""
Dataset loading and demonstration-data generation for PumpPulse AI.

IMPORTANT:
- Real industrial evaluation requires an external labeled run-to-failure or
  fault-seeded dataset (e.g., CWRU Bearing, NASA IMS Bearing, or site-specific
  pump SCADA/vibration recordings).
- `generate_synthetic_demo_dataset()` is STRICTLY for pipeline verification,
  CI testing, and demonstration purposes. Metrics computed on it must NEVER
  be reported as real industrial model accuracy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from .feature_engineering import BASELINE_FEATURE_ORDER, extract_time_and_frequency_features


def generate_synthetic_demo_dataset(
    n_normal: int = 240,
    n_anomaly: int = 60,
    sampling_rate_hz: float = 1000.0,
    n_samples_per_signal: int = 256,
    seed: int = 42,
) -> Tuple[pd.DataFrame, np.ndarray]:
    """
    Generate a reproducible SYNTHETIC DEMONSTRATION dataset of extracted
    vibration signal features (0 = normal, 1 = anomaly).
    """
    rng = np.random.default_rng(seed)
    t = np.arange(n_samples_per_signal) / sampling_rate_hz
    rows = []
    labels = []

    for _ in range(n_normal):
        base_freq = rng.normal(50.0, 1.5)
        sig = 0.7 * np.sin(2 * np.pi * base_freq * t) + rng.normal(0.0, 0.15, size=len(t))
        feats = extract_time_and_frequency_features(sig, sampling_rate_hz)
        rows.append({k: feats[k] for k in BASELINE_FEATURE_ORDER})
        labels.append(0)

    for i in range(n_anomaly):
        fault_kind = i % 3
        base_freq = rng.normal(50.0, 2.0)
        if fault_kind == 0:
            # Elevated harmonic + higher amplitude (imbalance-like demo waveform)
            sig = (
                2.0 * np.sin(2 * np.pi * base_freq * t)
                + 0.8 * np.sin(2 * np.pi * 2 * base_freq * t)
                + rng.normal(0.0, 0.35, size=len(t))
            )
        elif fault_kind == 1:
            # High-frequency impulsive bursts (bearing-like demo waveform)
            sig = 0.8 * np.sin(2 * np.pi * base_freq * t) + rng.normal(0.0, 0.25, size=len(t))
            spikes = rng.choice(len(t), size=8, replace=False)
            sig[spikes] += rng.normal(4.5, 0.8, size=8)
        else:
            # Elevated broadband noise + DC shift (cavitation/offset-like demo waveform)
            sig = 1.1 * np.sin(2 * np.pi * 120.0 * t) + rng.normal(1.2, 0.9, size=len(t))

        feats = extract_time_and_frequency_features(sig, sampling_rate_hz)
        rows.append({k: feats[k] for k in BASELINE_FEATURE_ORDER})
        labels.append(1)

    df = pd.DataFrame(rows, columns=BASELINE_FEATURE_ORDER)
    y = np.asarray(labels, dtype=int)
    return df, y


def load_real_feature_csv(
    csv_path: str | Path,
    label_column: str = "label",
    feature_columns: list[str] | None = None,
) -> Tuple[pd.DataFrame, np.ndarray]:
    """
    Load a real industrial feature CSV file with explicit feature columns.
    Raises FileNotFoundError / ValueError with actionable messages if missing
    or malformed.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset CSV not found at {path}. Provide a real industrial dataset "
            "or run with --demo-synthetic (strictly for demonstration)."
        )
    df = pd.read_csv(path)
    cols = feature_columns or BASELINE_FEATURE_ORDER
    missing = [c for c in cols + [label_column] if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset CSV is missing required columns: {missing}")

    X = df[cols].astype(float)
    y = df[label_column].to_numpy()
    return X, y
