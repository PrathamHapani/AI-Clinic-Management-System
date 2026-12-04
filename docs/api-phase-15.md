# API notes — Phase 15 Staff

All routes require session auth and `X-Clinic-ID`.

## Staff
- `GET /api/staff/` — admin: all; others: own profile
- `POST /api/staff/` — invite (clinic admin / `staff.manage`)
- `POST /api/staff/role/` — `{user_id, role}`
- `POST /api/staff/<user_id>/deactivate/` — immediate session flush; last admin blocked

## Shifts / attendance / leave
- `GET|POST /api/shifts/`
- `GET /api/attendance/` · `POST /api/attendance/check-in/` · `POST /api/attendance/check-out/`
- `GET|POST /api/leave/` · `POST /api/leave/<id>/approve|reject|cancel/`

Approved doctor leave creates availability exceptions and returns conflicting appointment ids (appointments are not auto-cancelled).
