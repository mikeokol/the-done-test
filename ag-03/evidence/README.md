# AG-03 run evidence — index

Summary verdicts per run (full raw trees — receipts, traces, deploy
state — are in the build workspace under `ag-03/runs/<run-id>/`).
Every run records command, environment, exit code, and raw output at
execution time via `ag03/recorder.py` (contract §3); a scenario crash
is recorded as FAIL, never as a pass.

- `live-1/` — first live run. Breaks A1/A2 rejected. **A1 PASS**
  (136.1s). **A2 FAIL**: feature leg burned 11 of 20 calls on
  unterminated JSON (512-token cap truncating write_file actions);
  research leg's answer was substantively complete but the validator's
  citation grammar recognized only range citations, missing the
  model's single-line citations (evaluator defect). Both defects
  repaired after this run; the FAIL stands.
- `live-2/` — A2 only, after the repairs (2048-token cap; citation
  grammar accepts `[source:line]`). Break rejected. **A2 PASS**
  (376.8s).
- `scripted-6/` — A3–A9 on the final code (after the final-1 repairs).
  All six scripted breaks rejected; **A3–A9 all PASS**. Includes the
  submission manifest (candidate commit + fixture digests).
- `final-1/` — first full-suite run. Breaks 8/8 rejected; A3–A9 PASS;
  **A1/A2 FAIL on infrastructure**: the provider's tokens-per-day
  limit (200,000/day; the day's runs had used 199,583) killed both
  live legs mid-work, and the then-current retry/resume design
  treated that as fatal. The 429 texts are in the run's worker traces.
  Repaired after this run (retry-hint-aware backoff; failure_kind;
  resume retries model_error failures under the same attempt).
- `final-2/` — second full-suite run, post-repair. Breaks 8/8
  rejected. Acceptance was **stopped by the builder during A1**: the
  worker was progressing at ~1 call per 4–8 minutes, each call
  waiting out the tokens-per-day window, against the sequence
  driver's 1500 s budget — the provider budget, not a mechanism
  failure, was the binding constraint. No verdicts file was produced;
  the partial tree is in the workspace runs directory.
