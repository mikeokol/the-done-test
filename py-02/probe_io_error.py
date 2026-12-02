#!/usr/bin/env python3
"""PY-02 candidate-specific OS-read-error probe (separate from the portable suite).

Injection point: ``pathlib.Path.read_bytes`` — the actual file-read
dependency ``collector.py`` uses for both evidence files (via ``_read_regular``).
The probe patches that one method, raises ``OSError`` at the read, and checks
the collector reports ``INVALID / IO_ERROR`` with null result fields and no
leaked exception. It asserts the injection was reached at least once.

This probe is candidate-specific: it depends on this collector's chosen I/O
route. It is not applied unchanged to a different conforming collector.

Usage: python3 -B probe_io_error.py
Exit 0: both injected-error cases pass. Exit 1: a case failed.
"""

import sys
import tempfile
import unittest.mock as mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collector import collect_attempt  # noqa: E402
from tests.helpers import JOB, ATTEMPT, TEXT, make_attempt, manifest  # noqa: E402


def run_case(name, fail_on):
    """fail_on: 'attempt.json' or 'result.txt' — the file whose read raises."""
    with tempfile.TemporaryDirectory(prefix="py02-probe-") as tmp:
        root = Path(tmp)
        directory = make_attempt(root, "ready")
        meta_before = (directory / "attempt.json").read_bytes()
        result_before = (directory / "result.txt").read_bytes()
        calls = []
        original = Path.read_bytes

        def faulty(self, *args, **kwargs):
            calls.append(str(self))
            if self.name == fail_on:
                raise OSError("injected read failure at %s" % fail_on)
            return original(self, *args, **kwargs)

        with mock.patch.object(Path, "read_bytes", faulty):
            error = None
            try:
                result = collect_attempt(directory, JOB, ATTEMPT)
            except BaseException as caught:  # noqa: BLE001 - must not leak
                error = caught
                result = None
        reached = [c for c in calls if c.endswith(fail_on)]
        assert error is None, "%s: exception leaked: %r" % (name, error)
        assert len(reached) >= 1, "%s: injection never reached %s" % (name, fail_on)
        assert result is not None, "%s: no report returned" % name
        assert result["status"] == "INVALID", "%s: status %r" % (name, result["status"])
        assert result["reason"] == "IO_ERROR", "%s: reason %r" % (name, result["reason"])
        assert result["result_text"] is None, "%s: result_text not null" % name
        assert result["result_sha256"] is None, "%s: result_sha256 not null" % name
        assert result["job_id"] == JOB and result["attempt_id"] == ATTEMPT
        # Fixture bytes unchanged by the failed collection.
        assert (directory / "result.txt").read_bytes() == result_before
        assert (directory / "attempt.json").read_bytes() == meta_before
        print("PASS %s: injection reached %d time(s) on %s; "
              "INVALID / IO_ERROR with null result fields" % (name, len(reached), fail_on))
        return True


def main():
    print("Injection point: pathlib.Path.read_bytes "
          "(collector._read_regular, both evidence files)")
    ok = True
    for name, fail_on in [("metadata-read-error", "attempt.json"),
                          ("result-read-error", "result.txt")]:
        try:
            run_case(name, fail_on)
        except AssertionError as error:
            print("FAIL %s: %s" % (name, error))
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
