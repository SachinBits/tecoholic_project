# SiteGuard Dubai: system card

## Purpose and intended use
SiteGuard helps a site safety (HSE) officer at a mid-size Dubai contractor review construction-site
photos for missing helmets and hi-vis vests, other visible hazards, and possible non-compliance with the UAE midday
break. It drafts incident reports. It **supports** the officer's walk-around audit and checklist; it
does not replace them.

**Out of scope:** identifying, tracking or scoring individual workers; disciplinary decisions; live
CCTV surveillance; certifying a site as safe; legal advice.

## How it works
Privacy filter (local) → Foundry agent (`siteguard-agent`, GPT-4.1-class deployment) → tools:
`analyze_image` (vision, strict JSON), `check_heat_rule` (deterministic code), `file_search` (rule
library), `log_incident`, `draft_report` → officer confirms or rejects → report filed.

## Data
- **Input:** site photos uploaded by the officer, site name, capture time (EXIF or entered).
- **Before storage or any model call:** faces blurred (OpenCV YuNet), image re-encoded, so all EXIF
  metadata including GPS is removed; long side capped at 1600 px.
- **Stored:** blurred photo (Blob), incidents and audits (Table), filed reports (Blob). No raw photos.
- **Rule library:** paraphrased summaries of public MOHRE and Dubai Municipality rules, marked
  "verify before use".
- **Evaluation data:** 40–50 openly licensed public construction photos with team labels.

## Performance
Shown in the app on the **AI accuracy** page, and in `eval/results/results.md`. Two measures: (1) a benchmark on hand-labelled public photos; (2) live precision and recall from each company's own reviews, where confirmed = TP, rejected = FP, and an officer-added missed issue = FN. The benchmark reports per-photo precision and recall for "missing helmet" and "missing
vest", count error, latency, and the time comparison with a manual checklist. Known weak spots:
small or distant workers, people seen from behind, heavy shade or glare, crowded scenes, and
helmets of unusual colours.

## Limitations and failure modes
- **False negatives:** a worker without PPE is missed. Mitigation: SiteGuard supports the
  walk-around, it does not replace it; workers the model cannot judge are reported as "unclear".
- **False positives:** compliant workers are flagged. Mitigation: every incident needs officer
  confirmation; rejected findings are kept only for evaluation.
- **Wrong time:** the heat rule depends on the capture time. Mitigation: the officer-entered time
  takes priority over EXIF; unknown time is reported as "unknown", never as compliant.
- **Midday-break flag is not heat stress:** the heat check only shows that outdoor work appears to happen inside the 12:30–15:00 summer ban window (schedule compliance). It cannot show that any worker has heat stress; that depends on the person, hydration, acclimatisation, shade, humidity and workload, and must be judged on site. The flag, the agent instructions, the report writer and the UI all say this explicitly.
- **Exempt work:** some work may continue during the midday break. Mitigation: the officer confirms
  whether the activity is exempt (rule UAE-MIDDAY-BREAK-03).
- **Rule text:** paraphrased, not legal text.
- **Model or service outage:** photos stay queued and are retried 3 times; then they are marked failed with the error, and the officer can retry. No finding is ever invented when Foundry is unavailable.

## Responsible AI controls
| Principle | Control |
|---|---|
| Privacy | Faces blurred, metadata removed before storage; no identification; prompt forbids describing faces or ethnicity |
| Human oversight | Every incident needs confirmation; reports cannot be filed while any incident is pending |
| Reliability | Strict JSON schema; heat rule and PPE-count incidents checked in code (safety net) |
| Transparency | Every incident cites a rule ID; full agent trace in the UI and in Foundry Tracing |
| Fairness | Coaching, not discipline; no worker scoring; evaluation reviews errors by scene type |
| Security | Entra ID and managed identity (no keys in code), Key Vault, private Blob containers, Foundry default content filters |
| Accountability | Officer name and time recorded on every decision and filed report |
