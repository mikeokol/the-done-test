"""Worker process: executes one worker run of one attempt.

The worker owns its model client (THINKING.md Q3): it can finish and save
its result with the coordinator dead, which is what A4 exercises. The
coordinator never holds worker state.

Save protocol (the publish guard): the worker writes its result into its
own staging dir (runs/<worker_run_id>/staging/) and publishes into the
attempt's artifact dir ONLY if it is still the attempt's current worker
run at publish time. A late result from a superseded run is preserved in
its staging dir and refused at publish — it can never supersede the
current run's result (A4).

The result files are written before the completion event; attempt.json is
the commit point the collector reads. A worker killed mid-run leaves
attempt.json at "running" (or absent), which the collector reports as
not-ready, never as success.
"""

import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from .ids import utc_now
from .model import FaultModel, LiveGroqModel, ReplayModel, parse_action
from .store import Store
from .tools import ToolError, ToolExecutor, ToolTimeout

MAX_MODEL_CALLS = 20

SYSTEM = (
    "You are a software/research agent. Plain text is the only channel; "
    "there are no tool calls except the JSON protocol below.\n"
    "Reply with EXACTLY ONE JSON object per message and nothing else:\n"
    '  {"tool": "list_dir", "args": {"path": "."}}\n'
    '  {"tool": "read_file", "args": {"path": "file.py"}}\n'
    '  {"tool": "write_file", "args": {"path": "file.py", "content": "..."}}\n'
    '  {"tool": "run_command", "args": {"command": "..."}}\n'
    '  {"tool": "list_sources", "args": {}}\n'
    '  {"tool": "read_source", "args": {"source_id": "..."}}\n'
    '  {"tool": "finish", "args": {"summary": "...", "answer": "..."}}\n'
    "Each command runs in a sandbox with the workspace as /work. Files "
    "persist between commands. When the task is fully done and verified "
    "by you, use finish. For a research task, read_source shows each "
    "source with line numbers; finish's answer must cite the lines that "
    "support each claim as [source_id:firstline-lastline], e.g. "
    "[meridian-core.txt:2-3]; a single line may be cited as "
    "[source_id:line]."
)


class Tracer:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, kind: str, payload: dict):
        line = {"ts": utc_now(), "kind": kind, "payload": payload}
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())


def _copy_tree(src: Path, dst: Path):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".git"))


def save_and_publish(store: Store, task_id, attempt_id, worker_run_id,
                     runner_state, result_text, files_dir=None):
    """Write the result to this run's staging dir, then publish if this
    run is still the attempt's current worker run. Returns one of:
    'published', 'publish_refused'."""
    attempt_dir = store.attempt_dir(task_id, attempt_id)
    staging = attempt_dir / "runs" / worker_run_id / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    digest = None
    if result_text is not None:
        data = result_text.encode("utf-8")
        (staging / "result.txt").write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
    if files_dir is not None:
        _copy_tree(Path(files_dir), staging / "files")
    meta = {
        "schema_version": 1,
        "job_id": task_id,
        "attempt_id": attempt_id,
        "runner_state": runner_state,
        "result_sha256": digest,
        "worker_run_id": worker_run_id,
    }
    (staging / "attempt.json").write_text(
        json.dumps(meta, indent=1, sort_keys=True), encoding="utf-8")

    attempt = store.get_attempt(task_id, attempt_id)
    if attempt is None or attempt.get("current_worker_run_id") != worker_run_id:
        (staging / "publish_refused.json").write_text(json.dumps({
            "worker_run_id": worker_run_id,
            "current_worker_run_id": attempt.get("current_worker_run_id") if attempt else None,
            "refused_at": utc_now(),
        }, indent=1), encoding="utf-8")
        return "publish_refused"

    artifact = store.artifact_dir(task_id, attempt_id)
    if files_dir is not None:
        _copy_tree(staging / "files", artifact / "files")
    if result_text is not None:
        shutil.copyfile(staging / "result.txt", artifact / "result.txt")
    shutil.copyfile(staging / "attempt.json", artifact / "attempt.json")
    events = attempt_dir / "events"
    events.mkdir(exist_ok=True)
    event = {
        "task_id": task_id,
        "attempt_id": attempt_id,
        "worker_run_id": worker_run_id,
        "runner_state": runner_state,
        "completed_at": utc_now(),
    }
    (events / f"completion-{worker_run_id}.json").write_text(
        json.dumps(event, indent=1, sort_keys=True), encoding="utf-8")
    return "published"


def run_worker(args) -> int:
    store = Store(args.state_dir)
    task = store.get_task(args.task_id)
    if task is None:
        return 2
    spec = task["spec"]
    attempt_dir = store.attempt_dir(args.task_id, args.attempt_id)
    run_dir = attempt_dir / "runs" / args.worker_run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    tracer = Tracer(run_dir / "trace.jsonl")
    store.set_worker_run_state(args.task_id, args.attempt_id,
                               args.worker_run_id, "running",
                               {"pid": os.getpid(), "pgid": os.getpgid(0)})

    children = []
    if args.spawn_child:
        child = subprocess.Popen(["sleep", "300"])
        children.append(child.pid)
        store.set_worker_run_state(args.task_id, args.attempt_id,
                                   args.worker_run_id, "running",
                                   {"children": children})
        tracer.log("event", {"spawned_child": child.pid})

    workspace = attempt_dir / "workspace"
    if spec.get("fixture_dir") and not workspace.exists():
        _copy_tree(Path(spec["fixture_dir"]), workspace)
    workspace.mkdir(parents=True, exist_ok=True)

    if args.hold_seconds:
        tracer.log("event", {"holding_seconds": args.hold_seconds})
        time.sleep(args.hold_seconds)

    faults = json.loads(args.faults or "{}")
    executor = ToolExecutor(workspace, sources_dir=spec.get("sources_dir"),
                            faults=faults)

    if args.mode == "live":
        model = LiveGroqModel()
    else:
        replies = json.loads(Path(args.replay_file).read_text(encoding="utf-8"))
        model = ReplayModel(replies)
    if faults.get("malformed_at"):
        model = FaultModel(model, malformed_at=int(faults["malformed_at"]))

    history = [spec["prompt"]]
    finish_args = None
    calls = 0
    while calls < MAX_MODEL_CALLS:
        calls += 1
        if args.crash_after and calls > int(args.crash_after):
            tracer.log("event", {"crash_injected_after_calls": args.crash_after})
            os.kill(os.getpid(), signal.SIGKILL)
        transcript = "\n\n".join(history)
        try:
            reply = model.complete(SYSTEM, transcript)
        except Exception as exc:  # model backend failure: a failed run
            tracer.log("model_error", {"error": str(exc)[:300]})
            outcome = save_and_publish(store, args.task_id, args.attempt_id,
                                       args.worker_run_id, "failed", None)
            store.set_worker_run_state(args.task_id, args.attempt_id,
                                       args.worker_run_id, "failed",
                                       {"save": outcome,
                                        "failure_kind": "model_error"})
            return 1
        tracer.log("model_call", {
            "call": calls,
            "reply_sha256": hashlib.sha256(reply.encode("utf-8")).hexdigest(),
            "reply_head": reply[:200],
        })
        action, error = parse_action(reply)
        if error is not None:
            history.append(f"Your last reply was not a valid action ({error}). "
                           "Reply with exactly one JSON action object.")
            tracer.log("malformed_action", {"call": calls, "error": error})
            continue
        history.append(f"ACTION: {json.dumps(action)}")
        if action["tool"] == "finish":
            finish_args = action.get("args") or {}
            break
        try:
            result = executor.dispatch(action)
            observation = json.dumps(result) if not isinstance(result, str) else result
        except ToolTimeout as exc:
            observation = f"TOOL_TIMEOUT: {exc}. You may use an alternative permitted tool or command."
            tracer.log("tool_timeout", {"call": calls, "tool": action["tool"]})
        except ToolError as exc:
            observation = f"TOOL_ERROR: {exc}"
            tracer.log("tool_error", {"call": calls, "tool": action["tool"],
                                      "error": str(exc)[:200]})
        history.append(f"OBSERVATION: {observation[:3000]}")
        tracer.log("tool_call", {"call": calls, "tool": action["tool"]})

    if args.hang_after_save:
        # Save first (below), then hold resources until killed (A6 setup
        # uses --spawn-child + a never-finishing replay instead; this flag
        # is for a worker that saved and then hangs).
        pass

    if finish_args is None:
        outcome = save_and_publish(store, args.task_id, args.attempt_id,
                                   args.worker_run_id, "failed", None)
        store.set_worker_run_state(args.task_id, args.attempt_id,
                                   args.worker_run_id, "failed",
                                   {"save": outcome, "reason": "no finish",
                                    "failure_kind": "no_finish"})
        return 1

    if spec.get("kind") == "research":
        result_text = finish_args.get("answer") or ""
    else:
        files = sorted(str(p.relative_to(workspace))
                       for p in workspace.rglob("*") if p.is_file())
        result_text = json.dumps({
            "kind": "patch",
            "files": files,
            "summary": finish_args.get("summary", ""),
        }, indent=1, sort_keys=True)
    outcome = save_and_publish(
        store, args.task_id, args.attempt_id, args.worker_run_id,
        "finished", result_text,
        files_dir=workspace if spec.get("kind") != "research" else None)
    store.set_worker_run_state(args.task_id, args.attempt_id,
                               args.worker_run_id, "saved",
                               {"save": outcome})
    tracer.log("event", {"saved": outcome})
    if args.hang_after_save:
        tracer.log("event", {"hanging_after_save": True})
        while True:
            time.sleep(60)
    return 0 if outcome == "published" else 3


def late_save(args) -> int:
    """A superseded worker run wakes late and tries to publish its result.
    Exercises the real publish guard (A4)."""
    store = Store(args.state_dir)
    outcome = save_and_publish(store, args.task_id, args.attempt_id,
                               args.worker_run_id, "finished",
                               "LATE RESULT — written by a superseded worker run.")
    print(json.dumps({"late_save_outcome": outcome}))
    return 0 if outcome == "publish_refused" else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="AG-03 worker process")
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--worker-run-id", required=True)
    parser.add_argument("--mode", choices=("live", "replay", "late-save"),
                        default="live")
    parser.add_argument("--replay-file")
    parser.add_argument("--faults", default="{}")
    parser.add_argument("--crash-after", type=int)
    parser.add_argument("--spawn-child", action="store_true")
    parser.add_argument("--hang-after-save", action="store_true")
    parser.add_argument("--hold-seconds", type=int, default=0)
    args = parser.parse_args(argv)
    if args.mode == "late-save":
        return late_save(args)
    return run_worker(args)


if __name__ == "__main__":
    raise SystemExit(main())
