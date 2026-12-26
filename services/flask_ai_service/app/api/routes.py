"""Flask API routes for PumpPulse AI microservice."""

from __future__ import annotations

import logging
import os
import hmac

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.schemas import AnalyzeRequest
from app.services.analysis import analyze_signal
from app.services.model_info import model_info

logger = logging.getLogger("pumppulse.api")
api = Blueprint("api", __name__)


def _check_internal_api_key():
    """
    Validate X-Internal-API-Key header when INTERNAL_SERVICE_API_KEY is set.
    Allows local testing if the env var is intentionally unset.
    """
    expected = os.environ.get("INTERNAL_SERVICE_API_KEY", "").strip()
    if not expected:
        return None
    provided = request.headers.get("X-Internal-API-Key", "")
    if not hmac.compare_digest(provided, expected):
        logger.warning("Unauthorized internal API request to %s", request.path)
        return jsonify({"error": "unauthorized", "message": "Invalid or missing internal service API key."}), 401
    return None


@api.get("/health")
def health():
    info = model_info()
    return jsonify({
        "status": "ok",
        "service": "pumppulse-ai",
        "model_loaded": info.get("trained_artifact_present", False),
        "model_version": info.get("model_version", "unknown"),
    })


@api.get("/model-info")
def info():
    return jsonify(model_info())


@api.post("/signal-features")
def features():
    auth_err = _check_internal_api_key()
    if auth_err is not None:
        return auth_err
    try:
        raw = request.get_json(silent=False)
        if raw is None:
            return jsonify({"error": "validation_error", "message": "JSON body is required."}), 400
        payload = AnalyzeRequest.model_validate(raw)
        result = analyze_signal(payload.model_dump(), include_model=False)
        return jsonify({
            "equipment_id": payload.equipment_id,
            "sensor_type": payload.sensor_type,
            "analysis_status": result["analysis_status"],
            "quality_checks": result["quality_checks"],
            "features": result["features"],
            "explanation": result["explanation"],
        })
    except ValidationError as exc:
        return jsonify({"error": "validation_error", "details": exc.errors()}), 400
    except ValueError as exc:
        return jsonify({"error": "processing_error", "message": str(exc)}), 422
    except Exception as exc:
        logger.exception("Unhandled error in /signal-features")
        return jsonify({"error": "processing_error", "message": str(exc)}), 422


@api.post("/analyze")
def analyze():
    auth_err = _check_internal_api_key()
    if auth_err is not None:
        return auth_err
    try:
        raw = request.get_json(silent=False)
        if raw is None:
            return jsonify({"error": "validation_error", "message": "JSON body is required."}), 400
        payload = AnalyzeRequest.model_validate(raw)
        logger.info(
            "analyze_request equipment_id=%s sensor_type=%s samples=%d sr=%.2f idempotency_key=%s",
            payload.equipment_id,
            payload.sensor_type,
            len(payload.values),
            payload.sampling_rate_hz,
            payload.idempotency_key,
        )
        result = analyze_signal(payload.model_dump(), include_model=True)
        return jsonify(result)
    except ValidationError as exc:
        return jsonify({"error": "validation_error", "details": exc.errors()}), 400
    except ValueError as exc:
        return jsonify({"error": "processing_error", "message": str(exc)}), 422
    except Exception as exc:
        logger.exception("Unhandled error in /analyze")
        return jsonify({"error": "internal_error", "message": "Unexpected error during AI analysis."}), 500
