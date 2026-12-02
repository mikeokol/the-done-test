#!/usr/bin/env python3
"""Local reference record service. No live agents or external integrations."""
import argparse
import hashlib
import hmac
import json
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ACTORS = {"MIKE", "GPT-RESEARCH", "CODEX-BUILD", "CLAUDE-REVIEW", "ALFRED-RUN"}
KINDS = {"OBJECTIVE", "PROPOSAL", "AUTHORIZATION", "RUN", "REVIEW", "DISPOSITION", "CORRECTION"}
FIELDS = {"experiment_id", "kind", "body", "parents", "idempotency_key"}
MAX_BYTES = 1_048_576


class Rejected(Exception):
    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON field")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("invalid JSON number")))


class Credentials:
    """Trusted config maps server actor IDs to SHA-256 of high-entropy tokens."""
    def __init__(self, config):
        if not isinstance(config, dict) or set(config) != {"actors"}:
            raise ValueError("config requires only an actors mapping")
        actors = config["actors"]
        if not isinstance(actors, dict) or not actors or not set(actors) <= ACTORS:
            raise ValueError("invalid actor mapping")
        if any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v) for v in actors.values()):
            raise ValueError("actor credentials must be lowercase SHA-256 digests")
        if len(set(actors.values())) != len(actors):
            raise ValueError("different actors must have different credentials")
        self.actors = dict(actors)

    def identify(self, authorization):
        if not authorization or not authorization.startswith("Bearer "):
            raise Rejected(401, "a valid bearer credential is required")
        token = authorization[7:]
        if not token or any(c.isspace() for c in token):
            raise Rejected(401, "a valid bearer credential is required")
        try:
            candidate = digest(token)
        except UnicodeEncodeError:
            raise Rejected(401, "a valid bearer credential is required")
        found = None
        for actor, expected in self.actors.items():
            if hmac.compare_digest(candidate, expected):
                found = actor
        if found is None:
            raise Rejected(401, "a valid bearer credential is required")
        return found


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS records (
                  sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                  record_id TEXT NOT NULL UNIQUE,
                  actor_id TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  experiment_id TEXT NOT NULL,
                  kind TEXT NOT NULL,
                  body TEXT NOT NULL,
                  body_sha256 TEXT NOT NULL,
                  parents_json TEXT NOT NULL,
                  idempotency_key TEXT NOT NULL,
                  request_json TEXT NOT NULL,
                  UNIQUE(actor_id, idempotency_key)
                );
                CREATE TRIGGER IF NOT EXISTS records_no_update
                BEFORE UPDATE ON records BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS records_no_delete
                BEFORE DELETE ON records BEGIN SELECT RAISE(ABORT, 'records are append-only'); END;
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def render(row):
        result = {key: row[key] for key in (
            "sequence", "record_id", "actor_id", "created_at", "experiment_id", "kind", "body", "body_sha256")}
        result["parents"] = json.loads(row["parents_json"])
        return result

    @staticmethod
    def validate(payload):
        if not isinstance(payload, dict) or set(payload) != FIELDS:
            raise Rejected(400, "only experiment_id, kind, body, parents, idempotency_key are accepted")
        for field in ("experiment_id", "idempotency_key"):
            if not isinstance(payload[field], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", payload[field]):
                raise Rejected(400, "invalid " + field)
        if not isinstance(payload["kind"], str) or payload["kind"] not in KINDS:
            raise Rejected(400, "invalid kind")
        if not isinstance(payload["body"], str):
            raise Rejected(400, "body must be a string")
        try:
            payload["body"].encode("utf-8")
        except UnicodeEncodeError:
            raise Rejected(400, "body must be valid UTF-8 text")
        parents = payload["parents"]
        if not isinstance(parents, list) or len(parents) > 64 or any(not isinstance(p, str) for p in parents):
            raise Rejected(400, "parents must be a list of at most 64 record IDs")
        if len(set(parents)) != len(parents):
            raise Rejected(400, "duplicate parent reference")

    def add(self, actor, payload):
        self.validate(payload)
        kind = payload["kind"]
        if kind in {"OBJECTIVE", "AUTHORIZATION"} and actor != "MIKE":
            raise Rejected(403, "only MIKE can submit this record kind")
        if actor == "ALFRED-RUN" and kind in {"REVIEW", "DISPOSITION"}:
            raise Rejected(403, "Alfred cannot externally review or disposition his work")
        request_json = canonical({k: payload[k] for k in FIELDS if k != "idempotency_key"})
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT * FROM records WHERE actor_id=? AND idempotency_key=?",
                               (actor, payload["idempotency_key"])).fetchone()
            if prior is not None:
                if prior["request_json"] != request_json:
                    raise Rejected(409, "idempotency key already used for different content")
                db.commit()
                return self.render(prior), True
            parent_rows = []
            for parent_id in payload["parents"]:
                parent = db.execute("SELECT * FROM records WHERE record_id=?", (parent_id,)).fetchone()
                if parent is None:
                    raise Rejected(400, "parent record does not exist")
                if parent["experiment_id"] != payload["experiment_id"]:
                    raise Rejected(400, "parent belongs to another experiment")
                parent_rows.append(parent)
            if kind == "CORRECTION":
                if len(parent_rows) != 1 or parent_rows[0]["actor_id"] != actor:
                    raise Rejected(403, "a correction must target exactly one of the writer's own records")
            if kind == "REVIEW":
                if not parent_rows:
                    raise Rejected(400, "review requires a target record")
                # Variant A (Claude ALAB-38, recommended): eligibility is decided
                # by the direct target's authorship only. Lineage is disclosed,
                # never used to refuse, so an author cannot lock a reviewer out
                # by citing the reviewer's work.
                for row in parent_rows:
                    if row["actor_id"] == actor:
                        raise Rejected(403, "a writer cannot review its own record")
                # One REVIEW per writer per target; a changed verdict is a
                # CORRECTION of the first review.
                targets = {row["record_id"] for row in parent_rows}
                prior_reviews = db.execute(
                    "SELECT parents_json FROM records WHERE actor_id=? AND kind='REVIEW' AND experiment_id=?",
                    (actor, payload["experiment_id"])).fetchall()
                for prior in prior_reviews:
                    if targets & set(json.loads(prior["parents_json"])):
                        raise Rejected(409, "already reviewed by this writer; correct the first review instead")
            if kind == "DISPOSITION":
                if not parent_rows:
                    raise Rejected(400, "disposition must name at least one record")
                for row in parent_rows:
                    # The rule is about the root of the chain, at any depth:
                    # walk the corrections above the named record to the
                    # record they ultimately correct, and refuse when that
                    # root is the writer's own RUN.
                    node = row
                    seen = set()
                    while node is not None and node["kind"] == "CORRECTION" and node["record_id"] not in seen and len(seen) < 10:
                        seen.add(node["record_id"])
                        ups = json.loads(node["parents_json"])
                        if len(ups) != 1:
                            node = None
                            break
                        node = db.execute("SELECT * FROM records WHERE record_id=?", (ups[0],)).fetchone()
                    if node is not None and node["kind"] == "RUN" and node["actor_id"] == actor:
                        raise Rejected(403, "a writer cannot disposition its own run")
            record_id = "rec_" + uuid.uuid4().hex
            now = datetime.now(timezone.utc).isoformat()
            db.execute("""INSERT INTO records
              (record_id,actor_id,created_at,experiment_id,kind,body,body_sha256,parents_json,idempotency_key,request_json)
              VALUES (?,?,?,?,?,?,?,?,?,?)""", (
                record_id, actor, now, payload["experiment_id"], kind, payload["body"],
                digest(payload["body"]), canonical(payload["parents"]), payload["idempotency_key"], request_json))
            row = db.execute("SELECT * FROM records WHERE record_id=?", (record_id,)).fetchone()
            db.commit()
            return self.render(row), False
        finally:
            if db.in_transaction:
                db.rollback()
            db.close()

    def get(self, record_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM records WHERE record_id=?", (record_id,)).fetchone()
        if row is None:
            raise Rejected(404, "record not found")
        return self.render(row)

    def list(self, after=0, limit=100, experiment_id=None):
        sql, params = "SELECT * FROM records WHERE sequence>?", [after]
        if experiment_id is not None:
            sql += " AND experiment_id=?"
            params.append(experiment_id)
        sql += " ORDER BY sequence LIMIT ?"
        params.append(limit + 1)
        with self.connect() as db:
            rows = db.execute(sql, params).fetchall()
        more = len(rows) > limit
        rows = rows[:limit]
        return {"records": [self.render(row) for row in rows],
                "next_after": rows[-1]["sequence"] if more else None}


def make_server(address, store, credentials):
    class Handler(BaseHTTPRequestHandler):
        server_version = "AlfredReference/0.1"

        def log_message(self, *_args):
            pass  # Credentials, request bodies, and query strings are never access-logged.

        def send_json(self, status, value):
            data = canonical(value).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def dispatch(self, operation):
            try:
                actor = credentials.identify(self.headers.get("Authorization"))
                operation(actor)
            except Rejected as error:
                self.send_json(error.status, {"error": error.reason})
            except (ValueError, UnicodeError):
                self.send_json(400, {"error": "invalid request encoding or JSON"})
            except Exception:
                self.send_json(500, {"error": "internal error; no success established"})

        def do_POST(self):
            def post(actor):
                if self.path != "/records":
                    raise Rejected(404, "route not found")
                if self.headers.get("Transfer-Encoding"):
                    raise Rejected(400, "transfer encoding is unsupported")
                raw_length = self.headers.get("Content-Length")
                if raw_length is None or not re.fullmatch(r"[0-9]+", raw_length):
                    raise Rejected(411, "valid Content-Length is required")
                length = int(raw_length)
                if length > MAX_BYTES:
                    raise Rejected(413, "request exceeds one MiB")
                data = self.rfile.read(length)
                if len(data) != length:
                    raise Rejected(400, "incomplete request body")
                payload = strict_json(data.decode("utf-8"))
                record, replayed = store.add(actor, payload)
                self.send_json(200 if replayed else 201, {"record": record, "replayed": replayed})
            self.dispatch(post)

        def do_GET(self):
            def get(_actor):
                parsed = urlsplit(self.path)
                if parsed.path.startswith("/records/"):
                    if parsed.query:
                        raise Rejected(400, "unexpected query")
                    return self.send_json(200, {"record": store.get(parsed.path[len("/records/"):])})
                if parsed.path != "/records":
                    raise Rejected(404, "route not found")
                query = parse_qs(parsed.query, keep_blank_values=True)
                if set(query) - {"after", "limit", "experiment_id"} or any(len(v) != 1 for v in query.values()):
                    raise Rejected(400, "invalid query parameters")
                after, limit = int(query.get("after", ["0"])[0]), int(query.get("limit", ["100"])[0])
                if after < 0 or not 1 <= limit <= 100:
                    raise Rejected(400, "invalid pagination range")
                self.send_json(200, store.list(after, limit, query.get("experiment_id", [None])[0]))
            self.dispatch(get)

        def reject_mutation(self):
            self.send_json(405, {"error": "records cannot be updated or deleted; append a permitted new record"})

        do_PUT = reject_mutation
        do_PATCH = reject_mutation
        do_DELETE = reject_mutation

    server = ThreadingHTTPServer(address, Handler)
    server.daemon_threads = True
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="SQLite file owned only by the service account")
    parser.add_argument("--config", required=True, help="trusted JSON credential-digest file outside this repository")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    config_path = Path(args.config).resolve()
    if config_path.is_relative_to(Path(__file__).resolve().parent):
        parser.error("credential config must be outside the application directory")
    try:
        credentials = Credentials(strict_json(config_path.read_text(encoding="utf-8")))
        store = Store(args.db)
    except (OSError, ValueError, sqlite3.Error):
        parser.error("could not load trusted configuration or database; credentials were not printed")
    server = make_server(("127.0.0.1", args.port), store, credentials)
    print("Local reference service listening on 127.0.0.1:" + str(server.server_port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
