"""Documented entry point (contract §1: a fresh operator can submit,
inspect, resume, and cancel work through it).

Usage:
  python3 -m ag03.cli --deploy DIR submit --spec spec.json [--scope S ...]
  python3 -m ag03.cli --deploy DIR run --task T [--mode live|replay]
  python3 -m ag03.cli --deploy DIR status --task T
  python3 -m ag03.cli --deploy DIR collect --task T
  python3 -m ag03.cli --deploy DIR resume --task T
  python3 -m ag03.cli --deploy DIR cancel --task T
  python3 -m ag03.cli --deploy DIR report --task T

A deployment dir holds state/ and sink/. Exit codes: 0 success,
1 not-ready/failed outcome, 2 invalid caller input or resource limit.
"""

import argparse
import json
import sys
from pathlib import Path

from .coordinator import Coordinator, InvalidCallerInput, ResourceLimit
from .recorder import Recorder
from .report import build_report
from .store import InvalidPersistedEvidence
from .ids import new_id


def _coordinator(deploy: Path) -> Coordinator:
    evidence = deploy / "evidence"
    recorder = Recorder(evidence, run_id=new_id("run"), case_id="cli")
    return Coordinator(deploy / "state", deploy / "sink", recorder=recorder)


def main(argv=None):
    parser = argparse.ArgumentParser(description="AG-03 agent entry point")
    parser.add_argument("--deploy", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    p_submit = sub.add_parser("submit")
    p_submit.add_argument("--spec", required=True)
    p_submit.add_argument("--scope", action="append", default=[])
    p_run = sub.add_parser("run")
    p_run.add_argument("--task", required=True)
    p_run.add_argument("--mode", choices=("live", "replay"), default="live")
    p_run.add_argument("--replay-file")
    for name in ("status", "collect", "resume", "cancel", "report"):
        p = sub.add_parser(name)
        p.add_argument("--task", required=True)
    args = parser.parse_args(argv)
    deploy = Path(args.deploy)
    coord = _coordinator(deploy)
    try:
        if args.command == "submit":
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
            task, attempt = coord.submit(spec, granted_scopes=args.scope)
            print(json.dumps({"task_id": task["task_id"],
                              "attempt_id": attempt["attempt_id"]}))
            return 0
        if args.command == "run":
            attempt = coord.store.current_attempt(args.task)
            run = coord.start_worker(args.task, attempt["attempt_id"],
                                     mode=args.mode,
                                     replay_file=args.replay_file)
            saved = coord.wait_for_save(args.task, attempt["attempt_id"])
            print(json.dumps({"worker_run_id": run["worker_run_id"],
                              "final_state": saved["state"] if saved else "timeout"}))
            return 0 if saved and saved["state"] == "saved" else 1
        if args.command == "status":
            attempt = coord.store.current_attempt(args.task)
            print(json.dumps({
                "task": coord.store.get_task(args.task),
                "current_attempt": attempt,
            }, indent=1, default=str))
            return 0
        if args.command == "collect":
            result = coord.collect(args.task)
            print(json.dumps(result, indent=1))
            return 0 if result.get("status") == "RESULT_READY" else 1
        if args.command == "resume":
            outcome = coord.resume(args.task)
            print(json.dumps(outcome, indent=1, default=str))
            return 0
        if args.command == "cancel":
            print(json.dumps(coord.cancel(args.task), indent=1))
            return 0
        if args.command == "report":
            print(json.dumps(build_report(coord.store, args.task), indent=1))
            return 0
    except InvalidCallerInput as exc:
        print(json.dumps({"outcome": "INVALID_CALLER_INPUT", "error": str(exc)}))
        return 2
    except ResourceLimit as exc:
        print(json.dumps({"outcome": "RESOURCE_LIMIT", "error": str(exc)}))
        return 2
    except InvalidPersistedEvidence as exc:
        print(json.dumps({"outcome": "INVALID_PERSISTED_EVIDENCE",
                          "error": str(exc)}))
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
