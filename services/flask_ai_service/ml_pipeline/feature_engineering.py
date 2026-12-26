"""
Time-domain and FFT frequency-domain feature extraction for PumpPulse AI.

Preserves the baseline 8-feature order expected by the existing
IsolationForest artifact while also exposing extended spectral features.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
from scipy.stats import kurtosis, skew

# Exact order used by baseline-0.1 IsolationForest artifact
BASELINE_FEATURE_ORDER: List[str] = [
    "mean",
    "std",
    "rms",
    "peak",
    "crest_factor",
    "skewness",
    "kurtosis",
    "dominant_frequency_hz",
]


def _safe_float(val: float, default: float = 0.0) -> float:
    return float(val) if np.isfinite(val) else default


def extract_time_and_frequency_features(
    values: np.ndarray,
    sampling_rate_hz: float,
) -> Dict[str, float]:
    """
    Extract time-domain and FFT-based frequency-domain features from a 1D
    finite signal array.
    """
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or len(x) < 16 or not np.isfinite(x).all():
        raise ValueError("Signal must contain at least 16 finite numeric samples.")
    if sampling_rate_hz <= 0 or not np.isfinite(sampling_rate_hz):
        raise ValueError("sampling_rate_hz must be a positive finite number.")

    n = len(x)
    mean_val = float(np.mean(x))
    centered = x - mean_val
    std_val = float(np.std(x))
    rms = float(np.sqrt(np.mean(x ** 2)))
    peak = float(np.max(np.abs(x)))
    peak_to_peak = float(np.max(x) - np.min(x))
    mean_abs = float(np.mean(np.abs(x)))

    crest_factor = float(peak / rms) if rms > 1e-12 else 0.0
    shape_factor = float(rms / mean_abs) if mean_abs > 1e-12 else 0.0
    impulse_factor = float(peak / mean_abs) if mean_abs > 1e-12 else 0.0

    # Guard against constant signals producing NaN skew/kurtosis
    if std_val < 1e-12:
        skew_val = 0.0
        kurt_val = 0.0
    else:
        skew_val = _safe_float(skew(x, bias=False)) if n > 2 else 0.0
        kurt_val = _safe_float(kurtosis(x, bias=False)) if n > 3 else 0.0

    # FFT with Hann window to reduce spectral leakage
    window = np.hanning(n)
    window_norm = float(np.sum(window)) or 1.0
    spectrum = np.abs(np.fft.rfft(centered * window)) / window_norm
    freqs = np.fft.rfftfreq(n, d=1.0 / sampling_rate_hz)
    power = spectrum ** 2

    if len(spectrum) > 1:
        ac_spectrum = spectrum[1:]
        ac_freqs = freqs[1:]
        ac_power = power[1:]
        dom_idx = int(np.argmax(ac_spectrum))
        dominant_freq = float(ac_freqs[dom_idx])
        dominant_amp = float(ac_spectrum[dom_idx])

        total_power = float(np.sum(ac_power))
        if total_power > 1e-18:
            spectral_centroid = float(np.sum(ac_freqs * ac_power) / total_power)
            spectral_bandwidth = float(
                np.sqrt(np.sum(((ac_freqs - spectral_centroid) ** 2) * ac_power) / total_power)
            )
        else:
            spectral_centroid = 0.0
            spectral_bandwidth = 0.0

        # Divide AC Nyquist band into low / mid / high energy fractions
        nyquist = sampling_rate_hz / 2.0
        low_mask = ac_freqs < (nyquist * 0.2)
        mid_mask = (ac_freqs >= (nyquist * 0.2)) & (ac_freqs < (nyquist * 0.5))
        high_mask = ac_freqs >= (nyquist * 0.5)
        denom = total_power if total_power > 1e-18 else 1.0
        low_energy_ratio = float(np.sum(ac_power[low_mask]) / denom)
        mid_energy_ratio = float(np.sum(ac_power[mid_mask]) / denom)
        high_energy_ratio = float(np.sum(ac_power[high_mask]) / denom)

        # Top-3 spectral peaks
        top_indices = np.argsort(ac_spectrum)[::-1][:3]
        top_peaks = [
            {
                "frequency_hz": round(float(ac_freqs[i]), 3),
                "amplitude": round(float(ac_spectrum[i]), 6),
            }
            for i in top_indices
        ]
    else:
        dominant_freq = 0.0
        dominant_amp = 0.0
        total_power = 0.0
        spectral_centroid = 0.0
        spectral_bandwidth = 0.0
        low_energy_ratio = 0.0
        mid_energy_ratio = 0.0
        high_energy_ratio = 0.0
        top_peaks = []

    return {
        "sample_count": int(n),
        "sampling_rate_hz": float(sampling_rate_hz),
        "mean": round(mean_val, 6),
        "std": round(std_val, 6),
        "rms": round(rms, 6),
        "peak": round(peak, 6),
        "peak_to_peak": round(peak_to_peak, 6),
        "crest_factor": round(crest_factor, 6),
        "shape_factor": round(shape_factor, 6),
        "impulse_factor": round(impulse_factor, 6),
        "skewness": round(skew_val, 6),
        "kurtosis": round(kurt_val, 6),
        "dominant_frequency_hz": round(dominant_freq, 4),
        "dominant_amplitude": round(dominant_amp, 6),
        "spectral_energy": round(total_power, 8),
        "spectral_centroid_hz": round(spectral_centroid, 4),
        "spectral_bandwidth_hz": round(spectral_bandwidth, 4),
        "low_band_energy_ratio": round(low_energy_ratio, 6),
        "mid_band_energy_ratio": round(mid_energy_ratio, 6),
        "high_band_energy_ratio": round(high_energy_ratio, 6),
        "top_spectral_peaks": top_peaks,
    }
