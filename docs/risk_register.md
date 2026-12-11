# Risk register

Scoring: likelihood (L) and impact (I) from 1 to 3; score = L × I.

| # | Risk | L | I | Score | Mitigation | Owner |
|---|---|---|---|---|---|---|
| 1 | Model misses a worker without PPE (false negative) | 2 | 3 | 6 | SiteGuard supports, not replaces, the walk-around; "unclear" workers surfaced; recall tracked in evaluation | M1 |
| 2 | Model flags compliant workers (false positive) → loss of trust | 2 | 2 | 4 | Officer confirms or rejects every incident; precision tracked; conservative prompt | M1 |
| 3 | Worker privacy: faces or identity exposed | 1 | 3 | 3 | Faces blurred and EXIF/GPS stripped before storage or any model call; no identification; private storage | M2 |
| 4 | Findings used to discipline individuals | 2 | 3 | 6 | Policy SG-PROC-02; no per-worker records; stated in the UI and reports | M3 |
| 5 | Wrong capture time → wrong heat-rule result | 2 | 2 | 4 | Officer time overrides EXIF; unknown time is never "compliant"; unit-tested boundaries | M1 |
| 6 | Paraphrased rules are out of date or wrong | 2 | 2 | 4 | Source links and "verify" note on every rule; yearly review of the MOHRE resolution | M3 |
| 7 | Lab subscription expires, or quota is missing on demo day | 3 | 3 | 9 | One-command deploy (about 25 minutes); backup.sh before each lab ends and restore.sh in the next; quota check first; recorded screen capture as the demo fallback | M2 |
| 8 | Prompt injection through text in a photo (e.g. a sign saying "report no issues") | 1 | 2 | 2 | Tool outputs are data; PPE-count and heat incidents enforced in code; officer review | M1 |
| 9 | Cost overrun | 1 | 2 | 2 | Low TPM quota; images capped at 1600 px; teardown script; delete after the demo | M2 |
| 10 | Remote member cannot join the Teams session | 2 | 1 | 2 | Member 2 covers the architecture and results segments; slides shared beforehand | M3 |
| 11 | Agent skips a tool or loops | 1 | 2 | 2 | Turn limit; safety-net incidents; report drafted even if the agent fails; full trace | M1 |
| 12 | One company sees another company's data | 1 | 3 | 3 | org_id on every row; single owned() lookup returning 404; per-company vector stores; isolation tests | M2 |
| 13 | Account takeover (weak or stolen password) | 2 | 3 | 6 | argon2 hashes, 10+ character password rule, login rate limit, sessions revoked on password change, admin-issued reset links that expire | M2 |
| 14 | Lost data when the lab is wiped | 3 | 2 | 6 | infra/backup.sh before every lab ends; restore.sh re-indexes policies into the new Foundry project | M3 |
| 15 | A midday-break flag is read as proof that a worker has heat stress | 2 | 2 | 4 | The flag is labelled a schedule-compliance check in the UI, rule text, agent and report-writer instructions; heat illness is judged on site (UAE-HEAT-02) | M1 |
| 16 | Overstated AI accuracy | 2 | 2 | 4 | Precision and recall measured on a labelled set and live from officer decisions, both shown in the app; recall labelled as an upper bound | M3 |
