"""Consistent JSON exception handling for DRF views."""

from __future__ import annotations

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("pumppulse.api")


def pumppulse_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        return Response(
            {
                "error": True,
                "status_code": response.status_code,
                "details": response.data,
            },
            status=response.status_code,
        )

    if isinstance(exc, DjangoValidationError):
        return Response(
            {
                "error": True,
                "status_code": status.HTTP_400_BAD_REQUEST,
                "details": exc.message_dict if hasattr(exc, "message_dict") else exc.messages,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, DjangoPermissionDenied):
        return Response(
            {
                "error": True,
                "status_code": status.HTTP_403_FORBIDDEN,
                "details": str(exc) or "Permission denied.",
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    if isinstance(exc, IntegrityError):
        logger.warning("Database integrity error: %s", exc)
        return Response(
            {
                "error": True,
                "status_code": status.HTTP_409_CONFLICT,
                "details": "Database integrity constraint violated (duplicate or invalid reference).",
            },
            status=status.HTTP_409_CONFLICT,
        )

    logger.exception("Unhandled API exception in %s", context.get("view"))
    return Response(
        {
            "error": True,
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
            "details": "An unexpected internal server error occurred.",
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
