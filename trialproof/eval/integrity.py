"""Verify benchmark provenance before scoring saved predictions, including replay."""

import json
import sqlite3
from hashlib import sha256
from pathlib import Path

from trialproof.citations import Answer, validate
from trialproof.contracts import canonical, scoped
from trialproof.pack import Pack
from trialproof.snapshot import load


def check_trace(q, sections, trace, *, replay=False):
    sources = dict(zip(q.roles, scoped(q, sections)))
    rows = {}
    for row in trace["retrieved"]:
        s = sources[row["role"]]
        i = row["index"]
        if (
            row["trial"] != s.trial
            or row["section"] != s.name
            or row["key"] != s.row(i)
            or row["quote"] != s.rows[i]
            or row["key"] in rows
        ):
            raise ValueError("retrieval does not resolve")
        rows[row["key"]] = row
    if trace["arm"] in {"V", "F"} and trace["bindings"]:
        raise ValueError("unexpected structured data")
    if trace["arm"] != "G" and trace["paths"]:
        raise ValueError("wrong arm traversal")
    for fid, fact in trace["bindings"].items():
        src = sources[fact["role"]]
        required = {src.row(i) for i in fact["positions"]}
        if fact["section"] != src.key or not required <= rows.keys():
            raise ValueError("unresolved fact")
        if trace["arm"] == "G":
            graph = trace["paths"][fact["role"]]
            paths = [p for p in graph["paths"] if p["binding"] == fid]
            if len(paths) != 1 or set(paths[0]["rows"]) != required:
                raise ValueError("incomplete path")
            links = [graph["edges"][e] for e in paths[0]["edges"]]
            if {b for a, r, b in links if a == fid and r == "EVIDENCED_BY"} != required:
                raise ValueError("incomplete source path")
            if not any(b == fid and r in ("REPORTS", "RECEIVES", "HAS_RULE") for a, r, b in links):
                raise ValueError("missing owner")
    result = trace["result"]
    if result:
        pack = Pack(
            rows, trace["bindings"], trace["omitted"], trace["missing_groups"], trace["tokens"]
        )
        # Replays re-score the stored, validated prediction. Running a newer
        # extractor on a historical proof could change the set of dependencies.
        if replay:
            parsed = Answer.model_validate(result["answer"])
            expected = {key: rows[key] for c in parsed.clauses for key in c.row_keys}
            if result["citations"] != expected or result["claim_id"] != q.uid:
                raise ValueError("invalid historical citations")
            return
        checked = validate(q, sections, pack, canonical(result["answer"]))
        if (
            result["citations"] != checked["citations"]
            or result["claim_id"] != q.uid
            or (result["display"] != "Needs review" and result["display"] != checked["display"])
        ):
            raise ValueError("invalid cited answer")


def audit_records(run, manifest, *, replay=False):
    public = Path("data") / manifest["archive"] / "public" / (manifest["split"] + ".sqlite")
    if sha256(public.read_bytes()).hexdigest() != manifest["input_sha256"]:
        raise ValueError("snapshot mismatch")
    questions, sections = load(public)
    if manifest["split"] == "test" and (
        len(questions) != 500 or sorted(questions) != sorted(manifest["ids"])
    ):
        raise ValueError("test scope mismatch")
    for arm in manifest["arms"]:
        if (
            "prediction_hashes" in manifest
            and sha256((run / f"{arm}.jsonl").read_bytes()).hexdigest()
            != manifest["prediction_hashes"][arm]
        ):
            raise ValueError("terminal checksum mismatch")
        seen = set()
        for line in (run / f"{arm}.jsonl").read_text().splitlines():
            record = json.loads(line)
            uid = record["uid"]
            if uid not in questions or uid in seen or record["arm"] != arm:
                raise ValueError("unexpected terminal")
            seen.add(uid)
            if json.loads((run / "traces" / f"{uid}-{arm}.json").read_text()) != record:
                raise ValueError("trace and terminal disagree")
            check_trace(questions[uid], sections, record, replay=replay)
        if sorted(seen) != sorted(manifest["ids"]):
            raise ValueError("missing terminal")


def register(run):
    """Append a pointer and content checksums, never replace a prior manifest."""
    manifest = json.loads((run / "manifest.json").read_text())
    if manifest["status"] != "complete":
        raise ValueError("only finished runs can be catalogued")
    with sqlite3.connect("runs/catalog.sqlite") as db:
        db.execute("""CREATE TABLE IF NOT EXISTS completed(
            id TEXT PRIMARY KEY, split TEXT, purpose TEXT, finished TEXT, manifest TEXT,
            predictions TEXT, metrics TEXT)""")
        db.execute(
            "INSERT INTO completed VALUES(?,?,?,?,?,?,?)",
            (
                run.name,
                manifest["split"],
                manifest["purpose"],
                manifest["finished"],
                canonical(manifest),
                canonical(
                    {
                        a: sha256((run / f"{a}.jsonl").read_bytes()).hexdigest()
                        for a in manifest["arms"]
                    }
                ),
                sha256((run / "report/metrics.json").read_bytes()).hexdigest(),
            ),
        )
