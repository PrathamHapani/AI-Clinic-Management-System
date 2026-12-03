# Phase 9 — Appointments API

Clinic header required on all routes: `X-Clinic-ID: <clinic-uuid>`.
Session auth + CSRF for unsafe methods.

## Roles
| Action | ClinicAdmin | Doctor | Reception | Nurse |
|--------|-------------|--------|-----------|-------|
| Manage availability / book / cancel / reschedule | yes | yes | yes | no |
| View queue / slots | yes | yes | yes | yes |
| Check-in | yes | yes | yes | yes |

## Endpoints
- `GET/POST /api/doctors/availability/`
- `GET/POST /api/doctors/availability-exceptions/`
- `GET /api/appointments/slots/?doctor=&date=YYYY-MM-DD`
- `GET/POST /api/appointments/`
- `GET /api/appointments/today/?doctor=`
- `GET /api/appointments/<id>/`
- `POST /api/appointments/<id>/check-in|start|complete|cancel|no-show|reschedule/`

## Example book
```json
POST /api/appointments/
{
  "patient_id": "...",
  "doctor_id": "...",
  "starts_at": "2026-12-04T10:00:00+05:30",
  "ends_at": "2026-12-04T10:15:00+05:30",
  "reason": "Follow-up"
}
```

Overlap of active non-overbooked appointments is blocked by a PostgreSQL exclusion constraint (`btree_gist`). Adjacent slots (end = next start) are allowed.
