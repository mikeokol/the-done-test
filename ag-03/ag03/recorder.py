"""Evidence recorder — contract §3.

The recorder starts BEFORE the subprocess or effect request and records the
outcome as it happens. Every receipt carries: case and run IDs, candidate
commit (when known), contract and fixture digests, the relevant entity IDs,
the actual command and arguments, working directory, interpreter version,
environment additions with credentials omitted, start/end timestamps, exit
code / signal / timeout, and separate raw stdout and stderr files with byte
lengths and SHA-256 hashes.

Receipts are append-only files in the evidence directory. Each receipt JSON
is itself hashed, and each receipt names the hash of the previous receipt
in the same evidence directory, so a missing or edited receipt breaks the
chain visibly. Partial records from killed processes are preserved: a
receipt is written in two phases — a "started" record before the child
launches and a completed record after — and an interrupted run leaves the
started record in place, which the outside controller can read.
"""

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from .ids import new_id, utc_now

_SECRET_MARKERS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_env(env_additions: dict) -> dict:
    """Environment additions with credential-looking values omitted."""
    out = {}
    for key, value in (env_additions or {}).items():
        if any(marker in key.upper() for marker in _SECRET_MARKERS):
            out[key] = "<omitted>"
        else:
            out[key] = value
    return out


class Recorder:
    def __init__(self, evidence_dir, run_id: str, case_id: str = "-",
                 candidate_commit: str = "-", contract_digest: str = "-",
                 fixture_digest: str = "-"):
        self.dir = Path(evidence_dir).resolve()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self.case_id = case_id
        self.candidate_commit = candidate_commit
        self.contract_digest = contract_digest
        self.fixture_digest = fixture_digest
        self._chain_path = self.dir / "chain.txt"
        self._last_hash = self._read_chain()

    def _read_chain(self) -> str:
        if self._chain_path.exists():
            text = self._chain_path.read_text(encoding="utf-8").strip()
            return text or "-"
        return "-"

    def _append_receipt(self, receipt: dict) -> dict:
        receipt["prev_receipt_sha256"] = self._last_hash
        blob = json.dumps(receipt, indent=1, sort_keys=True).encode("utf-8")
        receipt["receipt_sha256"] = _sha256(blob)
        path = self.dir / f"{receipt['receipt_id']}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(json.dumps(receipt, indent=1, sort_keys=True).encode("utf-8"))
        os.replace(tmp, path)
        with open(self._chain_path, "a", encoding="utf-8") as fh:
            fh.write(receipt["receipt_sha256"] + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self._last_hash = receipt["receipt_sha256"]
        return receipt

    def _base(self, kind: str, entities: dict) -> dict:
        return {
            "receipt_id": new_id("receipt"),
            "kind": kind,
            "run_id": self.run_id,
            "case_id": self.case_id,
            "candidate_commit": self.candidate_commit,
            "contract_digest": self.contract_digest,
            "fixture_digest": self.fixture_digest,
            "entities": entities or {},
            "recorded_at": utc_now(),
        }

    def record_event(self, kind: str, entities: dict, payload: dict) -> dict:
        """Record a non-subprocess event (model call, fault trigger, sink
        observation, state snapshot) with the payload hashed as it happens."""
        receipt = self._base(kind, entities)
        receipt["payload"] = payload
        receipt["payload_sha256"] = _sha256(
            json.dumps(payload, sort_keys=True).encode("utf-8"))
        return self._append_receipt(receipt)

    def run(self, argv, cwd, entities=None, env_additions=None, timeout=None,
            stdin_bytes: bytes = b"") -> dict:
        """Run a subprocess under the recorder. The started record is on
        disk before the child launches; the completed receipt carries raw
        stdout/stderr files with lengths and hashes."""
        receipt_id = new_id("receipt")
        started = self._base("subprocess_started", entities)
        started["for_receipt_id"] = receipt_id
        started.update({
            "command": list(argv),
            "cwd": str(cwd),
            "interpreter": sys.version.split()[0],
            "python_executable": sys.executable,
            "env_additions": _safe_env(env_additions or {}),
            "timeout_seconds": timeout,
            "started_at": utc_now(),
        })
        self._append_receipt(started)

        env = dict(os.environ)
        env.update(env_additions or {})
        t0 = time.time()
        timed_out = False
        returncode = None
        stdout = b""
        stderr = b""
        try:
            proc = subprocess.run(
                list(argv), cwd=str(cwd), env=env, input=stdin_bytes,
                capture_output=True, timeout=timeout)
            returncode = proc.returncode
            stdout = proc.stdout or b""
            stderr = proc.stderr or b""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            stdout = exc.stdout or b""
            stderr = exc.stderr or b""
        duration = time.time() - t0

        out_path = self.dir / f"{receipt_id}.stdout"
        err_path = self.dir / f"{receipt_id}.stderr"
        out_path.write_bytes(stdout)
        err_path.write_bytes(stderr)

        done = self._base("subprocess", entities)
        done["receipt_id"] = receipt_id
        done["started_receipt_id"] = started["receipt_id"]
        done.update({
            "command": list(argv),
            "cwd": str(cwd),
            "interpreter": sys.version.split()[0],
            "python_executable": sys.executable,
            "env_additions": _safe_env(env_additions or {}),
            "timeout_seconds": timeout,
            "started_at": started["started_at"],
            "ended_at": utc_now(),
            "duration_seconds": round(duration, 3),
            "exit_code": returncode,
            "signal": (-returncode if isinstance(returncode, int) and returncode < 0 else None),
            "timed_out": timed_out,
            "stdout_file": out_path.name,
            "stdout_bytes": len(stdout),
            "stdout_sha256": _sha256(stdout),
            "stderr_file": err_path.name,
            "stderr_bytes": len(stderr),
            "stderr_sha256": _sha256(stderr),
        })
        return self._append_receipt(done)


def file_digest(path) -> str:
    return _sha256(Path(path).read_bytes())
