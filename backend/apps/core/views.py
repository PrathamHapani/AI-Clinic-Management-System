from __future__ import annotations


class ClinicScopedMixin:
    """
    For DRF viewsets on ClinicOwnedModel subclasses.
    - Lists/details only see rows for request.clinic.
    - Create stamps clinic + created_by from the trusted request (not the body).
    - Update keeps clinic fixed so clients cannot move a row to another clinic.
    """

    def get_queryset(self):
        qs = super().get_queryset()
        clinic = getattr(self.request, "clinic", None)
        if clinic is None:
            return qs.none()
        return qs.filter(clinic=clinic)

    def perform_create(self, serializer):
        serializer.save(
            clinic=self.request.clinic,
            created_by=self.request.user,
        )

    def perform_update(self, serializer):
        serializer.save(clinic=self.request.clinic)
