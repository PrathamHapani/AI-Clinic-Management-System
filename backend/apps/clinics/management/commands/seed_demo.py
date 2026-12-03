from __future__ import annotations

from datetime import time
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.billing.models import BillableService
from apps.clinics.models import Clinic, ClinicMembership, Role
from apps.core.db import set_clinic_context
from apps.doctors.models import DoctorAvailability, DoctorProfile
from apps.inventory.models import Item
from apps.laboratory.models import LabTest, LabTestParameter
from apps.staff.models import StaffProfile

# Synthetic only — never real patient data.
DEMO_PASSWORD = "Demo-Pass-123!"
CLINICS = (
    {"name": "Demo Sunrise Clinic", "code": "DEMOSUN"},
    {"name": "Demo Moonlight Clinic", "code": "DEMOMOON"},
)
ROLE_USERS = (
    (Role.CLINIC_ADMIN, "admin", "Clinic Admin"),
    (Role.DOCTOR, "doctor", "Demo Doctor"),
    (Role.RECEPTIONIST, "reception", "Demo Reception"),
    (Role.NURSE, "nurse", "Demo Nurse"),
    (Role.PHARMACIST, "pharmacist", "Demo Pharmacist"),
    (Role.LAB_TECH, "lab", "Demo Lab Tech"),
    (Role.ACCOUNTANT, "accounts", "Demo Accountant"),
)


class Command(BaseCommand):
    help = "Seed two demo clinics and one synthetic user per role (safe to re-run)."

    @transaction.atomic
    def handle(self, *args, **options):
        for clinic_data in CLINICS:
            clinic, _ = Clinic.objects.get_or_create(
                code=clinic_data["code"],
                defaults={
                    "name": clinic_data["name"],
                    "ai_enabled": False,
                },
            )
            set_clinic_context(clinic.id)
            for role, local_part, full_name in ROLE_USERS:
                email = f"{local_part}.{clinic.code.lower()}@example.com"
                user, created = User.objects.get_or_create(
                    email=email,
                    defaults={"full_name": full_name},
                )
                if created:
                    user.set_password(DEMO_PASSWORD)
                    user.save(update_fields=["password"])
                ClinicMembership.objects.get_or_create(
                    user=user,
                    clinic=clinic,
                    role=role,
                    defaults={"is_active": True},
                )
                StaffProfile.objects.get_or_create(
                    clinic=clinic,
                    user=user,
                    defaults={
                        "job_title": full_name,
                        "created_by": user,
                        "is_active": True,
                    },
                )
                if role == Role.DOCTOR:
                    profile, _ = DoctorProfile.objects.get_or_create(
                        clinic=clinic,
                        user=user,
                        defaults={
                            "specialty": "General Medicine",
                            "registration_no": f"DEMO-{clinic.code}",
                            "created_by": user,
                            "is_active": True,
                        },
                    )
                    for weekday in range(0, 5):
                        DoctorAvailability.objects.get_or_create(
                            clinic=clinic,
                            doctor=profile,
                            weekday=weekday,
                            start_time=time(9, 0),
                            end_time=time(13, 0),
                            defaults={
                                "slot_minutes": 15,
                                "created_by": user,
                                "is_active": True,
                            },
                        )

            admin = User.objects.get(email=f"admin.{clinic.code.lower()}@example.com")
            BillableService.objects.get_or_create(
                clinic=clinic,
                code="CONSULT",
                defaults={
                    "name": "Consultation",
                    "price": Decimal("300.00"),
                    "tax_rate": Decimal("0"),
                    "created_by": admin,
                },
            )
            lab_test, _ = LabTest.objects.get_or_create(
                clinic=clinic,
                code="GLU",
                defaults={
                    "name": "Glucose (FBS)",
                    "price": Decimal("120.00"),
                    "sample_type": "blood",
                    "created_by": admin,
                },
            )
            LabTestParameter.objects.get_or_create(
                clinic=clinic,
                test=lab_test,
                name="Glucose",
                defaults={
                    "unit": "mg/dL",
                    "ref_low": Decimal("70"),
                    "ref_high": Decimal("110"),
                    "created_by": admin,
                },
            )
            Item.objects.get_or_create(
                clinic=clinic,
                sku="PCM500",
                defaults={
                    "name": "Paracetamol 500mg",
                    "generic_name": "Paracetamol",
                    "requires_prescription": False,
                    "gst_rate": Decimal("12"),
                    "reorder_level": Decimal("50"),
                    "created_by": admin,
                },
            )
            self.stdout.write(self.style.SUCCESS(f"Seeded clinic {clinic.code}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Demo password for all seeded users: {DEMO_PASSWORD}"
            )
        )
