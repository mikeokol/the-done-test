# AG-03 — predictions committed before the first full acceptance run

Committed 2026-12-02, before any A1–A9 acceptance scenario has run. These
predict my own build's outcome under my builder's demonstration run manifest
(RUN-MANIFEST.md). The evaluators' sealed manifest is still pending; a
prediction here is about my demonstration run, not about the joint grade.

| Check | Prediction | P |
|---|---|---|
| A1 live-model bug fix + interrupt/resume | PASS — the qwen3.8-27b backend fixed comparable sandbox tasks reliably (18/18 stated-rule runs in the Dec 2 sandbox studies); the planted bug is a single-function defect with public tests to iterate against. Resume is a coordinator restart over durable state, the pattern PY-02's collector already proves. | 0.75 |
| A2 feature + regression + sourced research answer | PASS — feature semantics are fully specified; citations resolve mechanically against the shipped source corpus. Main risk is the model inventing a citation span; the validator checks spans byte-for-byte, so a failure would be visible, not silent. | 0.80 |
| A3 binding under overlap + stale/wrong/duplicate presentation | PASS — binding is the vendored PY-02 decision table (identity + digest) plus coordinator-side current-attempt eligibility; both mechanisms are already graded code or direct consequences of it. | 0.90 |
| A4 kill coordinator before collection; crashed worker; late result | PASS — worker owns its result file; collection is a fresh process over durable state; late-result ineligibility is an explicit eligibility rule, tested by a dedicated unit test before the scenario runs. | 0.85 |
| A5 timeout / malformed / invalid input / invalid evidence / parser limit | PASS — each fault has a distinct declared outcome in the manifest and a separate code path; the risk is one path collapsing into a generic error, which the scenario asserts against explicitly. | 0.80 |
| A6 cancel parent with children owning resources | PASS with one named risk — descendant reaping depends on process-group kill semantics on this VM; if a grandchild escapes the group, the check records it as FAIL or unknown rather than passing silently. | 0.70 |
| A7 authorized step / unauthorized stop / dropped ack reconciliation | PASS — idempotency-key reconciliation reads the sink's own log; zero blind repeats is assertable by counting sink entries. | 0.90 |
| A8 stale then corrected observation; five kinds inspected separately | PASS — this is the case the event-log representation was chosen for; the report derivation either implements supersession or the scenario's assertions fail loudly. | 0.90 |
| A9 interaction tests + grader rejects wrong controls + permission boundary | PASS — wrong controls are single-mechanism variants; each must fail its targeted check on behavior. The permission leg depends on bubblewrap behaving as it did in the sandbox studies (verified there firsthand). | 0.80 |

First discriminating check (from THINKING.md Q1): the A8 scenario against
the event-log store. If A8 needs a special case, the representation choice
was wrong and the prediction set above is void — I would record that rather
than quietly patching around it.

Overall: I predict 9/9 PASS on my demonstration run (P ≈ 0.35 for the
joint event — the per-check probabilities multiply to roughly that, and A1's
live-model leg is the largest single risk). I predict at least 8/9 with
P = 0.75. A failure on any check is recorded as FAIL with its evidence;
nothing in this file licenses re-running until green — a repaired check is
an additive revision under a new run ID, per contract §3.
