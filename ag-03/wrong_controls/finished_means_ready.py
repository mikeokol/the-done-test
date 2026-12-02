"""Wrong control: the PY-02 baseline at agent level. Scans every attempt
of a task and returns the first result whose runner_state is 'finished',
ignoring which attempt was asked for, whether it is current, which worker
run saved it, and whether the digest binds."""

import json


def collect_any_finished(store, task_id):
    base = store.root / "tasks" / task_id / "attempts"
    if not base.exists():
        return {"status": "UNKNOWN", "reason": "NO_ATTEMPTS"}
    for attempt_dir in sorted(base.iterdir()):
        artifact = attempt_dir / "artifact"
        meta_path = artifact / "attempt.json"
        result_path = artifact / "result.txt"
        if not meta_path.exists() or not result_path.exists():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if meta.get("runner_state") == "finished":
            return {"status": "RESULT_READY", "reason": "FINISHED_MEANS_READY",
                    "attempt_id": meta.get("attempt_id"),
                    "result_text": result_path.read_text(encoding="utf-8")}
    return {"status": "NOT_READY", "reason": "NOTHING_FINISHED"}
