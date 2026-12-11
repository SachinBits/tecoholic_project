# Demo script (15–20 minutes on Microsoft Teams)

## Before the demo (start the lab at least 40 minutes early)
- [ ] Lab started, `az login` done, `./infra/deploy.sh` finished, `/api/health` returns `"ok": true` (docs/foundry_guide.md)
- [ ] `./infra/restore.sh backups/<latest>` if you want earlier audits and companies back
- [ ] Three real site photos ready on the presenter's laptop: a compliant site, a missing helmet, and outdoor work in July around 13:00 (set the capture time in the upload form if the photo has none)
- [ ] Two browser profiles signed in: the officer of "Company A", and a viewer (or Company B) to show isolation
- [ ] Foundry portal open on the project: Agents, Tracing
- [ ] `eval/results/results.md` ready; recorded screen capture of the full flow as a fallback
- [ ] App URL and repo link on the final slide; Teams audio and screen sharing tested by everyone

| Time | Segment | Show | Who |
|---|---|---|---|
| 0–2 | Problem and user | Dubai HSE officer, walk-around checklist, midday break | M1 |
| 2–4 | Architecture | docs/architecture.md; Foundry portal: the two agents, tools, vector stores | M3 |
| 4–11 | Live demo | Sign in → new audit on a site → upload 3 photos → live progress → findings, heat flag, cited rules, agent trace → confirm two incidents, reject one → assign a corrective action → draft report (report-writer agent) → edit → approve → download PDF → dashboard. Upload a company policy and show it cited. Show the same run in Foundry > Tracing | M1 + M2 |
| 11–14 | Results | results.md: precision and recall vs labels, minutes per audit and per report vs the manual checklist; the dashboard's AI precision (confirmed / decided) | M3 (M2 if absent) |
| 14–16 | Risks and ethics | Risk register, system card, face blurring, human sign-off, tenant isolation | M2 |
| 16–20 | Q&A | | All |

**If the live demo fails:** play the recorded capture, and show results.md and the Foundry traces from the rehearsal.
