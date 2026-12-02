from __future__ import annotations

import logging

from django.db import connection, transaction
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import exception_handler as drf_exception_handler

from apps.accounts.services import client_ip
from apps.audit.services import log_event

logger = logging.getLogger(__name__)


def audit_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if isinstance(exc, PermissionDenied):
        request = context.get("request")
        if request is not None:
            try:
                # If a prior DB error aborted the transaction, skip audit write.
                if connection.in_atomic_block and getattr(
                    connection, "needs_rollback", False
                ):
                    return response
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
            except Exception:
                logger.exception("Failed to audit permission denial")
    return response
