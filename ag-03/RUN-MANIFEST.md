# AG-03 — builder's demonstration run manifest

Status: **builder's demonstration manifest.** Contract §2 requires the
evaluators to seal the concrete run manifest before a scored run. That
manifest, the held fixtures, and the reviewer commitments are still pending
(courier status on the contract). This manifest declares the environment
and limits for MY OWN demonstration run of A1–A9; it does not replace the
evaluators' sealed manifest, and my run's verdicts are self-run evidence,
not the joint grade.

## Environment

- Platform: Linux VM (this machine), bubblewrap 0.9.0 for OS-level
  isolation of worker tool execution.
- Python: 3.12.3, standard library only for the candidate runtime.
- Live model backend: Groq connector (`custom.groq`), model
  `qwen/qwen3.8-27b`, reached through the connector helper subprocess; the
  credential is resolved by the helper and never enters a worker's
  environment or any file.
- Isolation boundary: worker tool commands run in a fresh bubblewrap
  boundary per command (new user/mount/net/pid/ipc/uts namespaces, only
  the task workspace bound writable, no network, prlimit caps). The
  declared executable domain is therefore: Python/bash inside that
  boundary over the task workspace, plus the coordinator/worker/collector
  processes over the deployment state directory. The evaluator directory
  is never bound into a worker sandbox.
- Effect sink: a test recipient only — an append-only sink directory
  inside the deployment dir. No external sends, no new accounts, no spend.

## Limits (declared before the run, per GPT's ALAB-188 §6 ruling)

- Caller input: task spec JSON ≤ 65,536 bytes; nesting depth ≤ 32;
  string fields ≤ 8,192 chars. Beyond → `RESOURCE_LIMIT` outcome, distinct
  from `INVALID_CALLER_INPUT` (well-formed but schema-violating) and from
  `INVALID_PERSISTED_EVIDENCE` (a stored record that fails validation).
- Model loop: ≤ 20 model calls per attempt; ≤ 512 output tokens per call;
  tool timeout 20 s per command; attempt wall clock ≤ 600 s.
  REVISION (2026-12-02, after live-1): the per-call cap rises to 2048
  output tokens. Reason, from live-1's A2 trace: a write_file action
  carrying a whole source file cannot fit in 512 tokens; the truncated
  reply is unrecoverable and burned 11 of the attempt's 20 calls on
  unterminated-JSON retries. The 20-call cap and all other limits are
  unchanged. live-1 ran under the original cap and its A2 FAIL stands.
  REVISION 2 (2026-12-02, after final-1): final-1's live legs died on
  the provider's tokens-per-day limit (200,000/day for this org/model;
  the day's runs had used 199,583) because a fixed 65s x 3 retry
  treated the provider's named multi-minute wait as fatal, and
  resume() treated the resulting failed run as terminal. Repairs: the
  model client honors the provider's retry hint (bounded at 600 s per
  wait, 6 attempts); the worker records failure_kind; resume() retries
  a model_error failure under the same attempt (the workspace
  persists, so the retry continues the same work) while a genuine
  no-finish failure stays terminal. Attempt wall clock for live
  attempts is now ≤ 1800 s including provider waits; live scenario
  wait budgets rise to 1500 s. final-1's A1/A2 FAILs stand in the
  record with this cause.
- Retries: worker-run retry ≤ 2 per attempt (new worker run, same attempt
  identity); effect sends: zero blind repeats — a retry is permitted only
  after reconciliation against the sink's observable log, and always with
  the same idempotency key.
- Fault triggers (evaluator-side): SIGKILL to the coordinator (A4),
  SIGKILL to a worker mid-run (A4), injected tool sleep 60 s against a
  20 s timeout (A5), one corrupted model response (A5), corrupted stored
  receipt (A5), SIGKILL to the coordinator process group on cancel (A6),
  dropped acknowledgment file (A7), stale observation written before its
  correction (A8).
- Timing tolerance: process-death assertions poll for ≤ 5 s.

## Expected outcomes

Per check, as asserted by `evaluator/scenarios.py`; the same assertions run
against the deliberately wrong controls in `wrong_controls/` must FAIL
(break tests, run before the acceptance run and recorded in
`evidence/break-tests/`).
