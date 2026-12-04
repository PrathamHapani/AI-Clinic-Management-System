#!/usr/bin/env bash
# Daily logical backup. Encrypt and copy off-box. Restore drill required.
set -euo pipefail
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT_DIR=${BACKUP_DIR:-/var/backups/clinic}
mkdir -p "$OUT_DIR"
pg_dump "$DATABASE_URL" -Fc -f "$OUT_DIR/clinic_$STAMP.dump"
# Example: gpg --symmetric --cipher-algo AES256 "$OUT_DIR/clinic_$STAMP.dump"
echo "Wrote $OUT_DIR/clinic_$STAMP.dump"
