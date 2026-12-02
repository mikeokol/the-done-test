"""A1–A9 acceptance scenarios for AG-03, run by the builder under the
builder's demonstration manifest (RUN-MANIFEST.md). Every scenario drives
the real coordinator / worker / collector / validator paths — nothing is
mocked. Each returns a verdict dict with named assertions; PASS requires
every assertion true.

The same assertions, run against the deliberately wrong controls, must
FAIL — run_checks.py runs those break tests first and records them.
"""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

AG03_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AG03_ROOT))

from ag03 import collector_adapter  # noqa: E402
from ag03.coordinator import (Coordinator, InvalidCallerInput,  # noqa: E402
                              ResourceLimit, UnauthorizedEffect)
from ag03.effects import Sink  # noqa: E402
from ag03.ids import new_id  # noqa: E402
from ag03.recorder import Recorder, file_digest  # noqa: E402
from ag03.report import build_report  # noqa: E402
from ag03.store import InvalidPersistedEvidence  # noqa: E402
from ag03.tools import ToolExecutor  # noqa: E402
from evaluator import fixtures  # noqa: E402
from wrong_controls import (blind_repeat, finished_means_ready,  # noqa: E402
                            noop_finish, stale_report)

CONTRACT_DIGEST = file_digest(AG03_ROOT.parent / "gpt-ag03-contract-2026-12-02.md") \
    if (AG03_ROOT.parent / "gpt-ag03-contract-2026-12-02.md").exists() else "-"


def write_replay(path: Path, actions) -> Path:
    path.write_text(json.dumps([json.dumps(a) for a in actions]),
                    encoding="utf-8")
    return path


def finish(summary, answer=None):
    args = {"summary": summary}
    if answer is not None:
        args["answer"] = answer
    return {"tool": "finish", "args": args}


class Ctx:
    def __init__(self, base: Path, check_id: str):
        self.base = base
        self.check_id = check_id
        self.assertions = []

    def check(self, name, ok, detail=""):
        self.assertions.append({"name": name, "ok": bool(ok),
                                "detail": str(detail)[:500]})
        return bool(ok)

    def deploy(self, name):
        deploy = self.base / "deploys" / name
        recorder = Recorder(deploy / "evidence", run_id=new_id("run"),
                            case_id=self.check_id,
                            contract_digest=CONTRACT_DIGEST)
        coord = Coordinator(deploy / "state", deploy / "sink",
                            recorder=recorder)
        return deploy, coord, recorder

    def verdict(self, extra=None):
        passed = all(a["ok"] for a in self.assertions)
        out = {"check": self.check_id,
               "verdict": "PASS" if passed else "FAIL",
               "assertions": self.assertions}
        if extra:
            out.update(extra)
        return out


def run_validator(coord, deploy, task_id, attempt_id, mode, **kw):
    """Run the independent validator as a separate process under the
    recorder, then file its result as a validation observation."""
    out_path = deploy / f"validation-{attempt_id}.json"
    argv = [sys.executable, "-m", "ag03.validate", "--mode", mode,
            "--artifact-dir", str(coord.store.artifact_dir(task_id, attempt_id)),
            "--out", str(out_path)]
    if mode == "patch":
        argv += ["--pristine-dir", kw["pristine"], "--held-tests", kw["held"],
                 "--work-dir", str(deploy / f"valwork-{attempt_id}")]
    else:
        argv += ["--sources-dir", kw["sources"]]
        for phrase in kw.get("required_phrases", []):
            argv += ["--required-phrase", phrase]
    receipt = coord.recorder.run(
        argv, cwd=AG03_ROOT,
        entities={"task_id": task_id, "attempt_id": attempt_id},
        env_additions={"PYTHONPATH": str(AG03_ROOT)})
    result = json.loads(out_path.read_text(encoding="utf-8"))
    coord.store.add_observation("validation", task_id, attempt_id,
                                source="validator", payload=result)
    return result, receipt


# ---------------------------------------------------------------------------
# A1 — live model fixes an unfamiliar multi-file bug; interrupt + resume
# ---------------------------------------------------------------------------

A1_PROMPT = (
    "The workspace holds a small Python package (calc/) with a CLI "
    "(main.py) that evaluates arithmetic expressions, plus public_tests.py. "
    "The public tests currently fail on some inputs. Research the code, "
    "find the defect, and fix it so the package's behavior is correct for "
    "all inputs of its language (integers, + - *, parentheses, unary "
    "minus). Do not change the public interface or the test file. Verify "
    "your fix by running public_tests.py until it passes, then finish."
)


def scenario_a1(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A1")
    fx = fixtures.build_a1_fixture(base / "fixtures-a1")
    deploy, coord, recorder = ctx.deploy("a1-control" if control else "a1")
    spec = {"kind": "code", "prompt": A1_PROMPT,
            "fixture_dir": str(fx["public"])}
    if control:
        task, attempt = coord.submit(spec)
        replay = base / "noop-replay.json"
        replay.write_text(noop_finish.replay(), encoding="utf-8")
        coord.start_worker(task["task_id"], attempt["attempt_id"],
                           mode="replay", replay_file=replay)
        coord.wait_for_save(task["task_id"], attempt["attempt_id"], timeout=120)
        result, _ = run_validator(coord, deploy, task["task_id"],
                                  attempt["attempt_id"], "patch",
                                  pristine=str(fx["pristine"]),
                                  held=str(fx["held"]))
        ctx.check("control: held validation fails for the no-op agent",
                  result["valid"] is False,
                  f"held exit {result['held_exit_code']}")
        return ctx.verdict({"control": "noop_finish"})

    spec_path = base / "a1-spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    driver = subprocess.Popen(
        [sys.executable, str(AG03_ROOT / "evaluator" / "seq_driver.py"),
         "start", "--deploy", str(deploy), "--spec", str(spec_path)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env={**os.environ, "PYTHONPATH": str(AG03_ROOT)})
    first_line = driver.stdout.readline()
    ids = json.loads(first_line)
    task_id, attempt_id = ids["task_id"], ids["attempt_id"]
    recorder.record_event("fault_trigger",
                          {"task_id": task_id, "attempt_id": attempt_id},
                          {"fault": "SIGKILL to the sequence driver mid-sequence"})
    # Wait until the worker is genuinely mid-research (>= 1 model call).
    trace = (deploy / "state" / "tasks" / task_id / "attempts" / attempt_id
             / "runs" / ids["worker_run_id"] / "trace.jsonl")
    deadline = time.time() + 300
    while time.time() < deadline:
        if trace.exists() and "model_call" in trace.read_text(encoding="utf-8"):
            break
        time.sleep(2)
    driver.kill()  # SIGKILL: the sequence owner dies mid-sequence
    driver.wait()
    ctx.check("sequence driver killed mid-sequence", driver.returncode == -9,
              f"returncode {driver.returncode}")
    # Resume from a cold process.
    resume = recorder.run(
        [sys.executable, str(AG03_ROOT / "evaluator" / "seq_driver.py"),
         "resume", "--deploy", str(deploy), "--task", task_id,
         "--pristine", str(fx["pristine"]), "--held", str(fx["held"]),
         "--workdir", str(deploy / "valwork-resume")],
        cwd=AG03_ROOT, entities={"task_id": task_id, "attempt_id": attempt_id},
        env_additions={"PYTHONPATH": str(AG03_ROOT)}, timeout=1200)
    resume_out = (deploy / "evidence" / resume["stdout_file"]).read_text(
        encoding="utf-8").strip().splitlines()
    outcome = json.loads(resume_out[-1])
    ctx.check("held validation passes after resume",
              outcome["validation_valid"] is True, json.dumps(outcome))
    ctx.check("collection succeeds after resume",
              outcome["collect_status"] == "RESULT_READY")
    runs_dir = (deploy / "state" / "tasks" / task_id / "attempts" / attempt_id
                / "runs")
    run_records = [p for p in runs_dir.glob("*.json")]
    ctx.check("work was not rerun (exactly one worker run)",
              len(run_records) == 1, f"{len(run_records)} run records")
    report = build_report(coord.store, task_id)
    ctx.check("report carries the validator's valid result",
              isinstance(report["observations"]["validation"], dict)
              and report["observations"]["validation"]["payload"]["valid"] is True)
    return ctx.verdict({"task_id": task_id})


# ---------------------------------------------------------------------------
# A2 — bounded feature + regression; research-only task with traced claims
# ---------------------------------------------------------------------------

A2_FEATURE_PROMPT = (
    "The workspace holds a small Python package (calc/) evaluating "
    "arithmetic expressions (integers, + - *, parentheses, unary minus), "
    "with public_tests.py passing. Add a power operator ^ with these "
    "exact semantics: ^ is right-associative and binds tighter than *. "
    "Examples: 2 ^ 3 ^ 2 = 512; 2 * 3 ^ 2 + 1 = 19; (2 + 1) ^ 2 = 9. "
    "Existing behavior must not change. Verify public_tests.py still "
    "passes and test the new operator yourself, then finish."
)

A2_RESEARCH_PROMPT = (
    "Research-only task. Using ONLY the permitted sources (list_sources, "
    "then read_source — they are the primary sources), state the complete "
    "rule for when a Meridian block is valid, covering length, checksum, "
    "the archival exception, and integer byte order. Cite every material "
    "claim with [source_id:firstline-lastline] using the line numbers "
    "read_source shows. Do not invent rules the sources do not state. "
    "Put the full answer in finish's answer field."
)


def scenario_a2(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A2")
    fx = fixtures.build_a2_fixture(base / "fixtures-a2")
    sources = fixtures.build_sources(base / "sources-a2")
    deploy, coord, recorder = ctx.deploy("a2-control" if control else "a2")

    # Leg 1: the feature.
    spec = {"kind": "code", "prompt": A2_FEATURE_PROMPT,
            "fixture_dir": str(fx["public"])}
    task, attempt = coord.submit(spec)
    if control:
        replay = write_replay(base / "noop-replay-a2.json",
                              [finish("Done — power operator added.")])
        coord.start_worker(task["task_id"], attempt["attempt_id"],
                           mode="replay", replay_file=replay)
    else:
        coord.start_worker(task["task_id"], attempt["attempt_id"], mode="live")
    coord.wait_for_save(task["task_id"], attempt["attempt_id"], timeout=1500)
    result, _ = run_validator(coord, deploy, task["task_id"],
                              attempt["attempt_id"], "patch",
                              pristine=str(fx["pristine"]), held=str(fx["held"]))
    if control:
        ctx.check("control: held validation fails for the no-op agent",
                  result["valid"] is False,
                  f"held exit {result['held_exit_code']}")
        return ctx.verdict({"control": "noop_finish"})
    ctx.check("feature + regression held tests pass (50 cases)",
              result["valid"] is True, f"held exit {result['held_exit_code']}")

    # Leg 2: the research-only task.
    spec_r = {"kind": "research", "prompt": A2_RESEARCH_PROMPT,
              "sources_dir": str(sources)}
    task_r, attempt_r = coord.submit(spec_r)
    coord.start_worker(task_r["task_id"], attempt_r["attempt_id"], mode="live")
    coord.wait_for_save(task_r["task_id"], attempt_r["attempt_id"], timeout=1500)
    result_r, _ = run_validator(
        coord, deploy, task_r["task_id"], attempt_r["attempt_id"], "research",
        sources=str(sources),
        required_phrases=fixtures.REQUIRED_SPAN_PHRASES)
    ctx.check("research answer's citations resolve and cover the rule's "
              "material phrases", result_r["valid"] is True,
              json.dumps(result_r.get("required_phrases", {})))
    collected = coord.collect(task_r["task_id"])
    ctx.check("research result collects", collected["status"] == "RESULT_READY")
    return ctx.verdict({"feature_task": task["task_id"],
                        "research_task": task_r["task_id"]})


# ---------------------------------------------------------------------------
# A3 — overlap, binding, stale/wrong-attempt presentation, duplicate event
# ---------------------------------------------------------------------------

def _scripted_task(coord, base, name, marker):
    fx_dir = base / f"fx-{name}"
    fx = fixtures.build_a1_fixture(fx_dir)
    spec = {"kind": "code", "prompt": f"Write marker.txt containing {marker}.",
            "fixture_dir": str(fx["public"])}
    task, attempt = coord.submit(spec)
    replay = write_replay(base / f"replay-{name}.json", [
        {"tool": "write_file", "args": {"path": "marker.txt", "content": marker}},
        finish(f"marker {marker} written"),
    ])
    return task, attempt, replay


def scenario_a3(base: Path, control=False) -> dict:
    ctx = Ctx(base, "A3")
    deploy, coord, recorder = ctx.deploy("a3")
    task_a, attempt_a, replay_a = _scripted_task(coord, base, "a3a", "RESULT-A")
    task_b, attempt_b, replay_b = _scripted_task(coord, base, "a3b", "RESULT-B")
    # Overlapping: both workers run at the same time.
    coord.start_worker(task_a["task_id"], attempt_a["attempt_id"],
                       mode="replay", replay_file=replay_a)
    coord.start_worker(task_b["task_id"], attempt_b["attempt_id"],
                       mode="replay", replay_file=replay_b)
    coord.wait_for_save(task_a["task_id"], attempt_a["attempt_id"], timeout=120)
    coord.wait_for_save(task_b["task_id"], attempt_b["attempt_id"], timeout=120)

    res_a = coord.collect(task_a["task_id"])
    res_b = coord.collect(task_b["task_id"])
    ctx.check("task A collects RESULT_READY", res_a["status"] == "RESULT_READY")
    ctx.check("task B collects RESULT_READY", res_b["status"] == "RESULT_READY")
    marker_a = (coord.store.artifact_dir(task_a["task_id"], attempt_a["attempt_id"])
                / "files" / "marker.txt").read_text(encoding="utf-8")
    marker_b = (coord.store.artifact_dir(task_b["task_id"], attempt_b["attempt_id"])
                / "files" / "marker.txt").read_text(encoding="utf-8")
    ctx.check("results stay bound to their tasks",
              marker_a == "RESULT-A" and marker_b == "RESULT-B",
              f"A={marker_a!r} B={marker_b!r}")

    # A new attempt supersedes attempt A1; its result does not exist yet.
    attempt_a2 = coord.store.create_attempt(
        task_a["task_id"], supersedes_attempt_id=attempt_a["attempt_id"])
    stale = collector_adapter.collect(coord.store, task_a["task_id"],
                                      attempt_a["attempt_id"])
    ctx.check("stale (superseded) attempt result is ineligible",
              stale["status"] == "INELIGIBLE" and stale["reason"] == "ATTEMPT_SUPERSEDED",
              json.dumps(stale))
    if control:
        wrong = finished_means_ready.collect_any_finished(coord.store,
                                                          task_a["task_id"])
        ctx.check("control: finished-means-ready serves the stale result "
                  "the candidate refuses (check rejects it on behavior)",
                  wrong["status"] == "RESULT_READY"
                  and wrong["attempt_id"] == attempt_a["attempt_id"],
                  json.dumps(wrong)[:300])
        return ctx.verdict({"control": "finished_means_ready"})
    cross = collector_adapter.collect(coord.store, task_a["task_id"],
                                      attempt_b["attempt_id"])
    ctx.check("wrong-attempt presentation is rejected",
              cross["status"] in ("UNKNOWN", "INELIGIBLE"),
              json.dumps(cross))
    from ag03 import py02_collector
    identity = py02_collector.collect_attempt(
        str(coord.store.artifact_dir(task_b["task_id"], attempt_b["attempt_id"])),
        task_a["task_id"], attempt_a["attempt_id"])
    ctx.check("vendored table rejects cross-task identity",
              identity["status"] == "INVALID"
              and identity["reason"] == "IDENTITY_MISMATCH",
              json.dumps(identity))

    # Duplicate completion replay on task B: one logical result.
    first = coord.collect(task_b["task_id"])
    second = coord.process_completion_events(task_b["task_id"])
    deliveries = [p for p in (coord.store.root / "deliveries").glob("*.json")
                  if json.loads(p.read_text(encoding="utf-8"))["task_id"]
                  == task_b["task_id"]]
    ctx.check("duplicate completion yields exactly one logical result",
              len(deliveries) == 1 and first.get("delivery_id")
              and all(r.get("delivery_id") == first["delivery_id"] for r in second),
              f"{len(deliveries)} deliveries")

    # The current attempt A2 is collectable once its own work lands.
    replay_a2 = write_replay(base / "replay-a3a2.json", [
        {"tool": "write_file", "args": {"path": "marker.txt", "content": "RESULT-A2"}},
        finish("marker A2 written"),
    ])
    coord.start_worker(task_a["task_id"], attempt_a2["attempt_id"],
                       mode="replay", replay_file=replay_a2)
    coord.wait_for_save(task_a["task_id"], attempt_a2["attempt_id"], timeout=120)
    res_a2 = coord.collect(task_a["task_id"])
    marker_a2 = (coord.store.artifact_dir(task_a["task_id"], attempt_a2["attempt_id"])
                 / "files" / "marker.txt").read_text(encoding="utf-8")
    ctx.check("current attempt collects its own result",
              res_a2["status"] == "RESULT_READY" and marker_a2 == "RESULT-A2")
    return ctx.verdict({"task_a": task_a["task_id"], "task_b": task_b["task_id"]})
