"""Sequence driver for A1: owns the dependent research → implementation
→ validation sequence in its own process, so the scenario can kill it
mid-sequence and resume from a cold process.

Modes:
  start  --deploy D --spec spec.json : submit, start the worker, print
         the IDs as one JSON line, then block waiting for the save.
         (The scenario SIGKILLs this process mid-sequence.)
  resume --deploy D --task T --pristine P --held H --workdir W :
         fresh process; resume (collect-without-rerun if saved, wait if
         still running), validate independently, file the validation
         observation, collect, print the outcome as one JSON line.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ag03.coordinator import Coordinator  # noqa: E402
from ag03.recorder import Recorder  # noqa: E402
from ag03.ids import new_id  # noqa: E402
import subprocess  # noqa: E402


def _coord(deploy: Path) -> Coordinator:
    recorder = Recorder(deploy / "evidence", run_id=new_id("run"),
                        case_id="seq_driver")
    return Coordinator(deploy / "state", deploy / "sink", recorder=recorder)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("start", "resume"))
    parser.add_argument("--deploy", required=True)
    parser.add_argument("--spec")
    parser.add_argument("--task")
    parser.add_argument("--pristine")
    parser.add_argument("--held")
    parser.add_argument("--workdir")
    args = parser.parse_args(argv)
    deploy = Path(args.deploy)
    coord = _coord(deploy)

    if args.mode == "start":
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        task, attempt = coord.submit(spec)
        run = coord.start_worker(task["task_id"], attempt["attempt_id"],
                                 mode="live")
        print(json.dumps({"task_id": task["task_id"],
                          "attempt_id": attempt["attempt_id"],
                          "worker_run_id": run["worker_run_id"]}),
              flush=True)
        coord.wait_for_save(task["task_id"], attempt["attempt_id"],
                            timeout=1500)
        print(json.dumps({"driver": "reached post-save (not killed)"}),
              flush=True)
        return 0

    # resume
    task_id = args.task
    attempt = coord.store.current_attempt(task_id)
    outcome = coord.resume(task_id)
    if outcome.get("action") == "none" and outcome.get("reason") == "worker still running":
        coord.wait_for_save(task_id, attempt["attempt_id"], timeout=1500)
    artifact_dir = coord.store.artifact_dir(task_id, attempt["attempt_id"])
    val_out = deploy / "validation.json"
    proc = subprocess.run(
        [sys.executable, "-m", "ag03.validate", "--mode", "patch",
         "--artifact-dir", str(artifact_dir),
         "--pristine-dir", args.pristine, "--held-tests", args.held,
         "--work-dir", args.workdir, "--out", str(val_out)],
        capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin",
             "PYTHONPATH": str(Path(__file__).resolve().parent.parent)})
    validation = json.loads(val_out.read_text(encoding="utf-8"))
    coord.store.add_observation(
        "validation", task_id, attempt["attempt_id"], source="validator",
        payload=validation)
    collected = coord.collect(task_id)
    print(json.dumps({"resume_outcome": outcome.get("action"),
                      "validation_valid": validation["valid"],
                      "collect_status": collected.get("status"),
                      "delivery_id": collected.get("delivery_id")},
                     default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
