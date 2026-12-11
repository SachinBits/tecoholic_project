# Baseline protocol: manual checklist vs SiteGuard

**Question:** for the same photos, how long does a site audit and an incident report take by hand,
and with SiteGuard?

1. Make 5 "sites" of 8–10 photos each from the evaluation set.
2. **Manual checklist** (paper or spreadsheet PPE checklist): for each site, one member reviews every
   photo, ticks helmet, vest and heat for each worker, then writes an incident report in the
   company template. Time both steps with a stopwatch.
3. **SiteGuard:** a different member (so nobody has seen the photos before) uploads the same site,
   confirms or rejects every incident and files the report. Time the same two steps.
4. Record one row per site and method in `data/eval/manual_baseline.csv`:
   `method` (`manual_checklist` or `siteguard`), `site`, `auditor`, `photos`, `minutes_audit`,
   `minutes_report`.
5. `eval/run_eval.py` adds the means to `results.md`. Accuracy for the manual method can be scored
   against the same labels, to compare like with like.
