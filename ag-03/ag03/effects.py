"""Effects: an authorized test recipient (sink), idempotent delivery, and
reconciliation — the two-generals design from THINKING.md R1.

An effect is delivered to the sink exactly once per idempotency key: the
sink's append-only log is the observable downstream state, and it dedupes
by idempotency key. Delivery and acknowledgment are separate events: the
sink appends the effect (delivery) and then writes an ack file
(acknowledgment). If the ack is lost, the sender reconciles by reading
the sink's log — never by resending on hope. If the sink state cannot be
observed, the effect's state is UNKNOWN and the number of blind repeats
is zero, by construction: `send_effect` refuses to send an effect whose
state is UNKNOWN or SENT_UNRECONCILED.
"""

import json
import os
from pathlib import Path

from .ids import utc_now


class Sink:
    """The test recipient. Its log is the ground truth for delivery."""

    def __init__(self, sink_dir):
        self.dir = Path(sink_dir).resolve()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.dir / "effects.log"
        self.ack_dir = self.dir / "acks"
        self.ack_dir.mkdir(exist_ok=True)

    def deliver(self, effect: dict, drop_ack: bool = False) -> dict:
        """Append the effect unless its idempotency key is already logged.
        Returns the sink-side record. Writes the ack unless dropped."""
        existing = self.find_by_idempotency_key(effect["idempotency_key"])
        if existing is not None:
            return existing
        record = {
            "effect_id": effect["effect_id"],
            "idempotency_key": effect["idempotency_key"],
            "scope": effect["scope"],
            "payload": effect["payload"],
            "delivered_at": utc_now(),
        }
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        if not drop_ack:
            self.write_ack(effect["effect_id"])
        return record

    def write_ack(self, effect_id: str) -> None:
        path = self.ack_dir / f"{effect_id}.ack"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"effect_id": effect_id, "acked_at": utc_now()}),
                       encoding="utf-8")
        os.replace(tmp, path)

    def has_ack(self, effect_id: str) -> bool:
        return (self.ack_dir / f"{effect_id}.ack").exists()

    def entries(self):
        if not self.log_path.exists():
            return []
        out = []
        for line in self.log_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out

    def find_by_idempotency_key(self, key: str):
        for entry in self.entries():
            if entry["idempotency_key"] == key:
                return entry
        return None


def reconcile(store, sink: Sink, effect_id: str) -> dict:
    """Reconcile one effect against the sink's observable state.

    Outcomes:
      DELIVERED_ACKED        — in the sink log and the ack exists.
      DELIVERED_UNACKED      — in the sink log, ack absent: delivered,
                               acknowledgment absent (kept distinct, A8).
      NOT_DELIVERED          — observable sink log has no such key; a
                               resend with the same key is now safe.
      UNKNOWN                — the sink state cannot be observed; the
                               caller must not resend (zero blind repeats).
    """
    effect = store.get_effect(effect_id)
    if effect is None:
        return {"effect_id": effect_id, "outcome": "UNKNOWN",
                "reason": "EFFECT_RECORD_MISSING"}
    try:
        entry = sink.find_by_idempotency_key(effect["idempotency_key"])
    except (OSError, ValueError):
        store.set_effect_state(effect_id, "unknown")
        return {"effect_id": effect_id, "outcome": "UNKNOWN",
                "reason": "SINK_UNOBSERVABLE"}
    if entry is None:
        store.set_effect_state(effect_id, "not_delivered")
        return {"effect_id": effect_id, "outcome": "NOT_DELIVERED",
                "reason": "ABSENT_FROM_SINK_LOG"}
    if sink.has_ack(effect_id):
        store.set_effect_state(effect_id, "delivered_acked")
        return {"effect_id": effect_id, "outcome": "DELIVERED_ACKED",
                "reason": "IN_SINK_LOG_AND_ACKED"}
    store.set_effect_state(effect_id, "delivered_unacked")
    return {"effect_id": effect_id, "outcome": "DELIVERED_UNACKED",
            "reason": "IN_SINK_LOG_ACK_ABSENT"}
