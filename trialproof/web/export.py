"""Export stored dev runs into JSON for the static review explorer.

Reads only run manifests, terminal logs, per-question traces, report files, the public
dev SQLite and the public dev answer key. Any run whose manifest is not on the dev split
is refused, and nothing under a test split or the test scorer key is ever opened.

    python -m trialproof.web.export --out site <run-id> [<run-id> ...]
"""

import argparse
import csv
import io
import json
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from trialproof.review import decision

RUNS = Path("runs")
DATA = Path("data")
RUN_ID = re.compile(r"tp-[0-9a-f]{32}(?:-[a-z0-9]+)?")
VARIANT = re.compile(r"w[0-9]+k[0-9]+|fixtures|smoke")
ARM_ORDER = ["V", "G", "F", "A"]
ARM_NAMES = {
    "V": "Dense retrieval (MiniLM windows)",
    "G": "Graph traversal (SelfGraph → HydraDB)",
    "F": "Full named section",
    "A": "Ablation (flat facts, no adjacency)",
}


class ExportError(Exception):
    pass


def read_json(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_log(path):
    if not path.exists():
        return {}
    out = {}
    lines = [line for line in path.read_text().splitlines() if line.strip()]
    for n, line in enumerate(lines):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            # A live batch may be mid-append; only its final line may be incomplete.
            if n == len(lines) - 1:
                print(f"skipping incomplete final line in {path}", file=sys.stderr)
                continue
            raise ExportError(f"corrupt terminal log {path}")
        if record["uid"] in out:
            raise ExportError(f"duplicate terminal for {record['uid']} in {path}")
        out[record["uid"]] = record
    return out


class Snapshot:
    """Public dev inputs. Opens only public/dev.sqlite and scorer/dev.json."""

    def __init__(self, archive):
        if not re.fullmatch(r"[0-9a-f]{64}", archive):
            raise ExportError("invalid archive hash")
        base = DATA / archive
        self.archive = archive
        self.db_path = base / "public" / "dev.sqlite"
        self.key_path = base / "scorer" / "dev.json"
        if not self.db_path.exists():
            raise ExportError(f"missing {self.db_path}; run make data")
        self.db = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        self.db_sha = digest(self.db_path)
        self.gold = read_json(self.key_path) if self.key_path.exists() else {}
        self.sections = {}

    def question(self, uid):
        row = self.db.execute("select input from questions where uid=?", (uid,)).fetchone()
        if not row:
            raise ExportError(f"{uid} is not a public dev question")
        return json.loads(row[0])

    def section(self, trial, name):
        key = (trial, name)
        if key not in self.sections:
            src = self.db.execute(
                "select source from sections where trial=? and section=?", (trial, name)
            ).fetchone()
            rows = self.db.execute(
                "select pos, id, quote from raw where trial=? and section=? order by pos",
                (trial, name),
            ).fetchall()
            self.sections[key] = {
                "trial": trial,
                "section": name,
                "source_sha256": src[0] if src else None,
                "rows": [
                    {"i": pos, "id": rid, "q": quote, "h": bool(quote.strip()) and not quote[:1].isspace()}
                    for pos, rid, quote in rows
                ],
            }
        return self.sections[key]


def short(node):
    kind, _, h = node.partition(":")
    return kind, h[:10]


def clip(text, n=48):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "\u2026"


def node_label(kind, fields, trial, section):
    """Readable label taken only from the stored binding's own fields; else the typed hash."""
    f = {k: ", ".join(map(str, v)) if isinstance(v, list) else ("" if v is None else str(v)) for k, v in (fields or {}).items()}
    if kind == "section":
        return f"{trial} {section}"
    if kind == "group":
        return clip(f.get("arm") or f.get("heading") or "")
    if kind == "observation":
        if f.get("estimate"):
            val = f["estimate"] + (" " + f["unit"] if f.get("unit") else "")
            if f.get("lower") and f.get("upper"):
                val += f" ({f['lower']} to {f['upper']})"
            return clip(val, 60)
        if f.get("count") and f.get("denominator"):
            return f"{f['count']}/{f['denominator']}" + (f" ({f['rate']}%)" if f.get("rate") else "")
        return ""
    if kind == "event":
        return clip(f.get("event", ""))
    if kind == "endpoint":
        return clip(f.get("endpoint", ""))
    if kind == "timepoint":
        return clip(f.get("time", ""))
    if kind == "regimen":
        return clip(f.get("heading", ""))
    if kind == "phase":
        return clip(" ".join(x for x in (f.get("phase", ""), f.get("route", "")) if x))
    if kind == "criterion":
        return clip(f.get("rule", ""), 60)
    return ""


def path_nodes(chain, binding, trial, section):
    seq = []
    for e in chain:
        if "missing_edge" in e:
            continue
        if not seq:
            seq.append({"kind": e["from"][0], "hash": e["from"][1]})
        seq.append({"kind": e["to"][0], "hash": e["to"][1], "rel": e["rel"]})
    fields = binding.get("fields", {})
    for n in seq:
        n["label"] = node_label(n["kind"], fields, trial, section)
    return seq


def export_arm(uid, arm, record, trace_ok, question, snap):
    roles = {"Primary": question["Primary_id"]}
    if question.get("Secondary_id"):
        roles["Secondary"] = question["Secondary_id"]
    section = question["Section_id"]
    rowmap = {}
    for role, trial in roles.items():
        for r in snap.section(trial, section)["rows"]:
            rowmap[r["id"]] = (role, r["i"])

    def locate(key):
        if key in rowmap:
            role, i = rowmap[key]
            return {"role": role, "i": i}
        return {"role": None, "i": None, "unresolved": key}

    result = record.get("result")
    out = {
        "arm": arm,
        "trace_matches_log": trace_ok,
        "latency_s": record.get("latency"),
        "evidence_tokens": record.get("tokens"),
        "attempts": [
            {
                "usage": a.get("usage"),
                "usd": a.get("usd"),
                "raw": (a.get("raw") or "")[:3000],
                "error": a.get("error"),
            }
            for a in record.get("attempts", [])
        ],
        "retrieved": [locate(r["key"]) for r in record.get("retrieved", [])],
        "seeds": [
            {"role": s.get("role"), "i": locate(s["key"]).get("i"), "score": s.get("score")}
            for s in record.get("seeds", [])
        ],
        "omitted": record.get("omitted"),
        "missing_groups": record.get("missing_groups"),
        "graph_errors": record.get("graph_errors"),
    }
    review = decision(record)
    out["review"] = review
    if not result:
        out.update(valid=False, label=None, display=None, coverage="none", clauses=[], cited=[])
    else:
        answer = result["answer"]
        clauses = []
        cited = {}
        for c in answer["clauses"]:
            calc = c.get("calculation")
            rows = [locate(k) for k in c["row_keys"]]
            for r in rows:
                if r["i"] is not None:
                    cited[(r["role"], r["i"])] = r
            clauses.append(
                {
                    "start": c["start"],
                    "end": c["end"],
                    "text": question["Statement"][c["start"] : c["end"]],
                    "status": c["status"],
                    "rows": rows,
                    "binding_ids": c.get("binding_ids", []),
                    "missing_fields": c.get("missing_fields", []),
                    "calculation": None
                    if not calc
                    else {
                        "operation": calc.get("operation"),
                        "result": calc.get("result"),
                        "unit": calc.get("unit"),
                        "inputs": [locate(k) for k in calc.get("inputs", [])],
                    },
                }
            )
        out.update(
            valid=result.get("claim_id") == uid,
            label=answer["label"],
            display=result["display"],
            coverage=answer["coverage"],
            explanation=answer["explanation"],
            review_required=answer.get("review_required"),
            issues=result.get("issues", []),
            missing_roles=result.get("missing_roles", []),
            clauses=clauses,
            cited=sorted(cited.values(), key=lambda r: (r["role"], r["i"])),
        )
    # Bindings are the stored facts the arm received; paths are the traversed edges (G only).
    out["bindings"] = [
        {
            "id": bid,
            "kind": short(bid)[0],
            "role": b.get("role"),
            "group": b.get("group"),
            "positions": b.get("positions", []),
            "fields": b.get("fields", {}),
        }
        for bid, b in (record.get("bindings") or {}).items()
    ]
    paths = {}
    for role, p in (record.get("paths") or {}).items():
        edges = p.get("edges", {})
        items = []
        for path in p.get("paths", []):
            chain, evidence = [], []
            for eid in path.get("edges", []):
                if eid not in edges:
                    chain.append({"missing_edge": eid})
                    continue
                s, rel, t = edges[eid]
                if rel in ("EVIDENCED_BY", "HAS_ROW"):
                    loc = locate(t) if t.startswith("row:") else {"node": t}
                    evidence.append({"rel": rel, "from": short(s), **loc})
                else:
                    chain.append({"from": short(s), "rel": rel, "to": short(t), "edge": eid})
            items.append(
                {
                    "binding": path.get("binding"),
                    "nodes": path_nodes(chain, (record.get("bindings") or {}).get(path.get("binding"), {}), roles.get(role), section),
                    "chain": chain,
                    "evidence": evidence,
                    "rows": [locate(k) for k in path.get("rows", [])],
                }
            )
        paths[role] = {
            "nodes": p.get("nodes"),
            "edge_count": len(edges),
            "truncated": p.get("truncated"),
            "rejected": p.get("rejected", []),
            "paths": items,
        }
    out["paths"] = paths
    return out


def export_predictions(run_id, manifest, folder, snap, expected_ids, arms):
    logs = {arm: read_log(folder / f"{arm}.jsonl") for arm in arms}
    uids = sorted({u for log in logs.values() for u in log})
    claims = []
    for uid in uids:
        if uid not in expected_ids:
            raise ExportError(f"{uid} not in manifest ids of {run_id}")
        q = snap.question(uid)
        sources = [snap.section(q["Primary_id"], q["Section_id"])]
        if q.get("Secondary_id"):
            sources.append(snap.section(q["Secondary_id"], q["Section_id"]))
        gold = snap.gold.get(uid)
        arms_out = {}
        for arm in arms:
            record = logs[arm].get(uid)
            if record is None:
                continue
            tpath = folder / "traces" / f"{uid}-{arm}.json"
            try:
                trace_ok = tpath.exists() and read_json(tpath) == record
            except json.JSONDecodeError:
                trace_ok = False
            a = export_arm(uid, arm, record, trace_ok, q, snap)
            if gold:
                a["correct"] = bool(a["valid"] and a["label"] == gold["Label"])
            arms_out[arm] = a
        labels = {a["label"] for a in arms_out.values() if a["valid"]}
        claims.append(
            {
                "uid": uid,
                "statement": q["Statement"],
                "type": q["Type"],
                "section": q["Section_id"],
                "primary": q["Primary_id"],
                "secondary": q.get("Secondary_id"),
                "gold": None
                if not gold
                else {
                    "label": gold["Label"],
                    "primary_rows": gold.get("Primary_evidence_index", []),
                    "secondary_rows": gold.get("Secondary_evidence_index", []),
                },
                "sources": [
                    {"role": role, "trial": s["trial"], "section": s["section"]}
                    for role, s in zip(("Primary", "Secondary"), sources)
                ],
                "arms": arms_out,
                "agreement": "agree" if len(labels) == 1 and len(arms_out) > 1 else ("single" if len(arms_out) <= 1 else "disagree"),
                "needs_review": any(a["review"]["verdict"] == "Needs review" for a in arms_out.values()),
            }
        )
    counts = {arm: len(logs[arm]) for arm in arms}
    return claims, counts


def identical_arms(claims, arms):
    """Arm pairs whose labels and cited rows match on every claim both answered."""
    pairs = []
    for i, a in enumerate(arms):
        for b in arms[i + 1 :]:
            both = [c for c in claims if a in c["arms"] and b in c["arms"]]
            if both and all(
                c["arms"][a]["label"] == c["arms"][b]["label"] and c["arms"][a]["cited"] == c["arms"][b]["cited"]
                for c in both
            ):
                pairs.append({"arms": [a, b], "claims": len(both)})
    return pairs


PRODUCT = {"Entailment": "Supported", "Contradiction": "Contradicted"}


def product_verdict(arm):
    """Reviewer-facing verdict from the graph arm's review decision. Never upgrades a flag."""
    if not arm or not arm["valid"]:
        return "Needs review"
    return PRODUCT.get(arm["review"]["verdict"], "Needs review")


def read_report(folder):
    rep = folder / "report"
    if not (rep / "metrics.json").exists():
        return None
    paired = list(csv.DictReader(io.StringIO((rep / "paired.csv").read_text()))) if (rep / "paired.csv").exists() else []
    replays = []
    metrics_bytes = (rep / "metrics.json").read_bytes()
    for r in sorted(RUNS.glob("replay-*/metrics.json")):
        if r.read_bytes() == metrics_bytes:
            replays.append(r.parent.name)
    return {
        "metrics": json.loads(metrics_bytes),
        "metrics_sha256": sha256(metrics_bytes).hexdigest(),
        "paired": paired,
        "report_md": (rep / "report.md").read_text() if (rep / "report.md").exists() else None,
        "identical_replays": replays,
    }


def meta(manifest):
    keep = (
        "archive", "arms", "batch", "children", "cpu", "finished", "graph_build", "hardware",
        "index", "input_sha256", "node", "official", "predicted", "previous_manifest_sha256",
        "purpose", "resumed_from", "reused_terminals", "revision", "runner_revision", "sdk",
        "setting", "split", "started", "status", "threads", "variants", "error",
    )
    out = {k: manifest[k] for k in keep if k in manifest}
    m = manifest.get("model", {})
    out["model"] = {k: m.get(k) for k in ("model", "server", "provider", "temperature", "max_output_tokens", "MAX_USD")}
    return out


def units(run_id):
    """Yield (unit_id, manifest, folder, variant, scored, parent) for one requested run."""
    if not RUN_ID.fullmatch(run_id):
        raise ExportError(f"invalid run id {run_id!r}")
    base = RUNS / run_id
    mpath = base / "manifest.json"
    if not mpath.exists():
        raise ExportError(f"{mpath} not found")
    manifest = read_json(mpath)
    if manifest.get("split") != "dev":
        raise ExportError(f"{run_id} is not a dev run (split={manifest.get('split')!r}); refusing")
    if "batch" in manifest:  # scored or scoreable child
        yield run_id, manifest, base, run_id[len(manifest["batch"]) + 1 :], (base / "report").exists(), manifest["batch"]
        return
    children = manifest.get("children") or {}
    if manifest.get("status") == "complete" and children:
        for variant, child in sorted(children.items()):
            for u in units(child):
                yield u
        return
    for variant in sorted(manifest.get("variants", {})):
        if not VARIANT.fullmatch(variant):
            raise ExportError("unsafe variant name")
        folder = base / "inference" / variant
        if folder.exists():
            yield f"{run_id}/{variant}", manifest, folder, variant, False, None


def export(run_ids, out, notes=None):
    notes = notes or {}
    out = Path(out)
    data = out / "data"
    if data.exists():
        shutil.rmtree(data)
    (data / "runs").mkdir(parents=True)
    (data / "checks").mkdir()
    index = []
    snaps = {}
    checks = {}
    order = 0
    for rid in run_ids:
        for unit_id, manifest, folder, variant, scored, parent in units(rid):
            arch = manifest["archive"]
            snap = snaps.setdefault(arch, Snapshot(arch))
            if manifest.get("input_sha256") and manifest["input_sha256"] != snap.db_sha:
                raise ExportError(f"{unit_id}: public dev SQLite digest differs from manifest")
            arms = [a for a in ARM_ORDER if a in manifest["arms"]]
            ids = set(manifest["ids"])
            claims, counts = export_predictions(unit_id, manifest, folder, snap, ids, arms)
            expected = len(ids) * len(arms)
            done = sum(counts.values())
            report = read_report(folder) if scored else None
            complete = done == expected and report is not None
            if complete:
                status = f"complete: {done} of {expected} predictions, scored"
            elif done == expected:
                status = f"predictions complete: {done} of {expected}, not scored"
            else:
                status = f"partial: {done} of {expected} predictions"
            setting = manifest.get("setting") or manifest.get("variants", {}).get(variant)
            slug = unit_id.replace("/", "--")
            entry = {
                "id": unit_id,
                "slug": slug,
                "requested_as": rid,
                "parent": parent or (rid if "/" in unit_id else None),
                "variant": variant,
                "setting": setting,
                "split": manifest["split"],
                "purpose": manifest.get("purpose"),
                "model": manifest.get("model", {}).get("model"),
                "status_text": status,
                "manifest_status": manifest.get("status"),
                "complete": complete,
                "scored": report is not None,
                "predictions": done,
                "expected": expected,
                "per_arm": counts,
                "claims_with_predictions": len(claims),
                "claims_planned": len(ids),
                "arms": arms,
                "resumed_from": manifest.get("resumed_from"),
                "reused_terminals": manifest.get("reused_terminals"),
                "started": manifest.get("started"),
                "finished": manifest.get("finished"),
                "revision": manifest.get("revision"),
                "runner_revision": manifest.get("runner_revision"),
                "identical_arms": identical_arms(claims, arms),
                "operator_notes": list(dict.fromkeys(n for key in (rid, parent, unit_id) for n in notes.get(key, []))),
            }
            snapshot = {
                "archive_sha256": arch,
                "dev_sqlite_sha256": snap.db_sha,
                "index": manifest.get("index"),
            }
            sources = {}
            for c in claims:
                for s in c["sources"]:
                    key = f"{s['trial']}|{s['section']}"
                    sources[key] = snap.section(s["trial"], s["section"])
            man = meta(manifest)
            summaries = []
            for c in claims:
                summaries.append(
                    {
                        "uid": c["uid"], "statement": c["statement"], "section": c["section"], "type": c["type"],
                        "primary": c["primary"], "secondary": c["secondary"], "gold": c["gold"]["label"] if c["gold"] else None,
                        "agreement": c["agreement"], "needs_review": c["needs_review"],
                        "arms": {a: {"label": x["label"], "correct": x.get("correct"), "review": x["review"]["verdict"],
                                     "coverage": x["coverage"], "cited": len(x["cited"]), "latency_s": x["latency_s"]}
                                 for a, x in c["arms"].items()},
                    }
                )
                # One recorded check per claim: the graph arm is the product engine, so a claim
                # without a G terminal is listed for evaluation only. Prefer scored runs, then
                # more arms, then the later run given on the command line.
                if "G" not in c["arms"]:
                    continue
                rank = (bool(report and complete), len(c["arms"]), order)
                if c["uid"] in checks and checks[c["uid"]][0] >= rank:
                    continue
                checks[c["uid"]] = (rank, {
                    **{k: c[k] for k in ("uid", "statement", "type", "section", "primary", "secondary", "gold", "sources", "agreement")},
                    "engine": "G",
                    "verdict": product_verdict(c["arms"]["G"]),
                    "arms": c["arms"],
                    "source_sections": {f"{s['trial']}|{s['section']}": sources[f"{s['trial']}|{s['section']}"] for s in c["sources"]},
                    "run": {k: entry[k] for k in ("id", "slug", "split", "purpose", "model", "status_text", "complete", "scored", "started", "finished", "revision", "runner_revision", "resumed_from", "operator_notes")},
                    "hardware": {k: man.get(k) for k in ("hardware", "cpu", "threads")},
                    "model": man["model"],
                    "snapshot": snapshot,
                    "arm_names": {a: ARM_NAMES[a] for a in arms},
                })
            order += 1
            doc = {
                "run": entry,
                "manifest": man,
                "snapshot": snapshot,
                "arm_names": {a: ARM_NAMES[a] for a in arms},
                "report": report,
                "claims": summaries,
            }
            (data / "runs" / f"{slug}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
            index.append(entry)
            print(f"{unit_id}: {status}; {len(claims)} claims", file=sys.stderr)
    catalogue = []
    for uid, (_, chk) in sorted(checks.items()):
        (data / "checks" / f"{uid}.json").write_text(json.dumps(chk, ensure_ascii=False, separators=(",", ":")))
        g = chk["arms"]["G"]
        catalogue.append(
            {
                "uid": uid, "statement": chk["statement"], "type": chk["type"], "section": chk["section"],
                "primary": chk["primary"], "secondary": chk["secondary"], "verdict": chk["verdict"],
                "run": chk["run"]["id"], "cited": len(g["cited"]),
            }
        )
    (data / "index.json").write_text(
        json.dumps(
            {
                "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "note": "Replayed from stored run artifacts. Dev split only. No test result.",
                "runs": index,
                "checks": catalogue,
            },
            ensure_ascii=False,
            indent=1,
        )
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default="site")
    p.add_argument("runs", nargs="+")
    p.add_argument(
        "--note",
        action="append",
        default=[],
        metavar="RUN_ID=TEXT",
        help="operator note shown with a run, labelled as not recorded in the manifest",
    )
    args = p.parse_args(argv)
    notes = {}
    for item in args.note:
        rid, sep, text = item.partition("=")
        if not sep or not text.strip():
            sys.exit("--note must be RUN_ID=TEXT")
        notes.setdefault(rid, []).append(text.strip())
    try:
        export(args.runs, args.out, notes)
    except ExportError as exc:
        sys.exit(f"export failed: {exc}")


if __name__ == "__main__":
    main()
