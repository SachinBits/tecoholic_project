# What SiteGuard needs from Microsoft Foundry / Azure: step-by-step

> **LabOnDemand labs ("Prepare for an AI development project") allow ONLY Microsoft Foundry.**
> The lab's policy permits exactly one Foundry resource named `project<LabInstance>-resource`,
> one project `project<LabInstance>`, and a **gpt-5.2** deployment. It denies databases, storage
> and hosting. So in a lab, SiteGuard runs like this:
>
> | Part | Where |
> |---|---|
> | AI: agents, gpt-5.2, rule and policy vector stores | **Microsoft Foundry in the lab** (`./infra/deploy_lab.sh`) |
> | Web app, worker, PostgreSQL, photo/report files | **Your Mac** (`./dev.sh`, data in `.localdb/` and `data/files/`) |
>
> Your data stays on your Mac between labs. Only the Foundry part is rebuilt in each new lab
> (`deploy_lab.sh`, about 5 minutes). Company policy documents are re-indexed with
> `cd backend && uv run python -m app.admin reindex-policies`.
>
> ### Lab quick start (each lab session)
> 1. Start the lab. Then `! az logout; az login --use-device-code`. Sign in at microsoft.com/devicelogin
>    with the lab **email** and **TAP** (choose "Use your Temporary Access Pass").
> 2. `! ./infra/deploy_lab.sh`: creates the Foundry resource, project, gpt-5.2, your role, and the agents.
> 3. `! cd backend && uv run python -m app.admin reindex-policies` (only if companies uploaded policies before).
> 4. `./dev.sh` in a normal terminal, then open **http://localhost:5173** (API on :8010, database on :55433).
>
> The rest of this guide describes the **full Azure deployment** (`./infra/deploy.sh`) for a subscription
> without these restrictions, such as Azure for Students.

Everything in Azure is created by **one script** (`./infra/deploy.sh`). You do not create
resources by hand in the portal. You need to do four things: get a working subscription,
sign in, run the script, and back up before the lab ends.

---

## Part A: before you start (once)

1. **Tools on your Mac** (all already installed on this machine):
   ```bash
   brew install azure-cli uv node postgresql@17      # postgresql only for pg_dump/pg_restore
   ```
2. **Docker Desktop**: start it. It is only needed if the lab blocks cloud builds (`az acr build`).
3. In this folder: `uv sync && (cd frontend && npm install)`.

---

## Part B: every lab session (about 25 minutes)

### Step 1: start the lab and copy the sign-in details
1. Open the LabOnDemand lab **"Prepare for an AI development project"** and click **Launch**.
2. In the lab's **Instructions** pane, note the **Email address** (`User1-…@LODSPRODMCA.onmicrosoft.com`)
   and the **TAP** (Temporary Access Pass). The resource group is **ResourceGroup1**.
3. The timer shows about 60 minutes. Everything is deleted when it ends, so do Step 6 before then.

### Step 2: sign in to Azure from your Mac
In Claude Code, type (the `!` runs it in this session, so I can see the result):
```
! az logout; az login --use-device-code
```
1. A code appears. Open **https://microsoft.com/devicelogin** in your browser (a private window is best,
   so your own Microsoft account does not interfere).
2. Enter the code, then sign in with the **lab email**. When asked for a password, choose
   **"Use your Temporary Access Pass"** (or "Other ways to sign in") and paste the **TAP**.
3. Back in the terminal, pick the lab subscription if asked. Check it:
   ```
   ! az account show -o table
   ```
   The name should start with `MOC Subscription-lod…`.

> If you see `AADSTS130507 access pass could not be found`: the TAP belongs to an older or ended lab.
> Copy the TAP from the **current** lab's Instructions pane and sign in again.

### Step 3: check model quota (10 seconds)
```
! ./infra/check_quota.sh
```
You want a non-zero **limit** for `gpt-4.1` (or `gpt-4o`, `gpt-4.1-mini`). If everything is 0, try another region:
```
! ./infra/check_quota.sh swedencentral
! ./infra/check_quota.sh eastus2
```
Note the region that has quota. You will pass it as `MODEL_LOCATION` in Step 4.

### Step 4: deploy everything
A new lab is a new subscription, so first move the old settings file aside:
```
! mv .env.azure .env.azure.old 2>/dev/null; ./infra/deploy.sh
```
(or `MODEL_LOCATION=swedencentral ./infra/deploy.sh` if Step 3 pointed elsewhere).

What it creates in **ResourceGroup1**, in this order:

| # | What | Where you can see it |
|---|---|---|
| 1 | **Microsoft Foundry resource** `siteguard-ai-xxxxx` + **project** `siteguard` | ai.azure.com → your project |
| 2 | **Model deployment** `gpt-4.1` (or fallback), Global Standard | Foundry → Models + endpoints |
| 3 | **Storage**: blobs `photos`, `evidence`, `policies`, `reports` and the queue `photo-jobs` | Portal → Storage account |
| 4 | **Application Insights**, connected to the Foundry project | Foundry → Tracing |
| 5 | **PostgreSQL Flexible Server** `psql-siteguard-xxxxx` (Burstable B1ms) | Portal |
| 6 | **Key Vault** (DB URL, session key, App Insights) + **managed identity** with roles | Portal |
| 7 | Database tables (Alembic), then **vector store** `siteguard-rules` and agents **`siteguard-auditor`** and **`siteguard-report-writer`** | Foundry → Agents, Data/Vector stores |
| 8 | **Container Registry** + **Container Apps** `siteguard-web` and `siteguard-worker` | Portal |

At the end it prints **`SiteGuard is live at: https://siteguard-web.<…>.azurecontainerapps.io`**.

### Step 5: check it works
1. Open the URL and click **Start free** to create your company.
2. Add a site, start an audit and upload real site photos.
3. Within about 30–60 seconds each photo shows findings, the heat-rule check and incidents.
4. In **ai.azure.com** → project **siteguard**:
   - **Agents**: `siteguard-auditor` with 4 tools + file search, and `siteguard-report-writer`.
   - **Tracing**: one trace per photo, showing every tool call.
   - **Data / Vector stores**: `siteguard-rules`, plus one store per company that uploaded policies.
5. Health check: `curl https://<your-url>/api/health` must return `"ok": true`.

### Step 6: before the lab ends, back up
```
! ./infra/backup.sh
```
This saves the database and all photos, policies and reports to `backups/<timestamp>/` on your Mac.
Then let the lab expire, or run `./infra/teardown.sh`.

### Next lab: restore
Do Steps 1–4 again, then:
```
! ./infra/restore.sh backups/<timestamp>
```
This loads all companies, users, audits and incidents back. It also re-indexes each company's policy
documents into the new Foundry project. Users sign in with the same passwords.

---

## Part C: if something fails

| Message | What to do |
|---|---|
| `InsufficientQuota` / "No model could be deployed" | Step 3, then `MODEL_LOCATION=<region with quota> ./infra/deploy.sh` |
| `Could not assign 'Azure AI User'` | Your lab user is not Owner of ResourceGroup1. Ask the lab support or instructor for **Owner** (or **User Access Administrator**) on the group. Without it the app cannot call Foundry keylessly |
| PostgreSQL failed / `LocationIsOfferRestricted` | `PG_LOCATION=swedencentral ./infra/deploy.sh` (the database can live in another region) |
| `RequestDisallowedByPolicy` naming a resource type | The lab blocks that service. Send me the full message; the usual fallback is to run the app from your laptop with `./dev.sh` (still using Foundry, Postgres and Storage in Azure) |
| `az acr build` not allowed | Start Docker Desktop and run `./infra/deploy.sh app` again |
| 401/403 from Foundry right after deploy | Role assignments take 1–5 minutes. Wait, then `./infra/deploy.sh app` |
| `.env.azure belongs to another subscription` | `mv .env.azure .env.azure.old`, deploy, then restore your backup |

## Part D: what I may ask you for, and how to get it

| I ask for… | How you get it |
|---|---|
| "Paste the output of `az account show`" | Type `! az account show -o table` |
| "Which regions have quota?" | `! ./infra/check_quota.sh <region>` for `swedencentral`, `eastus2`, `uaenorth` |
| "Your role on the resource group" | `! az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv) -g ResourceGroup1 -o table` |
| "The Foundry project endpoint" | It is in `.env.azure` (`FOUNDRY_PROJECT_ENDPOINT`). Or in ai.azure.com → project → **Overview** → *Endpoint* |
| "A screenshot of Foundry Agents / Tracing" | ai.azure.com → your project → **Agents** (or **Tracing**) |
| "The worker logs" | `! az containerapp logs show -n siteguard-worker -g ResourceGroup1 --tail 100` |

Never paste the lab **password** or **TAP** into chat. Type it only in the Microsoft sign-in page.
