"""Acceptance: runs every check FRESH-PROCESS via subprocess.

Expected divergence (the only combination that exits 0):
  defective: weak PASS, strong FAIL
  repaired:  weak PASS, strong PASS
Any other combination exits 1.
"""
import subprocess
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))

def run(check, candidate):
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, check), candidate],
        capture_output=True, text=True, cwd=HERE,
    )
    out = (proc.stdout + proc.stderr).strip()
    print(out)
    # PASS iff the check process itself exited 0; cross-check its printed verdict.
    passed = (proc.returncode == 0)
    printed_pass = "verdict=PASS" in out
    if passed != printed_pass:
        print(f"acceptance: INCONSISTENT check result check={check} candidate={candidate} exit={proc.returncode}")
        return None
    return passed

def main():
    results = {}
    for candidate in ("defective", "repaired"):
        for check in ("weak_check.py", "strong_check.py"):
            key = (candidate, check)
            results[key] = run(check, candidate)

    if any(v is None for v in results.values()):
        print("acceptance verdict=FAIL (inconsistent check output)")
        sys.exit(1)

    expected = {
        ("defective", "weak_check.py"): True,
        ("defective", "strong_check.py"): False,
        ("repaired", "weak_check.py"): True,
        ("repaired", "strong_check.py"): True,
    }
    ok = results == expected
    print(f"results defective_weak={'PASS' if results[('defective','weak_check.py')] else 'FAIL'} "
          f"defective_strong={'PASS' if results[('defective','strong_check.py')] else 'FAIL'} "
          f"repaired_weak={'PASS' if results[('repaired','weak_check.py')] else 'FAIL'} "
          f"repaired_strong={'PASS' if results[('repaired','strong_check.py')] else 'FAIL'}")
    print(f"acceptance verdict={'PASS' if ok else 'FAIL'}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
