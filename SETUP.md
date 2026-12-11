# Developer setup

For deploying and running in a lab, follow **[docs/foundry_guide.md](docs/foundry_guide.md)**.

## Local development (against real Azure resources)
SiteGuard has no offline mode. Your laptop uses the Foundry project, PostgreSQL and Storage that
`./infra/deploy.sh core` created (settings in `.env.azure`, your `az login` for Entra ID).
```bash
./dev.sh     # API :8000 (auto-reload) + worker + React dev server http://localhost:5173
```

## Tests (no Azure needed)
The tests replace Foundry, Blob and Queue with fakes that live only in `tests/`.
```bash
uv run pytest -q                                   # SQLite
TEST_DATABASE_URL=postgresql+psycopg://user@localhost:5432/db uv run pytest -q   # PostgreSQL
cd frontend && npm run build                       # type-check + production build
```

## Database migrations
```bash
cd backend
uv run alembic revision --autogenerate -m "describe change"   # after editing models.py
uv run alembic upgrade head
```

## Changing the agents or the rule library
Edit `backend/app/agents/setup.py` (instructions), `backend/app/tools/__init__.py` (tool schemas)
or `data/rules/*.md`, then:
```bash
cd backend && uv run python -m app.agents.setup          # new agent versions (+ new rules store)
```

## Configuration (`.env.azure`, written by deploy.sh; `.env` for overrides)
| Variable | Meaning |
|---|---|
| `FOUNDRY_PROJECT_ENDPOINT` | `https://<account>.services.ai.azure.com/api/projects/siteguard` |
| `MODEL_DEPLOYMENT` | e.g. `gpt-4.1` |
| `RULES_VECTOR_STORE_ID` | built-in rules vector store (agents/setup.py) |
| `DATABASE_URL` | `postgresql+psycopg://…?sslmode=require` |
| `STORAGE_BLOB_URL`, `STORAGE_QUEUE_URL` | Storage endpoints (Entra ID) |
| `JWT_SECRET` | session signing key (48+ chars) |
| `PUBLIC_URL` | base URL for invite/reset links |
| `MONTHLY_PHOTO_QUOTA` | free plan limit per company (default 500) |
| `COOKIE_SECURE` | `false` only for http://localhost |

## Operations
| Task | Command |
|---|---|
| Redeploy code | `./infra/deploy.sh app` |
| Logs | `az containerapp logs show -n siteguard-web -g ResourceGroup1 --tail 100` (or `siteguard-worker`) |
| Re-queue stuck photos | `cd backend && uv run python -m app.admin requeue-pending` |
| Back up / restore | `./infra/backup.sh` · `./infra/restore.sh backups/<ts>` |
| Evaluate PPE detection | `uv run python eval/run_eval.py` (see data/eval/README.md) |
