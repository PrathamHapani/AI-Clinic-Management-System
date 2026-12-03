# API notes — Phases 9–14

All routes require session auth and `X-Clinic-ID` unless noted.

## Phase 9 Appointments
See `docs/api-phase-9.md`.

## Phase 10 EMR
See `docs/api-phase-10.md`.

## Phase 11 Prescriptions
- `POST /api/prescriptions/` draft with items
- `POST /api/prescriptions/<id>/issue/` (`acknowledge_allergy_warnings`)
- `POST /api/prescriptions/<id>/revise|cancel|pdf/`

## Phase 12 Laboratory
- `GET/POST /api/lab/tests/`
- `GET/POST /api/lab/orders/`
- `POST /api/lab/orders/<id>/collect-sample|verify/`
- `POST /api/lab/order-items/<id>/enter-results/`
- Doctors may see unverified results labelled `preliminary=true`.

## Phase 13 Billing
Rounding: each line amount/tax quantized to 2 dp half-up, then invoice totals.
Confirm GST split (CGST/SGST/IGST) and invoice format with an accountant before production.
- `GET/POST /api/billing/services/`
- `GET/POST /api/invoices/` + `issue|void|charges`
- `POST /api/payments/` / `POST /api/refunds/` (idempotency_key required)
- `GET /api/billing/summary/?invoice=`

## Phase 14 Pharmacy / inventory
Confirm Schedule H/H1/X and register rules with a pharmacist before real use.
- `GET/POST /api/inventory/items|suppliers/`
- `POST /api/inventory/purchase-orders/` + `/receive/`
- `GET /api/inventory/low-stock|expiring/`
- `POST /api/pharmacy/dispense/`

## Disclaimers
- GST line rounding is half-up to 2 dp; CGST/SGST/IGST split and legal invoice format need accountant sign-off.
- Pharmacy schedule / register rules are configurable hints only — not legal advice.
- Demo seed data is synthetic. Production use of personal health data must meet DPDP Act obligations; this codebase is not a compliance certification.
