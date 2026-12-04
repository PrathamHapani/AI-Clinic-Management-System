# Go-live checklist

- [ ] Production settings pass `manage.py check --deploy`
- [ ] Separate migration owner DB role vs app role (no BYPASSRLS)
- [ ] Backups encrypted + restore drill recorded
- [ ] Redis + Celery worker/beat on Linux
- [ ] HTTPS, HSTS, secure cookies
- [ ] SMS DLT / WhatsApp Business setup completed outside app
- [ ] Privacy lawyer sign-off; AI kept off or contracted
- [ ] Staff trained on deactivate / break-glass audit

## Not in version 1
Inpatient beds, insurance claims, teleconsultation, lab instrument HL7/ASTM, ABDM.
