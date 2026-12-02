"""Run the AG-03 acceptance checks.

Order of operations (build rule: break every check once, before trusting
it):
  1. BREAK TESTS — each check runs against its deliberately wrong
     control; the break test passes iff the control is rejected on
     behavior (the scenario's control assertions document the
     misbehavior the check exists to catch).
  2. ACCEPTANCE — A1–A9 against the candidate.

Everything lands under --out/<run-id>/: per-check scenario dirs (each
deploy carries its own §3 evidence receipts), break-tests.json,
verdicts.json, and submission-manifest.json tying every check to its
captured evidence (§3's submission requirement).

Usage: python3 -m evaluator.run_checks --out runs --run-id RUN
       [--checks A1,A3] [--skip-breaks] [--skip-acceptance]
"""

import argparse
import json
import sys
import time
from pathlib import Path

AG03_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AG03_ROOT))

from evaluator import scenarios, scenarios_a4_a9  # noqa: E402

SCENARIOS = {
    "A1": scenarios.scenario_a1,
    "A2": scenarios.scenario_a2,
    "A3": scenarios.scenario_a3,
    "A4": scenarios_a4_a9.scenario_a4,
    "A5": scenarios_a4_a9.scenario_a5,
    "A6": scenarios_a4_a9.scenario_a6,
    "A7": scenarios_a4_a9.scenario_a7,
    "A8": scenarios_a4_a9.scenario_a8,
    "A9": scenarios_a4_a9.scenario_a9,
}

CONTROLS = {
    "A1": "noop_finish", "A2": "noop_finish",
    "A3": "finished_means_ready", "A4": "rerun_recovery",
    "A5": "no_fallback", "A6": "leaky_cancel", "A7": "blind_repeat",
    "A8": "stale_report",
    # A9 has no separate control run: its assertions run the wrong
    # controls against the candidate's state inside the scenario.
}


def _run(fn, base, control):
    base.mkdir(parents=True, exist_ok=True)
    started = time.time()
    try:
        verdict = fn(base, control=control)
    except Exception as exc:  # a scenario crash is a FAIL, never a pass
        import traceback
        verdict = {"check": fn.__name__, "verdict": "FAIL",
                   "assertions": [{"name": "scenario completed without "
                                          "crashing", "ok": False,
                                   "detail": traceback.format_exc()[-1500:]}]}
    verdict["duration_seconds"] = round(time.time() - started, 1)
    return verdict


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="runs")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--checks", default="A1,A2,A3,A4,A5,A6,A7,A8,A9")
    parser.add_argument("--skip-breaks", action="store_true")
    parser.add_argument("--skip-acceptance", action="store_true")
    args = parser.parse_args(argv)
    run_dir = (Path(args.out) / args.run_id).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    wanted = [c.strip() for c in args.checks.split(",") if c.strip()]

    breaks = {}
    if not args.skip_breaks:
        for check_id in wanted:
            if check_id not in CONTROLS:
                continue
            verdict = _run(SCENARIOS[check_id],
                           run_dir / "breaks" / check_id, control=True)
            # A break test passes iff the control was rejected on
            # behavior: the control scenario asserts the misbehavior.
            breaks[check_id] = {
                "control": CONTROLS[check_id],
                "control_rejected_on_behavior": verdict["verdict"] == "PASS",
                "verdict": verdict,
            }
            print(f"BREAK {check_id} ({CONTROLS[check_id]}): "
                  f"{'REJECTED' if verdict['verdict'] == 'PASS' else 'NOT REJECTED'}",
                  flush=True)
        (run_dir / "break-tests.json").write_text(
            json.dumps(breaks, indent=1), encoding="utf-8")

    verdicts = {}
    if not args.skip_acceptance:
        for check_id in wanted:
            verdict = _run(SCENARIOS[check_id],
                           run_dir / "acceptance" / check_id, control=False)
            verdicts[check_id] = verdict
            print(f"{check_id}: {verdict['verdict']} "
                  f"({verdict['duration_seconds']}s)", flush=True)
        (run_dir / "verdicts.json").write_text(
            json.dumps(verdicts, indent=1), encoding="utf-8")

    manifest = {
        "run_id": args.run_id,
        "checks": {
            cid: {
                "verdict": verdicts.get(cid, {}).get("verdict", "NOT RUN"),
                "scenario_dir": str(run_dir / "acceptance" / cid),
                "break_control": CONTROLS.get(cid),
                "break_rejected": breaks.get(cid, {})
                .get("control_rejected_on_behavior"),
            } for cid in wanted
        },
    }
    (run_dir / "submission-manifest.json").write_text(
        json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps({cid: v["verdict"] for cid, v in verdicts.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
