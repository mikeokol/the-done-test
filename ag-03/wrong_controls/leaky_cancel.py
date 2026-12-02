"""Wrong control: cancel kills only the worker's own pid, never its
process group, so children the worker spawned keep running (A6)."""

import os
import signal


def cancel_pid_only(store, task_id) -> dict:
    store.mark_task_cancelled(task_id)
    attempt = store.current_attempt(task_id)
    killed = []
    if attempt is not None:
        run_id = attempt.get("current_worker_run_id")
        if run_id:
            run = store.get_worker_run(task_id, attempt["attempt_id"], run_id)
            pid = (run or {}).get("pid")
            if pid:
                try:
                    os.kill(pid, signal.SIGKILL)
                    killed.append(pid)
                except ProcessLookupError:
                    pass
    return {"task_id": task_id, "cancelled": True, "killed_pids": killed}
