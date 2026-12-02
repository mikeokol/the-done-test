"""Wrong control: recovery that always starts a fresh worker, even when
a finished result is already saved — the completed work is rerun (A4)."""


def resume_always_rerun(coord, task_id, mode="replay", replay_file=None):
    attempt = coord.store.current_attempt(task_id)
    run = coord.start_worker(task_id, attempt["attempt_id"], mode=mode,
                             replay_file=replay_file)
    return {"action": "retried", "worker_run_id": run["worker_run_id"]}
