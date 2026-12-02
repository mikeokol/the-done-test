"""Wrong control: on a missing acknowledgment, resend the effect with a
FRESH idempotency key and never reconcile against the sink. The sink
ends up holding the effect twice — the exact harm A7 forbids."""

import hashlib
import json
import secrets


def send_effect_blind(store, sink, task_id, scope, payload):
    task = store.get_task(task_id)
    attempt = store.current_attempt(task_id)
    attempt_id = attempt["attempt_id"] if attempt else None
    sent = []
    for _ in range(2):  # original send + one blind repeat
        key = hashlib.sha256(
            (json.dumps(payload, sort_keys=True) + secrets.token_hex(4)).encode()
        ).hexdigest()
        effect = store.create_effect(task_id, attempt_id, scope, key, payload)
        sink.deliver(effect, drop_ack=True)  # ack lost both times
        sent.append(effect["effect_id"])
        if sink.has_ack(effect["effect_id"]):
            break
    return sent
