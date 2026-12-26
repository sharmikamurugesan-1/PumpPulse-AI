"""Model metadata service wrapper delegating to ml_pipeline.inference."""

from __future__ import annotations

from typing import Any, Dict

from ml_pipeline.inference import registry


def model_info() -> Dict[str, Any]:
    return registry.get_model_info()
