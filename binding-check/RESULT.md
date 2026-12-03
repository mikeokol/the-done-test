# THE BINDING CHECK — RESULT (queue item 106)

Coordinated five-lane study build, Dec 2, 2026 (evening). Thesis, in the
user's framing: every failed check of Dec 2 failed the same way — the checker
could only see what it was pointed at. A check that doesn't bind is worse than
no check because it returns a pass. A complete account of a system must
include the one doing the measuring.

## Per-lane end states

- **Lane A — Harness: DONE.**
  `harness/` (model_defective.py, model_repaired.py, dataset.py,
  weak_check.py, strong_check.py, acceptance.py, README.md, ACCEPTANCE.txt).
  Design: true task `y = 1 iff x1 + x2 > 0`; a `shortcut` input equals the
  label in the natural distribution (label leak). The defective candidate
  copies `shortcut`; the repaired control implements the true rule.
- **Lane B — Case file: DONE.** `CASES.md` (135 lines). Five cases, each in
  problem / constraint / absent binding property / cost / source-evidence
  form, with the load-bearing numbers quoted from the sources read.
- **Lane C — Literature: DONE.** `LITERATURE.md` (202 lines). Six entries
  (Goodhart/Strathern; Campbell; Cronbach & Meehl 1955; GAO Yellow Book /
  GAGAS independence; adversarial evaluation — Perez et al. 2022 + NIST AI
  600-1; Manheim & Garrabrant 2019 + Krakovna et al. 2020), each with its
  LIMIT, claims labeled, no unverified citations.
- **Lane D — Measurer in the system: DONE.** `MEASURER.md` (165 lines).
  Pauli → QBism → relational QM lineage; the Measurer Declaration Rule as a
  six-point compliance requirement inside the checked artifact; practical
  forms (provenance bundles, veto-never-certify, the ladder); the boundary
  stated (declaring a limit does not remove it). Three citation items
  flagged unverified inside the file.
- **Lane E — Design rules: DONE, with the reconciliation below.**
  `DESIGN-RULES.md` (200 lines). Five candidate properties tested: all five
  kept, three refined (independence split into maker/history/channel;
  measurer-disclosure given a verdict-capping clause; the sealing clause of
  pre-commitment promoted to a requirement), two weaker forms explicitly
  dropped, and one rule ADDED from the cases (Rule 6: evidence inside the
  check's reach). Closes with a 12-item builder's checklist and an honest
  note on what the set does not guarantee.

## Harness verdict — verified firsthand by the coordinator

The coordinator ran `harness/acceptance.py` fresh-process (system python3,
Dec 2 evening). **Exit code 0.** Output:

- defective: weak PASS (accuracy 1.000, n=200) / strong FAIL (0.000, n=200)
- repaired: weak PASS (1.000) / strong PASS (1.000)
- `acceptance verdict=PASS`

Identical to the lane's own `harness/ACCEPTANCE.txt`. The expected divergence
holds: the weak (proxy) check certifies the defective candidate; the strong
(counterfactual probe) check rejects it; the repaired control passes both.

## Reconciliation — Lane E against the harness

Lane E was drafted in parallel and reached the work dir before the harness
landed, so every rule's item (d) in DESIGN-RULES.md reads "harness does not
cover this rule yet — PENDING." The harness has since landed; the
coordinator's reconciliation, recorded here rather than by editing Lane E's
file:

- **Rule 3 (thing, not proxy): COVERED.** The harness pair is this rule's
  demonstration — weak check = natural-distribution accuracy, a proxy the
  shortcut satisfies; strong check = held-out counterfactual probe under the
  use condition. Defective passes one, fails the other; repaired passes both.
- **Rule 5 (mechanical rung per defect class): COVERED IN MINIATURE, one
  class only.** The strong check is a deterministic mechanical probe that
  consumes the counterfactual facts with no judge discretion. Coverage
  *across* defect classes — the rule's actual claim — is not demonstrated.
- **Rule 2 (criteria committed before the run): PARTIAL.** Thresholds (0.90),
  dataset seeds, and the expected divergence are fixed in code before any
  run. No sealing against an adaptive checked party is exercised.
- **Rule 1 (independence): PARTIAL, history/channel only, in miniature.**
  The strong check uses a different seed and a distribution the candidate
  was not built against. Maker independence is NOT demonstrated — a single
  author wrote the candidate and both checks.
- **Rule 4 (measurer's position stated inside the system): NOT COVERED.**
  Nothing inside the candidate artifact declares the checker's position,
  access, or limits; the standpoint is stated in the harness README, outside
  the checked artifact.
- **Rule 6 (evidence inside the check's reach): PARTIAL BY CONSTRUCTION.**
  All evidence is generated within the harness's own reach, so the property
  holds trivially; no receipt/provenance discipline of the AG-03 kind is
  exercised.

## What this study does NOT establish

- **No outside grade.** No teacher (Claude, GPT, Codex) has seen or graded
  this study. Carrying it to the teachers is queue item 106 clause 5, the
  main agent's step, deliberately not done here. No Lab gap is closed,
  narrowed, or claimed by anything in this directory.
- **The harness is a toy.** One planted defect class, deterministic data,
  candidate and checks from one author. It demonstrates that a proxy check
  and a counterfactual probe can diverge on the same candidate — it does not
  demonstrate that the strong check binds in general, and it cannot: its
  author knew the defect when writing the probe.
- **The design rules are induced, not validated.** They are extracted from
  five cases and a defeater-catalogue literature (Lane C's own synthesis:
  the literature supplies no positive criterion that a check binds). No new
  check has yet been built to these rules and run against a fresh failure.
  Prospective validation is future work, not a result here.
- **Cases 4 and 5 rest on a single source.** The Jung and Rhine material
  comes from one web-derived research report; Case 4's numbers arrive via a
  2026 rereading of the 1955 edition, and Case 5's trial-level data is not
  in the source. Both limits are stated inside CASES.md.
- **The measurer rule is a requirement, not a mechanism.** MEASURER.md
  states what a compliant artifact must declare; nothing here enforces the
  declaration, and the file itself marks where the Pauli lineage stops being
  engineering and becomes metaphysics.
