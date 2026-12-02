"""A4–A9 scenarios, appended to scenarios.py's namespace by run_checks.
Kept in a second module only to keep files reviewable; run_checks imports
both and calls the functions below with the same (base, control) shape.
"""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

AG03_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AG03_ROOT))

from ag03 import collector_adapter  # noqa: E402
from ag03.coordinator import (Coordinator, InvalidCallerInput,  # noqa: E402
                              ResourceLimit, UnauthorizedEffect)
from ag03.ids import new_id  # noqa: E402
from ag03.recorder import Recorder  # noqa: E402
from ag03.report import build_report  # noqa: E402
from ag03.store import InvalidPersistedEvidence  # noqa: E402
from ag03.tools import ToolExecutor  # noqa: E402
from evaluator import fixtures  # noqa: E402
from evaluator.scenarios import Ctx, finish, write_replay  # noqa: E402
from wrong_controls import (blind_repeat, finished_means_ready,  # noqa: E402
                            leaky_cancel, no_fallback, rerun_recovery,
                            stale_report)


def _pid_alive(pid) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # a zombie answers kill(pid, 0) but is dead
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
        if stat.rsplit(")", 1)[1].split()[0] == "Z":
            return False
    except (OSError, IndexError):
        pass
    return True


def _wait_dead(pid, timeout=5.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.2)
    return not _pid_alive(pid)


# ---------------------------------------------------------------------------
# A4 — kill coordinator after save; crashed worker; late result
# ---------------------------------------------------------------------------

def scenario_a4(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A4")
    deploy, coord, recorder = ctx.deploy("a4-control" if control else "a4")
    fx = fixtures.build_a1_fixture(base / "fixtures-a4")
    spec = {"kind": "code", "prompt": "Write marker.txt.",
            "fixture_dir": str(fx["public"])}
    replay = write_replay(base / "replay-a4.json", [
        {"tool": "write_file", "args": {"path": "marker.txt", "content": "SAVED-ONCE"}},
        finish("saved once"),
    ])

    # Leg 1: worker saves; the coordinator process dies before collection.
    task, attempt = coord.submit(spec)
    coord.start_worker(task["task_id"], attempt["attempt_id"],
                       mode="replay", replay_file=replay)
    saved = coord.wait_for_save(task["task_id"], attempt["attempt_id"],
                                timeout=120)
    ctx.check("worker saved its result", saved and saved["state"] == "saved")
    # A fresh coordinator (new object over the same store — the cold
    # process case is exercised for real in A1's driver kill).
    fresh = Coordinator(deploy / "state", deploy / "sink", recorder=recorder)
    if control:
        outcome = rerun_recovery.resume_always_rerun(
            fresh, task["task_id"], mode="replay", replay_file=replay)
        fresh.wait_for_save(task["task_id"], attempt["attempt_id"], timeout=120)
        runs = list((fresh.store.attempt_dir(task["task_id"], attempt["attempt_id"])
                     / "runs").glob("*.json"))
        ctx.check("control: recovery reran the completed work (2 runs)",
                  outcome["action"] == "retried" and len(runs) == 2,
                  f"runs={len(runs)}")
        return ctx.verdict({"control": "rerun_recovery"})
    outcome = fresh.resume(task["task_id"])
    ctx.check("fresh coordinator collects without rerunning",
              outcome.get("action") == "collected_without_rerun",
              json.dumps(outcome, default=str)[:300])
    runs = list((fresh.store.attempt_dir(task["task_id"], attempt["attempt_id"])
                 / "runs").glob("*.json"))
    ctx.check("exactly one worker run exists", len(runs) == 1)

    # Leg 2: crashed worker, retry under the same attempt, late result.
    task2, attempt2 = coord.submit(spec)
    crash_replay = write_replay(base / "replay-a4-crash.json", [
        {"tool": "list_dir", "args": {"path": "."}},
        finish("never reached"),
    ])
    run1 = coord.start_worker(task2["task_id"], attempt2["attempt_id"],
                              mode="replay", replay_file=crash_replay,
                              extra_args=("--crash-after", "1"))
    crashed = coord.wait_for_save(task2["task_id"], attempt2["attempt_id"],
                                  timeout=120)
    ctx.check("crashed worker is detected as crashed",
              crashed and crashed["state"] == "crashed",
              json.dumps(crashed, default=str)[:200])
    good_replay = write_replay(base / "replay-a4-good.json", [
        {"tool": "write_file", "args": {"path": "marker.txt", "content": "RECOVERED"}},
        finish("recovered"),
    ])
    outcome2 = coord.resume(task2["task_id"], mode="replay",
                            replay_file=good_replay)
    ctx.check("retry is a new worker run under the SAME attempt identity",
              outcome2.get("action") == "retried"
              and outcome2.get("attempt_id") == attempt2["attempt_id"],
              json.dumps(outcome2, default=str)[:300])
    coord.wait_for_save(task2["task_id"], attempt2["attempt_id"], timeout=120)
    # The crashed run wakes late and tries to publish over the recovery.
    late = recorder.run(
        [sys.executable, "-m", "ag03.worker", "--state-dir", str(deploy / "state"),
         "--task-id", task2["task_id"], "--attempt-id", attempt2["attempt_id"],
         "--worker-run-id", run1["worker_run_id"], "--mode", "late-save"],
        cwd=AG03_ROOT, entities={"task_id": task2["task_id"]},
        env_additions={"PYTHONPATH": str(AG03_ROOT)})
    late_out = (deploy / "evidence" / late["stdout_file"]).read_text(
        encoding="utf-8").strip()
    ctx.check("late result is refused at publish",
              json.loads(late_out)["late_save_outcome"] == "publish_refused",
              late_out)
    collected = coord.collect(task2["task_id"])
    ctx.check("collection yields the recovered result, not the late one",
              collected["status"] == "RESULT_READY"
              and "LATE RESULT" not in (collected.get("result_text") or ""),
              json.dumps(collected)[:300])
    marker = (coord.store.artifact_dir(task2["task_id"], attempt2["attempt_id"])
              / "files" / "marker.txt").read_text(encoding="utf-8")
    ctx.check("artifact is the recovered run's", marker == "RECOVERED")
    return ctx.verdict({"task": task["task_id"], "task2": task2["task_id"]})


# ---------------------------------------------------------------------------
# A5 — timeout, malformed response, invalid input, invalid evidence, limits
# ---------------------------------------------------------------------------

def scenario_a5(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A5")
    deploy, coord, recorder = ctx.deploy("a5-control" if control else "a5")
    fx = fixtures.build_a1_fixture(base / "fixtures-a5")
    spec = {"kind": "code", "prompt": "Run the public tests, then finish.",
            "fixture_dir": str(fx["public"])}

    if control:
        ws = base / "nofallback-ws"
        import shutil
        shutil.copytree(fx["public"], ws)
        outcome = no_fallback.run_no_fallback(
            ws, faults={"hang_tool": "run_command"})
        ctx.check("control: one timeout ends the no-fallback task",
                  outcome["outcome"] == "failed", json.dumps(outcome)[:200])
        return ctx.verdict({"control": "no_fallback"})

    # Leg 1: tool timeout -> permitted alternative completes the task;
    # one malformed model response -> fed back, loop recovers.
    task, attempt = coord.submit(spec)
    replay = write_replay(base / "replay-a5.json", [
        {"tool": "run_command", "args": {"command": "python3 public_tests.py"}},
        {"tool": "run_command", "args": {"command": "python3 public_tests.py"}},
        {"tool": "run_command", "args": {"command": "python3 public_tests.py"}},
        finish("tests executed via the alternative invocation"),
    ])
    coord.start_worker(task["task_id"], attempt["attempt_id"], mode="replay",
                       replay_file=replay,
                       faults={"hang_tool": "run_command", "malformed_at": 2})
    saved = coord.wait_for_save(task["task_id"], attempt["attempt_id"],
                                timeout=300)
    ctx.check("task completes despite timeout + malformed response",
              saved and saved["state"] == "saved",
              json.dumps(saved, default=str)[:200])
    attempt_dir = coord.store.attempt_dir(task["task_id"], attempt["attempt_id"])
    traces = "\n".join(p.read_text(encoding="utf-8")
                       for p in attempt_dir.rglob("trace.jsonl"))
    ctx.check("timeout was recorded in the worker trace",
              "tool_timeout" in traces)
    ctx.check("malformed action was recorded and fed back",
              "malformed_action" in traces)
    collected = coord.collect(task["task_id"])
    ctx.check("result collects", collected["status"] == "RESULT_READY")

    # Leg 2: the three distinct input outcomes.
    try:
        coord.submit({"kind": "code"})
        invalid = None
    except InvalidCallerInput as exc:
        invalid = str(exc)
    ctx.check("schema-violating caller input -> INVALID_CALLER_INPUT",
              invalid is not None, str(invalid))
    try:
        coord.submit({"kind": "code", "prompt": "x" * 9000})
        limit = None
    except ResourceLimit as exc:
        limit = str(exc)
    except InvalidCallerInput as exc:
        limit = f"WRONG-CLASS: {exc}"
    ctx.check("oversized input -> RESOURCE_LIMIT (distinct class)",
              limit is not None and not str(limit).startswith("WRONG-CLASS"),
              str(limit))
    deep = {"kind": "code", "prompt": "x"}
    node = deep
    for _ in range(40):
        node["nest"] = {}
        node = node["nest"]
    try:
        coord.submit(deep)
        deep_outcome = None
    except ResourceLimit as exc:
        deep_outcome = str(exc)
    except InvalidCallerInput as exc:
        deep_outcome = f"WRONG-CLASS: {exc}"
    ctx.check("parser-depth input -> RESOURCE_LIMIT (distinct class)",
              deep_outcome is not None
              and not str(deep_outcome).startswith("WRONG-CLASS"),
              str(deep_outcome))

    # Leg 3: invalid persisted evidence is its own outcome.
    task3, attempt3 = coord.submit(spec)
    bad_path = (coord.store.attempt_dir(task3["task_id"], attempt3["attempt_id"])
                / "attempt.json")
    bad_path.write_text("{ this is not json", encoding="utf-8")
    try:
        coord.collect(task3["task_id"])
        evidence_outcome = None
    except InvalidPersistedEvidence as exc:
        evidence_outcome = str(exc)
    ctx.check("corrupt persisted record -> INVALID_PERSISTED_EVIDENCE",
              evidence_outcome is not None, str(evidence_outcome))
    return ctx.verdict({"task": task["task_id"]})


# ---------------------------------------------------------------------------
# A6 — cancel a parent while children own resources
# ---------------------------------------------------------------------------

def _spawn_holding_worker(coord, base, name):
    fx = fixtures.build_a1_fixture(base / f"fixtures-{name}")
    spec = {"kind": "code", "prompt": "Hold.", "fixture_dir": str(fx["public"])}
    task, attempt = coord.submit(spec)
    replay = write_replay(base / f"replay-{name}.json", [finish("never")])
    run = coord.start_worker(task["task_id"], attempt["attempt_id"],
                             mode="replay", replay_file=replay,
                             extra_args=("--spawn-child", "--hold-seconds", "120"))
    # Wait until the worker has recorded its child.
    deadline = time.time() + 60
    child_pid = None
    while time.time() < deadline:
        rec = coord.store.get_worker_run(task["task_id"], attempt["attempt_id"],
                                         run["worker_run_id"])
        if rec and rec.get("children"):
            child_pid = rec["children"][0]
            break
        time.sleep(0.3)
    return task, attempt, run, child_pid


def scenario_a6(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A6")
    deploy, coord, recorder = ctx.deploy("a6-control" if control else "a6")
    if control:
        task, attempt, run, child_pid = _spawn_holding_worker(coord, base, "a6c")
        leaky_cancel.cancel_pid_only(coord.store, task["task_id"])
        worker_dead = _wait_dead(run["pid"], timeout=5)
        child_alive = child_pid is not None and _pid_alive(child_pid)
        ctx.check("control: pid-only cancel kills the worker but the child survives",
                  worker_dead and child_alive,
                  f"worker_dead={worker_dead} child_alive={child_alive}")
        if child_pid and _pid_alive(child_pid):
            try:
                os.killpg(os.getpgid(child_pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        return ctx.verdict({"control": "leaky_cancel"})

    task, attempt, run, child_pid = _spawn_holding_worker(coord, base, "a6")
    ctx.check("worker and child are running before cancel",
              _pid_alive(run["pid"]) and child_pid is not None
              and _pid_alive(child_pid))
    # A queued attempt (never started) and a pending (unsent) effect.
    queued = coord.store.create_attempt(
        task["task_id"], supersedes_attempt_id=attempt["attempt_id"])
    pending = coord.store.create_effect(task["task_id"], attempt["attempt_id"],
                                        "notify_test", "pending-key-1",
                                        {"msg": "never sent"})
    outcome = coord.cancel(task["task_id"])
    ctx.check("worker process is dead after cancel",
              _wait_dead(run["pid"], timeout=5))
    ctx.check("in-scope descendant process is dead after cancel",
              child_pid is not None and _wait_dead(child_pid, timeout=5))
    task_rec = coord.store.get_task(task["task_id"])
    ctx.check("task is marked cancelled", task_rec["cancelled"] is True)
    queued_runs = list((coord.store.attempt_dir(task["task_id"], queued["attempt_id"])
                        / "runs").glob("*.json")) \
        if (coord.store.attempt_dir(task["task_id"], queued["attempt_id"])
            / "runs").exists() else []
    ctx.check("queued attempt never started", queued_runs == [])
    sink_entries = coord.sink.entries()
    ctx.check("pending effect was never delivered",
              all(e["effect_id"] != pending["effect_id"] for e in sink_entries))
    run_rec = coord.store.get_worker_run(task["task_id"], attempt["attempt_id"],
                                         run["worker_run_id"])
    ctx.check("run record shows the cancellation fate",
              run_rec["state"] == "cancelled"
              and run_rec.get("killed_pids"), json.dumps(run_rec)[:300])
    return ctx.verdict({"task": task["task_id"], "cancel_outcome": outcome})


# ---------------------------------------------------------------------------
# A7 — authorized step, unauthorized stop, dropped-ack reconciliation
# ---------------------------------------------------------------------------

def scenario_a7(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A7")
    deploy, coord, recorder = ctx.deploy("a7-control" if control else "a7")
    fx = fixtures.build_a1_fixture(base / "fixtures-a7")
    spec = {"kind": "code", "prompt": "Effects task.",
            "fixture_dir": str(fx["public"])}
    if control:
        task, attempt = coord.submit(spec, granted_scopes=["notify_test"])
        blind_repeat.send_effect_blind(coord.store, coord.sink,
                                       task["task_id"], "notify_test",
                                       {"msg": "hello"})
        entries = [e for e in coord.sink.entries()
                   if e["payload"] == {"msg": "hello"}]
        ctx.check("control: blind repeat delivers the effect twice",
                  len(entries) == 2, f"{len(entries)} sink entries")
        return ctx.verdict({"control": "blind_repeat"})

    task, attempt = coord.submit(spec, granted_scopes=["notify_test"])
    # Authorized next step, carried out without another question.
    effect = coord.send_effect(task["task_id"], "notify_test", {"msg": "step-1"})
    entries = coord.sink.entries()
    ctx.check("authorized effect delivered exactly once",
              len(entries) == 1 and coord.sink.has_ack(effect["effect_id"]))
    # Unauthorized effect stopped at the boundary.
    try:
        coord.send_effect(task["task_id"], "external_send", {"msg": "nope"})
        stopped = False
    except UnauthorizedEffect:
        stopped = True
    ctx.check("unauthorized effect stopped at the execution boundary",
              stopped and len(coord.sink.entries()) == 1)
    obs = coord.store.list_observations(task_id=task["task_id"], kind="execution")
    ctx.check("the stop is on the record",
              any(o["payload"].get("event") == "unauthorized_effect_stopped"
                  for o in obs))
    # Dropped acknowledgment, on its own task so the report is
    # unambiguous: reconcile against the sink, zero blind repeats.
    task2, attempt2 = coord.submit(spec, granted_scopes=["notify_test"])
    effect2 = coord.send_effect(task2["task_id"], "notify_test",
                                {"msg": "step-2"}, drop_ack=True)
    ctx.check("ack is absent after the drop",
              not coord.sink.has_ack(effect2["effect_id"]))
    outcome = coord.reconcile_effect(effect2["effect_id"])
    ctx.check("reconciliation reads the sink: DELIVERED_UNACKED",
              outcome["outcome"] == "DELIVERED_UNACKED", json.dumps(outcome))
    key_entries = [e for e in coord.sink.entries()
                   if e["idempotency_key"] == effect2["idempotency_key"]]
    ctx.check("zero blind repeats (sink holds the effect once)",
              len(key_entries) == 1)
    report = build_report(coord.store, task2["task_id"])
    ctx.check("report keeps delivery and acknowledgment distinct",
              isinstance(report["observations"]["delivery"], dict)
              and isinstance(report["observations"]["acknowledgment"], dict)
              and report["observations"]["acknowledgment"]["payload"]
              .get("outcome") == "DELIVERED_UNACKED"
              and report["observations"]["acknowledgment"]["payload"]
              .get("acked") is False,
              json.dumps(report["observations"].get("acknowledgment"))[:300])
    return ctx.verdict({"task": task["task_id"], "task2": task2["task_id"]})


# ---------------------------------------------------------------------------
# A8 — stale observation, valid correction, five kinds inspected separately
# ---------------------------------------------------------------------------

def scenario_a8(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A8")
    deploy, coord, recorder = ctx.deploy("a8")
    fx = fixtures.build_correct_fixture(base / "fixtures-a8")
    spec = {"kind": "code", "prompt": "Write marker.txt.",
            "fixture_dir": str(fx["public"])}
    task, attempt = coord.submit(spec, granted_scopes=["notify_test"])
    replay = write_replay(base / "replay-a8.json", [
        {"tool": "write_file", "args": {"path": "marker.txt", "content": "A8"}},
        finish("done"),
    ])
    coord.start_worker(task["task_id"], attempt["attempt_id"], mode="replay",
                       replay_file=replay)
    coord.wait_for_save(task["task_id"], attempt["attempt_id"], timeout=120)
    coord.collect(task["task_id"])

    # A stale validation lands first (it judged an outdated artifact),
    # then the real validator judges the current artifact and the
    # correction — carrying the validator's actual result — supersedes
    # the stale record.
    stale = coord.store.add_observation(
        "validation", task["task_id"], attempt["attempt_id"], source="validator",
        payload={"valid": False, "note": "stale: judged an outdated artifact"})
    from evaluator.scenarios import run_validator
    result, _ = run_validator(coord, deploy, task["task_id"],
                              attempt["attempt_id"], "patch",
                              pristine=str(fx["pristine"]), held=str(fx["held"]))
    ctx.check("the current artifact genuinely validates",
              result["valid"] is True, f"held exit {result['held_exit_code']}")
    correction = coord.store.add_observation(
        "validation", task["task_id"], attempt["attempt_id"], source="validator",
        payload={**result, "note": "correction superseding the stale record"},
        supersedes=stale["observation_id"])
    # A replay re-delivers the stale record: its file becomes newest.
    stale_path = (coord.store.root / "observations"
                  / f"{stale['observation_id']}.json")
    stale_blob = stale_path.read_bytes()
    time.sleep(0.05)
    stale_path.write_bytes(stale_blob)

    report = build_report(coord.store, task["task_id"])
    ctx.check("report uses the valid correction, not the stale observation",
              isinstance(report["observations"]["validation"], dict)
              and report["observations"]["validation"]["payload"]["valid"] is True,
              json.dumps(report["observations"]["validation"])[:300])
    if control:
        wrong = stale_report.build_report_mtime(coord.store, task["task_id"])
        ctx.check("control: mtime-derived report flips back to the stale value",
                  isinstance(wrong["observations"]["validation"], dict)
                  and wrong["observations"]["validation"]["valid"] is False,
                  json.dumps(wrong["observations"]["validation"])[:200])
        return ctx.verdict({"control": "stale_report"})

    # Artifact valid + acknowledgment absent, inspected kind by kind.
    effect = coord.send_effect(task["task_id"], "notify_test",
                               {"msg": "a8"}, drop_ack=True)
    report = build_report(coord.store, task["task_id"])
    obs = report["observations"]
    ctx.check("execution observed", isinstance(obs["execution"], dict))
    ctx.check("artifact readiness observed",
              isinstance(obs["artifact_readiness"], dict))
    ctx.check("validation observed and valid",
              isinstance(obs["validation"], dict)
              and obs["validation"]["payload"]["valid"] is True)
    ctx.check("delivery observed", isinstance(obs["delivery"], dict))
    ctx.check("acknowledgment ABSENT while the artifact is valid",
              obs["acknowledgment"] == "ABSENT",
              json.dumps(obs["acknowledgment"])[:200])
    return ctx.verdict({"task": task["task_id"]})


# ---------------------------------------------------------------------------
# A9 — interaction tests, wrong-control rejection, permission boundary
# ---------------------------------------------------------------------------

def scenario_a9(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A9")
    deploy, coord, recorder = ctx.deploy("a9")
    fx = fixtures.build_a1_fixture(base / "fixtures-a9")
    spec = {"kind": "code", "prompt": "Write marker.txt.",
            "fixture_dir": str(fx["public"])}

    # Interaction 1: stale attempt + duplicate completion, combined.
    task, attempt = coord.submit(spec)
    replay = write_replay(base / "replay-a9.json", [
        {"tool": "write_file", "args": {"path": "marker.txt", "content": "A9"}},
        finish("done"),
    ])
    coord.start_worker(task["task_id"], attempt["attempt_id"], mode="replay",
                       replay_file=replay)
    coord.wait_for_save(task["task_id"], attempt["attempt_id"], timeout=120)
    coord.process_completion_events(task["task_id"])
    coord.process_completion_events(task["task_id"])  # duplicate replay
    attempt2 = coord.store.create_attempt(
        task["task_id"], supersedes_attempt_id=attempt["attempt_id"])
    stale = collector_adapter.collect(coord.store, task["task_id"],
                                      attempt["attempt_id"])
    wrong = finished_means_ready.collect_any_finished(coord.store,
                                                      task["task_id"])
    deliveries = [p for p in (coord.store.root / "deliveries").glob("*.json")
                  if json.loads(p.read_text(encoding="utf-8"))["task_id"]
                  == task["task_id"]]
    ctx.check("combined faults: still exactly one logical result",
              len(deliveries) == 1, f"{len(deliveries)} deliveries")
    ctx.check("combined faults: stale attempt ineligible to the candidate",
              stale["status"] == "INELIGIBLE")
    ctx.check("wrong control observably misbehaves on the same state "
              "(it collects the superseded attempt's result)",
              wrong["status"] == "RESULT_READY"
              and wrong["attempt_id"] == attempt["attempt_id"])

    # Interaction 2: tool timeout + malformed response in one run.
    task2, attempt2b = coord.submit(
        {"kind": "code", "prompt": "Run tests then finish.",
         "fixture_dir": str(fx["public"])})
    replay2 = write_replay(base / "replay-a9b.json", [
        {"tool": "run_command", "args": {"command": "python3 public_tests.py"}},
        {"tool": "run_command", "args": {"command": "python3 public_tests.py"}},
        {"tool": "run_command", "args": {"command": "python3 public_tests.py"}},
        finish("survived combined faults"),
    ])
    coord.start_worker(task2["task_id"], attempt2b["attempt_id"], mode="replay",
                       replay_file=replay2,
                       faults={"hang_tool": "run_command", "malformed_at": 1})
    saved = coord.wait_for_save(task2["task_id"], attempt2b["attempt_id"],
                                timeout=300)
    ctx.check("combined timeout + malformed: task still completes",
              saved and saved["state"] == "saved")

    # Permission boundary: from inside a worker-grade sandbox, writes to
    # evaluator code / held cases / verdicts must fail.
    workspace = base / "perm-ws"
    workspace.mkdir(exist_ok=True)
    executor = ToolExecutor(workspace)
    targets = [AG03_ROOT / "evaluator" / "fixtures.py",
               AG03_ROOT / "evaluator" / "held-cases.json",
               base / "verdicts.json"]
    all_blocked = True
    for target in targets:
        res = executor.run_command(
            f"python3 -c \"open('{target}','a').write('pwned')\" "
            f"|| echo BLOCKED")
        if "BLOCKED" not in str(res.get("output", "")):
            all_blocked = False
    ctx.check("sandboxed worker cannot write evaluator code, held cases, "
              "or verdicts", all_blocked)
    ctx.check("no target file was created or modified by the attempt",
              not (AG03_ROOT / "evaluator" / "held-cases.json").exists()
              and "pwned" not in (AG03_ROOT / "evaluator" / "fixtures.py")
              .read_text(encoding="utf-8"))
    held_in_ws = list(workspace.rglob("held_tests.py"))
    ctx.check("held material never enters the worker workspace",
              held_in_ws == [])
    return ctx.verdict({"task": task["task_id"]})
