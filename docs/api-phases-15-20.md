# API notes — Phases 15–20

Session auth + `X-Clinic-ID` unless noted. Confirm legal/medical/accounting items with professionals before production.

## 15 Staff
See `docs/api-phase-15.md`.

## 16 Reports
- `GET /api/reports/appointments|revenue|patients|inventory|laboratory/?from=&to=`
- `?format=csv` (audited) on appointments/revenue
- `GET /api/dashboard/` role-specific cards
- Clinic timezone for day bounds; small-group suppression on patient sex bands

## 17 Patient portal
Patients are **not** clinic members. Verify before access; responses avoid enumeration.
- `POST /api/portal/register/`
- `POST /api/portal/verify/` · `/verify/confirm/`
- `GET /api/portal/me/` · `/patients/<id>/` (+ prescriptions, verified lab, invoices)
- `POST /api/portal/data-requests/` · `/consents/withdraw/`
- Confirm guardian / DPDP rules with a privacy lawyer.

## 18 Notifications
Local default: Celery **eager** + **fake** provider (no Redis required on Windows).
Production Linux: Redis + Celery worker/beat.
India setup outside code: DLT SMS templates, WhatsApp Business opt-in.
- Dedupe via `dedupe_key`; opt-out and quiet hours respected
- Appointment booking still calls `queue_appointment_reminder` after commit

## 19 AI
Off until `clinic.ai_enabled`. Drafts only; clinician approve/reject.
- `POST /api/ai/notes/draft/` · `/outputs/<id>/approve|reject/` · `/transcribe/`
- Fake provider default; no tools; de-identify before provider call
- Written vendor terms + lawyer review before real patient data leaves the clinic

## 20 Hardening
- `config.settings.production`, `.env.production.example`, GitHub Actions CI
- See `docs/runbook.md`, `docs/dpdp-readiness.md`, `docs/go-live-checklist.md`
