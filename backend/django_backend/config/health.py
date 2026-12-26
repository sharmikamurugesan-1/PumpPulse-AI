"""Health-check endpoints for Django, PostgreSQL, and Flask AI service."""

from __future__ import annotations

from django.db import connections
from django.db.utils import OperationalError
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from config.ai_client import AIServiceError, FlaskAIClient


class HealthCheckView(APIView):
    """Aggregate health check verifying Django, database, and Flask AI service."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(summary="Service health check (Django, PostgreSQL, Flask AI)")
    def get(self, request):
        db_ok = True
        db_engine = ""
        db_error = None
        try:
            conn = connections["default"]
            conn.ensure_connection()
            db_engine = conn.settings_dict.get("ENGINE", "")
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1;")
                cursor.fetchone()
        except OperationalError as exc:
            db_ok = False
            db_error = str(exc)

        ai_status = {"status": "unknown"}
        ai_ok = False
        try:
            client = FlaskAIClient(timeout=2.0, max_retries=0)
            ai_status = client.health()
            ai_ok = ai_status.get("status") == "ok"
        except AIServiceError as exc:
            ai_status = {"status": "unreachable", "error": exc.message}

        http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(
            {
                "status": "ok" if (db_ok and ai_ok) else "degraded" if db_ok else "error",
                "django": "ok",
                "database": {
                    "status": "ok" if db_ok else "error",
                    "engine": db_engine,
                    "error": db_error,
                },
                "flask_ai_service": ai_status,
            },
            status=http_status,
        )
