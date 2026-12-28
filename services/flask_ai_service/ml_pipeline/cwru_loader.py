"""
Real public dataset loader & training script for the Case Western Reserve
University (CWRU) Bearing Data Center vibration recordings.

Source: https://engineering.case.edu/bearingdatacenter/download-data-file
Attribution: Case Western Reserve University Bearing Data Center (public research dataset).
Scope Note: CWRU recordings are motor bearing test-rig accelerometer signals (12 kHz
drive-end), NOT pump-specific hydraulic measurements.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from scipy.io import loadmat
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .evaluate import evaluate_binary_predictions, evaluate_multiclass_predictions
from .feature_engineering import BASELINE_FEATURE_ORDER, extract_time_and_frequency_features

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "model_artifacts"
CWRU_DIR = Path(__file__).resolve().parents[1] / "data" / "cwru"

CWRU_FILES: List[Tuple[str, str, int, str]] = [
    ("Normal_0hp_97.mat", "normal", 0, "CWRU 97 (Normal, 0 HP, 1797 RPM)"),
    ("IR007_0hp_105.mat", "inner_race_fault", 1, "CWRU 105 (Inner Race 0.007 in, 0 HP)"),
    ("B007_0hp_118.mat", "ball_fault", 2, "CWRU 118 (Ball Fault 0.007 in, 0 HP)"),
    ("OR007_0hp_130.mat", "outer_race_fault", 3, "CWRU 130 (Outer Race 0.007 in @6:00, 0 HP)"),
]

SAMPLING_RATE_HZ = 12000.0
WINDOW_SIZE = 1024


def _find_de_signal(mat_data: dict) -> np.ndarray:
    """Locate the drive-end accelerometer signal array inside a CWRU .mat file."""
    for key in mat_data:
        if key.endswith("_DE_time"):
            arr = np.asarray(mat_data[key], dtype=float).ravel()
            if arr.size >= WINDOW_SIZE:
                return arr
    raise ValueError(f"No *_DE_time key found in CWRU file. Keys: {list(mat_data.keys())}")


def build_cwru_feature_dataset(
    cwru_dir: Path = CWRU_DIR,
    window_size: int = WINDOW_SIZE,
    train_fraction: float = 0.7,
) -> pd.DataFrame:
    """
    Convert CWRU .mat recordings into non-overlapping windowed feature rows
    with temporal block train/test split to prevent adjacent-window leakage.
    """
    rows: List[Dict] = []
    for filename, fault_class, class_id, source_label in CWRU_FILES:
        path = cwru_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing CWRU file: {path}")
        mat = loadmat(str(path))
        signal = _find_de_signal(mat)
        n_windows = len(signal) // window_size
        split_idx = int(n_windows * train_fraction)

        for w in range(n_windows):
            seg = signal[w * window_size : (w + 1) * window_size]
            feats = extract_time_and_frequency_features(seg, SAMPLING_RATE_HZ)
            row = {k: feats[k] for k in BASELINE_FEATURE_ORDER}
            row.update({
                "source_file": filename,
                "source_label": source_label,
                "fault_class": fault_class,
                "class_id": class_id,
                "is_anomaly": 0 if class_id == 0 else 1,
                "window_index": w,
                "split": "train" if w < split_idx else "test",
            })
            rows.append(row)

    df = pd.DataFrame(rows)
    out_csv = cwru_dir / "cwru_features.csv"
    df.to_csv(out_csv, index=False)
    return df


def train_and_evaluate_cwru(
    cwru_dir: Path = CWRU_DIR,
    output_dir: Path = ARTIFACTS_DIR,
    version: str = "cwru-1.0",
    random_state: int = 42,
) -> Dict:
    """Train IsolationForest & RandomForestClassifier on genuine CWRU features."""
    output_dir.mkdir(parents=True, exist_ok=True)
    df = build_cwru_feature_dataset(cwru_dir=cwru_dir)

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    X_train = train_df[BASELINE_FEATURE_ORDER].to_numpy(dtype=float)
    X_test = test_df[BASELINE_FEATURE_ORDER].to_numpy(dtype=float)
    y_train_bin = train_df["is_anomaly"].to_numpy(dtype=int)
    y_test_bin = test_df["is_anomaly"].to_numpy(dtype=int)
    y_train_cls = train_df["fault_class"].to_numpy()
    y_test_cls = test_df["fault_class"].to_numpy()

    # 1. Unsupervised IsolationForest trained strictly on Normal baseline train windows
    X_normal_train = X_train[y_train_bin == 0]
    iso_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", IsolationForest(n_estimators=200, contamination=0.05, random_state=random_state)),
    ])
    iso_pipeline.fit(X_normal_train)
    iso_pred = (iso_pipeline.predict(X_test) == -1).astype(int)
    iso_score = -iso_pipeline.decision_function(X_test)
    iso_metrics = evaluate_binary_predictions(y_test_bin, iso_pred, iso_score)

    # 2. Supervised 4-class RandomForestClassifier (balanced class weights)
    labels = ["normal", "inner_race_fault", "ball_fault", "outer_race_fault"]
    rf_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=random_state)),
    ])
    rf_pipeline.fit(X_train, y_train_cls)
    rf_pred = rf_pipeline.predict(X_test)
    rf_metrics = evaluate_multiclass_predictions(y_test_cls, rf_pred, labels=labels)

    baseline_stats = {}
    for idx, name in enumerate(BASELINE_FEATURE_ORDER):
        col = X_normal_train[:, idx]
        baseline_stats[name] = {
            "mean": round(float(np.mean(col)), 6),
            "std": round(float(np.std(col)) or 1.0, 6),
        }

    joblib.dump(iso_pipeline, output_dir / "isolation_forest.joblib")
    joblib.dump(rf_pipeline, output_dir / "random_forest.joblib")

    metadata = {
        "model_name": "IsolationForest",
        "classifier_name": "RandomForestClassifier",
        "model_version": version,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "feature_order": BASELINE_FEATURE_ORDER,
        "data_source": "Case Western Reserve University (CWRU) Bearing Data Center (12 kHz DE, 0 HP)",
        "source_url": "https://engineering.case.edu/bearingdatacenter/download-data-file",
        "is_synthetic_demo_data": False,
        "dataset_scope_note": (
            "Public motor bearing test-rig accelerometer dataset (12 kHz, 0 HP, ~1797 RPM). "
            "Not pump-specific hydraulic telemetry; cross-machine generalization must be validated "
            "on site-specific industrial pump data before production deployment."
        ),
        "split_strategy": "Temporal block split per recording (first 70% non-overlapping windows train, last 30% test)",
        "total_windows": int(len(df)),
        "trained_samples_count": int(len(train_df)),
        "evaluation_samples_count": int(len(test_df)),
        "class_distribution": {str(k): int(v) for k, v in df["fault_class"].value_counts().items()},
        "isolation_forest_metrics": iso_metrics,
        "classifier_artifact_present": True,
        "classifier_metrics": rf_metrics,
        "baseline_feature_stats": baseline_stats,
        "rul_forecasting_status": {
            "implemented": False,
            "reason": (
                "CWRU contains seeded fault snapshots, not run-to-failure lifespans. "
                "RUL forecasting requires labeled run-to-failure time-series datasets "
                "(e.g., NASA IMS Bearing) with known failure timestamps."
            ),
        },
    }

    (output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    result = train_and_evaluate_cwru()
    print(json.dumps(result, indent=2))
