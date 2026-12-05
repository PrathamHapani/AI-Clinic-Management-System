# Manual / future Playwright smoke

Playwright is not installed in this pass. Use this checklist until automated e2e lands.

1. Start Django on `:8000` and `npm run dev` on `:5173`
2. Open `/login`, sign in with a seeded staff user
3. Confirm dashboard loads and clinic switcher lists memberships
4. Open Patients — list returns rows (or empty state)
5. Open a role-gated page without permission — warning alert
6. Open `/portal` — register and verify screens render
7. Confirm Network tab: mutating calls send `X-CSRFToken` and `X-Clinic-ID`
