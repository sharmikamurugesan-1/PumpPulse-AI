"""
Core signal analysis orchestration combining sensor-quality screening,
DSP time/frequency feature extraction, cached ML inference, uncertainty
estimation, and transparent feature explanations.
"""

from __future__ import annotations

from typing import Any, Dict

from ml_pipeline.inference import explain_features, registry, score_features
from ml_pipeline.preprocessing import assess_signal_quality
from ml_pipeline.feature_engineering import extract_time_and_frequency_features


def analyze_signal(payload: Dict[str, Any], include_model: bool = True) -> Dict[str, Any]:
    """
    Analyze a sensor signal payload end-to-end.

    Returns consistent quality, feature, anomaly, confidence/uncertainty,
    and explanation structures. When the signal is unusable (e.g., too many
    NaN/Inf values or insufficient samples), ML scoring is safely skipped.
    """
    cleaned_arr, quality = assess_signal_quality(
        payload["values"],
        sensor_type=payload.get("sensor_type", "vibration"),
        min_samples=16,
    )
    quality_dict = quality.to_dict()

    if not quality.is_usable:
        return {
            "equipment_id": payload["equipment_id"],
            "sensor_type": payload["sensor_type"],
            "unit": payload.get("unit"),
            "analysis_status": "rejected_low_quality",
            "analysis_type": "dsp_ml_pipeline_v2",
            "quality_checks": quality_dict,
            "features": None,
            "confidence_score": 0.0,
            "uncertainty_indicator": "HIGH",
            "explanation": None,
            "anomaly": {
                "available": False,
                "status": "skipped_invalid_signal",
                "label": "unknown",
                "decision_score": None,
                "anomaly_score": None,
                "confidence_score": 0.0,
                "uncertainty_indicator": "HIGH",
                "fault_classification": {
                    "available": False,
                    "reason": "Signal failed sensor-quality screening.",
                },
            } if include_model else None,
            "model": registry.get_model_info() if include_model else None,
            "recommendation": (
                "Signal rejected due to poor sensor quality "
                f"({', '.join(quality.flags)}). Inspect sensor wiring and sampling configuration."
            ),
        }

    features = extract_time_and_frequency_features(cleaned_arr, payload["sampling_rate_hz"])

    response: Dict[str, Any] = {
        "equipment_id": payload["equipment_id"],
        "sensor_type": payload["sensor_type"],
        "unit": payload.get("unit"),
        "analysis_status": "completed",
        "analysis_type": "dsp_ml_pipeline_v2",
        "quality_checks": quality_dict,
        "features": features,
    }

    if include_model:
        anomaly = score_features(features, quality_score=quality.quality_score)
        response["anomaly"] = anomaly
        response["confidence_score"] = anomaly.get("confidence_score")
        response["uncertainty_indicator"] = anomaly.get("uncertainty_indicator", "HIGH")
        response["explanation"] = anomaly.get("explanation")
        response["model"] = registry.get_model_info()
        response["recommendation"] = _build_recommendation(anomaly, quality_dict)
    else:
        explanation = explain_features(features)
        response["confidence_score"] = round(float(quality.quality_score), 4)
        response["uncertainty_indicator"] = (
            "HIGH" if quality.quality_score < 0.5 else "MODERATE" if quality.quality_score < 0.8 else "LOW"
        )
        response["explanation"] = explanation
        response["recommendation"] = "Feature extraction completed without ML anomaly scoring."

    return response


def _build_recommendation(anomaly: Dict[str, Any], quality: Dict[str, Any]) -> str:
    if quality.get("quality_status") in {"UNRELIABLE", "INVALID"}:
        return (
            "Sensor reading quality is unreliable "
            f"({', '.join(quality.get('flags', []))}). Verify sensor calibration before acting on AI output."
        )
    if not anomaly.get("available"):
        return "AI anomaly model is unavailable. Rely on threshold alarms and manual inspection."
    if anomaly.get("label") == "anomaly":
        if anomaly.get("uncertainty_indicator") == "HIGH":
            return "Possible anomaly detected with HIGH uncertainty. Re-sample and schedule visual inspection."
        return (
            "Abnormal operating signature detected. Schedule diagnostic inspection "
            "(check bearing condition, shaft alignment, imbalance, and cavitation indicators)."
        )
    return "Operating signature appears within the baseline normal envelope. Continue routine monitoring."
