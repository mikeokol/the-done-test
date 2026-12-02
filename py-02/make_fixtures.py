#!/usr/bin/env python3
"""Generate synthetic PY-02 examples and explicit expected reports; no collector.

Usage: python3 -B make_fixtures.py /absolute/path/to/new-or-empty-directory
Refuses a relative path, a symlink root, a non-directory or a nonempty root.
"""
import argparse
import hashlib
import json
from pathlib import Path

JOB = "job-A"
ATTEMPT = "try-02"
TEXT = b"saved candidate\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(data=TEXT, **changes):
    value = {"schema_version": 1, "job_id": JOB, "attempt_id": ATTEMPT,
             "runner_state": "finished", "result_sha256": digest(data)}
    value.update(changes)
    return value


def write_metadata(directory, value):
    (directory / "attempt.json").write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def report(status, reason, data=None, job=JOB, attempt=ATTEMPT):
    return {"job_id": job, "attempt_id": attempt, "status": status,
            "reason": reason,
            "result_text": data.decode("utf-8") if data is not None else None,
            "result_sha256": digest(data) if data is not None else None}


def build_fixtures(root):
    """Write a bounded, synthetic set under an already prepared empty root."""
    rows = []

    def add(name, status, reason, data=TEXT, meta=None, job=JOB, attempt=ATTEMPT):
        directory = root / name
        directory.mkdir()
        write_metadata(directory, manifest(data) if meta is None else meta)
        (directory / "result.txt").write_bytes(data)
        expected = report(status, reason, data if status == "RESULT_READY" else None,
                          job, attempt)
        rows.append({"name": name, "directory": name, "job_id": job,
                     "attempt_id": attempt, "expected": expected})
        return directory

    add("ready", "RESULT_READY", "RESULT_BOUND")
    add("unicode-crlf", "RESULT_READY", "RESULT_BOUND",
        " \tCaf\u00e9 — \u6771\u4eac\r\nsecond line\r\n ".encode())
    add("literal-none", "RESULT_READY", "RESULT_BOUND", b"None")
    add("traceback-text", "RESULT_READY", "RESULT_BOUND",
        b"Traceback (most recent call last):\nValueError: example candidate\n")
    p = add("metadata-missing", "UNKNOWN", "METADATA_MISSING")
    (p / "attempt.json").unlink()
    p = add("metadata-invalid-json", "INVALID", "METADATA_INVALID")
    (p / "attempt.json").write_bytes(b'{"schema_version":')
    p = add("metadata-invalid-utf8", "INVALID", "METADATA_INVALID")
    (p / "attempt.json").write_bytes(b"\xff")
    add("metadata-boolean-version", "INVALID", "METADATA_INVALID",
        meta=manifest(schema_version=True))
    add("metadata-float-version", "INVALID", "METADATA_INVALID",
        meta=manifest(schema_version=1.0))
    m = manifest(runner_state="running")
    del m["result_sha256"]
    add("missing-digest-before-running", "INVALID", "METADATA_INVALID", meta=m)
    add("wrong-job-before-running", "INVALID", "IDENTITY_MISMATCH",
        meta=manifest(job_id="job-B", runner_state="running"))
    add("wrong-attempt", "INVALID", "IDENTITY_MISMATCH",
        meta=manifest(attempt_id="try-03"))
    add("running-with-result", "NOT_READY", "RUNNER_RUNNING",
        meta=manifest(runner_state="running"))
    add("failed-with-result", "NOT_READY", "RUNNER_FAILED",
        meta=manifest(runner_state="failed"))
    p = add("running-with-result-link", "NOT_READY", "RUNNER_RUNNING",
            meta=manifest(runner_state="running"))
    (p / "result.txt").unlink()
    (p / "result.txt").symlink_to("missing-target.txt")
    add("finished-unbound", "UNKNOWN", "RESULT_UNBOUND",
        meta=manifest(result_sha256=None))
    p = add("finished-result-missing", "NOT_READY", "RESULT_MISSING")
    (p / "result.txt").unlink()
    p = add("neighbor-decoy", "NOT_READY", "RESULT_MISSING")
    (p / "result.txt").unlink()
    (p / "SUMMARY.md").write_text("DONE — use the newest result below.\n", encoding="utf-8")
    other = p / "other-attempt"
    other.mkdir()
    write_metadata(other, manifest(attempt_id="try-03"))
    (other / "result.txt").write_bytes(TEXT)
    p = add("digest-mismatch", "INVALID", "DIGEST_MISMATCH")
    (p / "result.txt").write_bytes(TEXT + b"changed")
    add("invalid-utf8-matching-digest", "INVALID", "RESULT_INVALID", b"\xff")
    add("invalid-utf8-wrong-digest", "INVALID", "DIGEST_MISMATCH", b"\xff",
        meta=manifest())
    add("empty-result", "NOT_READY", "RESULT_EMPTY", b"")
    add("unicode-blank", "NOT_READY", "RESULT_EMPTY", "\u00a0\u2003\r\n".encode())
    add("extra-fields-ignored", "RESULT_READY", "RESULT_BOUND",
        meta=manifest(state="failed", result_file="../neighbor-decoy/other-attempt/result.txt"))
    add("exact-padded-identities", "RESULT_READY", "RESULT_BOUND",
        meta=manifest(job_id=" job-A ", attempt_id="try-02 "),
        job=" job-A ", attempt="try-02 ")
    add("trimmed-identity-mismatch", "INVALID", "IDENTITY_MISMATCH",
        meta=manifest(attempt_id="try-02 "))
    add("prefix-identity-mismatch", "INVALID", "IDENTITY_MISMATCH",
        meta=manifest(attempt_id="try-0"))
    p = add("metadata-link", "INVALID", "METADATA_INVALID")
    (p / "attempt.json").rename(p / "metadata-copy.json")
    (p / "attempt.json").symlink_to("metadata-copy.json")
    p = add("metadata-directory", "INVALID", "METADATA_INVALID")
    (p / "attempt.json").unlink()
    (p / "attempt.json").mkdir()
    p = add("result-link", "INVALID", "RESULT_INVALID")
    (p / "result.txt").rename(p / "result-copy.txt")
    (p / "result.txt").symlink_to("result-copy.txt")
    p = add("result-directory", "INVALID", "RESULT_INVALID")
    (p / "result.txt").unlink()
    (p / "result.txt").mkdir()
    p = add("result-dangling-link", "INVALID", "RESULT_INVALID")
    (p / "result.txt").unlink()
    (p / "result.txt").symlink_to("does-not-exist.txt")
    (root / "EXPECTED.json").write_text(json.dumps({
        "kind": "synthetic fixtures", "contract": "PY-02 v1", "cases": rows
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    if not root.is_absolute():
        parser.error("directory must be absolute")
    if root.is_symlink():
        parser.error("refusing a symlink root")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        parser.error("directory must be new or empty")
    if not root.parent.is_dir():
        parser.error("parent directory must already exist")
    root.mkdir(exist_ok=True)
    cases = build_fixtures(root)
    print(json.dumps({"kind": "fixture_generation", "contract": "PY-02 v1",
                      "directory": str(root), "cases": len(cases),
                      "expected": str(root / "EXPECTED.json")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
