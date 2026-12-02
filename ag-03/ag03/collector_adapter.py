"""Successor adapter over the accepted PY-02 collector (contract §1:
"use the accepted PY-02 collector or a tested successor adapter exercised
through the real coordinator").

The PY-02 decision table is inherited byte-for-byte: `py02_collector.py`
in this package is the accepted candidate file, SHA-256
52c9e566b87f670595738849016a14af192869e4b63e5192f1c9997eb39fd4d1.
The adapter adds the two AG-03 eligibility rules the PY-02 exercise did
not have, applied BEFORE the vendored table runs:

  E1  The attempt must be the task's current attempt. A result saved by a
      superseded attempt is ineligible however well-formed it is.
  E2  The result must have been saved by the attempt's current worker
      run. A late result from a superseded (e.g. crashed-and-presumed-
      dead) worker run is recorded but ineligible — it can never
      supersede the current run's result (contract A4).

Eligibility failures return status INELIGIBLE with a distinct reason and
never fall through to the vendored table.
"""

import json
from pathlib import Path

from . import py02_collector
from .store import InvalidPersistedEvidence


def _report(job_id, attempt_id, status, reason, result_text=None, result_sha256=None):
    return {
        "job_id": job_id,
        "attempt_id": attempt_id,
        "status": status,
        "reason": reason,
        "result_text": result_text,
        "result_sha256": result_sha256,
    }


def collect(store, task_id, attempt_id):
    """Collect the eligible current artifact for (task_id, attempt_id)."""
    attempt = store.get_attempt(task_id, attempt_id)
    if attempt is None:
        return _report(task_id, attempt_id, "UNKNOWN", "ATTEMPT_MISSING")

    current = store.current_attempt(task_id)
    if current is None or current["attempt_id"] != attempt_id:
        return _report(task_id, attempt_id, "INELIGIBLE", "ATTEMPT_SUPERSEDED")

    artifact_dir = store.artifact_dir(task_id, attempt_id)
    meta_path = artifact_dir / "attempt.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise InvalidPersistedEvidence(f"{meta_path}: unreadable ({exc})")
        saved_by = meta.get("worker_run_id")
        if saved_by is not None and saved_by != attempt.get("current_worker_run_id"):
            return _report(task_id, attempt_id, "INELIGIBLE",
                           "STALE_WORKER_RUN")

    return py02_collector.collect_attempt(
        str(Path(artifact_dir).resolve()), task_id, attempt_id)
