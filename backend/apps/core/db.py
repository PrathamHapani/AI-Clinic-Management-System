from __future__ import annotations

import uuid

from django.db import connection


def set_clinic_context(clinic_id: uuid.UUID | str | None) -> None:
    """
    Bind PostgreSQL RLS to this transaction via SET LOCAL (set_config ..., true).

    Works with ATOMIC_REQUESTS=True: each request is one transaction, so the
    setting lasts for the request and does not leak to the next one on the
    same pooled connection.

    Important: SET LOCAL is a no-op outside a transaction block. Tests must run
    inside django_db's atomic wrapper (default) or an explicit atomic().

    Call the same helper from Celery tasks inside the task's transaction after
    you know the job's clinic.
    """
    if not connection.in_atomic_block:
        raise RuntimeError(
            "set_clinic_context() requires an open transaction "
            "(ATOMIC_REQUESTS or transaction.atomic)."
        )
    with connection.cursor() as cursor:
        if clinic_id is None:
            cursor.execute("SELECT set_config('app.current_clinic', '', true)")
        else:
            cursor.execute(
                "SELECT set_config('app.current_clinic', %s, true)",
                [str(clinic_id)],
            )


def clear_clinic_context() -> None:
    set_clinic_context(None)
