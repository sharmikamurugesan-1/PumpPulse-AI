"""Request/response schemas for the PumpPulse AI Flask microservice."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(min_length=1, max_length=64)
    sensor_type: str = Field(min_length=1, max_length=80)
    values: List[Optional[float]] = Field(min_length=16, max_length=200000)
    sampling_rate_hz: float = Field(gt=0, le=1_000_000)
    unit: str = Field(min_length=1, max_length=24)
    model_version: Optional[str] = Field(default=None, max_length=64)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)

    @field_validator("sensor_type")
    @classmethod
    def normalize_sensor_type(cls, v: str) -> str:
        return v.strip().lower()
