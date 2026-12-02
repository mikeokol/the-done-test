"""Shared fixture builders for the PY-02 portable suite.

Only the public API (collect_attempt) and the CLI are exercised by the
tests; nothing here inspects collector source, private helpers, or exact
exception wording.
"""

import hashlib
import importlib.util
import json
import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

JOB = "job-A"
ATTEMPT = "try-02"
TEXT = b"saved candidate\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(data=TEXT, **changes):
    value = {
        "schema_version": 1,
        "job_id": JOB,
        "attempt_id": ATTEMPT,
        "runner_state": "finished",
        "result_sha256": digest(data),
    }
    value.update(changes)
    return value


def write_metadata(directory, value):
    (directory / "attempt.json").write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_attempt(root, name, meta=..., result=TEXT):
    """Create root/name with attempt.json from meta and result.txt.

    meta may be a dict (written as JSON), raw bytes (written as-is), or None
    (no attempt.json). result may be bytes, None (no result.txt), or a
    ("link", target) tuple to create a symlink instead of a file.
    Returns the attempt directory Path.
    """
    directory = root / name
    directory.mkdir(parents=True, exist_ok=True)
    if meta is ...:
        meta = manifest()
    if meta is not None:
        if isinstance(meta, (bytes, bytearray)):
            (directory / "attempt.json").write_bytes(bytes(meta))
        else:
            write_metadata(directory, meta)
    if result is not None:
        if isinstance(result, tuple) and result[0] == "link":
            (directory / "result.txt").symlink_to(result[1])
        else:
            (directory / "result.txt").write_bytes(result)
    return directory


def candidate_path():
    target = os.environ.get("PY02_TARGET")
    if target:
        return Path(target)
    return Path(__file__).resolve().parent.parent / "collector.py"


def load_candidate():
    path = candidate_path()
    spec = importlib.util.spec_from_file_location("py02_candidate", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, path


def snapshot(root):
    """Before/after fixture snapshot: kinds, mtimes, bytes, link targets."""
    records = {}
    for p in [root, *sorted(root.rglob("*"))]:
        s = p.lstat()
        entry = {"mtime_ns": s.st_mtime_ns, "kind": stat.S_IFMT(s.st_mode)}
        if stat.S_ISREG(s.st_mode):
            entry["sha256"] = digest(p.read_bytes())
        elif stat.S_ISLNK(s.st_mode):
            entry["link"] = os.readlink(p)
        records[str(p.relative_to(root))] = entry
    return records


def expected_report(status, reason, data=None, job=JOB, attempt=ATTEMPT):
    return {
        "job_id": job,
        "attempt_id": attempt,
        "status": status,
        "reason": reason,
        "result_text": data.decode("utf-8") if data is not None else None,
        "result_sha256": digest(data) if data is not None else None,
    }
