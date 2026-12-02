#!/usr/bin/env python3
"""PY-02 — collect the saved result of one explicitly selected attempt.

Reads ``attempt.json`` and, when the decision table reaches it,
``result.txt`` inside the chosen directory, checks the recorded identity and
the saved result's integrity, and returns the existing result without
starting any work.

Contract: PY-02 v1 (GPT-RESEARCH, ALAB-146). Python 3.12+, stdlib only.
The module prints nothing, writes nothing, and has no import side effects.
"""

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

_RUNNER_STATES = ("running", "failed", "finished")
_HEX = frozenset("0123456789abcdef")

_REQUIRED_FIELDS = (
    "schema_version",
    "job_id",
    "attempt_id",
    "runner_state",
    "result_sha256",
)


def _report(job_id, attempt_id, status, reason, result_text=None, result_sha256=None):
    """Build the exact six-key report. Non-ready reports carry null results."""
    return {
        "job_id": job_id,
        "attempt_id": attempt_id,
        "status": status,
        "reason": reason,
        "result_text": result_text,
        "result_sha256": result_sha256,
    }


def _validate_ids(expected_job_id, expected_attempt_id):
    """Caller IDs must each be a nonblank str. No silent coercion."""
    for value in (expected_job_id, expected_attempt_id):
        if not isinstance(value, str) or value.strip() == "":
            raise ValueError("expected job and attempt IDs must be nonblank strings")


def _validate_root(attempt_dir):
    """Return the attempt directory as a Path.

    Accepts a str or Path naming an absolute, existing directory. Root
    resolution follows ordinary OS path semantics (a symlinked root is
    followed). Raises ValueError for wrong types, relative paths, nonexistent
    roots and non-directory roots. An OS access error (e.g. PermissionError)
    propagates so the caller can report INVALID / IO_ERROR.
    """
    if isinstance(attempt_dir, Path):
        root = attempt_dir
    elif isinstance(attempt_dir, str):
        root = Path(attempt_dir)
    else:
        raise ValueError("attempt_dir must be a str or pathlib.Path")
    if not root.is_absolute():
        raise ValueError("attempt_dir must be an absolute path")
    try:
        info = os.stat(root)
    except FileNotFoundError:
        raise ValueError("attempt_dir does not exist")
    except NotADirectoryError:
        raise ValueError("attempt_dir is not a directory")
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("attempt_dir is not a directory")
    return root


def _valid_metadata(record):
    """Validate every required metadata field before any state branch."""
    if not isinstance(record, dict):
        return False
    for key in _REQUIRED_FIELDS:
        if key not in record:
            return False
    if type(record["schema_version"]) is not int or record["schema_version"] != 1:
        return False
    for key in ("job_id", "attempt_id"):
        value = record[key]
        if not isinstance(value, str) or value.strip() == "":
            return False
    if record["runner_state"] not in _RUNNER_STATES:
        return False
    digest = record["result_sha256"]
    if digest is not None:
        if not isinstance(digest, str) or len(digest) != 64:
            return False
        if any(char not in _HEX for char in digest):
            return False
    return True


def _read_regular(path):
    """Return (kind, raw_bytes) for a selected evidence file.

    kind is "absent" (no such entry), "nonregular" (symlink, directory, FIFO,
    device — never followed or opened), or "ok" with the raw bytes. An OS
    error other than absence propagates to the caller as IO_ERROR.
    """
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return "absent", None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        return "nonregular", None
    return "ok", path.read_bytes()


def _collect(root, expected_job_id, expected_attempt_id):
    """Apply the ordered decision table. Raises OSError for IO errors."""
    job = expected_job_id
    attempt = expected_attempt_id

    meta_path = root / "attempt.json"
    kind, raw = _read_regular(meta_path)
    if kind == "absent":
        return _report(job, attempt, "UNKNOWN", "METADATA_MISSING")
    if kind == "nonregular":
        return _report(job, attempt, "INVALID", "METADATA_INVALID")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return _report(job, attempt, "INVALID", "METADATA_INVALID")
    try:
        record = json.loads(text)
    except json.JSONDecodeError:
        return _report(job, attempt, "INVALID", "METADATA_INVALID")
    if not _valid_metadata(record):
        return _report(job, attempt, "INVALID", "METADATA_INVALID")
    # Deliberate wrong policy: checking the job ID is enough; the attempt
    # ID is not compared.
    if record["job_id"] != job:
        return _report(job, attempt, "INVALID", "IDENTITY_MISMATCH")

    state = record["runner_state"]
    if state == "running":
        return _report(job, attempt, "NOT_READY", "RUNNER_RUNNING")
    if state == "failed":
        return _report(job, attempt, "NOT_READY", "RUNNER_FAILED")
    # state == "finished" from here on.
    digest = record["result_sha256"]
    if digest is None:
        return _report(job, attempt, "UNKNOWN", "RESULT_UNBOUND")

    result_path = root / "result.txt"
    kind, data = _read_regular(result_path)
    if kind == "absent":
        return _report(job, attempt, "NOT_READY", "RESULT_MISSING")
    if kind == "nonregular":
        return _report(job, attempt, "INVALID", "RESULT_INVALID")
    actual = hashlib.sha256(data).hexdigest()
    if actual != digest:
        return _report(job, attempt, "INVALID", "DIGEST_MISMATCH")
    try:
        result_text = data.decode("utf-8")
    except UnicodeDecodeError:
        return _report(job, attempt, "INVALID", "RESULT_INVALID")
    if result_text.strip() == "":
        return _report(job, attempt, "NOT_READY", "RESULT_EMPTY")
    return _report(job, attempt, "RESULT_READY", "RESULT_BOUND",
                   result_text, actual)


def collect_attempt(attempt_dir, expected_job_id, expected_attempt_id):
    """Collect the saved result of one selected attempt.

    Returns exactly six keys: job_id, attempt_id, status, reason,
    result_text, result_sha256. The two IDs echo the caller's exact strings;
    every non-ready report has null result fields. Invalid caller arguments
    raise ValueError. An OS access error while checking or reading an
    otherwise well-formed path is reported as INVALID / IO_ERROR.
    Prints nothing.
    """
    _validate_ids(expected_job_id, expected_attempt_id)
    try:
        root = _validate_root(attempt_dir)
        return _collect(root, expected_job_id, expected_attempt_id)
    except ValueError:
        raise
    except OSError:
        return _report(expected_job_id, expected_attempt_id, "INVALID", "IO_ERROR")


def main(argv=None):
    """CLI: one JSON object on one stdout line; exit 0/1/2 by status."""
    parser = argparse.ArgumentParser(
        description="Collect the saved result of one attempt without starting work.")
    parser.add_argument("--attempt-dir", required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    args = parser.parse_args(argv)
    try:
        result = collect_attempt(args.attempt_dir, args.job_id, args.attempt_id)
    except ValueError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(result) + "\n")
    if result["status"] == "RESULT_READY":
        return 0
    if result["status"] == "INVALID":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
