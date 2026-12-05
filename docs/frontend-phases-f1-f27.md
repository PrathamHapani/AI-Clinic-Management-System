# Frontend phases F1–F27 — delivery report

Implemented under `frontend/` against the existing Django session API.

## Stack

- React 19, Vite 8, JavaScript (no TypeScript)
- Tailwind CSS 4 (`@tailwindcss/vite`)
- React Router 7, TanStack Query 5, React Hook Form + Zod
- Radix primitives, Recharts, Lucide, Vitest + Testing Library

## Phase coverage

| Phase | Status | Notes |
|------|--------|-------|
| F1–F3 Scaffold | Done | Vite app, Tailwind theme (blue `#2563EB`, teal `#0D9488`, Inter), `/api` proxy, Vitest |
| F4 apiClient | Done | credentials, CSRF, `X-Clinic-ID`, `ApiError`, clinic id in `sessionStorage` only |
| F5–F6 Auth | Done | Login, 2FA verify, `/me`, clinic switcher, guards |
| F7–F8 UI + layout | Done | Button/Input/Table/etc., staff sidebar layout |
| F9 Dashboard | Done | `/api/dashboard/` cards |
| F10 Patients | Done | List/search/create/detail |
| F11 Appointments | Done | Today queue + lifecycle actions |
| F12 Encounters | Done | List/create/detail, vitals, sign |
| F13 Prescriptions | Done | Draft + issue |
| F14 Lab | Done | Orders, collect, verify |
| F15 Billing | Done | Invoices, issue, payments + idempotency key |
| F16 Pharmacy/Inventory | Done | Dispense + items/low/expiring |
| F17 Staff | Done | Invite/list/deactivate |
| F18 Reports | Done | Charts + CSV link |
| F19 Notifications | Done | Info page (no inbox API on backend) |
| F20 Portal | Done | Register / verify / me / consent withdraw |
| F21 AI | Done | Draft + approve/reject; respects `ai_enabled` |
| F22 a11y | Partial | Labels, focus-visible, `sr-only`, nav aria; not a full WCAG audit |
| F23 Errors | Done | `ErrorBoundary`, query/mutation alerts |
| F24 E2E | Deferred | Playwright not installed; smoke checklist below |
| F25 Build | Done | `npm run build` |
| F26 Report | Done | This document |
| F27 Commits | Pending user request | Commit when asked |

## How to run

```bash
# terminal 1
cd backend && python manage.py runserver

# terminal 2
cd frontend && npm install && npm run dev
```

Open `http://127.0.0.1:5173/login`.

## Manual smoke checklist

1. CSRF cookie set after visiting login
2. Staff login → dashboard with clinic switcher
3. Patients list loads with `X-Clinic-ID`
4. Role-gated nav hides staff/AI for reception-only users
5. Portal register/verify pages render (OTP may fail in fake provider mode)
6. Production build: `npm run build`

## Known gaps / security reminders

- Backend OTP not delivered in demo; portal verify may stall
- UI role gates are not security boundaries
- Notifications have no list API
- Some create forms take raw UUIDs (patient/doctor/encounter) for speed — pickers can be added later
- Confirm GST, pharmacy schedule rules, and DPDP obligations before real PHI

## Tests

```bash
cd frontend && npm run test:run
```

Covers apiClient headers, permissions helpers, and LoginPage render.
