# SiteGuard Dubai: presentation script

Team Nexus · deck: `docs/SiteGuard_TeamNexus.pptx`

**Length:** about 21 minutes: 15 minutes of slides and 5½ minutes of live demo, then Q&A. If your slot is 15 minutes, see "Cutting to 15 minutes" at the end.

**Speakers:**
- **M1** opens and runs the problem part and the demo.
- **M2** covers responsible AI and helps with the demo.
- **M3** covers architecture, tech stack and results.

Change the names to suit your team. Each block is written to be read aloud at a normal pace (about 130 words a minute). *Stage directions are in italics.* This script is also in each slide's speaker notes (PowerPoint → Slide Show → Presenter View).

**Where the live demo goes:** after slide 8. Slide 16 (demo plan) is hidden; it's the run of show for your team.

**Naming:** say "Azure AI Foundry" (or just "Foundry" once it's been introduced).

---

## Slide 1: Title (M1, 0:40)

"Good morning. We're Team Nexus, and this is **SiteGuard Dubai**: an AI safety copilot for construction sites, built on **Azure AI Foundry**.

An HSE officer walks a site and takes photos. SiteGuard checks them for missing helmets and vests, and for outdoor work during the UAE midday break. It cites the rule behind every finding and turns the officer's decisions into a signed-off report the same day.

The AI suggests and the officer decides. And all of the AI runs on Foundry: the agents, the gpt-5.2 model, the rule search and the evaluations.

What you see on screen is the real product, not a mock-up."

## Slide 2: The problem (M1, 1:00)

"Three problems.

First, **heat**. From 15 June to 15 September, UAE law bans outdoor work in direct sun between 12:30 and 15:00, and officers have to check this across several sites a day.

Second, **PPE checks are done by eye**: helmets and hi-vis vests are checked against a paper checklist. Things get missed, and there's little evidence afterwards.

Third, **reporting is slow**: reports are written by hand at the end of the day, and corrective actions are chased by email.

Our user is the HSE officer of a mid-size Dubai contractor. Today they use a paper checklist and a supervisor's signature. We don't replace that process; we make it faster and better evidenced."

## Slide 3: The flow (M1, 0:50)

"The whole flow, in five steps.

1. The officer uploads photos after the walk-around.
2. A privacy filter blurs faces and removes GPS data before anything is stored or sent to a model.
3. Our **Foundry agent** analyses each photo: PPE, the midday-break window and other hazards, each with a cited rule.
4. The officer confirms or rejects each finding, and can add anything the AI missed.
5. Corrective actions get owners and due dates, and an AI-drafted PDF report is ready the same day.

All measured on gpt-5.2 in Foundry: about 6 seconds for the vision step, about 35 seconds for a full agent run. And **zero** findings are filed without an officer's decision."

## Slide 4: What the officer sees (M1, 0:45)

"This is a real screenshot from the running app: a roadworks photo taken on 14 July at 13:10.

The Foundry agent counted 4 workers, all 4 without a helmet. Because 13:10 falls inside the ban window, it raised a **possible midday-break non-compliance**: a schedule check, not a claim that anyone has heat stress.

Each finding cites its rule, here DM-PPE-01 and UAE-MIDDAY-BREAK-01, retrieved by **Foundry file search**. And every incident stays **pending** until the officer confirms or rejects it."

## Slide 5: Three AI capabilities on Foundry (M3, 1:00)

"The brief asked for three AI capabilities. All three live in one Azure AI Foundry project.

**One: multimodal vision.** A gpt-5.2 deployment from **Foundry Models** reads the privacy-filtered photo and returns strict JSON: workers, missing helmets and vests, outdoor or not, and other hazards.

**Two: an agent with custom tools.** The `siteguard-auditor` agent in **Foundry Agent Service** has four function tools: analyze image, check heat rule, search company policies and log incident. A second Foundry agent, the report writer, drafts the audit report as strict JSON.

**Three: retrieval with citations.** A **Foundry vector store** holds the Dubai and UAE rules, and every customer company gets its own private Foundry vector store for its own policies. That's why every incident carries a rule ID."

## Slide 6: Architecture (M3, 1:10)

"The architecture, with Azure AI Foundry at the core.

The officer uses a browser or phone. `siteguard-web` is a FastAPI API that also serves the React app. It stores data in PostgreSQL, and blurred photos and PDFs in storage.

Each photo becomes a job on a queue. `siteguard-worker` picks it up and calls the auditor agent through the **Foundry Responses API**. When the agent calls one of our function tools, that code runs in **our** backend and only sees **that company's** data. File search runs inside Foundry. The web app also calls Foundry directly, to draft reports with the report-writer agent and to index company policies.

Around it are Key Vault and managed identity, so there are no keys in code, plus Container Apps, Application Insights feeding **Foundry Tracing**, and GitHub Actions."

## Slide 7: Tech stack (M3, 1:00)

"Our tech stack is one Python app, with Azure AI Foundry for every AI step. The rows marked with a star run on Foundry.

- **AI agents:** Foundry Agent Service hosts both agents, the auditor and the report writer.
- **AI model:** gpt-5.2 from the Azure AI Foundry model catalog, for vision and reasoning.
- **Agent calls:** go through the Foundry Responses API, with our four function tools, using the azure-ai-projects SDK.
- **Rule search:** Foundry vector stores with file search, with one private store per company.
- **Evaluation:** our benchmark is logged in Foundry Evaluations.
- **Monitoring:** Foundry Tracing through Application Insights, plus the default guardrails on the model.

Around Foundry:
- **Backend:** Python and FastAPI, with SQLAlchemy and Alembic migrations, and a queue worker.
- **Data:** PostgreSQL and Azure Storage for files and the queue.
- **Frontend:** React and TypeScript with Vite and Tailwind, served by the same FastAPI app.
- **Privacy:** OpenCV's YuNet model blurs faces.
- **Security:** Entra ID and a managed identity, so there are no keys, plus Key Vault.
- **Hosting and tests:** Docker, Azure Container Apps and GitHub Actions running 34 tests."

## Slide 8: One photo, end to end (M3, 0:50)

"This is what the Foundry agent actually did for that roadworks photo, from its trace.

1. **analyze_image**: 4 workers, 4 without helmets, outdoors.
2. **check_heat_rule**: 13:10 on 14 July is inside the ban window. That's plain code, not the model, and the time comes from the officer, never the model.
3. **file_search** and **search_company_policies** retrieved the two rules.
4. **log_incident**, three times: three pending incidents.
5. A **safety net** re-runs the deterministic checks, so a rule-based issue is never silently missed.

35 seconds on gpt-5.2. Now let's show it live."

---

## Live demo (M1 drives, M2 narrates, 5:30)

*Have ready: the Azure AI Foundry project and agents set up (docs/foundry_guide.md), the app running, signed in as the officer of the demo company, three photos on the desktop (compliant, missing helmet, outdoor work in July around 13:00), and the Foundry portal open on the project's Agents page.*

| Time | Do | Say |
|---|---|---|
| 0:00 | Dashboard | "The officer's dashboard: open incidents by severity, incidents per site, overdue actions and this month's photo quota." |
| 0:20 | **Audits → New audit**, pick a site, drop in 3 photos, set the capture time on the heat photo | "A new site visit. We upload three photos from the walk-around. This one has no time in its file, so the officer enters it: 14 July, 13:10." |
| 0:50 | Progress bars move | "Each photo is now a job in the queue, and the worker is calling our Foundry agent right now. The photos are already blurred." |
| 1:30 | Open the missing-helmet photo | "Findings: workers counted, missing helmets, and the rule each one cites. Here's the agent's own explanation, and the tool calls it made." |
| 2:00 | Open the heat photo, point at the scope note | "The midday-break flag. Read the wording: possible non-compliance with the work schedule. It says nothing about any worker's health." |
| 2:30 | **Confirm** two incidents, **Reject** one, then **Add an issue the AI missed** | "The officer decides: confirm, confirm, and this one's a false alarm, so reject. And here's something the AI missed, added by hand. Each decision feeds the live accuracy numbers." |
| 3:10 | Assign a corrective action with an owner and due date | "A corrective action with an owner and a due date. Overdue actions show on the dashboard." |
| 3:40 | **Draft report** → edit a line → **Approve** → download the PDF | "Every incident is decided, so the Foundry report-writer agent drafts the report. The officer edits it, approves it, and the PDF is ready." |
| 4:30 | Foundry portal → **Agents → siteguard-auditor** | "And here's the agent in Azure AI Foundry: its instructions, its four tools and the rule library it searches." |
| 5:10 | Back to slides | "So does it actually work well? Let's look at what we built in, then the numbers." |

**If anything fails:** say "Let's switch to the recording from our rehearsal" and play it. Don't debug live.

---

## Slide 9: Midday-break flag scope (M2, 0:55)

*This answers the professor's comment directly.*

"In our review we were told: *a midday-break flag is not proof of individual heat stress.* We agree, and we changed the product to say so.

**What SiteGuard checks:** whether the capture time is inside 12:30 to 15:00, between 15 June and 15 September, with workers visibly working outdoors. Exempt work is flagged for the officer to confirm.

**What it cannot know:** whether any individual worker has heat stress. It can't see hydration, acclimatisation, rest or workload, or the shade, humidity and real exposure on site.

So the product says exactly this, and so do both Foundry agents' instructions: *possible midday-break non-compliance*, a work-schedule check, not evidence of heat stress. Heat illness is judged by people on site."

## Slide 10: Responsible by design (M2, 0:55)

"Six controls, all built in.

- **Privacy first.** Faces are blurred and GPS data removed before storage or any model call.
- **Human in the loop.** Every AI finding needs an officer's decision, and rejected findings never reach a report.
- **Grounded and cited.** Every incident cites a rule, retrieved by Foundry file search.
- **Tenant isolation.** Every record carries the company ID, and each company has its own Foundry vector store. Our tests check this.
- **No keys in code.** Managed identity, Key Vault and Entra ID sign-in to Foundry.
- **Honest metrics.** Precision and recall are measured and shown in the app.

These findings are for safety coaching, not for disciplining workers."

## Slide 11: Compared with camera-based monitoring (M1, 1:00)

*Second review comment.*

"We were also asked how we compare with Intenseye, which detects missing hard hats and vests from CCTV.

- **What you need.** Camera platforms need CCTV and are priced per camera. SiteGuard needs a phone and the walk-around the officer already does.
- **Where it fits.** Cameras suit fixed facilities. Construction sites change every week.
- **Local compliance.** We check the UAE midday-break window and cite Dubai and UAE rules and company policies.
- **Finding to paperwork.** Officer sign-off goes straight to actions and a same-day PDF.
- **Trust and privacy.** Measured accuracy in the product, and no continuous recording.

To be fair, camera platforms are stronger at real-time, continuous detection. The two can work together."

## Slide 12: Measured accuracy (M3, 1:15)

*Third review comment: show measured precision and recall.*

"These are measured numbers, not claims.

We used the public Roboflow 100 *construction-safety* dataset. We ran held-out photos through the same Foundry model and prompt as the product, compared the output with the human labels, and logged the run in **Foundry Evaluations**. That's 48 photos: 17 with a missing helmet and 24 with a missing vest.

- **Missing vest:** 86% precision, 75% recall. That's solid.
- **Missing helmet:** 62% precision, 53% recall. That's weaker, and we say so.

The vision step took 6.3 seconds per photo, and the worker count was off by 0.4 on average.

Two classroom photos labelled 'no helmet' were excluded as not being workplaces. Including them, helmet recall is 47%. We report both numbers."

## Slide 13: Live review and lessons (M3, 1:00)

"We also ran 22 new photos through the **full app** and decided each finding as an officer would. Confirm counts as correct, reject as a false alarm, and an added issue as a miss.

- **Missing vest:** 8 confirmed, 2 rejected and 2 missed: 80% precision and 80% recall. That recall is an upper bound, since it only counts recorded misses.
- **Missing helmet:** 4 false alarms.

Three lessons:
1. White or unusual helmets are sometimes read as bare heads. That's our next fix.
2. Public labels are noisy, so we exclude bad ones openly.
3. The review loop works: false alarms are rejected before any report."

## Slide 14: Deployment on Azure (M3, 0:40)

"Deployment is one command. `deploy.sh` creates the Azure AI Foundry resource and project, the gpt-5.2 deployment, both agents and the rule library. It also creates PostgreSQL, storage, the two Container Apps, Key Vault and Application Insights connected to Foundry Tracing.

To keep it healthy we have:
- 34 automated tests and GitHub Actions on every push.
- Database migrations.
- A health check that covers the database, storage, queue and the Foundry agents.
- Backup and restore scripts.

And it's keyless: the app signs in to Azure AI Foundry with Entra ID and a managed identity."

## Slide 15: Cost on Azure (M3, 0:50)

"What does it cost? We measured it rather than guessed.

A full Foundry agent run on one photo uses about 15,000 input tokens and 800 output tokens. At gpt-5.2 list prices that's about **4 cents a photo**.

For one company auditing 500 photos a month, the whole platform costs about **$90 a month**. About $20 of that is the AI. The rest is hosting, and the biggest part is the two Container Apps.

Because the hosting is shared, ten companies bring it down to about **$28 per company per month**. These are Azure list prices, and anyone can check them in the Azure pricing calculator."

## Slide 16: Demo plan (hidden)

*Run of show for the team. Hidden during the presentation.*

## Slide 17: Future work (M1, 0:45)

"Five things next.

1. **Raise helmet recall** with few-shot examples and helmet-colour guidance, re-tested in Foundry Evaluations.
2. **A field pilot**: one contractor, two sites, four weeks.
3. **Production hosting on Azure** with our deploy script.
4. **An Arabic and Urdu interface** for site teams, using Azure AI Translator.
5. **More hazards**: harnesses, scaffold tags and edge protection."

## Slide 18: Thank you (M1, 0:30)

"To sum up: SiteGuard turns the photos an officer already takes into cited, officer-approved incidents and a same-day report. It's built on Azure AI Foundry, and its accuracy is measured and published inside the product.

The code is on GitHub. Thank you, and we're happy to take questions."

---

## Cutting to 15 minutes

- **Demo:** cut to 4 minutes. Skip the corrective action and the Foundry portal step.
- **Slide 8 (agent run):** one sentence: "The demo will show this live."
- **Slides 14 (deployment), 15 (cost) and 7 (tech stack):** 20 seconds each, on the headline only.

---

## Likely questions: short answers

**"Why not just use YOLO / a trained detector?"**
A detector would likely beat us on helmet recall, and trying one from the Foundry model catalog is on our roadmap. But a detector only gives boxes. We also need reasoning: is the work outdoors, is it inside the ban window, which rule applies, and a written explanation. A detector can become one more tool for the agent.

**"Why Azure AI Foundry and not calling a model API directly?"**
Foundry gives us managed agents with versioned instructions and tools, vector stores and file search for citations, evaluations to measure each change, tracing, content filters and Entra ID sign-in, all in one project. Without it we'd have to build each of those ourselves.

**"What does it cost to run on Azure?"** (details: docs/cost_estimate.md)
We measured it. A full Foundry agent run uses about 15,000 input and 800 output tokens, so about **4 cents a photo** at gpt-5.2 list prices. One company auditing 500 photos a month is about **$90 a month** all-in: roughly $20 of AI, and the rest is Container Apps, PostgreSQL and storage. With ten companies that drops to about **$28 per company**, because the infrastructure is shared. We built the estimate from Azure's published prices, and it can be checked in the Azure pricing calculator.

**"Is gpt-5.2 too slow or expensive per photo?"**
About 25 seconds for the full agent run, and about 4 cents. An audit is a few dozen photos, not a video stream, so cost scales with audits, not cameras. The Batch API would halve the token price for audits that aren't urgent.

**"What if the photo's time is wrong?"**
The time comes from the photo's EXIF data or the officer, never from the model. If there's no time, the heat check is skipped and the app says so.

**"Couldn't the AI make up a rule?"**
Citations come from Foundry file-search results over our rule library or the company's own documents. They're shown with the rule ID before the officer confirms.

**"How do you stop one company seeing another's data?"**
Every query is filtered by company ID, function tools only receive the current company's context, and each company has its own Foundry vector store. Automated tests cover this.

**"Is the 80% live recall real?"**
It only counts misses an officer recorded, so it's an upper bound. That's why we also report the benchmark recall, which is measured against human labels.

**"What about worker privacy / surveillance?"**
Faces are blurred before storage or any model call, GPS data is removed, there's no continuous recording, and findings are for coaching, not discipline.

**"Is it running on Azure?"**
The AI runs on Azure AI Foundry: both agents, gpt-5.2, the vector stores and the evaluations. The full Azure deployment of the web app is one script, `deploy.sh`.
