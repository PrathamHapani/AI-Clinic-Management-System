# Security gap report (Steps A–H)

Fake data only. **Do not use real patient data** until privacy-lawyer review, DPDP processes, professional pen-test, SMS DLT / WhatsApp registration, and AI vendor contracts are done.

| Gap | Status | Proof |
|-----|--------|-------|
| RLS missing on some clinic tables | **Closed** | Migration `core.0004_...`; `test_every_clinic_owned_table_has_force_rls_and_policy`, `test_extra_clinic_tables_have_rls` |
| App role sees other clinics / no context | **Closed** (when `SET ROLE clinic` / runtime `clinic_app`) | `test_app_role_without_context_sees_zero_rows_on_clinic_tables`, `test_app_role_cannot_read_or_write_other_clinic_with_raw_sql` |
| App still often connects as `postgres` locally | **Partly closed** | Docs + `MIGRATION_DATABASE_URL` / `DJANGO_USE_MIGRATION_DATABASE`; you must point `DATABASE_URL` at `clinic_app` and transfer ownership (see `docs/database-roles.md`) |
| Append-only tables writable | **Closed** for listed tables | `test_append_only_tables_reject_update_delete_as_app_role` + audit trigger |
| Endpoint permission classes | **Closed** (allowlist) | `test_api_routes_have_explicit_permissions` |
| Role × clinic matrix | **Partly closed** | `test_matrix_patients_list_by_role`, platform admin / anonymous / IDOR patient UUID; expand to every route over time |
| Audit on patient reads | **Closed** for patient detail | `test_patient_detail_read_is_audited_without_secrets` |
| Upload fail-safe scan | **Closed** (fake scanner) | `test_infected_not_downloadable`, `test_pending_not_downloadable`, type/size/path tests |
| ClamAV on Windows | **Needs professional / Linux prod** | Interface ready; daemon on Ubuntu |
| N+1 / pagination | **Partly closed** | Paginated patients/appointments/invoices/Rx/lab/stock; `test_patient_list_query_budget` |
| Locust load test | **Not run** | Optional; not executed in this pass |
| `check --deploy` | **Partly closed** | Production settings present; run with temp env vars (Step G) |
| Privacy lawyer / DPDP / pen-test / DLT / AI contracts | **Needs professional** | Outside code |

## Outside code (must stay blocked for real PHI)

1. Privacy lawyer review (consent, guardians, AI, processors).
2. DPDP operational processes (breach 72h / CERT-In 6h).
3. Professional penetration test.
4. SMS DLT + WhatsApp Business registration.
5. Written AI vendor terms before any identifiable data leaves the clinic.
