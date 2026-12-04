"""
Routes under /api/ that may omit clinic membership permissions.
Every entry needs a reason. Adding AllowAny elsewhere must fail the matrix test.
"""

# path name or path regex prefix → reason
API_ALLOWLIST = {
    "api-health": "liveness probe, no PHI",
    "api-csrf": "issues CSRF cookie for SPA login",
    "api-login": "unauthenticated session login",
    "api-logout": "ends session; authenticated optional",
    "api-2fa-verify": "completes login after password",
    # Portal registration / verify start must not require clinic membership
    "portal-register": "patient self-registration",
    "portal-verify": "OTP start; must not enumerate patients",
    "portal-verify-confirm": "OTP confirm; uniform error messages",
}

ALLOWLIST_PATH_PREFIXES = (
    "/api/health/",
    "/api/auth/csrf/",
    "/api/auth/login/",
    "/api/auth/logout/",
    "/api/auth/2fa/",
    "/api/portal/register/",
    "/api/portal/verify/",
)
