"""Fail if /api/ routes lack explicit permissions (except allowlist)."""

from __future__ import annotations

pytestmark = __import__("pytest").mark.django_db

from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.core.api_allowlist import ALLOWLIST_PATH_PREFIXES


def _collect(patterns, prefix=""):
    out = []
    for p in patterns:
        if isinstance(p, URLResolver):
            out.extend(_collect(p.url_patterns, prefix + str(p.pattern)))
        elif isinstance(p, URLPattern):
            out.append((prefix + str(p.pattern), p))
    return out


def _is_allowlisted(path: str) -> bool:
    cleaned = path.replace("^", "").replace("$", "")
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    for pref in ALLOWLIST_PATH_PREFIXES:
        if cleaned.startswith(pref) or pref.rstrip("/") in cleaned:
            return True
    return False


def test_api_routes_have_explicit_permissions():
    failures = []
    for path, pattern in _collect(get_resolver().url_patterns):
        if "api/" not in path and not path.startswith("api"):
            continue
        if _is_allowlisted(path):
            continue
        callback = pattern.callback
        view_cls = getattr(callback, "view_class", None) or getattr(callback, "cls", None)
        if view_cls is None:
            failures.append(f"function view not allowlisted: {path}")
            continue
        if not issubclass(view_cls, APIView):
            failures.append(f"non-APIView: {path} {view_cls}")
            continue
        perms = list(getattr(view_cls, "permission_classes", []) or [])
        if not perms:
            failures.append(f"no permission_classes: {path} {view_cls.__name__}")
            continue
        if any(p is AllowAny or p == AllowAny for p in perms):
            failures.append(f"AllowAny not allowlisted: {path} {view_cls.__name__}")
    assert not failures, "\n".join(failures)
