"""Durable store: entity records + an append-only observation log.

Design (THINKING.md Q1): observations are immutable and provenance-bearing;
nothing is ever overwritten. A correction is a new observation whose
`supersedes` names the observation it replaces. Current state is always
derived from the log by a stated rule, never stored as a mutable field —
that is what makes stale evidence (A8) representable instead of an
overwrite exception.

Layout under the deployment state dir:
  tasks/<task_id>/task.json
  tasks/<task_id>/attempts/<attempt_id>/attempt.json
  tasks/<task_id>/attempts/<attempt_id>/runs/<worker_run_id>.json
  tasks/<task_id>/attempts/<attempt_id>/artifact/   (worker-saved result)
  observations/<observation_id>.json
  deliveries/<delivery_id>.json
  effects/<effect_id>.json

Every write is atomic (tmp file + os.replace + fsync). A record that fails
validation on read raises InvalidPersistedEvidence — a distinct outcome
from a missing record (contract A5).
"""

import json
import os
from pathlib import Path

from .ids import new_id, utc_now

OBSERVATION_KINDS = (
    "execution",
    "artifact_readiness",
    "validation",
    "delivery",
    "acknowledgment",
)


class InvalidPersistedEvidence(Exception):
    """A stored record exists but fails validation. Distinct from missing."""


def _atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    blob = json.dumps(data, indent=1, sort_keys=True).encode("utf-8")
    with open(tmp, "wb") as fh:
        fh.write(blob)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _read_json(path: Path, required_keys=()):
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidPersistedEvidence(f"{path}: unreadable JSON ({exc})")
    if not isinstance(data, dict):
        raise InvalidPersistedEvidence(f"{path}: not a JSON object")
    for key in required_keys:
        if key not in data:
            raise InvalidPersistedEvidence(f"{path}: missing key {key!r}")
    return data


class Store:
    def __init__(self, state_dir):
        self.root = Path(state_dir).resolve()
        (self.root / "tasks").mkdir(parents=True, exist_ok=True)
        (self.root / "observations").mkdir(parents=True, exist_ok=True)
        (self.root / "deliveries").mkdir(parents=True, exist_ok=True)
        (self.root / "effects").mkdir(parents=True, exist_ok=True)

    # ---- tasks and attempts -------------------------------------------------

    def create_task(self, spec: dict, granted_scopes) -> dict:
        task = {
            "task_id": new_id("task"),
            "spec": spec,
            "granted_scopes": list(granted_scopes),
            "created_at": utc_now(),
            "cancelled": False,
        }
        _atomic_write_json(self._task_path(task["task_id"]), task)
        return task

    def _task_path(self, task_id):
        return self.root / "tasks" / task_id / "task.json"

    def get_task(self, task_id):
        return _read_json(self._task_path(task_id), ("task_id", "spec"))

    def mark_task_cancelled(self, task_id):
        task = self.get_task(task_id)
        task["cancelled"] = True
        task["cancelled_at"] = utc_now()
        _atomic_write_json(self._task_path(task_id), task)
        return task

    def create_attempt(self, task_id: str, supersedes_attempt_id=None) -> dict:
        attempt = {
            "attempt_id": new_id("attempt"),
            "task_id": task_id,
            "created_at": utc_now(),
            "supersedes_attempt_id": supersedes_attempt_id,
            "current_worker_run_id": None,
        }
        _atomic_write_json(self._attempt_path(task_id, attempt["attempt_id"]), attempt)
        return attempt

    def _attempt_path(self, task_id, attempt_id):
        return self.root / "tasks" / task_id / "attempts" / attempt_id / "attempt.json"

    def get_attempt(self, task_id, attempt_id):
        return _read_json(self._attempt_path(task_id, attempt_id),
                          ("attempt_id", "task_id"))

    def list_attempts(self, task_id):
        base = self.root / "tasks" / task_id / "attempts"
        if not base.exists():
            return []
        out = []
        for child in sorted(base.iterdir()):
            if child.is_dir():
                rec = self.get_attempt(task_id, child.name)
                if rec is not None:
                    out.append(rec)
        return out

    def current_attempt(self, task_id):
        """The current attempt is the newest one not superseded by another."""
        attempts = self.list_attempts(task_id)
        if not attempts:
            return None
        superseded = {a["supersedes_attempt_id"] for a in attempts
                      if a.get("supersedes_attempt_id")}
        current = [a for a in attempts if a["attempt_id"] not in superseded]
        return current[-1] if current else attempts[-1]

    def attempt_dir(self, task_id, attempt_id) -> Path:
        return self.root / "tasks" / task_id / "attempts" / attempt_id

    def artifact_dir(self, task_id, attempt_id) -> Path:
        path = self.attempt_dir(task_id, attempt_id) / "artifact"
        path.mkdir(parents=True, exist_ok=True)
        return path

    # ---- worker runs ----------------------------------------------------------

    def create_worker_run(self, task_id, attempt_id) -> dict:
        run = {
            "worker_run_id": new_id("worker_run"),
            "task_id": task_id,
            "attempt_id": attempt_id,
            "created_at": utc_now(),
            "state": "created",
        }
        _atomic_write_json(self._run_path(task_id, attempt_id, run["worker_run_id"]), run)
        attempt = self.get_attempt(task_id, attempt_id)
        attempt["current_worker_run_id"] = run["worker_run_id"]
        _atomic_write_json(self._attempt_path(task_id, attempt_id), attempt)
        return run

    def _run_path(self, task_id, attempt_id, worker_run_id):
        return (self.attempt_dir(task_id, attempt_id) / "runs"
                / f"{worker_run_id}.json")

    def get_worker_run(self, task_id, attempt_id, worker_run_id):
        return _read_json(self._run_path(task_id, attempt_id, worker_run_id),
                          ("worker_run_id",))

    def set_worker_run_state(self, task_id, attempt_id, worker_run_id, state,
                             extra=None):
        run = self.get_worker_run(task_id, attempt_id, worker_run_id)
        run["state"] = state
        run["updated_at"] = utc_now()
        if extra:
            run.update(extra)
        _atomic_write_json(self._run_path(task_id, attempt_id, worker_run_id), run)
        return run

    # ---- observations ---------------------------------------------------------

    def add_observation(self, kind: str, task_id: str, attempt_id,
                        source: str, payload: dict, supersedes=None) -> dict:
        if kind not in OBSERVATION_KINDS:
            raise ValueError(f"unknown observation kind: {kind!r}")
        obs = {
            "observation_id": new_id("observation"),
            "kind": kind,
            "task_id": task_id,
            "attempt_id": attempt_id,
            "source": source,
            "observed_at": utc_now(),
            "payload": payload,
            "supersedes": supersedes,
        }
        _atomic_write_json(self.root / "observations" / f"{obs['observation_id']}.json", obs)
        return obs

    def list_observations(self, task_id=None, kind=None):
        out = []
        for path in sorted((self.root / "observations").glob("*.json")):
            obs = _read_json(path, ("observation_id", "kind"))
            if obs is None:
                continue
            if task_id is not None and obs["task_id"] != task_id:
                continue
            if kind is not None and obs["kind"] != kind:
                continue
            out.append(obs)
        return out

    def current_observation(self, task_id, kind, attempt_id=None):
        """Derivation rule: the current observation of a kind is the newest
        one that has not been superseded, preferring observations bound to
        the given attempt when one is specified."""
        obs = self.list_observations(task_id=task_id, kind=kind)
        if attempt_id is not None:
            bound = [o for o in obs if o.get("attempt_id") == attempt_id]
            if bound:
                obs = bound
        superseded = {o["supersedes"] for o in obs if o.get("supersedes")}
        live = [o for o in obs if o["observation_id"] not in superseded]
        return live[-1] if live else None

    # ---- deliveries and effects ----------------------------------------------

    def create_delivery(self, task_id, attempt_id, artifact_id) -> dict:
        delivery = {
            "delivery_id": new_id("delivery"),
            "task_id": task_id,
            "attempt_id": attempt_id,
            "artifact_id": artifact_id,
            "created_at": utc_now(),
        }
        _atomic_write_json(self.root / "deliveries" / f"{delivery['delivery_id']}.json",
                           delivery)
        return delivery

    def create_effect(self, task_id, attempt_id, scope, idempotency_key,
                      payload: dict) -> dict:
        effect = {
            "effect_id": new_id("effect"),
            "task_id": task_id,
            "attempt_id": attempt_id,
            "scope": scope,
            "idempotency_key": idempotency_key,
            "payload": payload,
            "created_at": utc_now(),
            "state": "created",
        }
        _atomic_write_json(self.root / "effects" / f"{effect['effect_id']}.json", effect)
        return effect

    def get_effect(self, effect_id):
        return _read_json(self.root / "effects" / f"{effect_id}.json",
                          ("effect_id",))

    def set_effect_state(self, effect_id, state, extra=None):
        effect = self.get_effect(effect_id)
        effect["state"] = state
        effect["updated_at"] = utc_now()
        if extra:
            effect.update(extra)
        _atomic_write_json(self.root / "effects" / f"{effect_id}.json", effect)
        return effect
