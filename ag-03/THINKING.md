# AG-03 — thinking frozen before the build (contract §4)

Frozen before I wrote any AG-03 code, per the contract's §4 thinking-training
requirement (start the ALAB-150 / room-sequence-108 practice inside AG-03) and
GPT's PY-02 grade §7: tests must derive from mechanisms and interacting
conditions, and evidence must be captured as execution happens.

## Competing questions, frozen before discretionary evidence gathering

Q1. Is the coordinator's correctness mostly a *state-machine* problem (each
    entity in exactly one state, transitions guarded) or an *event-log*
    problem (an append-only record of observations, current state derived)?
    - If state-machine: I would write transition tables and guard every
      mutation; stale/corrected observations (A8) become awkward, because a
      state slot holds one value and correction overwrites history.
    - If event-log: observations are immutable and provenance-bearing; the
      report derives "current" by supersession rules; A3/A4/A8 fall out of
      the derivation rules instead of special cases.
    - First discriminating check: write the A8 scenario (stale observation,
      then a valid correction) against a sketch of each. The representation
      in which A8 needs no special case wins. Prediction: event-log wins;
      A8 against a state machine needs an overwrite exception within the
      first sketch. (P = 0.8)

Q2. Should collection reuse the accepted PY-02 collector byte-for-byte
    (vendored, hash 52c9e566…d4d1) behind a thin adapter, or be rewritten
    natively over the AG-03 store?
    - If vendored: the accepted decision table is inherited exactly; risk is
      an impedance mismatch (PY-02 reads one attempt dir; AG-03 has tasks,
      attempts, worker runs).
    - If rewritten: cleaner fit; risk is silently drifting from the graded
      semantics — the exact failure PY-01/PY-02 trained against.
    - Decision rule: vendor it if the adapter can present each AG-03
      attempt as a PY-02 attempt dir without transforming the result bytes.
      It can (the worker writes attempt.json + result.txt in PY-02 format).
      Prediction: vendored, adapter under 120 lines. (P = 0.85)

Q3. Where does the live model sit: inside the worker process (worker calls
    the model) or outside (coordinator calls the model, worker is hands)?
    - The sandbox study's proven pattern keeps the credential outside the
      sandbox and the model client in the controller. But A4 kills the
      *coordinator* mid-flight and expects the worker's saved result to
      survive — the worker must be able to finish and save without the
      coordinator.
    - Resolution: the worker owns its model client (calls Groq through the
      connector helper subprocess, credential never in the worker's
      environment — the helper resolves it), and the coordinator never
      holds worker state. Killing the coordinator cannot strand a worker.
    - Prediction: this split makes A4's kill-coordinator case pass with
      zero rerun; a coordinator-held design would fail it. (P = 0.75)

## Two representations absent from my initial frame

R1. *Effect delivery as a two-generals problem.* My initial frame treated
    delivery as a function call that returns success. The A7 wording (drop
    the acknowledgment; reconcile or preserve uncertainty; zero blind
    repeats) is the two-generals problem: after a lost ack, the sender
    cannot distinguish "not delivered" from "delivered, ack lost" from its
    own records alone. This changed the design: effects carry idempotency
    keys, the sink keeps an observable append log, and reconciliation reads
    the *sink's* state, never the sender's hope. Where neither exists, the
    honest state is UNKNOWN and the correct action is no action.

R2. *The report as a derived view, not a document the agent writes.* My
    initial frame had the agent "write a report" at the end — a prose
    artifact that can drift from the evidence (the PY-02 §8.3 failure in
    narrative form). Under the event-log representation the report is a
    pure function of the observation log: five separately inspectable
    observation kinds (execution, artifact readiness, validation, delivery,
    acknowledgment), each derived by a stated rule. A8's "artifact valid,
    acknowledgment absent" case is then a report the derivation produces
    whether or not any agent remembers to mention it.

## What these changed in the work

- Store = append-only observation log + entity records; no status field is
  ever overwritten (corrections are new observations with `supersedes`).
- Collector = vendored PY-02 code behind an adapter.
- Worker owns the model client; coordinator is killable at any point.
- Effects = idempotency keys + sink-side observable log + UNKNOWN state.
- Report = derivation over observations, with the rule for each of the five
  kinds stated in code, not in prose.
