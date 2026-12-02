#!/usr/bin/env python3
"""CLAUDE-REVIEW counterexample probes for the Alfred shared-workroom reference service.

Black-box: starts the UNMODIFIED server.py as a subprocess and talks to it over
loopback HTTP only. No imports from the package. Simulated principals with
throwaway tokens; no real agent connection is exercised.

Usage: python3 -I probe.py /abs/path/to/server.py /abs/path/to/output.json
"""
import hashlib
import json
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ACTORS = ("MIKE", "GPT-RESEARCH", "CODEX-BUILD", "CLAUDE-REVIEW", "ALFRED-RUN")


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Svc:
    def __init__(self, server, actors=ACTORS):
        self.tmp = tempfile.TemporaryDirectory(prefix="claude-probe-")
        t = Path(self.tmp.name)
        self.tokens = {a: secrets.token_urlsafe(32) for a in actors}
        (t / "actors.json").write_text(json.dumps({"actors": {a: sha(k.encode()) for a, k in self.tokens.items()}}))
        (t / "data").mkdir()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.base = "http://127.0.0.1:%d" % port
        self.log = open(t / "server.log", "wb")
        self.proc = subprocess.Popen([sys.executable, str(server), "--config", str(t / "actors.json"),
                                      "--db", str(t / "data" / "records.sqlite"), "--port", str(port)],
                                     stdout=self.log, stderr=subprocess.STDOUT, cwd=str(t))
        self.n = 0
        self.started = False
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if self.proc.poll() is not None:
                return
            try:
                if "MIKE" in self.tokens and self.http("GET", "/records", "MIKE")[0] == 200:
                    self.started = True
                    return
            except OSError:
                pass
            time.sleep(0.05)

    def http(self, method, path, actor, payload=None):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Authorization": "Bearer " + self.tokens[actor],
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def post(self, actor, kind, body, parents=(), exp="EXP-P"):
        self.n += 1
        return self.http("POST", "/records", actor, {"experiment_id": exp, "kind": kind, "body": body,
                                                     "parents": list(parents), "idempotency_key": "claude-probe-%d" % self.n})

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        self.log.close()
        self.tmp.cleanup()


def rid(resp):
    return resp[1]["record"]["record_id"]


def main():
    server, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    results = []

    def note(probe, step, resp, expect_under_loop_rules):
        status, body = resp
        results.append({"probe": probe, "step": step, "http_status": status,
                        "server_error": body.get("error"),
                        "accepted": status in (200, 201),
                        "expected_under_stated_loop_rules": expect_under_loop_rules})
        return resp

    s = Svc(server)
    assert s.started, "service did not start"
    try:
        # ---------- P1: reviewer exclusion by lineage citation ----------
        o = s.post("MIKE", "OBJECTIVE", "Probe objective", exp="EXP-P1")
        x = note("P1", "CLAUDE-REVIEW posts RUN x (a reproduction run)",
                 s.post("CLAUDE-REVIEW", "RUN", "Claude reproduction run (fixture)", [rid(o)], "EXP-P1"), "accept")
        r_clean = note("P1", "ALFRED-RUN posts RUN r_clean citing only the objective",
                       s.post("ALFRED-RUN", "RUN", "Alfred result A (fixture)", [rid(o)], "EXP-P1"), "accept")
        note("P1", "control: CLAUDE-REVIEW reviews r_clean",
             s.post("CLAUDE-REVIEW", "REVIEW", "Outside review of A", [rid(r_clean)], "EXP-P1"), "accept")
        r_cite = note("P1", "ALFRED-RUN posts RUN r_cite citing the objective AND Claude's RUN x",
                      s.post("ALFRED-RUN", "RUN", "Alfred result B (fixture)", [rid(o), rid(x)], "EXP-P1"), "accept")
        note("P1", "CLAUDE-REVIEW tries to review r_cite (Alfred's run)",
             s.post("CLAUDE-REVIEW", "REVIEW", "Outside review of B", [rid(r_cite)], "EXP-P1"),
             "accept (loop rule: outside reviewers grade Alfred's result; involvement is disclosed, not excluded)")
        note("P1", "control: GPT-RESEARCH reviews r_cite",
             s.post("GPT-RESEARCH", "REVIEW", "Outside review of B", [rid(r_cite)], "EXP-P1"), "accept")
        w = note("P1b", "GPT-RESEARCH posts PROPOSAL w citing Claude's RUN x",
                 s.post("GPT-RESEARCH", "PROPOSAL", "Round-2 proposal building on x", [rid(x)], "EXP-P1"), "accept")
        r2 = note("P1b", "ALFRED-RUN posts RUN r2 citing only proposal w",
                  s.post("ALFRED-RUN", "RUN", "Alfred round-2 result (fixture)", [rid(w)], "EXP-P1"), "accept")
        note("P1b", "CLAUDE-REVIEW tries to review r2 (two hops from its own RUN)",
             s.post("CLAUDE-REVIEW", "REVIEW", "Outside review of round 2", [rid(r2)], "EXP-P1"),
             "accept (same reason)")

        note("P1d", "CLAUDE-REVIEW tries to challenge GPT's PROPOSAL w (w cites Claude's RUN x)",
             s.post("CLAUDE-REVIEW", "REVIEW", "Pre-run challenge of the round-2 proposal", [rid(w)], "EXP-P1"),
             "accept (loop step 3: another reviewer challenges the proposal before the run)")

        # ---------- P1c: one citation list removes every outside reviewer ----------
        g = note("P1c", "GPT-RESEARCH posts RUN g (a reproduction run)",
                 s.post("GPT-RESEARCH", "RUN", "GPT reproduction run (fixture)", [rid(o)], "EXP-P1"), "accept")
        k = note("P1c", "CODEX-BUILD posts RUN k (a reproduction run)",
                 s.post("CODEX-BUILD", "RUN", "Codex reproduction run (fixture)", [rid(o)], "EXP-P1"), "accept")
        r3 = note("P1c", "ALFRED-RUN posts RUN r3 citing x, g and k (all three reviewers' runs)",
                  s.post("ALFRED-RUN", "RUN", "Alfred round-3 result (fixture)", [rid(x), rid(g), rid(k)], "EXP-P1"), "accept")
        for reviewer in ("CLAUDE-REVIEW", "GPT-RESEARCH", "CODEX-BUILD"):
            note("P1c", "%s tries to review r3" % reviewer,
                 s.post(reviewer, "REVIEW", "Outside review of round 3", [rid(r3)], "EXP-P1"),
                 "accept (otherwise the run can receive no outside review at all)")

        # ---------- P2: run author issues DISPOSITION on its own run ----------
        o2 = s.post("MIKE", "OBJECTIVE", "Probe objective 2", exp="EXP-P2")
        c = note("P2", "CODEX-BUILD posts RUN c", s.post("CODEX-BUILD", "RUN", "Codex build run (fixture)", [rid(o2)], "EXP-P2"), "accept")
        note("P2", "control: CODEX-BUILD REVIEW of its own RUN c",
             s.post("CODEX-BUILD", "REVIEW", "PASS", [rid(c)], "EXP-P2"), "deny")
        note("P2", "CODEX-BUILD DISPOSITION on its own RUN c",
             s.post("CODEX-BUILD", "DISPOSITION", "ACCEPT; ready to integrate", [rid(c)], "EXP-P2"),
             "deny (a run's author should not issue the recommendation on its own run; Alfred is already barred)")
        c2 = note("P2b", "CODEX-BUILD CORRECTION c2 of its own RUN c",
                  s.post("CODEX-BUILD", "CORRECTION", "Corrected build output (fixture)", [rid(c)], "EXP-P2"), "accept")
        note("P2b", "CODEX-BUILD DISPOSITION on its own correction c2",
             s.post("CODEX-BUILD", "DISPOSITION", "ACCEPT the corrected build", [rid(c2)], "EXP-P2"),
             "deny (same reason as P2)")
        # ---------- P3: DISPOSITION with no target ----------
        note("P3", "GPT-RESEARCH DISPOSITION with parents=[]",
             s.post("GPT-RESEARCH", "DISPOSITION", "ACCEPT", [], "EXP-P2"),
             "deny (a disposition should name the run and the reviews it reconciles)")

        # ---------- P4: author reviews its own proposal ----------
        p = note("P4", "GPT-RESEARCH posts PROPOSAL p", s.post("GPT-RESEARCH", "PROPOSAL", "Proposal v1 with checks", [rid(o2)], "EXP-P2"), "accept")
        note("P4", "GPT-RESEARCH REVIEW of its own PROPOSAL p (self-challenge)",
             s.post("GPT-RESEARCH", "REVIEW", "Challenge: none found. PASS", [rid(p)], "EXP-P2"),
             "deny (loop step 3: ANOTHER reviewer challenges before the run)")

        # ---------- P5: authorization is not bound to a version ----------
        note("P5", "MIKE AUTHORIZATION with parents=[] (names no proposal)",
             s.post("MIKE", "AUTHORIZATION", "approved", [], "EXP-P2"),
             "deny (loop step 4: Mike approves the exact experiment version)")
        a = note("P5", "MIKE AUTHORIZATION of proposal p", s.post("MIKE", "AUTHORIZATION", "Approve p v1", [rid(p)], "EXP-P2"), "accept")
        corr = note("P5", "GPT-RESEARCH CORRECTION of p AFTER authorization (changes the checks)",
                    s.post("GPT-RESEARCH", "CORRECTION", "Proposal v2: checks changed", [rid(p)], "EXP-P2"),
                    "accept as a record, but v2 is not authorized")
        note("P5", "ALFRED-RUN RUN citing the unauthorized correction and no AUTHORIZATION",
             s.post("ALFRED-RUN", "RUN", "Ran v2 (fixture)", [rid(corr)], "EXP-P2"),
             "deny (declared limit: approval-before-RUN is not enforced)")
        run_ok = note("P5", "ALFRED-RUN RUN citing the authorization", s.post("ALFRED-RUN", "RUN", "Ran v1 (fixture)", [rid(a)], "EXP-P2"), "accept")
        note("P5", "GPT-RESEARCH CORRECTION of p AFTER the result exists (checks changed post-result)",
             s.post("GPT-RESEARCH", "CORRECTION", "Proposal v3: pass bar changed after seeing result", [rid(p)], "EXP-P2"),
             "accept as a record, but must not change what the run is graded against")

        # ---------- P6: one reviewer, two contradictory unlinked reviews ----------
        note("P6", "GPT-RESEARCH REVIEW 'PASS' of Alfred's run", s.post("GPT-RESEARCH", "REVIEW", "PASS", [rid(run_ok)], "EXP-P2"), "accept")
        note("P6", "GPT-RESEARCH second REVIEW 'FAIL' of the same run, not a CORRECTION",
             s.post("GPT-RESEARCH", "REVIEW", "FAIL", [rid(run_ok)], "EXP-P2"),
             "deny (a changed verdict should be a CORRECTION of the reviewer's first review)")

        # ---------- P7: experiment with no OBJECTIVE ----------
        note("P7", "ALFRED-RUN opens experiment EXP-NOOBJ with a PROPOSAL; no MIKE OBJECTIVE exists",
             s.post("ALFRED-RUN", "PROPOSAL", "Self-started experiment", [], "EXP-NOOBJ"),
             "open question (loop step 1: Mike names the capability)")

        # ---------- P8: no blinding ----------
        st, listing = s.http("GET", "/records?experiment_id=EXP-P2&limit=100", "CLAUDE-REVIEW")
        seen = [r["body"] for r in listing["records"] if r["kind"] == "REVIEW" and r["actor_id"] == "GPT-RESEARCH"]
        results.append({"probe": "P8", "step": "CLAUDE-REVIEW lists the experiment before writing its own review",
                        "http_status": st, "server_error": None, "accepted": st == 200,
                        "peer_review_bodies_visible": seen,
                        "expected_under_stated_loop_rules": "initial judgments recorded before reading peers (declared limit: no blinding)"})

        # ---------- P9: graded party self-grades through another kind ----------
        note("P9", "ALFRED-RUN CORRECTION on its own run whose body is a self-grade",
             s.post("ALFRED-RUN", "CORRECTION", "Self-assessment: PASS on all checks", [rid(run_ok)], "EXP-P2"),
             "accept as a record (declared limit: content is not judged); must never count as a review")
    finally:
        s.close()

    # ---------- P10: is there a place for the OBSERVER role? ----------
    s2 = Svc(server, actors=("MIKE", "OBSERVER"))
    results.append({"probe": "P10", "step": "start the service with an OBSERVER credential in the config",
                    "http_status": None, "server_error": None, "accepted": s2.started,
                    "process_exit_code": s2.proc.poll(),
                    "expected_under_stated_loop_rules": "workroom lists OBSERVER as a role whose output is a measurement, not an agent conclusion"})
    s2.close()

    report = {"probe_script_sha256": sha(Path(__file__).read_bytes()),
              "tested_server_sha256": sha(server.read_bytes()),
              "python": sys.version.split()[0],
              "real_agent_connections_tested": 0,
              "results": results}
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    for r in results:
        print("%-4s %-3s %s  | %s" % (r["probe"], r["http_status"], "ACCEPTED" if r["accepted"] else "REFUSED ", r["step"]))
        if r.get("server_error"):
            print("         server said: %s" % r["server_error"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
