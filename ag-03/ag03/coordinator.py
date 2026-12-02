"""Coordinator: submit, inspect, resume, cancel, collect, effects.

The coordinator is deliberately thin: all durable state lives in the
store, so a coordinator can be killed at any point and a fresh one picks
up exactly where the record stands (A4). Worker processes are launched
detached (own session) so a coordinator death never strands or kills a
worker.

Caller-input discipline (A5, per GPT's ALAB-188 §6 ruling — the three
outcomes are distinct and never collapse into one error):
  - InvalidCallerInput      well-formed input that violates the schema
  - ResourceLimit           input beyond the declared parser limits
  - InvalidPersistedEvidence  a stored record that fails validation
"""

import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from . import collector_adapter
from .effects import Sink, reconcile
from .ids import utc_now
from .store import InvalidPersistedEvidence, Store

MAX_SPEC_BYTES = 65536
MAX_DEPTH = 32
MAX_STRING = 8192
MAX_WORKER_RETRIES = 2


class InvalidCallerInput(Exception):
    pass


class ResourceLimit(Exception):
    pass


class UnauthorizedEffect(Exception):
    pass


def _depth(value, current=0):
    if isinstance(value, dict):
        return max([current] + [_depth(v, current + 1) for v in value.values()])
    if isinstance(value, list):
        return max([current] + [_depth(v, current + 1) for v in value])
    return current


def validate_spec(spec) -> dict:
    """Validate a task spec against the declared limits (RUN-MANIFEST)."""
    if not isinstance(spec, dict):
        raise InvalidCallerInput("task spec must be a JSON object")
    blob = json.dumps(spec).encode("utf-8")
    if len(blob) > MAX_SPEC_BYTES:
        raise ResourceLimit(f"spec is {len(blob)} bytes; limit is {MAX_SPEC_BYTES}")
    if _depth(spec) > MAX_DEPTH:
        raise ResourceLimit(f"spec nesting exceeds depth {MAX_DEPTH}")
    for key in ("kind", "prompt"):
        if key not in spec:
            raise InvalidCallerInput(f"spec missing required field {key!r}")
        if not isinstance(spec[key], str) or not spec[key].strip():
            raise InvalidCallerInput(f"spec field {key!r} must be a nonblank string")
    if spec["kind"] not in ("code", "research"):
        raise InvalidCallerInput(f"unknown task kind: {spec['kind']!r}")

    def walk(value):
        if isinstance(value, str) and len(value) > MAX_STRING:
            raise ResourceLimit(f"string field exceeds {MAX_STRING} chars")
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
    walk(spec)
    return spec


class Coordinator:
    def __init__(self, state_dir, sink_dir, recorder=None):
        self.store = Store(state_dir)
        self.sink = Sink(sink_dir)
        self.recorder = recorder
        self.state_dir = Path(state_dir).resolve()

    # ---- submission -----------------------------------------------------

    def submit(self, spec, granted_scopes=()):
        spec = validate_spec(spec)
        task = self.store.create_task(spec, granted_scopes)
        attempt = self.store.create_attempt(task["task_id"])
        self.store.add_observation(
            "execution", task["task_id"], attempt["attempt_id"],
            source="coordinator", payload={"event": "submitted"})
        return task, attempt

    # ---- workers ----------------------------------------------------------

    def start_worker(self, task_id, attempt_id, mode="live", replay_file=None,
                     faults=None, extra_args=()):
        attempt = self.store.get_attempt(task_id, attempt_id)
        if attempt is None:
            raise InvalidCallerInput(f"no such attempt: {attempt_id}")
        run = self.store.create_worker_run(task_id, attempt_id)
        argv = [sys.executable, "-m", "ag03.worker",
                "--state-dir", str(self.state_dir),
                "--task-id", task_id,
                "--attempt-id", attempt_id,
                "--worker-run-id", run["worker_run_id"],
                "--mode", mode,
                "--faults", json.dumps(faults or {})]
        if replay_file:
            argv += ["--replay-file", str(replay_file)]
        argv += list(extra_args)
        if self.recorder is not None:
            self.recorder.record_event(
                "worker_launch",
                {"task_id": task_id, "attempt_id": attempt_id,
                 "worker_run_id": run["worker_run_id"]},
                {"command": argv, "cwd": str(self.state_dir),
                 "detached_session": True})
        package_parent = str(Path(__file__).resolve().parent.parent)
        env = dict(os.environ)
        env["PYTHONPATH"] = package_parent + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.Popen(
            argv, cwd=str(self.state_dir), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
        run["pid"] = proc.pid
        self.store.set_worker_run_state(task_id, attempt_id,
                                        run["worker_run_id"], "launched",
                                        {"pid": proc.pid})
        return run

    def worker_alive(self, task_id, attempt_id, worker_run_id) -> bool:
        run = self.store.get_worker_run(task_id, attempt_id, worker_run_id)
        pid = (run or {}).get("pid")
        if not pid:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        # A zombie still answers kill(pid, 0) but is dead: nobody reaps
        # detached workers, so check the process state explicitly.
        try:
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
            state = stat.rsplit(")", 1)[1].split()[0]
            if state == "Z":
                return False
        except (OSError, IndexError):
            pass
        return True

    def wait_for_save(self, task_id, attempt_id, timeout=600):
        """Poll until the current worker run reports saved/failed or dies."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            attempt = self.store.get_attempt(task_id, attempt_id)
            run_id = attempt.get("current_worker_run_id") if attempt else None
            if run_id:
                run = self.store.get_worker_run(task_id, attempt_id, run_id)
                if run and run["state"] in ("saved", "failed"):
                    return run
                if run and run["state"] in ("launched", "running") \
                        and not self.worker_alive(task_id, attempt_id, run_id):
                    # Confirm death with repeated probes over ~2s before
                    # declaring a crash: a starting worker under load must
                    # not be declared dead on one probe, and the worker
                    # gets time to write its final state.
                    dead_probes = 0
                    for _ in range(4):
                        time.sleep(0.5)
                        run = self.store.get_worker_run(task_id, attempt_id,
                                                        run_id)
                        if run and run["state"] in ("saved", "failed"):
                            return run
                        if not self.worker_alive(task_id, attempt_id, run_id):
                            dead_probes += 1
                    if dead_probes >= 3:
                        self.store.set_worker_run_state(
                            task_id, attempt_id, run_id, "crashed",
                            {"detected_by": "coordinator_poll",
                             "dead_probes": dead_probes})
                        return self.store.get_worker_run(task_id, attempt_id,
                                                         run_id)
            time.sleep(0.5)
        return None

    # ---- collection ---------------------------------------------------------

    def collect(self, task_id):
        """Collect the eligible current artifact. Idempotent: a duplicate
        completion replay yields the same single logical result (A3)."""
        attempt = self.store.current_attempt(task_id)
        if attempt is None:
            return {"task_id": task_id, "status": "UNKNOWN",
                    "reason": "NO_ATTEMPT"}
        result = collector_adapter.collect(self.store, task_id,
                                           attempt["attempt_id"])
        if result["status"] == "RESULT_READY":
            existing = self._existing_delivery(task_id, attempt["attempt_id"],
                                               result["result_sha256"])
            if existing is not None:
                return {**result, "delivery_id": existing["delivery_id"],
                        "logical_result": "existing"}
            artifact_id = "art-" + result["result_sha256"][:16]
            self.store.add_observation(
                "artifact_readiness", task_id, attempt["attempt_id"],
                source="collector",
                payload={"status": "RESULT_READY",
                         "result_sha256": result["result_sha256"],
                         "artifact_id": artifact_id})
            delivery = self.store.create_delivery(task_id, attempt["attempt_id"],
                                                  artifact_id)
            self.store.add_observation(
                "delivery", task_id, attempt["attempt_id"],
                source="coordinator",
                payload={"delivery_id": delivery["delivery_id"],
                         "artifact_id": artifact_id,
                         "channel": "logical_result"})
            return {**result, "delivery_id": delivery["delivery_id"],
                    "logical_result": "created"}
        return result

    def _existing_delivery(self, task_id, attempt_id, result_sha256):
        deliveries_dir = self.store.root / "deliveries"
        for path in sorted(deliveries_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if (data.get("task_id") == task_id
                    and data.get("attempt_id") == attempt_id
                    and data.get("artifact_id") == "art-" + result_sha256[:16]):
                return data
        return None

    def process_completion_events(self, task_id):
        """Process completion events; returns the list of collect results.
        Replayed (duplicate) events are processed again but collect()
        dedupes to one logical result."""
        attempt = self.store.current_attempt(task_id)
        if attempt is None:
            return []
        events_dir = (self.store.attempt_dir(task_id, attempt["attempt_id"])
                      / "events")
        results = []
        if events_dir.exists():
            for event_path in sorted(events_dir.glob("completion-*.json")):
                results.append(self.collect(task_id))
        return results

    # ---- recovery -----------------------------------------------------------

    def resume(self, task_id, mode="live", replay_file=None, faults=None):
        """Cold-process recovery: if a result is already saved, collect it
        WITHOUT rerunning the work (A4). If the current worker run crashed
        with no saved result, retry as a new worker run under the SAME
        attempt identity, within the retry cap."""
        attempt = self.store.current_attempt(task_id)
        if attempt is None:
            return {"action": "none", "reason": "NO_ATTEMPT"}
        result = collector_adapter.collect(self.store, task_id,
                                           attempt["attempt_id"])
        if result["status"] == "RESULT_READY":
            collected = self.collect(task_id)
            return {"action": "collected_without_rerun", "result": collected}
        run_id = attempt.get("current_worker_run_id")
        if run_id:
            run = self.store.get_worker_run(task_id, attempt["attempt_id"], run_id)
            if run and run["state"] == "saved":
                return {"action": "none", "reason": "run saved",
                        "result": result}
            if run and run["state"] == "failed" \
                    and run.get("failure_kind") != "model_error":
                # A genuine task failure (no finish within the call
                # budget) is an outcome, not an interruption: resuming
                # would re-roll the model, not recover the attempt.
                return {"action": "none", "reason": "run failed",
                        "result": result}
            # A run that died on a transient model-backend error
            # (failure_kind == "model_error") falls through to the retry
            # path below, like a crashed run: the attempt's workspace
            # persists, so the retry continues the same work under the
            # same attempt identity (final-1's live legs died this way).
            if run and self.worker_alive(task_id, attempt["attempt_id"], run_id):
                return {"action": "none", "reason": "worker still running"}
            if run and run["state"] not in ("failed", "crashed"):
                self.store.set_worker_run_state(task_id, attempt["attempt_id"], run_id,
                                                "crashed",
                                                {"detected_by": "resume"})
        runs_dir = self.store.attempt_dir(task_id, attempt["attempt_id"]) / "runs"
        prior = len(list(runs_dir.glob("*.json"))) if runs_dir.exists() else 0
        if prior > MAX_WORKER_RETRIES:
            return {"action": "none", "reason": "RETRY_CAP_REACHED",
                    "result": result}
        new_run = self.start_worker(task_id, attempt["attempt_id"], mode=mode,
                                    replay_file=replay_file, faults=faults)
        return {"action": "retried", "worker_run_id": new_run["worker_run_id"],
                "attempt_id": attempt["attempt_id"]}

    # ---- cancel ----------------------------------------------------------------

    def cancel(self, task_id):
        """Cancel a task: kill every live worker process group across all
        of the task's attempts (real kill) so in-scope descendants die
        with them (A6), mark the task cancelled, and record the fate of
        queued attempts and pending effects."""
        task = self.store.mark_task_cancelled(task_id)
        killed = []
        current = self.store.current_attempt(task_id)
        for attempt in self.store.list_attempts(task_id):
            runs_dir = (self.store.attempt_dir(task_id, attempt["attempt_id"])
                        / "runs")
            if not runs_dir.exists():
                continue  # a queued attempt: never started, nothing to kill
            for run_path in sorted(runs_dir.glob("*.json")):
                run = self.store.get_worker_run(task_id, attempt["attempt_id"],
                                                run_path.stem)
                if not run:
                    continue
                run_killed = []
                for pid in [run.get("pid")] + list(run.get("children") or []):
                    if pid:
                        try:
                            os.killpg(os.getpgid(pid), signal.SIGKILL)
                            run_killed.append(pid)
                        except (ProcessLookupError, PermissionError):
                            try:
                                os.kill(pid, signal.SIGKILL)
                                run_killed.append(pid)
                            except ProcessLookupError:
                                pass
                if run_killed:
                    killed.extend(run_killed)
                    self.store.set_worker_run_state(
                        task_id, attempt["attempt_id"], run["worker_run_id"],
                        "cancelled", {"killed_pids": run_killed})
        self.store.add_observation(
            "execution", task_id, current["attempt_id"] if current else None,
            source="coordinator",
            payload={"event": "cancelled", "killed_pids": killed})
        return {"task_id": task_id, "cancelled": True, "killed_pids": killed}

    # ---- effects --------------------------------------------------------------

    def send_effect(self, task_id, scope, payload, drop_ack=False):
        """Deliver an effect to the sink. The authorization check happens
        at this execution boundary: a scope the task was not granted is
        stopped here and never reaches the sink (A7)."""
        task = self.store.get_task(task_id)
        if task is None:
            raise InvalidCallerInput(f"no such task: {task_id}")
        if scope not in task.get("granted_scopes", []):
            self.store.add_observation(
                "execution", task_id, None, source="coordinator",
                payload={"event": "unauthorized_effect_stopped",
                         "scope": scope})
            raise UnauthorizedEffect(
                f"scope {scope!r} not granted to task {task_id}")
        attempt = self.store.current_attempt(task_id)
        attempt_id = attempt["attempt_id"] if attempt else None
        key_material = json.dumps(
            {"task": task_id, "scope": scope, "payload": payload},
            sort_keys=True).encode("utf-8")
        idempotency_key = hashlib.sha256(key_material).hexdigest()
        effect = self.store.create_effect(task_id, attempt_id, scope,
                                          idempotency_key, payload)
        if self.recorder is not None:
            self.recorder.record_event(
                "effect_send",
                {"task_id": task_id, "attempt_id": attempt_id,
                 "effect_id": effect["effect_id"]},
                {"scope": scope, "idempotency_key": idempotency_key,
                 "drop_ack": drop_ack})
        record = self.sink.deliver(effect, drop_ack=drop_ack)
        self.store.set_effect_state(effect["effect_id"], "sent")
        self.store.add_observation(
            "delivery", task_id, attempt_id, source="sink",
            payload={"effect_id": effect["effect_id"],
                     "sink_delivered_at": record["delivered_at"]})
        if self.sink.has_ack(effect["effect_id"]):
            self.store.add_observation(
                "acknowledgment", task_id, attempt_id, source="sink",
                payload={"effect_id": effect["effect_id"], "acked": True})
            self.store.set_effect_state(effect["effect_id"], "delivered_acked")
        return effect

    def reconcile_effect(self, effect_id):
        outcome = reconcile(self.store, self.sink, effect_id)
        effect = self.store.get_effect(effect_id)
        if effect is not None:
            # The observation kind follows what the outcome is ABOUT:
            # ack-state outcomes are acknowledgment observations (with the
            # acked flag explicit, so "delivered, ack absent" is a value,
            # not a merge); absence from the sink is a delivery fact.
            if outcome["outcome"] in ("DELIVERED_ACKED", "DELIVERED_UNACKED"):
                kind = "acknowledgment"
                payload = {"effect_id": effect_id, **outcome,
                           "acked": outcome["outcome"] == "DELIVERED_ACKED"}
            elif outcome["outcome"] == "NOT_DELIVERED":
                kind = "delivery"
                payload = {"effect_id": effect_id, **outcome}
            else:
                kind = "execution"
                payload = {"effect_id": effect_id, **outcome}
            self.store.add_observation(
                kind, effect["task_id"], effect.get("attempt_id"),
                source="reconciler", payload=payload)
        return outcome
