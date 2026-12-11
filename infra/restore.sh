#!/usr/bin/env bash
# Restores a backup into the CURRENT deployment (run ./infra/deploy.sh core first).
#   ./infra/restore.sh backups/20261211-180000
set -euo pipefail
cd "$(dirname "$0")/.."
DIR="${1:?usage: infra/restore.sh backups/<timestamp>}"
get() { grep "^$1=" .env.azure | head -1 | cut -d= -f2-; }
PGRESTORE=$(command -v pg_restore || echo /opt/homebrew/opt/postgresql@17/bin/pg_restore)
DB_URL=$(get DATABASE_URL | sed 's|postgresql+psycopg://|postgresql://|')
ST=stsiteguard$(get SUFFIX)
read -r -p "This REPLACES all data in the current deployment with $DIR. Continue? [y/N] " ok
[ "$ok" = "y" ] || exit 0
echo "==> Database"
"$PGRESTORE" --clean --if-exists --no-owner --no-privileges --dbname "$DB_URL" "$DIR/siteguard.dump"
(cd backend && uv run alembic upgrade head)   # in case the backup is from an older schema
for c in photos evidence policies reports; do
  if [ -d "$DIR/blobs/$c" ] && [ -n "$(ls -A "$DIR/blobs/$c")" ]; then
    echo "==> Blobs: $c"
    az storage blob upload-batch --account-name "$ST" --auth-mode login -d "$c" -s "$DIR/blobs/$c" --overwrite -o none
  fi
done
echo "==> Re-indexing company policy documents in the new Foundry project"
(cd backend && uv run python -m app.admin reindex-policies)
(cd backend && uv run python -m app.admin requeue-pending)
echo "Restore complete."
