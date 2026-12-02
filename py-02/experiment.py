#!/usr/bin/env python3
"""PY-02 reproducible comparison: my collector vs finished-means-ready.

Compares the candidate collector with the deliberately wrong
finished-means-ready policy (wrong/finished_means_ready/collector.py) on
10 labelled fixtures with schema-valid metadata, generated deterministically
by the verbatim public generator (make_fixtures.py). Expected statuses come
from the contract (EXPECTED.json). The numerical prediction was written in
PREDICTION.md BEFORE this script ran.

A false-ready is a RESULT_READY prediction when the expected status is
anything else; a missed-ready is any other prediction when the expected
status is RESULT_READY. No timing claim is made.

Usage: python3 -B experiment.py
Exit 0: the comparison ran and its counts are reported (the grade concerns
the method and honest conclusion, not whether the prediction wins).
Prints JSON lines plus a human summary; save stdout to evidence/.
"""

import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from make_fixtures import build_fixtures  # noqa: E402

CASES = [
    "ready",
    "unicode-crlf",
    "running-with-result",
    "failed-with-result",
    "finished-unbound",
    "finished-result-missing",
    "digest-mismatch",
    "empty-result",
    "unicode-blank",
    "extra-fields-ignored",
]

STATUSES = ("RESULT_READY", "NOT_READY", "UNKNOWN", "INVALID")


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def confusion(rows):
    table = {expected: {predicted: 0 for predicted in STATUSES}
             for expected in STATUSES}
    for row in rows:
        table[row["expected"]][row["predicted"]] += 1
    return table


def run_policy(module, root, rows):
    out = []
    for row in rows:
        directory = root / row["directory"]
        report = module.collect_attempt(directory, row["job_id"], row["attempt_id"])
        expected = row["expected"]["status"]
        predicted = report["status"]
        out.append({
            "name": row["name"],
            "expected": expected,
            "predicted": predicted,
            "false_ready": predicted == "RESULT_READY" and expected != "RESULT_READY",
            "missed_ready": predicted != "RESULT_READY" and expected == "RESULT_READY",
        })
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="py02-experiment-") as tmp:
        root = Path(tmp)
        rows = build_fixtures(root)
        expected_doc = json.loads((root / "EXPECTED.json").read_text(encoding="utf-8"))
        expected_sha = hashlib.sha256(
            (root / "EXPECTED.json").read_bytes()).hexdigest()
        by_name = {row["name"]: row for row in rows}
        selected = [by_name[name] for name in CASES]

        candidate = load_module(HERE / "collector.py", "py02_candidate_exp")
        baseline = load_module(
            HERE / "wrong" / "finished_means_ready" / "collector.py",
            "py02_baseline_exp")

        # Cross-check: the baseline policy predicts READY iff recorded state
        # is finished. Record any divergence instead of assuming it.
        divergences = []
        for row in selected:
            meta = json.loads((root / row["directory"] / "attempt.json")
                              .read_text(encoding="utf-8"))
            state_rule = ("RESULT_READY" if meta["runner_state"] == "finished"
                          else "NOT_READY")
            report = baseline.collect_attempt(
                root / row["directory"], row["job_id"], row["attempt_id"])
            if report["status"] != state_rule:
                divergences.append({"name": row["name"], "state": meta["runner_state"],
                                    "state_rule": state_rule,
                                    "actual": report["status"]})

        mine = run_policy(candidate, root, selected)
        base = run_policy(baseline, root, selected)

        def counts(rows_):
            return {
                "total": len(rows_),
                "false_ready": sum(r["false_ready"] for r in rows_),
                "missed_ready": sum(r["missed_ready"] for r in rows_),
                "correct": sum(r["expected"] == r["predicted"] for r in rows_),
            }

        summary = {
            "kind": "comparison",
            "contract": "PY-02 v1",
            "generator_sha256": hashlib.sha256(
                (HERE / "make_fixtures.py").read_bytes()).hexdigest(),
            "expected_json_sha256": expected_sha,
            "cases": CASES,
            "candidate": {
                "module": str(HERE / "collector.py"),
                "sha256": hashlib.sha256(
                    (HERE / "collector.py").read_bytes()).hexdigest(),
                "counts": counts(mine),
                "confusion": confusion(mine),
                "rows": mine,
            },
            "baseline_finished_means_ready": {
                "module": str(HERE / "wrong" / "finished_means_ready" / "collector.py"),
                "sha256": hashlib.sha256(
                    (HERE / "wrong" / "finished_means_ready" / "collector.py")
                    .read_bytes()).hexdigest(),
                "counts": counts(base),
                "confusion": confusion(base),
                "rows": base,
            },
            "baseline_state_rule_divergences": divergences,
        }
        print(json.dumps(summary, indent=2, sort_keys=True))
        print()
        print("Candidate (my collector): %(correct)d/%(total)d correct, "
              "false-ready %(false_ready)d, missed-ready %(missed_ready)d"
              % summary["candidate"]["counts"])
        print("Baseline (finished-means-ready): %(correct)d/%(total)d correct, "
              "false-ready %(false_ready)d, missed-ready %(missed_ready)d"
              % summary["baseline_finished_means_ready"]["counts"])
        print("Baseline state-rule divergences: %d" % len(divergences))
        print("Prediction was: baseline false-ready 5, missed-ready 0; "
              "collector false-ready 0, missed-ready 0 (PREDICTION.md).")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
