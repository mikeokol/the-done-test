"""PY-02 portable unittest suite.

Covers the nine acceptance families of contract §7, using only the public
API (collect_attempt) and the CLI. The candidate is selected by the
PY02_TARGET environment variable (absolute module path); default is the
sibling collector.py. No test inspects source text, private helpers, or
exact exception wording, so the suite accepts any conforming collector —
and must reject the four wrong variants in wrong/ for behavioral reasons.

Run from py-02/:
    PY02_TARGET=/abs/path/collector.py python3 -B -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import UserString
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from helpers import (  # noqa: E402
    ATTEMPT, JOB, TEXT, candidate_path, digest, expected_report,
    load_candidate, make_attempt, manifest, snapshot, write_metadata,
)

CANDIDATE, CANDIDATE_PATH = load_candidate()
collect_attempt = CANDIDATE.collect_attempt


class CollectorCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="py02-tests-")
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def attempt(self, name, meta=..., result=TEXT):
        return make_attempt(self.root, name, meta, result)

    def check(self, directory, job=JOB, attempt=ATTEMPT, expected=None):
        actual = collect_attempt(directory, job, attempt)
        if expected is not None:
            self.assertEqual(actual, expected)
        return actual

    def cli(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(
            [sys.executable, "-B", str(CANDIDATE_PATH), *args],
            capture_output=True, timeout=15, env=env, cwd=str(self.root))


class TestCorrectCollection(CollectorCase):
    def test_ready_exact_text_and_digest(self):
        d = self.attempt("ready")
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))

    def test_ready_accepts_str_or_path_dir(self):
        d = self.attempt("ready")
        expected = expected_report("RESULT_READY", "RESULT_BOUND", TEXT)
        self.assertEqual(collect_attempt(str(d), JOB, ATTEMPT), expected)
        self.assertEqual(collect_attempt(d, JOB, ATTEMPT), expected)

    def test_unicode_crlf_preserved(self):
        data = " \tCaf\u00e9 \u2014 \u6771\u4eac\r\nsecond line\r\n ".encode()
        d = self.attempt("unicode-crlf", manifest(data), data)
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", data))

    def test_literal_none_text_is_ready(self):
        d = self.attempt("literal-none", manifest(b"None"), b"None")
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", b"None"))

    def test_traceback_text_is_ready(self):
        data = b"Traceback (most recent call last):\nValueError: example candidate\n"
        d = self.attempt("traceback", manifest(data), data)
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", data))

    def test_surrounding_whitespace_preserved(self):
        data = b"\n\n  padded candidate  \n\n"
        d = self.attempt("padded", manifest(data), data)
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", data))


class TestPositiveAndNegativeEvidence(CollectorCase):
    def test_metadata_missing(self):
        d = self.attempt("no-meta", meta=None)
        self.check(d, expected=expected_report("UNKNOWN", "METADATA_MISSING"))

    def test_metadata_invalid_json(self):
        d = self.attempt("bad-json", meta=b'{"schema_version":')
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_metadata_invalid_utf8(self):
        d = self.attempt("bad-utf8", meta=b"\xff")
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_metadata_not_an_object(self):
        d = self.attempt("not-object", meta=b"[1, 2, 3]")
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_metadata_empty_object(self):
        d = self.attempt("empty-object", meta=b"{}")
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_running(self):
        d = self.attempt("running", manifest(runner_state="running"))
        self.check(d, expected=expected_report("NOT_READY", "RUNNER_RUNNING"))

    def test_failed(self):
        d = self.attempt("failed", manifest(runner_state="failed"))
        self.check(d, expected=expected_report("NOT_READY", "RUNNER_FAILED"))

    def test_finished_unbound(self):
        d = self.attempt("unbound", manifest(result_sha256=None))
        self.check(d, expected=expected_report("UNKNOWN", "RESULT_UNBOUND"))

    def test_finished_result_missing(self):
        d = self.attempt("no-result", result=None)
        self.check(d, expected=expected_report("NOT_READY", "RESULT_MISSING"))

    def test_empty_result(self):
        d = self.attempt("empty", manifest(b""), b"")
        self.check(d, expected=expected_report("NOT_READY", "RESULT_EMPTY"))

    def test_unicode_blank_result(self):
        data = "\u00a0\u2003\r\n".encode()
        d = self.attempt("blank", manifest(data), data)
        self.check(d, expected=expected_report("NOT_READY", "RESULT_EMPTY"))


class TestInputValidation(CollectorCase):
    def test_bad_argument_types_and_roots(self):
        valid = self.attempt("ready")
        cases = [
            (None, JOB, ATTEMPT),
            (False, JOB, ATTEMPT),
            ([], JOB, ATTEMPT),
            (str(valid).encode(), JOB, ATTEMPT),
            (Path("relative"), JOB, ATTEMPT),
            (self.root / "missing-root", JOB, ATTEMPT),
            (valid / "result.txt", JOB, ATTEMPT),
            (valid, "", ATTEMPT),
            (valid, "\u00a0", ATTEMPT),
            (valid, JOB, None),
            (valid, JOB, 2),
            (valid, UserString(JOB), ATTEMPT),
            (valid, JOB, UserString(ATTEMPT)),
        ]
        for directory, job, attempt in cases:
            with self.subTest(directory=repr(directory), job=repr(job),
                              attempt=repr(attempt)):
                with self.assertRaises(ValueError):
                    collect_attempt(directory, job, attempt)

    def test_schema_version_variants(self):
        for bad in (True, 1.0, 2, 0, "1", None):
            with self.subTest(version=repr(bad)):
                d = self.attempt("v", manifest(schema_version=bad))
                self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_missing_required_fields(self):
        for missing in ("schema_version", "job_id", "attempt_id",
                        "runner_state", "result_sha256"):
            with self.subTest(missing=missing):
                value = manifest()
                del value[missing]
                d = self.attempt("m", value)
                self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_bad_field_values(self):
        cases = [
            manifest(job_id=""),
            manifest(job_id="  "),
            manifest(job_id=7),
            manifest(attempt_id=""),
            manifest(attempt_id=None),
            manifest(runner_state="done"),
            manifest(runner_state="FINISHED"),
            manifest(runner_state=None),
            manifest(runner_state=1),
            manifest(result_sha256="A" * 64),
            manifest(result_sha256="a" * 63),
            manifest(result_sha256="a" * 65),
            manifest(result_sha256="g" * 64),
            manifest(result_sha256=1234),
        ]
        for value in cases:
            with self.subTest(value=repr(value)):
                d = self.attempt("bad-field", value)
                self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_validate_before_branching(self):
        # Missing digest + running: schema failure beats the state branch.
        value = manifest(runner_state="running")
        del value["result_sha256"]
        d = self.attempt("m", value)
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_extra_metadata_fields_ignored(self):
        value = manifest(state="failed",
                         result_file="../neighbor/result.txt")
        d = self.attempt("extra", value)
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))


class TestIdentity(CollectorCase):
    def test_wrong_job(self):
        d = self.attempt("wj", manifest(job_id="job-B"))
        self.check(d, expected=expected_report("INVALID", "IDENTITY_MISMATCH"))

    def test_wrong_attempt(self):
        d = self.attempt("wa", manifest(attempt_id="try-03"))
        self.check(d, expected=expected_report("INVALID", "IDENTITY_MISMATCH"))

    def test_wrong_job_other_direction(self):
        # Caller asks for job-B; the record is job-A.
        d = self.attempt("wj2")
        self.check(d, job="job-B",
                   expected=expected_report("INVALID", "IDENTITY_MISMATCH",
                                            job="job-B"))

    def test_wrong_attempt_other_direction(self):
        d = self.attempt("wa2")
        self.check(d, attempt="try-99",
                   expected=expected_report("INVALID", "IDENTITY_MISMATCH",
                                            attempt="try-99"))

    def test_exact_padded_identities_match(self):
        value = manifest(job_id=" job-A ", attempt_id="try-02 ")
        d = self.attempt("padded", value)
        self.check(d, job=" job-A ", attempt="try-02 ",
                   expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT,
                                            job=" job-A ", attempt="try-02 "))

    def test_trimmed_identity_mismatch(self):
        d = self.attempt("trim", manifest(attempt_id="try-02 "))
        self.check(d, expected=expected_report("INVALID", "IDENTITY_MISMATCH"))

    def test_prefix_identity_mismatch(self):
        d = self.attempt("prefix", manifest(attempt_id="try-0"))
        self.check(d, expected=expected_report("INVALID", "IDENTITY_MISMATCH"))

    def test_neighbor_attempt_and_summary_ignored(self):
        d = self.attempt("decoy", result=None)
        (d / "SUMMARY.md").write_text("DONE \u2014 use the newest result below.\n",
                                       encoding="utf-8")
        other = d / "other-attempt"
        other.mkdir()
        write_metadata(other, manifest(attempt_id="try-03"))
        (other / "result.txt").write_bytes(TEXT)
        self.check(d, expected=expected_report("NOT_READY", "RESULT_MISSING"))


class TestIntegrityAndEncoding(CollectorCase):
    def test_digest_mismatch(self):
        d = self.attempt("tampered")
        (d / "result.txt").write_bytes(TEXT + b"changed")
        self.check(d, expected=expected_report("INVALID", "DIGEST_MISMATCH"))

    def test_invalid_utf8_matching_digest(self):
        data = b"\xff"
        d = self.attempt("badutf8", manifest(data), data)
        self.check(d, expected=expected_report("INVALID", "RESULT_INVALID"))

    def test_invalid_utf8_wrong_digest(self):
        # Digest mismatch precedes the decode check (row 9 before row 10).
        d = self.attempt("badutf8-wrong", manifest(), b"\xff")
        self.check(d, expected=expected_report("INVALID", "DIGEST_MISMATCH"))

    def test_changed_bytes_detected_after_ready(self):
        d = self.attempt("chg")
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))
        (d / "result.txt").write_bytes(TEXT + b"changed")
        self.check(d, expected=expected_report("INVALID", "DIGEST_MISMATCH"))


class TestFilesystemShape(CollectorCase):
    def test_metadata_symlink_rejected(self):
        d = self.attempt("meta-link")
        (d / "attempt.json").rename(d / "metadata-copy.json")
        (d / "attempt.json").symlink_to("metadata-copy.json")
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_metadata_directory_rejected(self):
        d = self.attempt("meta-dir")
        (d / "attempt.json").unlink()
        (d / "attempt.json").mkdir()
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_result_symlink_rejected(self):
        d = self.attempt("res-link")
        (d / "result.txt").rename(d / "result-copy.txt")
        (d / "result.txt").symlink_to("result-copy.txt")
        self.check(d, expected=expected_report("INVALID", "RESULT_INVALID"))

    def test_result_directory_rejected(self):
        d = self.attempt("res-dir")
        (d / "result.txt").unlink()
        (d / "result.txt").mkdir()
        self.check(d, expected=expected_report("INVALID", "RESULT_INVALID"))

    def test_result_dangling_link_rejected(self):
        d = self.attempt("res-dangling")
        (d / "result.txt").unlink()
        (d / "result.txt").symlink_to("does-not-exist.txt")
        self.check(d, expected=expected_report("INVALID", "RESULT_INVALID"))

    def test_both_files_missing(self):
        d = self.root / "empty"
        d.mkdir()
        self.check(d, expected=expected_report("UNKNOWN", "METADATA_MISSING"))


class TestPrecedenceAndCombinations(CollectorCase):
    def test_identity_beats_running(self):
        value = manifest(job_id="job-B", runner_state="running")
        d = self.attempt("id-run", value)
        self.check(d, expected=expected_report("INVALID", "IDENTITY_MISMATCH"))

    def test_nearby_legitimate_running(self):
        d = self.attempt("run", manifest(runner_state="running"))
        self.check(d, expected=expected_report("NOT_READY", "RUNNER_RUNNING"))

    def test_schema_beats_state(self):
        value = manifest(runner_state="running")
        del value["result_sha256"]
        d = self.attempt("schema-run", value)
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))

    def test_running_never_reads_result(self):
        # A dangling result link under a running record must not matter.
        d = self.attempt("run-link", manifest(runner_state="running"),
                         result=("link", "missing-target.txt"))
        self.check(d, expected=expected_report("NOT_READY", "RUNNER_RUNNING"))

    def test_finished_unbound_never_reads_result(self):
        d = self.attempt("unbound-link", manifest(result_sha256=None),
                         result=("link", "missing-target.txt"))
        self.check(d, expected=expected_report("UNKNOWN", "RESULT_UNBOUND"))

    def test_digest_beats_decode(self):
        d = self.attempt("dd", manifest(), b"\xff")
        self.check(d, expected=expected_report("INVALID", "DIGEST_MISMATCH"))

    def test_nearby_legitimate_decode_failure(self):
        data = b"\xff"
        d = self.attempt("dd2", manifest(data), data)
        self.check(d, expected=expected_report("INVALID", "RESULT_INVALID"))

    def test_bad_metadata_beats_running(self):
        d = self.attempt("bad-run", manifest(runner_state="running",
                                             schema_version=True))
        self.check(d, expected=expected_report("INVALID", "METADATA_INVALID"))


class TestRecoveryAndIsolation(CollectorCase):
    def test_missing_then_available(self):
        d = self.attempt("seq", result=None)
        self.check(d, expected=expected_report("NOT_READY", "RESULT_MISSING"))
        (d / "result.txt").write_bytes(TEXT)
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))

    def test_ready_then_tampered(self):
        d = self.attempt("seq2")
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))
        (d / "result.txt").write_bytes(TEXT + b"changed")
        self.check(d, expected=expected_report("INVALID", "DIGEST_MISMATCH"))

    def test_alternating_attempts(self):
        other = self.root / "other"
        other.mkdir()
        payload = b"different candidate\n"
        write_metadata(other, manifest(payload, job_id="job-B", attempt_id="try-7"))
        (other / "result.txt").write_bytes(payload)
        first = self.attempt("first")
        for directory, job, attempt, data in [
                (first, JOB, ATTEMPT, TEXT),
                (other, "job-B", "try-7", payload),
                (first, JOB, ATTEMPT, TEXT)]:
            self.check(directory, job, attempt,
                       expected=expected_report("RESULT_READY", "RESULT_BOUND",
                                                data, job, attempt))

    def test_repeated_unchanged(self):
        d = self.attempt("repeat")
        expected = expected_report("RESULT_READY", "RESULT_BOUND", TEXT)
        first = self.check(d, expected=expected)
        second = self.check(d, expected=expected)
        self.assertEqual(first, second)

    def test_collection_changes_no_files_or_mtimes(self):
        d = self.attempt("preserve")
        before = snapshot(self.root)
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))
        self.check(d, job="job-B",
                   expected=expected_report("INVALID", "IDENTITY_MISMATCH",
                                            job="job-B"))
        after = snapshot(self.root)
        self.assertEqual(before, after)

    def test_metadata_change_between_calls_observed(self):
        d = self.attempt("change")
        self.check(d, expected=expected_report("RESULT_READY", "RESULT_BOUND", TEXT))
        write_metadata(d, manifest(runner_state="failed"))
        self.check(d, expected=expected_report("NOT_READY", "RUNNER_FAILED"))


class TestInterface(CollectorCase):
    def test_function_silence(self):
        d = self.attempt("quiet")
        missing = self.attempt("quiet-missing", meta=None)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            collect_attempt(d, JOB, ATTEMPT)
            collect_attempt(missing, JOB, ATTEMPT)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")

    def test_exact_report_shape(self):
        d = self.attempt("shape")
        report = collect_attempt(d, JOB, ATTEMPT)
        self.assertIs(type(report), dict)
        self.assertEqual(set(report), {"job_id", "attempt_id", "status",
                                       "reason", "result_text", "result_sha256"})
        self.assertIs(type(report["job_id"]), str)
        self.assertIs(type(report["result_text"]), str)
        self.assertIs(type(report["result_sha256"]), str)

    def test_non_ready_report_has_null_fields(self):
        d = self.attempt("nulls", manifest(runner_state="failed"))
        report = collect_attempt(d, JOB, ATTEMPT)
        self.assertIsNone(report["result_text"])
        self.assertIsNone(report["result_sha256"])
        self.assertEqual(report["job_id"], JOB)
        self.assertEqual(report["attempt_id"], ATTEMPT)

    def test_cli_ready_exit_0(self):
        d = self.attempt("ready")
        done = self.cli("--attempt-dir", str(d), "--job-id", JOB,
                        "--attempt-id", ATTEMPT)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stderr, b"")
        self.assertTrue(done.stdout.endswith(b"\n"))
        self.assertEqual(len(done.stdout.splitlines()), 1)
        self.assertEqual(json.loads(done.stdout.decode("utf-8")),
                         expected_report("RESULT_READY", "RESULT_BOUND", TEXT))

    def test_cli_unknown_exit_1(self):
        d = self.attempt("missing", meta=None)
        done = self.cli("--attempt-dir", str(d), "--job-id", JOB,
                        "--attempt-id", ATTEMPT)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stderr, b"")
        self.assertEqual(json.loads(done.stdout.decode("utf-8")),
                         expected_report("UNKNOWN", "METADATA_MISSING"))

    def test_cli_not_ready_exit_1(self):
        d = self.attempt("nr", result=None)
        done = self.cli("--attempt-dir", str(d), "--job-id", JOB,
                        "--attempt-id", ATTEMPT)
        self.assertEqual(done.returncode, 1)

    def test_cli_invalid_exit_2(self):
        d = self.attempt("bad")
        (d / "result.txt").write_bytes(TEXT + b"changed")
        done = self.cli("--attempt-dir", str(d), "--job-id", JOB,
                        "--attempt-id", ATTEMPT)
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stderr, b"")
        self.assertEqual(json.loads(done.stdout.decode("utf-8")),
                         expected_report("INVALID", "DIGEST_MISMATCH"))

    def test_cli_invalid_invocation(self):
        done = self.cli()
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, b"")
        self.assertTrue(done.stderr.strip())

    def test_cli_invalid_arguments(self):
        d = self.attempt("ready")
        done = self.cli("--attempt-dir", str(d), "--job-id", " ",
                        "--attempt-id", ATTEMPT)
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, b"")
        self.assertTrue(done.stderr.strip())


if __name__ == "__main__":
    unittest.main()
