# SiteGuard

**AI safety audits for construction sites in Dubai: a multi-tenant SaaS built on Microsoft Foundry.**

Contractor companies sign up, invite their HSE team, add sites, and upload photos after each
walk-around. A Microsoft Foundry agent checks each photo for missing helmets and hi-vis vests,
other visible hazards, and the UAE summer midday break. It logs incidents that cite the rule they
break. Officers confirm or reject every finding, assign corrective actions, and approve a PDF report
that a second Foundry agent drafts.

- **Run it / deploy it:** [docs/foundry_guide.md](docs/foundry_guide.md) (step by step) · [SETUP.md](SETUP.md) (developer details)
- **Why SiteGuard vs Intenseye:** [docs/competitive_analysis.md](docs/competitive_analysis.md)
- **Design:** [docs/architecture.md](docs/architecture.md) · [docs/system_card.md](docs/system_card.md) · [docs/risk_register.md](docs/risk_register.md)

## Measured accuracy (gpt-5.2 on Microsoft Foundry)
Benchmark: 48 held-out workplace photos from Roboflow 100 "construction-safety" (CC BY 4.0), per photo
"at least one worker without …". Details: [eval/results/results.md](eval/results/results.md).

| Check | Precision | Recall | F1 |
|---|---|---|---|
| Missing vest | 86% | 75% | 0.80 |
| Missing helmet | 62% | 53% | 0.57 |

Live review of 22 further photos through the full app: missing vest 80% precision / 80% recall; 4 helmet
false alarms (white or unusual helmets read as bare heads, the known weak spot).

Presentation: [docs/SiteGuard_TeamNexus.pptx](docs/SiteGuard_TeamNexus.pptx), with the speaker script in [docs/presentation_script.md](docs/presentation_script.md) (also in the slides' speaker notes)

## Features
| | |
|---|---|
| Accounts | Company sign-up, email + password (argon2), roles owner/admin/officer/viewer, invite and reset links, several companies per user |
| Audits | Multi-photo upload, faces blurred and EXIF/GPS removed before storage, queued processing with live progress and retry |
| AI (Foundry) | `siteguard-auditor` agent: vision analysis, deterministic heat-rule tool, file search over the Dubai/UAE rule library, search over the company's own policies, incident logging · `siteguard-report-writer` agent: strict-JSON report draft |
| Review | Confirm or reject each incident, adjust severity, comments and history; findings the agent missed are added by a rule check |
| Follow-up | Corrective actions with assignee, due date, overdue tracking and evidence photos |
| Reports | Editable AI draft → officer approval → PDF with incidents, rules and blurred photos |
| Policies | Upload company HSE documents (PDF/DOCX/MD/TXT) into the company's private Foundry vector store |
| Measured accuracy | AI accuracy page: benchmark precision/recall on labelled photos, plus live precision/recall from officer confirm/reject decisions and "missed issue" entries |
| Admin | Dashboard, monthly photo quota, activity log, company settings |
| Ops | One-command Azure deploy, Key Vault + managed identity (no keys in code), Foundry tracing, backup and restore between labs |

## Stack
FastAPI · SQLAlchemy 2 + Alembic · PostgreSQL Flexible Server · Azure Blob + Queue Storage ·
Microsoft Foundry (Agent Service, Responses API, vector stores, evaluations, tracing) · React 19 +
TypeScript + Tailwind + TanStack Query · Azure Container Apps (web + worker) · GitHub Actions.

## Repo map
```
backend/app/
  main.py            API, security headers, serves the React build
  auth.py            sessions, CSRF, roles, rate limit
  models.py          database schema (multi-tenant: every row has org_id)
  routers/           auth, org/team, sites, audits+photos, incidents+actions, reports, rules, dashboard
  agents/            setup.py (creates Foundry assets), auditor.py (tool loop), reporter.py
  tools/             analyze_image, heat_rule, policies, incidents (the agent's function tools)
  services/          storage (Blob/Queue), pdf, policies (vector stores), common
  worker.py          queue consumer (Container App siteguard-worker)
  privacy.py         face blurring + metadata removal
backend/migrations/  Alembic
frontend/src/        React app (pages/, ui.tsx, api.ts)
infra/               deploy.sh, check_quota.sh, backup.sh, restore.sh, teardown.sh
data/rules/          built-in rule library (paraphrased Dubai/UAE rules)
eval/                PPE detection evaluation against labelled photos
tests/               29 backend tests (SQLite and PostgreSQL)
```
