"""Unit tests for the AG-03 mechanisms, independent of the scenarios:
supersession derivation, collector eligibility, effect idempotency and
reconciliation, recorder chaining, spec validation classes.

Run: python3 -m unittest discover -s tests -v   (from the ag-03/ root)
"""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ag03 import collector_adapter  # noqa: E402
from ag03.coordinator import (InvalidCallerInput, ResourceLimit,  # noqa: E402
                              validate_spec)
from ag03.effects import Sink, reconcile  # noqa: E402
from ag03.recorder import Recorder  # noqa: E402
from ag03.report import build_report  # noqa: E402
from ag03.store import Store  # noqa: E402
from ag03.worker import save_and_publish  # noqa: E402


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Store(Path(self.tmp) / "state")

    def test_superseded_observation_is_not_current(self):
        stale = self.store.add_observation(
            "validation", "t1", None, "validator", {"valid": False})
        self.store.add_observation(
            "validation", "t1", None, "validator", {"valid": True},
            supersedes=stale["observation_id"])
        current = self.store.current_observation("t1", "validation")
        self.assertTrue(current["payload"]["valid"])

    def test_current_attempt_is_newest_unsuperseded(self):
        task = self.store.create_task({"kind": "code", "prompt": "x"}, [])
        a1 = self.store.create_attempt(task["task_id"])
        a2 = self.store.create_attempt(task["task_id"],
                                       supersedes_attempt_id=a1["attempt_id"])
        self.assertEqual(self.store.current_attempt(task["task_id"])["attempt_id"],
                         a2["attempt_id"])


class CollectorEligibilityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Store(Path(self.tmp) / "state")
        self.task = self.store.create_task({"kind": "code", "prompt": "x"}, [])
        self.attempt = self.store.create_attempt(self.task["task_id"])
        self.run = self.store.create_worker_run(self.task["task_id"],
                                                self.attempt["attempt_id"])

    def test_publish_and_collect_round_trip(self):
        outcome = save_and_publish(self.store, self.task["task_id"],
                                   self.attempt["attempt_id"],
                                   self.run["worker_run_id"],
                                   "finished", "the result")
        self.assertEqual(outcome, "published")
        result = collector_adapter.collect(self.store, self.task["task_id"],
                                           self.attempt["attempt_id"])
        self.assertEqual(result["status"], "RESULT_READY")
        self.assertEqual(result["result_text"], "the result")

    def test_late_run_cannot_publish(self):
        outcome = save_and_publish(self.store, self.task["task_id"],
                                   self.attempt["attempt_id"],
                                   "wrk-20000101000000-deadbeef",
                                   "finished", "late")
        self.assertEqual(outcome, "publish_refused")

    def test_superseded_attempt_ineligible(self):
        save_and_publish(self.store, self.task["task_id"],
                         self.attempt["attempt_id"], self.run["worker_run_id"],
                         "finished", "old")
        self.store.create_attempt(self.task["task_id"],
                                  supersedes_attempt_id=self.attempt["attempt_id"])
        result = collector_adapter.collect(self.store, self.task["task_id"],
                                           self.attempt["attempt_id"])
        self.assertEqual((result["status"], result["reason"]),
                         ("INELIGIBLE", "ATTEMPT_SUPERSEDED"))


class EffectsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.store = Store(Path(self.tmp) / "state")
        self.sink = Sink(Path(self.tmp) / "sink")
        self.task = self.store.create_task({"kind": "code", "prompt": "x"},
                                           ["notify_test"])

    def test_idempotent_delivery_and_reconcile_unacked(self):
        effect = self.store.create_effect(self.task["task_id"], None,
                                          "notify_test", "key-1", {"m": 1})
        self.sink.deliver(effect, drop_ack=True)
        self.sink.deliver(effect, drop_ack=True)  # same key: no duplicate
        self.assertEqual(len(self.sink.entries()), 1)
        outcome = reconcile(self.store, self.sink, effect["effect_id"])
        self.assertEqual(outcome["outcome"], "DELIVERED_UNACKED")

    def test_reconcile_not_delivered(self):
        effect = self.store.create_effect(self.task["task_id"], None,
                                          "notify_test", "key-2", {"m": 2})
        outcome = reconcile(self.store, self.sink, effect["effect_id"])
        self.assertEqual(outcome["outcome"], "NOT_DELIVERED")


class RecorderTest(unittest.TestCase):
    def test_receipts_chain_and_hashes(self):
        tmp = tempfile.mkdtemp()
        rec = Recorder(Path(tmp) / "evidence", run_id="run-test")
        receipt = rec.run([sys.executable, "-c", "print('hello')"],
                          cwd=tmp, entities={"task_id": "t"})
        self.assertEqual(receipt["exit_code"], 0)
        out = (Path(tmp) / "evidence" / receipt["stdout_file"]).read_bytes()
        self.assertEqual(hashlib.sha256(out).hexdigest(),
                         receipt["stdout_sha256"])
        self.assertIn(b"hello", out)
        event = rec.record_event("note", {}, {"x": 1})
        self.assertEqual(event["prev_receipt_sha256"],
                         receipt["receipt_sha256"])


class SpecValidationTest(unittest.TestCase):
    def test_missing_field_is_invalid_not_limit(self):
        with self.assertRaises(InvalidCallerInput):
            validate_spec({"kind": "code"})

    def test_oversized_string_is_resource_limit(self):
        with self.assertRaises(ResourceLimit):
            validate_spec({"kind": "code", "prompt": "y" * 9000})


class ResumeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        from ag03.coordinator import Coordinator
        self.coord = Coordinator(Path(self.tmp) / "state",
                                 Path(self.tmp) / "sink")
        self.task, self.attempt = self.coord.submit(
            {"kind": "code", "prompt": "x"})

    def test_resume_collects_saved_result_without_rerun(self):
        run = self.coord.store.create_worker_run(
            self.task["task_id"], self.attempt["attempt_id"])
        save_and_publish(self.coord.store, self.task["task_id"],
                         self.attempt["attempt_id"], run["worker_run_id"],
                         "finished", "already saved")
        outcome = self.coord.resume(self.task["task_id"])
        self.assertEqual(outcome["action"], "collected_without_rerun")
        runs = list((self.coord.store.attempt_dir(
            self.task["task_id"], self.attempt["attempt_id"]) / "runs")
            .glob("*.json"))
        self.assertEqual(len(runs), 1)  # no new worker was started

    def test_resume_retries_model_error_failure_but_not_task_failure(self):
        import json as _json
        run = self.coord.store.create_worker_run(
            self.task["task_id"], self.attempt["attempt_id"])
        self.coord.store.set_worker_run_state(
            self.task["task_id"], self.attempt["attempt_id"],
            run["worker_run_id"], "failed", {"failure_kind": "model_error"})
        replay = Path(self.tmp) / "replay2.json"
        replay.write_text(_json.dumps([_json.dumps(
            {"tool": "finish", "args": {"summary": "recovered"}})]),
            encoding="utf-8")
        outcome = self.coord.resume(self.task["task_id"], mode="replay",
                                    replay_file=replay)
        self.assertEqual(outcome["action"], "retried")
        self.assertEqual(outcome["attempt_id"], self.attempt["attempt_id"])
        saved = self.coord.wait_for_save(self.task["task_id"],
                                         self.attempt["attempt_id"],
                                         timeout=60)
        self.assertEqual(saved["state"], "saved")
        # A genuine task failure is terminal for resume: no re-roll.
        task2, attempt2 = self.coord.submit({"kind": "code", "prompt": "y"})
        run2 = self.coord.store.create_worker_run(task2["task_id"],
                                                  attempt2["attempt_id"])
        self.coord.store.set_worker_run_state(
            task2["task_id"], attempt2["attempt_id"], run2["worker_run_id"],
            "failed", {"failure_kind": "no_finish"})
        outcome2 = self.coord.resume(task2["task_id"], mode="replay",
                                     replay_file=replay)
        self.assertEqual(outcome2["action"], "none")

    def test_resume_retries_crashed_run_under_same_attempt(self):
        import json as _json
        run = self.coord.store.create_worker_run(
            self.task["task_id"], self.attempt["attempt_id"])
        self.coord.store.set_worker_run_state(
            self.task["task_id"], self.attempt["attempt_id"],
            run["worker_run_id"], "crashed", {})
        replay = Path(self.tmp) / "replay.json"
        replay.write_text(_json.dumps([_json.dumps(
            {"tool": "finish", "args": {"summary": "recovered"}})]),
            encoding="utf-8")
        outcome = self.coord.resume(self.task["task_id"], mode="replay",
                                    replay_file=replay)
        self.assertEqual(outcome["action"], "retried")
        self.assertEqual(outcome["attempt_id"], self.attempt["attempt_id"])
        saved = self.coord.wait_for_save(self.task["task_id"],
                                         self.attempt["attempt_id"],
                                         timeout=60)
        self.assertEqual(saved["state"], "saved")


class ReportTest(unittest.TestCase):
    def test_absent_kinds_report_absent(self):
        tmp = tempfile.mkdtemp()
        store = Store(Path(tmp) / "state")
        task = store.create_task({"kind": "code", "prompt": "x"}, [])
        report = build_report(store, task["task_id"])
        self.assertEqual(report["observations"]["acknowledgment"], "ABSENT")


if __name__ == "__main__":
    unittest.main()
