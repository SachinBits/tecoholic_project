#!/usr/bin/env bash
# Saves all SiteGuard data (PostgreSQL + all blobs) to backups/<timestamp>/.
# Run it BEFORE the lab ends. Needs pg_dump (brew install postgresql@17 or libpq).
set -euo pipefail
cd "$(dirname "$0")/.."
get() { grep "^$1=" .env.azure | head -1 | cut -d= -f2-; }
PGDUMP=$(command -v pg_dump || echo /opt/homebrew/opt/postgresql@17/bin/pg_dump)
DB_URL=$(get DATABASE_URL | sed 's|postgresql+psycopg://|postgresql://|')
ST=stsiteguard$(get SUFFIX)
OUT="backups/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT/blobs"
echo "==> Database"
"$PGDUMP" --format=custom --no-owner --no-privileges --file "$OUT/siteguard.dump" "$DB_URL"
for c in photos evidence policies reports; do
  echo "==> Blobs: $c"
  mkdir -p "$OUT/blobs/$c"
  az storage blob download-batch --account-name "$ST" --auth-mode login -s "$c" -d "$OUT/blobs/$c" -o none
done
echo "suffix=$(get SUFFIX) model=$(get MODEL_DEPLOYMENT) date=$(date -u +%FT%TZ)" > "$OUT/MANIFEST"
du -sh "$OUT"
echo "Backup saved in $OUT (contains customer data: keep it private, it is git-ignored)."
