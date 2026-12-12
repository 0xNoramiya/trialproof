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


def check_retrieval(q, sections, record, setting, flat=None):
    """Verify the logged retrieval experiment independently of answer correctness."""
    sources = dict(zip(q.roles, scoped(q, sections)))
    arm = record["arm"]
    seen = {r["key"] for r in record["retrieved"]}
    omitted = {
        role: [i for i in range(len(s.rows)) if s.row(i) not in seen] for role, s in sources.items()
    }
    if record["omitted"] != omitted:
        raise ValueError("incorrect omission log")
    if arm == "F":
        if record["seeds"] or any(omitted.values()):
            raise ValueError("full section arm incomplete")
    elif record["tokens"] > setting["limit"] or len(record["seeds"]) > setting["k"]:
        raise ValueError("retrieval ceiling exceeded")
    if arm == "G" and set(record["paths"]) != set(q.roles):
        raise ValueError("missing traversal role")
    for seed in record["seeds"]:
        source = sources[seed["role"]]
        keys = {source.row(i) for i in seed["positions"]}
        if seed["binding"] is not None:
            if arm != "A" or seed["key"] != seed["binding"]:
                raise ValueError("unexpected binding seed")
        elif seed["key"] not in keys:
            raise ValueError("foreign dense seed")
    if flat is not None:
        for fid, fact in record["bindings"].items():
            expected = flat[fact["section"]][fid]
            if fact != {**expected, "role": fact["role"]}:
                raise ValueError("binding differs from SelfGraph extraction")
    if not 1 <= len(record["attempts"]) <= 2:
        raise ValueError("incorrect attempt count")


def audit_records(run, manifest, *, replay=False):
    public = Path("data") / manifest["archive"] / "public" / (manifest["split"] + ".sqlite")
    if sha256(public.read_bytes()).hexdigest() != manifest["input_sha256"]:
        raise ValueError("snapshot mismatch")
    questions, sections = load(public)
    if manifest["split"] == "test" and (
        len(questions) != 500 or sorted(questions) != sorted(manifest["ids"])
    ):
        raise ValueError("test scope mismatch")
    seed_log = {}
    flat = None
    if manifest.get("flat_sha256") and not replay:
        flatfile = run.parent / manifest["index"] / "flat.json"
        if sha256(flatfile.read_bytes()).hexdigest() != manifest["flat_sha256"]:
            raise ValueError("flat index changed")
        flat = json.loads(flatfile.read_text())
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
            check_retrieval(questions[uid], sections, record, manifest["setting"], flat)
            if arm in {"V", "G"}:
                keys = [(h["role"], h["key"], h["positions"]) for h in record["seeds"]]
                if keys != seed_log.setdefault(uid, keys):
                    raise ValueError("V/G seeds differ")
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
