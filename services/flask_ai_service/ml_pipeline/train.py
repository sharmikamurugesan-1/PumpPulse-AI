"""
Reproducible training pipeline for PumpPulse AI.

Usage (real industrial dataset):
    python -m ml_pipeline.train --csv path/to/industrial_features.csv --version industrial-1.0

Usage (demonstration/CI only — NEVER claimed as industrial accuracy):
    python -m ml_pipeline.train --demo-synthetic --version demo-0.2
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .dataset import generate_synthetic_demo_dataset, load_real_feature_csv
from .evaluate import evaluate_binary_predictions, evaluate_multiclass_predictions
from .feature_engineering import BASELINE_FEATURE_ORDER

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "model_artifacts"


def train_models(
    X_df,
    y: np.ndarray,
    version: str,
    data_source: str,
    is_synthetic: bool,
    output_dir: Path = ARTIFACTS_DIR,
    random_state: int = 42,
    train_classifier: bool = True,
) -> Dict[str, Any]:
    """
    Train and persist reproducible anomaly detection (and optional fault
    classification) artifacts with leakage-free train/test split and scaling
    fit strictly on the training split.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    X = X_df[BASELINE_FEATURE_ORDER].to_numpy(dtype=float)

    unique_classes = np.unique(y)
    stratify = y if len(unique_classes) > 1 and np.min(np.bincount(y.astype(int))) >= 2 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=random_state, stratify=stratify
    )

    # Fit IsolationForest strictly on normal training samples (or all if unlabeled)
    normal_mask = y_train == 0
    X_if_train = X_train[normal_mask] if np.sum(normal_mask) >= 16 else X_train
    iso_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", IsolationForest(
            n_estimators=200,
            contamination=0.05,
            random_state=random_state,
        )),
    ])
    iso_pipeline.fit(X_if_train)

    if_raw_pred = iso_pipeline.predict(X_test)
    if_bin_pred = (if_raw_pred == -1).astype(int)
    if_anomaly_score = -iso_pipeline.decision_function(X_test)
    iso_metrics = evaluate_binary_predictions(y_test, if_bin_pred, if_anomaly_score)

    # Save healthy training baseline stats for transparent deviation explanations
    baseline_stats = {}
    for idx, name in enumerate(BASELINE_FEATURE_ORDER):
        col = X_if_train[:, idx]
        baseline_stats[name] = {
            "mean": round(float(np.mean(col)), 6),
            "std": round(float(np.std(col)) or 1.0, 6),
        }

    iso_path = output_dir / "isolation_forest.joblib"
    joblib.dump(iso_pipeline, iso_path)

    clf_metrics = None
    clf_present = False
    if train_classifier and len(unique_classes) >= 2:
        # Handle class imbalance via balanced class weights
        rf_pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("model", RandomForestClassifier(
                n_estimators=200,
                class_weight="balanced",
                random_state=random_state,
            )),
        ])
        rf_pipeline.fit(X_train, y_train)
        rf_pred = rf_pipeline.predict(X_test)
        if len(unique_classes) == 2:
            rf_proba = rf_pipeline.predict_proba(X_test)[:, 1]
            clf_metrics = evaluate_binary_predictions(y_test, rf_pred, rf_proba)
        else:
            clf_metrics = evaluate_multiclass_predictions(y_test, rf_pred, labels=list(unique_classes))

        rf_path = output_dir / "random_forest.joblib"
        joblib.dump(rf_pipeline, rf_path)
        clf_present = True

    metadata: Dict[str, Any] = {
        "model_name": "IsolationForest",
        "model_version": version,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "feature_order": BASELINE_FEATURE_ORDER,
        "data_source": data_source,
        "is_synthetic_demo_data": bool(is_synthetic),
        "warning": (
            "Metrics are computed on SYNTHETIC DEMONSTRATION DATA and must NOT "
            "be interpreted as real industrial performance."
            if is_synthetic
            else "Evaluate on site-specific holdout data before production deployment."
        ),
        "trained_samples_count": int(len(X_train)),
        "evaluation_samples_count": int(len(X_test)),
        "random_state": random_state,
        "isolation_forest_metrics": iso_metrics,
        "classifier_artifact_present": clf_present,
        "classifier_metrics": clf_metrics,
        "baseline_feature_stats": baseline_stats,
        "rul_forecasting_status": {
            "implemented": False,
            "reason": (
                "Remaining Useful Life (RUL) forecasting requires labeled "
                "run-to-failure time-series datasets with known failure timestamps "
                "(e.g., NASA IMS Bearing or site-specific CMMS failure logs)."
            ),
        },
    }

    meta_path = output_dir / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser(description="Train PumpPulse AI models.")
    parser.add_argument("--csv", type=str, default=None, help="Path to real industrial feature CSV.")
    parser.add_argument("--label-column", type=str, default="label", help="Target label column in CSV.")
    parser.add_argument("--demo-synthetic", action="store_true", help="Use synthetic demo dataset.")
    parser.add_argument("--version", type=str, default="baseline-0.2", help="Model version label.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    args = parser.parse_args()

    if args.csv:
        X_df, y = load_real_feature_csv(args.csv, label_column=args.label_column)
        meta = train_models(
            X_df, y,
            version=args.version,
            data_source=str(args.csv),
            is_synthetic=False,
            random_state=args.seed,
        )
    elif args.demo_synthetic:
        X_df, y = generate_synthetic_demo_dataset(seed=args.seed)
        meta = train_models(
            X_df, y,
            version=args.version,
            data_source="synthetic_demo_generator_v1",
            is_synthetic=True,
            random_state=args.seed,
        )
    else:
        raise SystemExit("Specify either --csv <path> or --demo-synthetic.")

    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
