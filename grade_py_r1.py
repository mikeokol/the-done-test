#!/usr/bin/env python3
"""Open grader for exercise PY-R1: close the correction-chain hole, test first.

It grades files, never descriptions. Every check it makes is listed in this
file and printed when it runs, so knowing the grader helps in one way only:
by making the fix and the tests right. Standard library only.

Usage:
    python3 grade_py_r1.py --start start/server.py --fixed YOUR/server.py \
        --tests YOUR/test_chain.py [--package-dir DIR] [--out results.json]

--start        the exercise's starting file, unchanged (SHA-256 e0155a34...).
--fixed        your corrected copy of it.
--tests        your own test file: unittest.TestCase classes that read the
               server path from the environment variable SERVER_UNDER_TEST.
--package-dir  optional: the folder that holds the original package's
               test_acceptance.py, to re-run its 19 checks on your fix.

Exit code 0 means every required check passed.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import probe  # noqa: E402  (the pack's helper: starts a throwaway copy of a server file on loopback)

START_SHA256 = "e0155a34522aa14041db04117162301f7f73d23e8aa38f41d7fea237c72412f2"
# Answers of the 36-step probe on the reviewed fix (Variant A). A repair must not change them.
EXPECTED_PROBE = [201] * 17 + [403, 403, 201, 403, 400, 201, 403] + [201] * 7 + [409, 201, 200, 201, None]
KNOWN_ACCEPTANCE_FAILURE = "own_run_review_through_lineage_denied"  # removed on purpose by Variant A
MAX_CHANGED_LINES = 40


class Check(NamedTuple):
    name: str
    passed: bool | None  # None = skipped
    detail: str
    required: bool = True


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safely(name: str, check: Callable[[], list[Check]]) -> list[Check]:
    """A problem inside the grader must show up as a failed check, never as a pass or a bare traceback."""
    try:
        return check()
    except Exception as exc:  # reported in the output, not swallowed
        return [Check(name, False, "the grader could not complete this check: %s: %s" % (type(exc).__name__, exc))]


def chain_top(svc: probe.Svc, actor: str, root_kind: str, corrections: int) -> str:
    """Post a root record with `corrections` corrections above it; return the top record id."""
    objective = svc.post("MIKE", "OBJECTIVE", "objective")
    top = svc.post(actor, root_kind, "root", [probe.rid(objective)])
    for i in range(corrections):
        top = svc.post(actor, "CORRECTION", "correction %d" % (i + 1), [probe.rid(top)])
    return probe.rid(top)


def rule_cases(server: Path) -> list[Check]:
    """The rule: a writer cannot disposition its own RUN, however many corrections sit above it."""
    checks = []

    def case(name: str, want: int, build: Callable[[probe.Svc], int]) -> None:
        svc = probe.Svc(server)
        try:
            got = build(svc) if svc.started else "server did not start"
        finally:
            svc.close()
        checks.append(Check(name, got == want, "expected %s, got %s" % (want, got)))

    for n in range(5):
        case("own RUN, %d correction(s) above it: DISPOSITION refused" % n, 403,
             lambda s, n=n: s.post("CODEX-BUILD", "DISPOSITION", "ACCEPT", [chain_top(s, "CODEX-BUILD", "RUN", n)])[0])
    case("another reviewer may disposition that RUN", 201,
         lambda s: s.post("GPT-RESEARCH", "DISPOSITION", "ACCEPT", [chain_top(s, "CODEX-BUILD", "RUN", 0)])[0])
    case("own PROPOSAL with 2 corrections above it: DISPOSITION allowed", 201,
         lambda s: s.post("CODEX-BUILD", "DISPOSITION", "WITHDRAW", [chain_top(s, "CODEX-BUILD", "PROPOSAL", 2)])[0])
    case("two targets, one of them the writer's own chain: refused", 403,
         lambda s: s.post("CODEX-BUILD", "DISPOSITION", "ACCEPT",
                          [chain_top(s, "GPT-RESEARCH", "RUN", 0), chain_top(s, "CODEX-BUILD", "RUN", 2)])[0])
    case("DISPOSITION with no target: refused", 400,
         lambda s: s.post("CODEX-BUILD", "DISPOSITION", "ACCEPT", [])[0])
    return checks


def probe_regression(server: Path) -> list[Check]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "probe.json"
        subprocess.run([sys.executable, "-I", str(HERE / "probe.py"), str(server), str(out)],
                       capture_output=True, timeout=120, check=False)
        got = [r["http_status"] for r in json.loads(out.read_text())["results"]] if out.exists() else []
    wrong = [i + 1 for i, (g, w) in enumerate(zip(got, EXPECTED_PROBE)) if g != w]
    ok = len(got) == len(EXPECTED_PROBE) and not wrong
    return [Check("36-step probe: same answers as before the repair", ok,
                  "36 of 36" if ok else "steps that differ: %s (%d of 36 steps ran)" % (wrong, len(got)))]


def acceptance(server: Path, package_dir: Path | None) -> list[Check]:
    name = "original package's 19 checks: 18 pass, 1 known failure"
    if package_dir is None:
        return [Check(name, None, "skipped: no --package-dir given (the grader runs this one)", required=False)]
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "run"  # the checker refuses an output folder that already exists
        subprocess.run([sys.executable, "-I", str(package_dir / "test_acceptance.py"), "--server", str(server),
                        "--output-dir", str(out_dir)], capture_output=True, timeout=300, check=False)
        result_file = out_dir / "results.json"
        if not result_file.exists():
            return [Check(name, False, "the checker produced no results.json")]
        result = json.loads(result_file.read_text())
    failing = [c["name"] for c in result["cases"] if c["status"] != "PASS"]
    ok = result["passed"] == 18 and failing == [KNOWN_ACCEPTANCE_FAILURE]
    return [Check(name, ok, "%d pass; failing: %s" % (result["passed"], failing))]


class TestRun(NamedTuple):
    exit_code: int
    ran: int
    last_line: str


def run_author_tests(tests: Path, server: Path) -> TestRun:
    """Run the student's unittest file in a fresh process against one server file."""
    env = dict(os.environ, SERVER_UNDER_TEST=str(server))
    env["PYTHONPATH"] = os.pathsep.join(p for p in (env.get("PYTHONPATH"), str(HERE)) if p)  # so `import probe` works
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(tests.parent), "-p", tests.name],
                          capture_output=True, text=True, env=env, cwd=str(tests.parent), timeout=600, check=False)
    output = done.stderr + done.stdout
    ran = re.search(r"^Ran (\d+) tests?", output, re.MULTILINE)
    lines = [line for line in output.splitlines() if line.strip()]
    return TestRun(done.returncode, int(ran.group(1)) if ran else 0, lines[-1] if lines else "(no output)")


def author_tests(tests: Path | None, start: Path, fixed: Path) -> list[Check]:
    if tests is None:
        return [Check("your tests fail on START and pass on FIXED", None, "skipped: no --tests given (needed for a grade)")]
    red, green = run_author_tests(tests, start), run_author_tests(tests, fixed)
    return [
        Check("your tests FAIL on the unrepaired file (red)", red.ran > 0 and red.exit_code != 0,
              "ran %d test(s): %s" % (red.ran, red.last_line)),
        Check("your tests PASS on your repair (green)", green.ran > 0 and green.exit_code == 0,
              "ran %d test(s): %s" % (green.ran, green.last_line)),
    ]


def diff_size(start: Path, fixed: Path) -> list[Check]:
    lines = difflib.unified_diff(start.read_text().splitlines(), fixed.read_text().splitlines(), lineterm="", n=0)
    changed = sum(1 for line in lines if line[:1] in "+-" and line[:3] not in ("+++", "---"))
    return [Check("small change", changed <= MAX_CHANGED_LINES,
                  "%d changed lines (a warning above %d, not a failure)" % (changed, MAX_CHANGED_LINES), required=False)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", type=Path, required=True)
    parser.add_argument("--fixed", type=Path, required=True)
    parser.add_argument("--tests", type=Path)
    parser.add_argument("--package-dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    # Servers and tests run from other folders, so every path must be absolute.
    for name in ("start", "fixed", "tests", "package_dir"):
        if getattr(args, name) is not None:
            setattr(args, name, getattr(args, name).resolve())
    for name in ("start", "fixed"):
        if not getattr(args, name).is_file():
            print("no such file for --%s: %s" % (name, getattr(args, name)))
            return 2

    print("grade_py_r1.py %s | Python %s" % (sha256(Path(__file__).resolve())[:16], platform.python_version()))
    start_hash = sha256(args.start)
    checks = [Check("START is the exercise's starting file", start_hash == START_SHA256, start_hash[:16] + "...")]
    checks += safely("the rule at every chain depth", lambda: rule_cases(args.fixed))
    checks += safely("36-step probe", lambda: probe_regression(args.fixed))
    checks += safely("original package's 19 checks", lambda: acceptance(args.fixed, args.package_dir))
    checks += safely("your tests", lambda: author_tests(args.tests, args.start, args.fixed))
    checks += safely("small change", lambda: diff_size(args.start, args.fixed))

    for c in checks:
        label = "SKIP" if c.passed is None else "PASS" if c.passed else ("FAIL" if c.required else "WARN")
        print("%-4s %s -- %s" % (label, c.name, c.detail))
    failed = [c for c in checks if c.required and c.passed is False]
    skipped = [c for c in checks if c.required and c.passed is None]
    verdict = "FAIL" if failed else "INCOMPLETE" if skipped else "PASS"
    print("VERDICT: %s  (fixed file SHA-256 %s)" % (verdict, sha256(args.fixed)))
    if args.out:
        args.out.write_text(json.dumps({"verdict": verdict, "fixed_sha256": sha256(args.fixed),
                                        "checks": [c._asdict() for c in checks]}, indent=2) + "\n")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
