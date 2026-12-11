#!/usr/bin/env bash
# Run SiteGuard on this Mac.
#   Lab mode (default when .env.azure has no STORAGE_BLOB_URL): Microsoft Foundry in the lab
#   (./infra/deploy_lab.sh), PostgreSQL + files on this Mac.
#   Full Azure mode: everything from ./infra/deploy.sh.
# Opens http://localhost:5173 (React dev server) → API :8010 → worker. Ports: SG_DB_PORT, SG_API_PORT.
set -euo pipefail
cd "$(dirname "$0")"
DB_PORT=${SG_DB_PORT:-55433}; API_PORT=${SG_API_PORT:-8010}
export VITE_API_PORT=$API_PORT
[ -f .env.azure ] || { echo "No .env.azure: run ./infra/deploy_lab.sh first (docs/foundry_guide.md)."; exit 1; }
PGBIN=$(dirname "$(command -v pg_ctl || echo /opt/homebrew/opt/postgresql@17/bin/pg_ctl)")
LOCAL_ENV=.env.local

if ! grep -q '^STORAGE_BLOB_URL=' .env.azure; then
  # ---- local PostgreSQL in .localdb (port $DB_PORT) + files in data/files ----
  if [ ! -d .localdb ]; then
    echo "==> Creating local PostgreSQL in .localdb"
    "$PGBIN/initdb" -D .localdb -U siteguard --auth=trust >/dev/null
  fi
  "$PGBIN/pg_ctl" -D .localdb status >/dev/null 2>&1 || \
    "$PGBIN/pg_ctl" -D .localdb -o "-p $DB_PORT -k /tmp" -l .localdb/server.log start >/dev/null
  until "$PGBIN/pg_isready" -h localhost -p $DB_PORT >/dev/null 2>&1; do sleep 0.5; done
  "$PGBIN/psql" -h localhost -p $DB_PORT -U siteguard -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='siteguard'" | grep -q 1 || \
    "$PGBIN/createdb" -h localhost -p $DB_PORT -U siteguard siteguard
  if [ ! -f "$LOCAL_ENV" ]; then
    { echo "STORAGE_BACKEND=local"
      echo "DATABASE_URL=postgresql+psycopg://siteguard@localhost:$DB_PORT/siteguard"
      echo "JWT_SECRET=$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')"
      echo "COOKIE_SECURE=false"
      echo "PUBLIC_URL=http://localhost:5173"
      echo "TRACING=false"; } > "$LOCAL_ENV"
    chmod 600 "$LOCAL_ENV"
  fi
fi

uv sync -q
(cd frontend && [ -d node_modules ] || npm install --silent)
(cd backend && uv run alembic upgrade head)
uv run uvicorn app.main:app --app-dir backend --port $API_PORT & API=$!
uv run python backend/run_worker.py & WORKER=$!
trap 'kill $API $WORKER 2>/dev/null' EXIT
until curl -sf localhost:$API_PORT/api/health >/dev/null; do sleep 1; done
echo "==> $(curl -s localhost:$API_PORT/api/health)"
echo "==> Open http://localhost:5173"
cd frontend && npm run dev
