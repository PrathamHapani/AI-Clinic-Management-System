# Phase 10 — EMR API

Header: `X-Clinic-ID`. Clinical access: doctor (`clinical.manage`), nurse limited (`clinical.view_limited` — vitals + read).

## Endpoints
- `GET/POST /api/encounters/`
- `GET/PATCH /api/encounters/<id>/`
- `POST /api/encounters/<id>/sign/` (doctor only; locks note)
- `POST /api/encounters/<id>/addenda/` `{ "text": "..." }`
- `POST /api/encounters/<id>/vitals/`
- `POST /api/encounters/<id>/diagnoses/`
- `GET /api/patients/<id>/history/`
- `POST /api/documents/` multipart `file` + `patient_id`
- `GET /api/documents/<id>/download/`

Signed encounters cannot change clinical fields (service + DB trigger). Corrections use addenda only.
Files live under `backend/private_media/` (not web-served).
