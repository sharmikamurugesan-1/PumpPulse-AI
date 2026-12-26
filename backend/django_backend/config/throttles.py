"""Custom DRF rate throttle classes."""

from rest_framework.throttling import ScopedRateThrottle


class AIInferenceThrottle(ScopedRateThrottle):
    scope = "ai_inference"
