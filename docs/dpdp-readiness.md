# DPDP readiness (engineering checklist)

This is engineering guidance, **not legal advice**. A privacy lawyer must review before real patient data is processed. Main DPDP obligations escalate from **13 May 2027**.

| Item | Status | Notes |
|---|---|---|
| Consent notices / versioned records | Partly done | `ConsentRecord` + portal withdraw |
| Access / correction / erasure / nomination requests | Partly done | Tracked in `DataRequest`; no auto-delete of clinical rows |
| Breach tooling (72h Board / CERT-In 6h) | Needs professional | Process + contacts required |
| Logs ≥ 1 year | Partly done | Audit append-only; retention job TBD |
| Processor contracts (host/SMS/WA/email/AI) | Needs professional | |
| Children's / guardian data | Partly done | Relationship field; legal confirm needed |
| AI external processing | Needs professional | Off by default; fake provider in tests |

Penetration test by a professional before go-live.
