"""Feature extraction service wrapper delegating to ml_pipeline."""

from __future__ import annotations

from typing import Dict, List

import numpy as np

from ml_pipeline.feature_engineering import extract_time_and_frequency_features


def extract_features(values: List[float], sampling_rate_hz: float) -> Dict:
    arr = np.asarray(values, dtype=float)
    return extract_time_and_frequency_features(arr, sampling_rate_hz)
