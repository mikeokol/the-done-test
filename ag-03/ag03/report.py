"""The report is a derived view over the observation log, never a document
an agent writes from memory (THINKING.md R2).

For each of the five observation kinds the derivation rule is the same:
the current observation of that kind for the task's current attempt —
newest, not superseded (store.current_observation). Each kind is reported
separately, so the case "artifact valid, acknowledgment absent" (A8) is a
value this function produces structurally: validation present, delivery
present, acknowledgment ABSENT — three distinct fields, never merged into
one "done" flag.
"""

from .store import OBSERVATION_KINDS


def build_report(store, task_id):
    task = store.get_task(task_id)
    if task is None:
        return {"task_id": task_id, "status": "UNKNOWN", "reason": "TASK_MISSING"}
    current = store.current_attempt(task_id)
    attempt_id = current["attempt_id"] if current else None
    report = {
        "task_id": task_id,
        "attempt_id": attempt_id,
        "task_cancelled": bool(task.get("cancelled")),
        "observations": {},
    }
    for kind in OBSERVATION_KINDS:
        obs = store.current_observation(task_id, kind, attempt_id=attempt_id)
        if obs is None:
            report["observations"][kind] = "ABSENT"
        else:
            report["observations"][kind] = {
                "observation_id": obs["observation_id"],
                "source": obs["source"],
                "observed_at": obs["observed_at"],
                "payload": obs["payload"],
            }
    return report
