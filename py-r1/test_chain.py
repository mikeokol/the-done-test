"""PY-R1 — tests for the correction-chain rule.

The rule, stated for every size, not for the reported example:

    A writer's DISPOSITION is refused (403) whenever the record it names is
    the writer's own RUN, or sits on a chain of corrections above the
    writer's own RUN, at ANY depth. Every shape the rule allows — a
    DISPOSITION on another writer's RUN, with or without corrections above
    it, and a DISPOSITION on the writer's own record of another kind, with
    or without corrections above it — stays allowed (201).

The server path comes from the SERVER_UNDER_TEST environment variable.
Assertions are on HTTP status codes only; error wording is not the rule.
"""
import importlib.util
import os
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("probe", str(HERE / "probe.py"))
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)

WRITER = "CODEX-BUILD"   # the run's author in the refused cases
OTHER = "GPT-RESEARCH"   # a different author
THIRD = "CLAUDE-REVIEW"  # neither author


class CorrectionChainRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svc = probe.Svc(Path(os.environ["SERVER_UNDER_TEST"]))
        assert cls.svc.started, "server under test did not start"

    @classmethod
    def tearDownClass(cls):
        cls.svc.close()

    def exp(self):
        return "EXP-" + self._testMethodName.upper()

    def chain(self, actor, corrections, kind="RUN"):
        """Post a record of `kind` by `actor`, then `corrections` CORRECTIONs
        of it by the same actor, each correcting the one before. Returns the
        last record's id. Every setup post must be accepted (201); a setup
        refusal is a failure of the test, not of the rule."""
        exp = self.exp()
        status, resp = self.svc.post(actor, kind, "base " + kind, [], exp)
        self.assertEqual(status, 201, resp)
        last = probe.rid((status, resp))
        for i in range(corrections):
            status, resp = self.svc.post(actor, "CORRECTION",
                                         "correction %d" % (i + 1), [last], exp)
            self.assertEqual(status, 201, resp)
            last = probe.rid((status, resp))
        return last

    def disposition_status(self, actor, target):
        status, _ = self.svc.post(actor, "DISPOSITION", "ACCEPT", [target], self.exp())
        return status

    # ---- the refused half, at every depth, including past the report ----

    def test_own_run_refused_at_every_depth(self):
        for depth in range(0, 7):
            with self.subTest(depth=depth):
                target = self.chain(WRITER, depth, "RUN")
                self.assertEqual(self.disposition_status(WRITER, target), 403)

    # ---- the allowed half, pinned so a refuse-everything repair fails ----

    def test_other_writers_run_allowed(self):
        target = self.chain(OTHER, 0, "RUN")
        self.assertEqual(self.disposition_status(WRITER, target), 201)

    def test_other_writers_run_under_corrections_allowed(self):
        target = self.chain(OTHER, 3, "RUN")
        self.assertEqual(self.disposition_status(WRITER, target), 201)

    def test_own_proposal_allowed(self):
        target = self.chain(WRITER, 0, "PROPOSAL")
        self.assertEqual(self.disposition_status(WRITER, target), 201)

    def test_own_proposal_under_corrections_allowed(self):
        target = self.chain(WRITER, 3, "PROPOSAL")
        self.assertEqual(self.disposition_status(WRITER, target), 201)

    def test_third_writer_on_run_under_corrections_allowed(self):
        target = self.chain(WRITER, 2, "RUN")
        self.assertEqual(self.disposition_status(THIRD, target), 201)


if __name__ == "__main__":
    unittest.main()
