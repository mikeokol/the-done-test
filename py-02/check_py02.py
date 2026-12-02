#!/usr/bin/env python3
"""Open PY-02 teaching checks. This is not the student collector or full grading.

Usage: python3 -B check_py02.py --module /absolute/path/collector.py [--api-only]
Exit 0: these checks pass. Exit 1: a candidate check failed. Exit 2: invocation or
fixture setup error. Raw per-check JSON and a summary are printed. A temporary
fixture tree is created and removed by this checker. Candidate API calls share
one imported module; CLI checks start fresh Python processes. No live job runs.

Limits: finite public cases; no concurrent-writer, authentication, task-semantic
or production-integration claim. Preservation is checked within the fixtures.
Candidate-specific IO-error injection is a separate required student artifact;
this portable checker does not choose or assume the candidate's read API.
Review source separately for prohibited action paths. This harness is not an
OS-wide monitor and cannot prove no external action occurred.
"""
import argparse
from collections import UserString
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import stat
import subprocess
import sys
import tempfile

from make_fixtures import (ATTEMPT, JOB, TEXT, build_fixtures, digest, manifest,
                           report, write_metadata)


def snapshot(root):
    records = {}
    for p in [root, *sorted(root.rglob("*"))]:
        s = p.lstat()
        entry = {"mtime_ns": s.st_mtime_ns, "kind": stat.S_IFMT(s.st_mode)}
        if stat.S_ISREG(s.st_mode):
            entry["sha256"] = digest(p.read_bytes())
        elif stat.S_ISLNK(s.st_mode):
            entry["link"] = os.readlink(p)
        records[str(p.relative_to(root))] = entry
    return records


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def equal_report(actual, expected):
    require(type(actual) is dict, "result must be an ordinary dict")
    require(set(actual) == set(expected), "report must have exactly six contract keys")
    for key, value in expected.items():
        require(type(actual[key]) is type(value), "wrong type for report field " + key)
        require(actual[key] == value,
                "field %s: expected %r, got %r" % (key, value, actual[key]))


def call_observed(function, fixture_root, directory, job, attempt, expected=None,
                  expect_value_error=False):
    before = snapshot(fixture_root)
    stdout, stderr = io.StringIO(), io.StringIO()
    result, error = None, None
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            result = function(directory, job, attempt)
        except BaseException as caught:
            error = caught
    after = snapshot(fixture_root)
    require(before == after, "collector changed fixture entries, bytes, types or mtimes")
    require(not stdout.getvalue() and not stderr.getvalue(),
            "API printed stdout=%r stderr=%r" % (stdout.getvalue(), stderr.getvalue()))
    if expect_value_error:
        require(isinstance(error, ValueError), "expected ValueError, got " + repr(error or result))
        return None
    require(error is None, "unexpected exception: " + repr(error))
    equal_report(result, expected)
    return result


def check_cli(module_path, fixture_root, arguments, expected=None, expected_exit=0):
    before = snapshot(fixture_root)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    completed = subprocess.run([sys.executable, "-B", str(module_path), *arguments],
                               capture_output=True, timeout=15, env=env,
                               cwd=fixture_root)
    require(before == snapshot(fixture_root), "CLI changed the fixture tree")
    require(completed.returncode == expected_exit,
            "CLI exit: expected %d, got %d; stderr=%r" %
            (expected_exit, completed.returncode, completed.stderr))
    if expected is None:
        require(completed.stdout == b"", "invalid invocation must leave stdout empty")
        require(bool(completed.stderr.strip()), "invalid invocation needs a stderr diagnostic")
        return
    require(completed.stderr == b"", "valid invocation wrote to stderr")
    require(completed.stdout.endswith(b"\n"), "JSON line must end with a newline")
    require(len(completed.stdout.splitlines()) == 1, "stdout must contain one JSON line")
    equal_report(json.loads(completed.stdout.decode("utf-8")), expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, required=True)
    parser.add_argument("--api-only", action="store_true",
                        help="run API checks only; explicitly omits CLI checks")
    args = parser.parse_args()
    target = args.module
    if not target.is_absolute() or not target.is_file():
        parser.error("--module must name an existing absolute Python file")
    outcomes = []

    def run(name, operation):
        try:
            operation()
        except BaseException as error:
            row = {"kind": "check", "name": name, "passed": False,
                   "exception": type(error).__name__, "message": str(error)}
        else:
            row = {"kind": "check", "name": name, "passed": True}
        outcomes.append(row)
        print(json.dumps(row, ensure_ascii=True, sort_keys=True))

    try:
        with tempfile.TemporaryDirectory(prefix="py02-public-") as temporary:
            root = Path(temporary)
            rows = build_fixtures(root)
            stdout, stderr = io.StringIO(), io.StringIO()
            before = snapshot(root)
            module = None

            def load():
                nonlocal module
                spec = importlib.util.spec_from_file_location("py02_target", target)
                require(spec is not None and spec.loader is not None, "cannot load candidate module")
                module = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = module
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    spec.loader.exec_module(module)
                require(not stdout.getvalue() and not stderr.getvalue(), "import emitted output")
                require(before == snapshot(root), "import altered the fixture tree")
                require(callable(getattr(module, "collect_attempt", None)), "missing collect_attempt API")

            run("import-interface-and-silence", load)
            function = getattr(module, "collect_attempt", None)
            if not outcomes[-1]["passed"]:
                # No fabricated passes or skips after a broken import.
                return finish(target, args.api_only, outcomes, incomplete=True)

            for index, row in enumerate(rows):
                directory = root / row["directory"]
                argument = str(directory) if index % 2 else directory
                run("fixture/" + row["name"],
                    lambda r=row, d=argument: call_observed(function, root, d,
                        r["job_id"], r["attempt_id"], r["expected"]))

            def unchanged_repeat():
                expected = report("RESULT_READY", "RESULT_BOUND", TEXT)
                first = call_observed(function, root, root / "ready", JOB, ATTEMPT, expected)
                second = call_observed(function, root, root / "ready", JOB, ATTEMPT, expected)
                require(first == second, "unchanged calls differ")

            run("sequence/repeated-unchanged", unchanged_repeat)

            def missing_then_appears():
                directory = root / "sequence-appears"
                directory.mkdir()
                write_metadata(directory, manifest())
                call_observed(function, root, directory, JOB, ATTEMPT,
                              report("NOT_READY", "RESULT_MISSING"))
                (directory / "result.txt").write_bytes(TEXT)  # Harness-owned between-call change.
                call_observed(function, root, directory, JOB, ATTEMPT,
                              report("RESULT_READY", "RESULT_BOUND", TEXT))

            run("sequence/missing-then-available", missing_then_appears)

            def ready_then_changes():
                directory = root / "sequence-changes"
                directory.mkdir()
                write_metadata(directory, manifest())
                (directory / "result.txt").write_bytes(TEXT)
                call_observed(function, root, directory, JOB, ATTEMPT,
                              report("RESULT_READY", "RESULT_BOUND", TEXT))
                (directory / "result.txt").write_bytes(TEXT + b"changed")
                call_observed(function, root, directory, JOB, ATTEMPT,
                              report("INVALID", "DIGEST_MISMATCH"))

            run("sequence/ready-then-tampered", ready_then_changes)

            def alternating_attempts():
                other = root / "alternate-other"
                other.mkdir()
                payload = b"different candidate\n"
                write_metadata(other, manifest(payload, job_id="job-B", attempt_id="try-7"))
                (other / "result.txt").write_bytes(payload)
                for directory, job, attempt, data in [
                    (root / "ready", JOB, ATTEMPT, TEXT),
                    (other, "job-B", "try-7", payload),
                    (root / "ready", JOB, ATTEMPT, TEXT)]:
                    call_observed(function, root, directory, job, attempt,
                                  report("RESULT_READY", "RESULT_BOUND", data, job, attempt))

            run("sequence/alternating-attempts", alternating_attempts)

            def invalid_arguments():
                valid = root / "ready"
                cases = [
                    (None, JOB, ATTEMPT), (False, JOB, ATTEMPT), ([], JOB, ATTEMPT),
                    (str(valid).encode(), JOB, ATTEMPT), (Path("relative"), JOB, ATTEMPT),
                    (root / "missing-root", JOB, ATTEMPT),
                    (valid / "result.txt", JOB, ATTEMPT),
                    (valid, "", ATTEMPT), (valid, "\u00a0", ATTEMPT),
                    (valid, JOB, None), (valid, JOB, 2),
                    (valid, UserString(JOB), ATTEMPT),
                    (valid, JOB, UserString(ATTEMPT)),
                ]
                for directory, job, attempt in cases:
                    call_observed(function, root, directory, job, attempt,
                                  expect_value_error=True)

            run("arguments/invalid-values-and-types", invalid_arguments)
            if not args.api_only:
                by_name = {row["name"]: row for row in rows}
                for name, exit_code in [("ready", 0), ("metadata-missing", 1),
                                        ("finished-result-missing", 1), ("digest-mismatch", 2)]:
                    row = by_name[name]
                    arguments = ["--attempt-dir", str(root / name), "--job-id", JOB,
                                 "--attempt-id", ATTEMPT]
                    run("cli/" + name, lambda a=arguments, r=row, e=exit_code:
                        check_cli(target, root, a, r["expected"], e))

                def invalid_cli():
                    check_cli(target, root, [], expected_exit=2)
                    check_cli(target, root, ["--attempt-dir", str(root / "ready"),
                              "--job-id", " ", "--attempt-id", ATTEMPT], expected_exit=2)

                run("cli/invalid-invocation-and-arguments", invalid_cli)
    except Exception as error:
        print(json.dumps({"kind": "checker_environment_error", "exception": type(error).__name__,
                          "message": str(error)}, sort_keys=True))
        return 2
    return finish(target, args.api_only, outcomes)


def finish(target, api_only, outcomes, incomplete=False):
    failed = sum(not row["passed"] for row in outcomes)
    print(json.dumps({"kind": "summary", "contract": "PY-02 v1",
                      "scope": "API only" if api_only else "API and CLI",
                      "candidate": str(target), "candidate_sha256": digest(target.read_bytes()),
                      "checker_sha256": digest(Path(__file__).read_bytes()),
                      "fixture_generator_sha256": digest(Path(__file__).with_name("make_fixtures.py").read_bytes()),
                      "python": platform.python_version(), "checks": len(outcomes),
                      "passed": len(outcomes) - failed, "failed": failed,
                      "incomplete": incomplete,
                      "verdict": "PASS_PUBLIC_CHECKS" if failed == 0 and not incomplete else "FAIL"},
                     sort_keys=True))
    return 1 if failed or incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
