# Architecture

```mermaid
flowchart TB
  user([HSE officers, admins, viewers<br/>of many companies]) -->|HTTPS| web
  subgraph aca[Azure Container Apps · managed identity · Key Vault secrets]
    web[siteguard-web<br/>FastAPI API + React SPA]
    worker[siteguard-worker<br/>queue consumer]
  end
  web --> pg[(PostgreSQL Flexible Server<br/>orgs, users, sites, audits, photos,<br/>incidents, actions, reports, activity)]
  web --> blob[(Blob Storage<br/>photos · evidence · policies · reports)]
  web -->|one message per photo| q[[Storage Queue photo-jobs]]
  q --> worker
  worker --> pg
  worker --> blob
  subgraph foundry[Microsoft Foundry project 'siteguard']
    aud[Agent siteguard-auditor]
    rep[Agent siteguard-report-writer]
    model[Model deployment gpt-4.1]
    vsr[(Vector store<br/>siteguard-rules)]
    vso[(Vector store per company<br/>policy documents)]
    aud --> model
    rep --> model
    aud -->|file_search| vsr
  end
  worker -->|Responses API + agent_reference<br/>runs function tools| aud
  worker -->|analyze_image: vision call| model
  worker -->|search_company_policies| vso
  web -->|draft report| rep
  web -->|index uploaded policies| vso
  web -. traces .-> appi[Application Insights<br/>= Foundry Tracing]
  worker -. traces .-> appi
```

## One photo, end to end
1. **Upload** (`POST /api/audits/{id}/photos`, officer role). Faces are blurred and EXIF/GPS removed
   (`privacy.py`). The monthly quota is checked. The JPEG goes to Blob `photos/<org>/<audit>/<photo>.jpg`,
   a `photos` row is committed, then a queue message `{photo_id}` is sent.
2. **Worker** picks up the message. It runs the auditor agent (`agents/auditor.py`):
   `responses.create(input=…, extra_body={"agent_reference": …})`. For each `function_call` it runs the
   tool for **that tenant only** (`tools/`) and returns `function_call_output` with `previous_response_id`.
   - `analyze_image` → model deployment, strict JSON schema
   - `check_heat_rule` → deterministic code, using the recorded capture time (never the model's copy)
   - `file_search` (inside Foundry) → built-in rules; `search_company_policies` → that company's store
   - `log_incident` → `incidents` row, status `pending`, cited rule
3. **Safety net**: possible midday-break non-compliance or a missing helmet or vest that the agent did not log is added
   with `source = rule_check`.
4. Retries: 3 attempts with back-off (queue visibility timeout). After that the photo is marked
   `failed` and the officer can retry it.
5. **Review**: officers confirm or reject each incident. A report can be drafted only when no photo
   is still processing and no incident is pending.
6. **Report**: the report-writer agent turns the confirmed incidents into strict JSON. The officer
   edits and approves it, then `services/pdf.py` renders the PDF into Blob `reports/`.

## Multi-tenancy and security
- Every tenant table has `org_id`. Every lookup goes through `routers/common.owned()`, which returns
  404 for another company's rows. Tests check isolation.
- Sessions: an HS256 JWT in an httpOnly, SameSite=Lax, Secure cookie, bound to one org. The
  token version is bumped on password change or reset.
- CSRF: every mutating `/api` request needs the `x-siteguard-csrf` header (middleware).
- Login rate limit; argon2id password hashes; single-use, hashed invite and reset tokens that expire.
- Content-Security-Policy and other security headers. Photos are served only through the API after
  an access check; Blob containers are private.
- Azure: user-assigned managed identity (Azure AI User, Blob/Queue Data Contributor, AcrPull, Key Vault get).
  The DB URL and session key are Key Vault references. There are no keys in code or images.

## Why these choices
| Choice | Reason |
|---|---|
| Foundry Agent Service for orchestration, tools in our backend | Foundry decides the steps and hosts the model, vector stores, tracing and evals. Tools need tenant data and must stay tenant-scoped |
| Foundry vector stores instead of a separate AI Search resource | Created and managed in the project, citations built in, one store per company for isolation |
| Queue + worker | Vision and agent runs take 10–60 s; uploads return at once and processing survives restarts |
| PostgreSQL | Relational SaaS data, transactions, reporting queries |
| Heat rule in code | A legal rule with exact boundaries: tested, deterministic |
| OpenCV face blurring | The Azure Face API is Limited Access, and SiteGuard never needs identity |
| Backup/restore scripts | The lab subscription is wiped after each session |
