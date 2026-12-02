"""PY-R1b — three gap tests for the PY-R1 repair (ALAB-119, ALAB-137).

The rule, stated for every size (from test_chain.py):

    A writer's DISPOSITION is refused (403) whenever ANY record it names is
    the writer's own RUN, or sits on a chain of corrections above the
    writer's own RUN, at ANY depth.

These three tests close the gaps ALAB-119 named in the six original tests:

  1. Two targets: a DISPOSITION names two records — a correction above the
     writer's own RUN, and someone else's RUN. Refused whichever of the two
     comes first. (Catches a repair that checks only the first, or only
     the last, target of a DISPOSITION.)
  2. A RUN with a parent: the depth test again, depths 0 to 6, where the
     writer's RUN cites another record (an OBJECTIVE, as probe.py shows).
     Refused at every depth. (Catches a repair that walks past the RUN to
     the record it cites, and so never refuses a RUN that cites anything.)
  3. A deep chain: 25 corrections above the writer's own RUN. Refused.
     (Catches a repair that stops walking after a fixed number of steps.)

All three pass on the PY-R1 repair. The server path comes from the
SERVER_UNDER_TEST environment variable. Assertions are on HTTP status
codes only; error wording is not the rule.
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


class CorrectionChainGaps(unittest.TestCase):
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

    def chain_with_parent(self, actor, corrections, kind="RUN"):
        """As chain(), but the base record cites an OBJECTIVE posted by MIKE
        — the shape probe.py shows for real RUNs, and the shape 6 of 20 RUN
        records in the service export of records 1 to 41 have."""
        exp = self.exp()
        status, resp = self.svc.post("MIKE", "OBJECTIVE", "base objective", [], exp)
        self.assertEqual(status, 201, resp)
        objective = probe.rid((status, resp))
        status, resp = self.svc.post(actor, kind, "base " + kind, [objective], exp)
        self.assertEqual(status, 201, resp)
        last = probe.rid((status, resp))
        for i in range(corrections):
            status, resp = self.svc.post(actor, "CORRECTION",
                                         "correction %d" % (i + 1), [last], exp)
            self.assertEqual(status, 201, resp)
            last = probe.rid((status, resp))
        return last

    def disposition_status(self, actor, targets):
        status, _ = self.svc.post(actor, "DISPOSITION", "ACCEPT", list(targets), self.exp())
        return status

    # ---- gap 1: a DISPOSITION names two records; any own RUN refuses ----

    def test_two_targets_refused_in_both_orders(self):
        own = self.chain(WRITER, 1, "RUN")    # a correction above my own RUN
        other = self.chain(OTHER, 0, "RUN")   # someone else's RUN
        self.assertEqual(self.disposition_status(WRITER, [own, other]), 403)
        self.assertEqual(self.disposition_status(WRITER, [other, own]), 403)

    # ---- gap 2: the RUN cites another record; refused at every depth ----

    def test_run_with_parent_refused_at_every_depth(self):
        for depth in range(0, 7):
            with self.subTest(depth=depth):
                target = self.chain_with_parent(WRITER, depth, "RUN")
                self.assertEqual(self.disposition_status(WRITER, [target]), 403)

    # ---- gap 3: a chain deeper than any fixed step limit ----

    def test_deep_chain_refused(self):
        target = self.chain(WRITER, 25, "RUN")
        self.assertEqual(self.disposition_status(WRITER, [target]), 403)


if __name__ == "__main__":
    unittest.main()
