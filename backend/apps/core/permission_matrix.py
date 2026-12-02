"""
Single source of truth for role → permission codes.

Levels from the product matrix:
  M = create/edit (manage)
  V = view
  L = limited view/edit
  O = own records only
  - = none

Super Admin (platform_admin) gets NO patient-data permissions by default.
Emergency break-glass is handled separately and must be audited.
"""

from __future__ import annotations

from apps.clinics.models import Role

# Explicit permission codes used by HasClinicPermission / tests.
PERMISSION_CODES = (
    # Clinics and users
    "clinics.manage",
    "users.manage",
    # Patient profile
    "patients.manage",
    "patients.view_limited",
    "patients.view_own",
    # Appointments
    "appointments.manage",
    "appointments.view_limited",
    "appointments.view_own",
    # Clinical notes and vitals
    "clinical.manage",
    "clinical.view_limited",
    # Prescriptions
    "prescriptions.manage",
    "prescriptions.view",
    "prescriptions.view_limited",
    "prescriptions.view_own",
    # Laboratory
    "laboratory.manage",
    "laboratory.view_limited",
    "laboratory.view",
    "laboratory.view_own",
    # Billing
    "billing.manage",
    "billing.refund_payment",
    "billing.view_limited",
    "billing.view_own",
    # Pharmacy and inventory
    "pharmacy.manage",
    "pharmacy.view",
    "inventory.manage",
    "inventory.view",
    # Staff
    "staff.manage",
    "staff.view_own",
    # Reports
    "reports.manage",
    "reports.view_limited",
    "reports.view_own",
    "reports.view",
    # AI assistant
    "ai.manage",
    "ai.view_limited",
    # Audit log
    "audit.view",
)

# Patient-linked codes Super Admin must not get without emergency access.
PATIENT_DATA_CODES = frozenset(
    code
    for code in PERMISSION_CODES
    if code.startswith(
        (
            "patients.",
            "appointments.",
            "clinical.",
            "prescriptions.",
            "laboratory.",
            "billing.",
        )
    )
    or code
    in {
        "pharmacy.manage",
        "pharmacy.view",
        "inventory.manage",
        "inventory.view",
    }
)

PLATFORM_ADMIN = "platform_admin"
PATIENT = "patient"

# role -> frozenset of permission codes
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    PLATFORM_ADMIN: frozenset(
        {
            "clinics.manage",
            "users.manage",
            "reports.view_limited",
            "audit.view",
        }
    ),
    Role.CLINIC_ADMIN: frozenset(
        {
            "clinics.manage",
            "users.manage",
            "patients.manage",
            "appointments.manage",
            "laboratory.view_limited",
            "billing.manage",
            "billing.refund_payment",
            "pharmacy.manage",
            "inventory.manage",
            "staff.manage",
            "reports.manage",
            "ai.view_limited",
            "audit.view",
        }
    ),
    Role.DOCTOR: frozenset(
        {
            "patients.manage",
            "appointments.manage",
            "clinical.manage",
            "prescriptions.manage",
            "laboratory.manage",
            "pharmacy.view",
            "staff.view_own",
            "reports.view_own",
            "ai.manage",
        }
    ),
    Role.RECEPTIONIST: frozenset(
        {
            "patients.manage",
            "appointments.manage",
            "billing.manage",
            "staff.view_own",
            "reports.view_limited",
        }
    ),
    Role.NURSE: frozenset(
        {
            "patients.view_limited",
            "appointments.view_limited",
            "clinical.view_limited",
            "prescriptions.view",
            "laboratory.view",
            "staff.view_own",
        }
    ),
    Role.PHARMACIST: frozenset(
        {
            "patients.view_limited",
            "prescriptions.view_limited",
            "billing.view_limited",
            "pharmacy.manage",
            "inventory.manage",
            "staff.view_own",
            "reports.view_limited",
        }
    ),
    Role.LAB_TECH: frozenset(
        {
            "patients.view_limited",
            "laboratory.manage",
            "staff.view_own",
            "reports.view_limited",
        }
    ),
    Role.ACCOUNTANT: frozenset(
        {
            "patients.view_limited",
            "billing.manage",
            "billing.refund_payment",
            "inventory.view",
            "staff.view_own",
            "reports.view",
        }
    ),
    PATIENT: frozenset(
        {
            "patients.view_own",
            "appointments.view_own",
            "prescriptions.view_own",
            "laboratory.view_own",
            "billing.view_own",
        }
    ),
}


def permissions_for_roles(roles) -> frozenset[str]:
    granted: set[str] = set()
    for role in roles:
        granted |= ROLE_PERMISSIONS.get(role, frozenset())
    return frozenset(granted)


def role_has_permission(role: str, code: str) -> bool:
    return code in ROLE_PERMISSIONS.get(role, frozenset())


def user_permission_roles(*, user, clinic_roles) -> frozenset[str]:
    """
    Roles that feed the matrix for this request.
    Platform admin flag is additive but still subject to PATIENT_DATA_CODES rules
    unless emergency access is active (checked by the permission class).
    """
    roles = set(clinic_roles or ())
    if getattr(user, "is_platform_admin", False):
        roles.add(PLATFORM_ADMIN)
    return frozenset(roles)
