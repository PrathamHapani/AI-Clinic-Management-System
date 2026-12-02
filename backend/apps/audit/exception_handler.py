from __future__ import annotations

from rest_framework.exceptions import PermissionDenied
from rest_framework.views import exception_handler as drf_exception_handler

from apps.accounts.services import client_ip
from apps.audit.services import log_event


def audit_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if isinstance(exc, PermissionDenied):
        request = context.get("request")
        if request is not None:
            log_event(
                action="permission.denied",
                actor=getattr(request, "user", None),
                clinic=getattr(request, "clinic", None),
                ip=client_ip(request),
                metadata={
                    "path": getattr(request, "path", ""),
                    "method": getattr(request, "method", ""),
                    "detail": str(exc.detail) if hasattr(exc, "detail") else str(exc),
                },
            )
    return response
