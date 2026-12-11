# Demo script (15–20 minutes on Microsoft Teams)

## Before the demo (start the lab at least 40 minutes early)
- [ ] Lab started, `az login` done, `./infra/deploy.sh` finished, `/api/health` returns `"ok": true` (docs/foundry_guide.md)
- [ ] `./infra/restore.sh backups/<latest>` if you want earlier audits and companies back
- [ ] Three real site photos ready on the presenter's laptop: a compliant site, a missing helmet, and outdoor work in July around 13:00 (set the capture time in the upload form if the photo has none)
- [ ] Two browser profiles signed in: the officer of "Company A", and a viewer (or Company B) to show isolation
- [ ] Foundry portal open on the project: Agents, Tracing
- [ ] Benchmark run done in a lab (`uv run python eval/run_eval.py`), so the **AI accuracy** page shows real numbers; `eval/results/results.md` ready; recorded screen capture of the full flow as a fallback
- [ ] App URL and repo link on the final slide; Teams audio and screen sharing tested by everyone

| Time | Segment | Show | Who |
|---|---|---|---|
| 0–2 | Problem, user and competition | Dubai HSE officer, walk-around checklist, midday break. Then the landing page's **SiteGuard vs camera-based monitoring** table: Intenseye needs CCTV per camera; SiteGuard works from walk-around photos, cites UAE rules, keeps a human in the loop, and measures its accuracy (docs/competitive_analysis.md) | M1 |
| 2–4 | Architecture | docs/architecture.md; Foundry portal: the two agents, tools, vector stores | M3 |
| 4–11 | Live demo | Sign in → new audit on a site → upload 3 photos → live progress → findings, heat flag, cited rules, agent trace → confirm two incidents, reject one → assign a corrective action → draft report (report-writer agent) → edit → approve → download PDF → dashboard. Upload a company policy and show it cited. Show the same run in Foundry > Tracing | M1 + M2 |
| 11–14 | Measured results | Open the **AI accuracy** page: benchmark precision and recall for missing helmet and vest on the labelled set (n photos, model, date), minutes per audit and per report vs the manual checklist, then the live precision and recall from the demo's own confirm/reject decisions and one "Add an issue the AI missed". Say plainly where it misses | M3 (M2 if absent) |
| 14–16 | Risks and ethics | Risk register, system card, face blurring, human sign-off, tenant isolation | M2 |
| 16–20 | Q&A | | All |

**If the live demo fails:** play the recorded capture, and show results.md and the Foundry traces from the rehearsal.

**About the midday-break flag (if asked):** it is a work-schedule compliance check, not evidence that a worker has heat stress. That is why it is phrased as "possible non-compliance" and needs officer confirmation.
