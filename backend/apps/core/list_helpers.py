from __future__ import annotations

from rest_framework.response import Response

from apps.core.pagination import ClinicPageNumberPagination


def paginated_response(*, request, view, queryset, serialize_many):
    paginator = ClinicPageNumberPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return paginator.get_paginated_response(serialize_many(page))
