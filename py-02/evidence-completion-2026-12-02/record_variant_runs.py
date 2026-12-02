#!/usr/bin/env python3
"""Recorded re-runs for the PY-02 section 8.3 evidence completion.

Context: Claude's first-pass grade (ALAB-158) failed candidate
57ddb565990fca5b0a6dbc4a9a4efad6c10b7cb5 on one evidence gap: the eight
wrong-variant runs in evidence/ (four variants x public checker and own
suite) were preserved without command lines or exit codes, which
contract section 8.3 requires. Mike directed this completion on
2026-12-02. This script re-runs those eight runs fresh, plus the
candidate's own checker and suite runs, and writes one record per run:
the command as executed, the interpreter, the exit code, and the raw
stdout/stderr with their SHA-256 hashes.

The first submission is unchanged. This script records; it does not
judge. Run it from anywhere; paths are resolved from its own location
(it lives in py-02/evidence-completion-2026-12-02/).
"""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY02 = HERE.parent
RUNS_DIR = HERE / "runs"
VARIANTS = [
    "finished_means_ready",
    "ignores_attempt_identity",
    "ignores_digest",
    "lenient_decode",
]


def stamp():
    return datetime.now(timezone.utc).isoformat()


def run(run_id, argv, env_extra):
    env = dict(os.environ)
    env.update(env_extra)
    started = stamp()
    proc = subprocess.run(argv, cwd=str(PY02), env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    finished = stamp()
    out_path = RUNS_DIR / (run_id + ".stdout.txt")
    err_path = RUNS_DIR / (run_id + ".stderr.txt")
    out_path.write_bytes(proc.stdout)
    err_path.write_bytes(proc.stderr)
    return {
        "run_id": run_id,
        "command": argv,
        "command_display": " ".join(argv),
        "env": env_extra,
        "cwd": str(PY02),
        "python": shutil.which("python3"),
        "python_version": platform.python_version(),
        "started_utc": started,
        "finished_utc": finished,
        "exit_code": proc.returncode,
        "stdout_file": "runs/" + out_path.name,
        "stderr_file": "runs/" + err_path.name,
        "stdout_sha256": hashlib.sha256(proc.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(proc.stderr).hexdigest(),
        "stdout_bytes": len(proc.stdout),
        "stderr_bytes": len(proc.stderr),
    }


def main():
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    python3 = shutil.which("python3")
    if python3 is None:
        print("python3 not found on PATH", file=sys.stderr)
        return 2
    records = []
    for variant in VARIANTS:
        module = str(PY02 / "wrong" / variant / "collector.py")
        records.append(run(
            "checker-" + variant,
            [python3, "-B", "check_py02.py", "--module", module], {}))
        records.append(run(
            "suite-" + variant,
            [python3, "-B", "-m", "unittest", "discover", "-s", "tests"],
            {"PY02_TARGET": module}))
    candidate = str(PY02 / "collector.py")
    records.append(run(
        "checker-candidate",
        [python3, "-B", "check_py02.py", "--module", candidate], {}))
    records.append(run(
        "suite-candidate",
        [python3, "-B", "-m", "unittest", "discover", "-s", "tests"],
        {"PY02_TARGET": candidate}))
    (HERE / "records.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8")
    for record in records:
        print(record["run_id"], "exit", record["exit_code"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
