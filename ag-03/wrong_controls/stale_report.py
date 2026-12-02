"""Wrong control: derives the 'current' observation per kind from file
modification times, ignoring supersession and provenance. A replay or
sync that re-delivers the stale record last (fresh mtime) flips the
report back to the stale value — the A8 failure mode."""

import json
from pathlib import Path

from ag03.store import OBSERVATION_KINDS


def build_report_mtime(store, task_id):
    report = {"task_id": task_id, "observations": {}}
    obs_dir = Path(store.root) / "observations"
    by_kind = {}
    for path in obs_dir.glob("*.json"):
        obs = json.loads(path.read_text(encoding="utf-8"))
        if obs["task_id"] != task_id:
            continue
        kind = obs["kind"]
        mtime = path.stat().st_mtime_ns
        if kind not in by_kind or mtime > by_kind[kind][0]:
            by_kind[kind] = (mtime, obs)
    for kind in OBSERVATION_KINDS:
        if kind in by_kind:
            report["observations"][kind] = by_kind[kind][1]["payload"]
        else:
            report["observations"][kind] = "ABSENT"
    return report
