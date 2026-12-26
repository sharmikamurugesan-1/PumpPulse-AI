"""
Signal preprocessing and sensor-quality assessment for PumpPulse AI.

Supports vibration, temperature, and electrical current signals. Performs
checks for missing (NaN/null), non-finite (Inf), flatline/frozen, saturated,
and excessively noisy or transient-spiked readings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np

SUPPORTED_SIGNAL_TYPES = {"vibration", "temperature", "current", "pressure", "flow", "speed"}

# Conservative physical plausibility bounds for industrial pump sensors.
# These are heuristic screening ranges, not site-specific calibration limits.
SIGNAL_BOUNDS: Dict[str, Tuple[float, float]] = {
    "vibration": (-500.0, 500.0),      # mm/s or g depending on sensor unit
    "temperature": (-50.0, 350.0),     # deg C
    "current": (-5.0, 2000.0),         # Amps (small negative tolerated for AC offset)
    "pressure": (-2.0, 500.0),         # bar
    "flow": (0.0, 50000.0),            # m3/h
    "speed": (0.0, 30000.0),           # RPM
}


@dataclass
class SignalQualityReport:
    """Structured result of sensor-quality screening."""

    is_usable: bool
    quality_status: str  # "GOOD" | "DEGRADED" | "UNRELIABLE" | "INVALID"
    quality_score: float  # 0.0 (unusable) to 1.0 (clean)
    sample_count: int
    missing_count: int
    non_finite_count: int
    out_of_range_count: int
    is_flatline: bool
    noise_level: str  # "LOW" | "MODERATE" | "HIGH" | "UNKNOWN"
    flags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "is_usable": self.is_usable,
            "quality_status": self.quality_status,
            "quality_score": round(float(self.quality_score), 4),
            "sample_count": int(self.sample_count),
            "missing_count": int(self.missing_count),
            "non_finite_count": int(self.non_finite_count),
            "out_of_range_count": int(self.out_of_range_count),
            "is_flatline": bool(self.is_flatline),
            "noise_level": self.noise_level,
            "flags": list(self.flags),
        }


def _coerce_array(values: List[float]) -> Tuple[np.ndarray, int, int]:
    """Convert raw input list to float array, counting missing and non-finite entries."""
    missing = 0
    cleaned: List[float] = []
    for item in values:
        if item is None:
            missing += 1
            cleaned.append(np.nan)
        else:
            try:
                val = float(item)
            except (TypeError, ValueError):
                missing += 1
                cleaned.append(np.nan)
            else:
                cleaned.append(val)

    arr = np.asarray(cleaned, dtype=float)
    non_finite = int(np.sum(~np.isfinite(arr))) - missing
    return arr, missing, max(non_finite, 0)


def assess_signal_quality(
    values: List[float],
    sensor_type: str = "vibration",
    min_samples: int = 16,
) -> Tuple[np.ndarray, SignalQualityReport]:
    """
    Validate and assess quality of a 1D sensor signal.

    Returns the imputed/cleaned numpy array (only when usable) and a detailed
    SignalQualityReport. Raises ValueError only if the input is structurally
    not 1D.
    """
    if not isinstance(values, (list, tuple, np.ndarray)):
        raise ValueError("Signal values must be a 1D sequence of numbers.")

    arr, missing_count, non_finite_count = _coerce_array(list(values))
    if arr.ndim != 1:
        raise ValueError("Signal must be a 1D array.")

    n = int(len(arr))
    flags: List[str] = []
    penalty = 0.0

    if n < min_samples:
        flags.append(f"insufficient_samples:{n}<{min_samples}")
        report = SignalQualityReport(
            is_usable=False,
            quality_status="INVALID",
            quality_score=0.0,
            sample_count=n,
            missing_count=missing_count,
            non_finite_count=non_finite_count,
            out_of_range_count=0,
            is_flatline=False,
            noise_level="UNKNOWN",
            flags=flags,
        )
        return arr, report

    bad_mask = ~np.isfinite(arr)
    bad_ratio = float(np.sum(bad_mask)) / n
    if missing_count > 0:
        flags.append(f"missing_values:{missing_count}")
        penalty += min(0.5, bad_ratio * 2.0)
    if non_finite_count > 0:
        flags.append(f"non_finite_values:{non_finite_count}")
        penalty += min(0.5, bad_ratio * 2.0)

    if bad_ratio > 0.25:
        flags.append("too_many_invalid_samples")
        report = SignalQualityReport(
            is_usable=False,
            quality_status="INVALID",
            quality_score=max(0.0, 1.0 - penalty),
            sample_count=n,
            missing_count=missing_count,
            non_finite_count=non_finite_count,
            out_of_range_count=0,
            is_flatline=False,
            noise_level="UNKNOWN",
            flags=flags,
        )
        return arr, report

    # Interpolate small gaps of missing/non-finite readings so FFT remains finite
    if np.any(bad_mask):
        idx = np.arange(n)
        good_idx = idx[~bad_mask]
        arr = arr.copy()
        arr[bad_mask] = np.interp(idx[bad_mask], good_idx, arr[good_idx])
        flags.append("interpolated_invalid_samples")

    # Plausibility bounds check
    st = (sensor_type or "vibration").strip().lower()
    bounds = SIGNAL_BOUNDS.get(st)
    out_of_range_count = 0
    if bounds is not None:
        lo, hi = bounds
        oor_mask = (arr < lo) | (arr > hi)
        out_of_range_count = int(np.sum(oor_mask))
        if out_of_range_count > 0:
            flags.append(f"out_of_range:{out_of_range_count}")
            penalty += min(0.4, (out_of_range_count / n) * 1.5)

    std = float(np.std(arr))
    rms = float(np.sqrt(np.mean(arr ** 2)))
    peak = float(np.max(np.abs(arr)))

    # Flatline / stuck-sensor check
    is_flatline = bool(std < 1e-9)
    if is_flatline:
        flags.append("flatline_signal")
        penalty += 0.6

    # Noise / spike ratio check using robust MAD and crest factor
    median = float(np.median(arr))
    mad = float(np.median(np.abs(arr - median)))
    robust_sigma = 1.4826 * mad
    crest = float(peak / rms) if rms > 1e-12 else 0.0

    noise_level = "LOW"
    if is_flatline:
        noise_level = "LOW"
    elif robust_sigma > 0 and (std / robust_sigma) > 2.0:
        noise_level = "HIGH"
        flags.append("high_impulsive_noise")
        penalty += 0.25
    elif crest > 6.0:
        noise_level = "HIGH"
        flags.append("extreme_crest_factor")
        penalty += 0.2
    elif robust_sigma > 0 and (std / robust_sigma) > 1.35:
        noise_level = "MODERATE"
        flags.append("moderate_noise")
        penalty += 0.1

    quality_score = float(np.clip(1.0 - penalty, 0.0, 1.0))
    if is_flatline or quality_score < 0.4:
        quality_status = "UNRELIABLE"
    elif quality_score < 0.8:
        quality_status = "DEGRADED"
    else:
        quality_status = "GOOD"

    report = SignalQualityReport(
        is_usable=True,
        quality_status=quality_status,
        quality_score=quality_score,
        sample_count=n,
        missing_count=missing_count,
        non_finite_count=non_finite_count,
        out_of_range_count=out_of_range_count,
        is_flatline=is_flatline,
        noise_level=noise_level,
        flags=flags,
    )
    return arr, report
