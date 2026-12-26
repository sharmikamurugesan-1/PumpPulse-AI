"""Comprehensive tests for Flask AI microservice and ML pipeline."""

from __future__ import annotations

import numpy as np
import pytest

from app import create_app
from ml_pipeline.dataset import generate_synthetic_demo_dataset
from ml_pipeline.train import train_models


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("INTERNAL_SERVICE_API_KEY", raising=False)
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def _sine_signal(freq_hz=50.0, amp=0.7, sr=1000.0, n=256, noise=0.05, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n) / sr
    return (amp * np.sin(2 * np.pi * freq_hz * t) + rng.normal(0.0, noise, size=n)).tolist()


def test_health(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "pumppulse-ai"
    assert "model_loaded" in data


def test_model_info_exposes_honest_limitations(client):
    res = client.get("/api/v1/model-info")
    assert res.status_code == 200
    data = res.get_json()
    assert data["baseline_model"] == "IsolationForest"
    assert data["trained_artifact_present"] is True
    assert isinstance(data["limitations"], list) and len(data["limitations"]) >= 2
    assert data["rul_forecasting"]["implemented"] is False


def test_signal_features_vibration_fft(client):
    payload = {
        "equipment_id": "pump-01",
        "sensor_type": "vibration",
        "values": _sine_signal(freq_hz=50.0, sr=1000.0, n=256),
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    res = client.post("/api/v1/signal-features", json=payload)
    assert res.status_code == 200
    data = res.get_json()
    feats = data["features"]
    assert data["analysis_status"] == "completed"
    assert feats["sample_count"] == 256
    for key in [
        "mean", "std", "rms", "peak", "peak_to_peak",
        "crest_factor", "skewness", "kurtosis",
        "dominant_frequency_hz", "spectral_energy",
        "spectral_centroid_hz", "top_spectral_peaks",
    ]:
        assert key in feats
    assert abs(feats["dominant_frequency_hz"] - 50.0) < 6.0


def test_analyze_valid_signals_and_honest_explanation(client):
    for sensor_type, unit in [("vibration", "mm/s"), ("temperature", "C"), ("current", "A")]:
        payload = {
            "equipment_id": "pump-02",
            "sensor_type": sensor_type,
            "values": _sine_signal(freq_hz=50.0, amp=1.0, sr=1000.0, n=128),
            "sampling_rate_hz": 1000.0,
            "unit": unit,
        }
        res = client.post("/api/v1/analyze", json=payload)
        assert res.status_code == 200
        data = res.get_json()
        assert data["analysis_status"] == "completed"
        assert data["anomaly"]["available"] is True
        assert data["anomaly"]["label"] in ["normal", "anomaly"]
        assert 0.0 <= data["confidence_score"] <= 1.0
        assert data["uncertainty_indicator"] in ["LOW", "MODERATE", "HIGH"]
        expl = data["explanation"]
        assert expl["method"] in ["shap_tree_explainer", "baseline_zscore_deviation"]
        if expl["method"] == "baseline_zscore_deviation":
            assert expl["is_genuine_shap"] is False


def test_quality_flatline_signal_flagged_unreliable(client):
    payload = {
        "equipment_id": "pump-03",
        "sensor_type": "vibration",
        "values": [2.5] * 64,
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    res = client.post("/api/v1/analyze", json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data["quality_checks"]["is_flatline"] is True
    assert data["quality_checks"]["quality_status"] == "UNRELIABLE"
    assert "flatline_signal" in data["quality_checks"]["flags"]


def test_quality_missing_values_interpolated(client):
    vals = _sine_signal(n=64)
    vals[5] = None
    vals[20] = None
    payload = {
        "equipment_id": "pump-04",
        "sensor_type": "vibration",
        "values": vals,
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    res = client.post("/api/v1/analyze", json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data["quality_checks"]["missing_count"] == 2
    assert "interpolated_invalid_samples" in data["quality_checks"]["flags"]


def test_quality_excessive_missing_rejected_safely(client):
    vals = [None] * 20 + [1.0] * 12
    payload = {
        "equipment_id": "pump-05",
        "sensor_type": "vibration",
        "values": vals,
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    res = client.post("/api/v1/analyze", json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data["analysis_status"] == "rejected_low_quality"
    assert data["quality_checks"]["is_usable"] is False
    assert data["anomaly"]["status"] == "skipped_invalid_signal"
    assert data["uncertainty_indicator"] == "HIGH"


def test_quality_noisy_impulsive_and_out_of_range(client):
    vals = _sine_signal(n=64, noise=0.05)
    vals[10] = 900.0  # spike & out of range
    vals[30] = -800.0
    payload = {
        "equipment_id": "pump-06",
        "sensor_type": "vibration",
        "values": vals,
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    res = client.post("/api/v1/analyze", json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data["quality_checks"]["out_of_range_count"] >= 2
    assert data["quality_checks"]["noise_level"] == "HIGH"


def test_validation_error_insufficient_values(client):
    payload = {
        "equipment_id": "pump-01",
        "sensor_type": "vibration",
        "values": [1.0, 2.0],
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    res = client.post("/api/v1/analyze", json=payload)
    assert res.status_code == 400
    assert res.get_json()["error"] == "validation_error"


def test_internal_api_key_enforcement(monkeypatch):
    monkeypatch.setenv("INTERNAL_SERVICE_API_KEY", "secret-internal-key-123")
    app = create_app()
    app.config["TESTING"] = True
    payload = {
        "equipment_id": "pump-01",
        "sensor_type": "vibration",
        "values": _sine_signal(n=32),
        "sampling_rate_hz": 1000.0,
        "unit": "mm/s",
    }
    with app.test_client() as c:
        unauth = c.post("/api/v1/analyze", json=payload)
        assert unauth.status_code == 401
        auth = c.post(
            "/api/v1/analyze",
            json=payload,
            headers={"X-Internal-API-Key": "secret-internal-key-123"},
        )
        assert auth.status_code == 200


def test_ml_pipeline_reproducible_training_in_tmp(tmp_path):
    X_df, y = generate_synthetic_demo_dataset(n_normal=60, n_anomaly=20, seed=7)
    meta = train_models(
        X_df,
        y,
        version="test-demo-0.1",
        data_source="unit_test_synthetic",
        is_synthetic=True,
        output_dir=tmp_path,
        random_state=7,
    )
    assert meta["is_synthetic_demo_data"] is True
    assert meta["rul_forecasting_status"]["implemented"] is False
    assert (tmp_path / "isolation_forest.joblib").exists()
    assert (tmp_path / "random_forest.joblib").exists()
    assert (tmp_path / "metadata.json").exists()
    for metric_key in ["precision", "recall", "f1_score", "confusion_matrix", "roc_auc"]:
        assert metric_key in meta["isolation_forest_metrics"]
        assert metric_key in meta["classifier_metrics"]
