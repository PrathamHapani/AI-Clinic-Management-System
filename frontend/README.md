# AI Clinic — Frontend

React 19 + Vite + Tailwind CSS 4 staff and patient-portal UI for the Django clinic API.

## Run

```bash
npm install
npm run dev
```

Vite proxies `/api` → `http://127.0.0.1:8000`. Start the Django server separately.

## Scripts

- `npm run dev` — development server
- `npm run build` — production bundle
- `npm run test:run` — Vitest unit tests
- `npm run lint` — oxlint

## Auth & security notes

- Session cookies + CSRF (`X-CSRFToken`)
- Clinic scope via `X-Clinic-ID` (clinic id kept in `sessionStorage` only — not PHI)
- No JWT; no patient names/MRN in `localStorage`
- Role checks in the UI are convenience only; the API enforces authorization
