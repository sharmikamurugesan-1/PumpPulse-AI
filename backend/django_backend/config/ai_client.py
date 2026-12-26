"""
Secure HTTP client for Django -> Flask AI microservice communication.

Includes:
- Internal API key authentication header (X-Internal-API-Key)
- Configurable timeout and retry with exponential backoff for transient errors
- Structured error reporting without crashing callers
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

import requests
from django.conf import settings

logger = logging.getLogger("pumppulse.ai_client")


class AIServiceError(Exception):
    """Raised when the Flask AI service returns an error or is unreachable."""

    def __init__(self, message: str, status_code: Optional[int] = None, details: Any = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details


class FlaskAIClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
    ):
        self.base_url = (base_url or settings.FLASK_AI_SERVICE_URL).rstrip("/")
        self.api_key = settings.INTERNAL_SERVICE_API_KEY if api_key is None else api_key
        self.timeout = settings.AI_SERVICE_TIMEOUT_SECONDS if timeout is None else timeout
        self.max_retries = settings.AI_SERVICE_MAX_RETRIES if max_retries is None else max_retries

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["X-Internal-API-Key"] = self.api_key
        return headers

    def _request(self, method: str, path: str, json_payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        last_exc: Optional[Exception] = None

        for attempt in range(self.max_retries + 1):
            try:
                resp = requests.request(
                    method=method,
                    url=url,
                    json=json_payload,
                    headers=self._headers(),
                    timeout=self.timeout,
                )
                if resp.status_code >= 500 and attempt < self.max_retries:
                    time.sleep(0.25 * (2 ** attempt))
                    continue

                if resp.status_code >= 400:
                    try:
                        body = resp.json()
                    except ValueError:
                        body = {"message": resp.text[:500]}
                    raise AIServiceError(
                        message=body.get("message") or body.get("error") or f"AI service returned {resp.status_code}",
                        status_code=resp.status_code,
                        details=body,
                    )
                return resp.json()
            except AIServiceError:
                raise
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_exc = exc
                logger.warning("AI service %s %s attempt %d failed: %s", method, path, attempt + 1, exc)
                if attempt < self.max_retries:
                    time.sleep(0.25 * (2 ** attempt))
                    continue
                raise AIServiceError(
                    message=f"Flask AI service unreachable: {exc}",
                    status_code=503,
                ) from exc
            except requests.RequestException as exc:
                raise AIServiceError(
                    message=f"Flask AI service request error: {exc}",
                    status_code=502,
                ) from exc

        raise AIServiceError(message=f"AI service failed after retries: {last_exc}", status_code=503)

    def health(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/health")

    def model_info(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/model-info")

    def analyze_signal(
        self,
        equipment_id: str,
        sensor_type: str,
        values: List[Optional[float]],
        sampling_rate_hz: float,
        unit: str,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "equipment_id": str(equipment_id),
            "sensor_type": str(sensor_type).lower(),
            "values": values,
            "sampling_rate_hz": float(sampling_rate_hz),
            "unit": str(unit),
        }
        if idempotency_key:
            payload["idempotency_key"] = str(idempotency_key)
        return self._request("POST", "/api/v1/analyze", json_payload=payload)
