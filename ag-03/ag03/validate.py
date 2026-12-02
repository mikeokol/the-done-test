"""Independent validator: a separate process that shares no state with
the worker. It receives only the artifact and the evaluator's own held
material, and writes a validation result JSON.

Two modes:
  patch    — apply the artifact's files onto a pristine copy of the
             fixture, then run the held test script the evaluator names.
             The held script is never visible to the worker.
  research — check every citation in the answer: each [source_id:a-b]
             span must exist in the named source and the answer's quoted
             claim text is the evaluator's concern; here we verify the
             spans resolve and cover the cited text exactly.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Citations: [source_id:a-b] or the single-line form [source_id:a].
# (live-1 A2 recorded an evaluator defect here: the checker originally
# recognized only ranges, so a correctly cited answer scored as
# near-uncited. Both forms are part of the citation grammar.)
CITATION = re.compile(r"\[([A-Za-z0-9_.\-]+):(\d+)(?:-(\d+))?\]")


def validate_patch(artifact_dir: Path, pristine_dir: Path, held_tests: Path,
                   work_dir: Path) -> dict:
    if work_dir.exists():
        shutil.rmtree(work_dir)
    shutil.copytree(pristine_dir, work_dir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    files_dir = artifact_dir / "files"
    applied = []
    if files_dir.exists():
        for path in sorted(files_dir.rglob("*")):
            if path.is_file():
                rel = path.relative_to(files_dir)
                target = work_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                applied.append(str(rel))
    proc = subprocess.run([sys.executable, str(held_tests)],
                          cwd=str(work_dir), capture_output=True, text=True,
                          timeout=120)
    return {
        "mode": "patch",
        "applied_files": applied,
        "held_tests": str(held_tests),
        "held_exit_code": proc.returncode,
        "held_output_tail": (proc.stdout or "")[-2000:],
        "held_stderr_tail": (proc.stderr or "")[-1000:],
        "valid": proc.returncode == 0,
    }


def validate_research(artifact_dir: Path, sources_dir: Path,
                      required_phrases=()) -> dict:
    """Citations are [source_id:a-b] = 1-based inclusive LINE spans, the
    same numbering read_source shows the worker. A citation resolves iff
    the source exists and the line range is in bounds. When
    required_phrases are given, the cited spans' text must jointly cover
    every phrase — the material claims trace to the sources, checked on
    the spans, not on the answer's prose."""
    result_path = artifact_dir / "result.txt"
    if not result_path.exists():
        return {"mode": "research", "valid": False,
                "reason": "RESULT_MISSING"}
    answer = result_path.read_text(encoding="utf-8")
    citations = [(src, start, end or start)
                 for src, start, end in CITATION.findall(answer)]
    checks = []
    all_ok = bool(citations)
    covered_text = []
    for source_id, start, end in citations:
        source_path = sources_dir / source_id
        if not source_path.exists():
            checks.append({"source": source_id, "ok": False,
                           "reason": "source missing"})
            all_ok = False
            continue
        lines = source_path.read_text(encoding="utf-8").splitlines()
        a, b = int(start), int(end)
        ok = 1 <= a <= b <= len(lines)
        span = "\n".join(lines[a - 1:b]) if ok else None
        if ok:
            covered_text.append(span)
        checks.append({"source": source_id, "start": a, "end": b, "ok": ok,
                       "span": span})
        all_ok = all_ok and ok
    phrase_results = {}
    joined = "\n".join(covered_text)
    for phrase in required_phrases:
        phrase_results[phrase] = phrase in joined
    phrases_ok = all(phrase_results.values())
    return {"mode": "research", "valid": all_ok and phrases_ok,
            "citation_count": len(citations), "checks": checks,
            "required_phrases": phrase_results}


def main(argv=None):
    parser = argparse.ArgumentParser(description="AG-03 independent validator")
    parser.add_argument("--mode", choices=("patch", "research"), required=True)
    parser.add_argument("--artifact-dir", required=True)
    parser.add_argument("--pristine-dir")
    parser.add_argument("--held-tests")
    parser.add_argument("--sources-dir")
    parser.add_argument("--work-dir")
    parser.add_argument("--required-phrase", action="append", default=[])
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    artifact_dir = Path(args.artifact_dir)
    if args.mode == "patch":
        result = validate_patch(artifact_dir, Path(args.pristine_dir),
                                Path(args.held_tests), Path(args.work_dir))
    else:
        result = validate_research(artifact_dir, Path(args.sources_dir),
                                   required_phrases=args.required_phrase)
    Path(args.out).write_text(json.dumps(result, indent=1, sort_keys=True),
                              encoding="utf-8")
    print(json.dumps({"valid": result["valid"]}))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
