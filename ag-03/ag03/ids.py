"""Identity for every entity in AG-03.

Task, attempt, worker run, artifact, delivery, observation, effect and
receipt each have their own identity (contract §1). IDs are prefixed,
timestamped and carry a random suffix; they are never reused.
"""

import secrets
import time

_PREFIXES = {
    "task": "tsk",
    "attempt": "att",
    "worker_run": "wrk",
    "artifact": "art",
    "delivery": "dlv",
    "observation": "obs",
    "effect": "eff",
    "receipt": "rcp",
    "run": "run",
    "case": "case",
}


def new_id(kind: str) -> str:
    if kind not in _PREFIXES:
        raise ValueError(f"unknown id kind: {kind!r}")
    stamp = time.strftime("%Y%m%d%H%M%S", time.gmtime())
    return f"{_PREFIXES[kind]}-{stamp}-{secrets.token_hex(4)}"


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
