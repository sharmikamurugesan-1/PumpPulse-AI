"""Anomaly scoring service wrapper delegating to ml_pipeline.inference."""

from __future__ import annotations

from typing import Any, Dict

from ml_pipeline.inference import BASELINE_FEATURE_ORDER, score_features as _score_features

FEATURE_ORDER = BASELINE_FEATURE_ORDER


def score_features(features: Dict[str, Any], quality_score: float = 1.0) -> Dict[str, Any]:
    return _score_features(features, quality_score=quality_score)
