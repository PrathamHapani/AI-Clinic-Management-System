from __future__ import annotations

from django.db import transaction

from apps.clinics.models import NumberSequence
from apps.core.db import set_clinic_context


@transaction.atomic
def next_number(*, clinic, kind: str, period: str = "", created_by=None) -> int:
    """
    Atomically increment a clinic number sequence (SELECT ... FOR UPDATE).
    Must run inside a transaction; sets RLS clinic context for the lock/read.
    """
    set_clinic_context(clinic.id)
    seq, _ = NumberSequence.objects.select_for_update().get_or_create(
        clinic=clinic,
        kind=kind,
        period=period or "",
        defaults={"last_value": 0, "created_by": created_by},
    )
    seq.last_value += 1
    seq.save(update_fields=["last_value", "updated_at"])
    return seq.last_value
