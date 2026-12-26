"""
Model loading, caching, validation, prediction logging, and explainability
for PumpPulse AI inference.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np

from .feature_engineering import BASELINE_FEATURE_ORDER

logger = logging.getLogger("pumppulse.ml.inference")

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "model_artifacts"
ISO_MODEL_PATH = ARTIFACTS_DIR / "isolation_forest.joblib"
RF_MODEL_PATH = ARTIFACTS_DIR / "random_forest.joblib"
METADATA_PATH = ARTIFACTS_DIR / "metadata.json"

# Optional genuine SHAP support — only enabled when the package is installed
try:
    import shap  # type: ignore
    _SHAP_AVAILABLE = True
except ImportError:
    shap = None
    _SHAP_AVAILABLE = False

# Default reference stats used ONLY if metadata.json lacks baseline_feature_stats
_FALLBACK_BASELINE_STATS: Dict[str, Dict[str, float]] = {
    "mean": {"mean": 0.0, "std": 0.5},
    "std": {"mean": 0.52, "std": 0.25},
    "rms": {"mean": 0.52, "std": 0.25},
    "peak": {"mean": 1.0, "std": 0.5},
    "crest_factor": {"mean": 1.95, "std": 0.6},
    "skewness": {"mean": 0.0, "std": 0.5},
    "kurtosis": {"mean": -1.2, "std": 1.0},
    "dominant_frequency_hz": {"mean": 50.0, "std": 10.0},
}


class ModelRegistry:
    """Thread-safe lazy loader and cache for trained model artifacts."""

    def __init__(self, artifacts_dir: Path = ARTIFACTS_DIR):
        self.artifacts_dir = Path(artifacts_dir)
        self._lock = threading.Lock()
        self._iso_model = None
        self._rf_model = None
        self._metadata: Optional[Dict[str, Any]] = None
        self._loaded_mtimes: Dict[str, float] = {}

    def _get_mtime(self, path: Path) -> float:
        return path.stat().st_mtime if path.exists() else -1.0

    def _reload_if_needed(self) -> None:
        iso_path = self.artifacts_dir / "isolation_forest.joblib"
        rf_path = self.artifacts_dir / "random_forest.joblib"
        meta_path = self.artifacts_dir / "metadata.json"

        with self._lock:
            meta_mtime = self._get_mtime(meta_path)
            if self._metadata is None or meta_mtime != self._loaded_mtimes.get("meta"):
                if meta_path.exists():
                    try:
                        self._metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                    except Exception as exc:
                        logger.warning("Failed to parse metadata.json: %s", exc)
                        self._metadata = {}
                else:
                    self._metadata = {}
                self._loaded_mtimes["meta"] = meta_mtime

            iso_mtime = self._get_mtime(iso_path)
            if iso_mtime != self._loaded_mtimes.get("iso"):
                if iso_path.exists():
                    try:
                        self._iso_model = joblib.load(iso_path)
                        logger.info("Loaded IsolationForest artifact from %s", iso_path)
                    except Exception as exc:
                        logger.error("Failed to load IsolationForest artifact: %s", exc)
                        self._iso_model = None
                else:
                    self._iso_model = None
                self._loaded_mtimes["iso"] = iso_mtime

            rf_mtime = self._get_mtime(rf_path)
            if rf_mtime != self._loaded_mtimes.get("rf"):
                if rf_path.exists():
                    try:
                        self._rf_model = joblib.load(rf_path)
                        logger.info("Loaded RandomForest artifact from %s", rf_path)
                    except Exception as exc:
                        logger.error("Failed to load RandomForest artifact: %s", exc)
                        self._rf_model = None
                else:
                    self._rf_model = None
                self._loaded_mtimes["rf"] = rf_mtime

    def get_metadata(self) -> Dict[str, Any]:
        self._reload_if_needed()
        return dict(self._metadata or {})

    def get_isolation_forest(self):
        self._reload_if_needed()
        return self._iso_model

    def get_random_forest(self):
        self._reload_if_needed()
        return self._rf_model

    def feature_order(self) -> List[str]:
        meta = self.get_metadata()
        order = meta.get("feature_order")
        if isinstance(order, list) and len(order) > 0:
            return order
        return list(BASELINE_FEATURE_ORDER)

    def get_model_info(self) -> Dict[str, Any]:
        self._reload_if_needed()
        meta = self._metadata or {}
        iso_present = self._iso_model is not None
        rf_present = self._rf_model is not None

        # Never silently advertise synthetic accuracy as real performance
        is_synthetic = meta.get(
            "is_synthetic_demo_data",
            "accuracy_on_synthetic_evaluation" in meta,
        )

        return {
            "service": "PumpPulse AI",
            "baseline_model": meta.get("model_name", "IsolationForest"),
            "model_version": meta.get("model_version", "unknown"),
            "trained_artifact_present": iso_present,
            "classifier_artifact_present": rf_present,
            "feature_order": self.feature_order(),
            "is_synthetic_demo_data": bool(is_synthetic),
            "data_source": meta.get("data_source", "unspecified_legacy_artifact"),
            "shap_installed": _SHAP_AVAILABLE,
            "scope": "Unsupervised anomaly scoring (IsolationForest) on extracted signal features.",
            "limitations": [
                "Model artifact bundled with the repository was trained on a small dataset; retrain on site-specific labeled industrial data before production use.",
                "IsolationForest decision scores are not calibrated fault probabilities.",
                "Remaining Useful Life (RUL) forecasting is not enabled until run-to-failure datasets with labeled failure timestamps are supplied.",
            ],
            "rul_forecasting": meta.get(
                "rul_forecasting_status",
                {
                    "implemented": False,
                    "reason": "Requires labeled run-to-failure time-series datasets for valid evaluation.",
                },
            ),
        }


registry = ModelRegistry()


def explain_features(
    features: Dict[str, Any],
    model=None,
    row: Optional[np.ndarray] = None,
    feature_order: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Generate feature attribution explanations.

    Uses genuine SHAP TreeExplainer only when `shap` is installed and a
    compatible tree estimator is available; otherwise returns a clearly labeled
    custom z-score baseline-deviation explanation (NEVER labeled as SHAP).
    """
    order = feature_order or registry.feature_order()

    if _SHAP_AVAILABLE and model is not None and row is not None:
        try:
            estimator = model.named_steps.get("model") if hasattr(model, "named_steps") else model
            transformed = (
                model[:-1].transform(row) if hasattr(model, "named_steps") and len(model.steps) > 1 else row
            )
            explainer = shap.TreeExplainer(estimator)
            shap_vals = explainer.shap_values(transformed)
            if isinstance(shap_vals, list):
                vals = shap_vals[1][0] if len(shap_vals) > 1 else shap_vals[0][0]
            else:
                vals = shap_vals[0]
            return {
                "method": "shap_tree_explainer",
                "is_genuine_shap": True,
                "attributions": {
                    k: round(float(vals[i]), 6) for i, k in enumerate(order)
                },
                "note": "Exact TreeSHAP attributions on model input features.",
            }
        except Exception as exc:
            logger.debug("Falling back from SHAP to baseline deviation: %s", exc)

    meta = registry.get_metadata()
    stats = meta.get("baseline_feature_stats") or _FALLBACK_BASELINE_STATS
    attributions: Dict[str, float] = {}
    for k in order:
        if k not in features or not isinstance(features[k], (int, float)):
            continue
        ref = stats.get(k, {"mean": 0.0, "std": 1.0})
        ref_mean = float(ref.get("mean", 0.0))
        ref_std = float(ref.get("std", 1.0)) or 1.0
        z_dev = abs(float(features[k]) - ref_mean) / ref_std
        attributions[k] = round(min(z_dev, 100.0), 4)

    return {
        "method": "baseline_zscore_deviation",
        "is_genuine_shap": False,
        "attributions": attributions,
        "note": (
            "Heuristic explanation measuring absolute deviation from reference "
            "healthy feature statistics (not SHAP). Install `shap` and supply a "
            "compatible tree model for genuine TreeSHAP values."
        ),
    }


def score_features(
    features: Dict[str, Any],
    quality_score: float = 1.0,
) -> Dict[str, Any]:
    """Run cached IsolationForest anomaly scoring with validation and logging."""
    model = registry.get_isolation_forest()
    meta = registry.get_metadata()
    order = registry.feature_order()

    if model is None:
        return {
            "available": False,
            "status": "not_trained",
            "label": "unknown",
            "decision_score": None,
            "anomaly_score": None,
            "confidence_score": None,
            "uncertainty_indicator": "HIGH",
            "model_name": "IsolationForest",
            "model_version": meta.get("model_version", "none"),
            "fault_classification": {
                "available": False,
                "reason": "No trained artifact present.",
            },
            "note": "Train a baseline model using `python -m ml_pipeline.train`.",
        }

    try:
        row = np.array([[float(features[k]) for k in order]], dtype=float)
    except (KeyError, TypeError, ValueError) as exc:
        logger.warning("Feature vector mismatch during scoring: %s", exc)
        return {
            "available": False,
            "status": "feature_mismatch",
            "label": "unknown",
            "error": str(exc),
        }

    if not np.isfinite(row).all():
        return {
            "available": False,
            "status": "non_finite_features",
            "label": "unknown",
            "error": "Extracted features contain non-finite values.",
        }

    pred = int(model.predict(row)[0])
    decision_score = float(model.decision_function(row)[0])
    label = "anomaly" if pred == -1 else "normal"

    # Normalized anomaly score (higher => more anomalous) for downstream display.
    # Explicitly documented as NOT a calibrated probability.
    anomaly_score = round(float(np.clip(0.5 - decision_score, 0.0, 1.0)), 4)

    # Heuristic confidence reflects distance from decision boundary * sensor quality
    boundary_strength = float(np.clip(abs(decision_score) / 0.25, 0.1, 1.0))
    confidence_score = round(float(np.clip(boundary_strength * quality_score, 0.0, 1.0)), 4)
    if quality_score < 0.5 or confidence_score < 0.4:
        uncertainty = "HIGH"
    elif quality_score < 0.8 or confidence_score < 0.7:
        uncertainty = "MODERATE"
    else:
        uncertainty = "LOW"

    # Optional supervised classification ONLY if artifact was trained on real
    # multi-class data with verified metadata.
    fault_clf: Dict[str, Any] = {
        "available": False,
        "reason": "Supervised fault classification requires a verified labeled industrial training dataset.",
    }
    rf_model = registry.get_random_forest()
    if rf_model is not None and not meta.get("is_synthetic_demo_data", "accuracy_on_synthetic_evaluation" in meta):
        try:
            rf_pred = rf_model.predict(row)[0]
            rf_probs = rf_model.predict_proba(row)[0]
            fault_clf = {
                "available": True,
                "predicted_class": str(rf_pred),
                "max_probability": round(float(np.max(rf_probs)), 4),
                "model_type": "RandomForestClassifier",
            }
        except Exception as exc:
            logger.warning("Fault classifier inference skipped: %s", exc)

    explanation = explain_features(features, model=model, row=row, feature_order=order)

    logger.info(
        "prediction_logged model=IsolationForest version=%s label=%s decision_score=%.4f confidence=%.4f uncertainty=%s",
        meta.get("model_version", "unknown"),
        label,
        decision_score,
        confidence_score,
        uncertainty,
    )

    return {
        "available": True,
        "status": "ok",
        "label": label,
        "decision_score": round(decision_score, 6),
        "anomaly_score": anomaly_score,
        "confidence_score": confidence_score,
        "uncertainty_indicator": uncertainty,
        "model_name": meta.get("model_name", "IsolationForest"),
        "model_version": meta.get("model_version", "unknown"),
        "is_synthetic_demo_data": bool(
            meta.get("is_synthetic_demo_data", "accuracy_on_synthetic_evaluation" in meta)
        ),
        "fault_classification": fault_clf,
        "explanation": explanation,
        "note": (
            "decision_score and anomaly_score are unsupervised IsolationForest "
            "outputs, not calibrated fault probabilities. confidence_score is a "
            "heuristic combining boundary margin and signal quality."
        ),
    }
