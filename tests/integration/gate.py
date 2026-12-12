"""Launch an isolated, persistent node. Never restart or delete a user's node."""

import asyncio
import json
import os
import secrets
import subprocess
import time
import traceback
import urllib.request
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from uuid import uuid4

from trialproof.contracts import Question, Section, canonical
from trialproof.graph.node import launch, ready, docker
from trialproof.graph.store import NODE, SDK, connect, ingest
from trialproof.graph.traverse import walk
from trialproof.vector import Index


def require(value, reason):
    if not value:
        raise RuntimeError(reason)


async def snapshot(graph, sections):
    entities = sorted([e.id async for e in graph.entities.iterate()])
    relations = sorted([e.id async for e in graph.relations.iterate()])
    paths = []
    for section, expected in zip(sections, [("2/17", "0/23"), ("1/12", "4/15")]):
        records, trace = await walk(graph, section, [2, 6])
        values = [f["fields"]["count"] + "/" + f["fields"]["denominator"] for f in records.values()]
        require(
            tuple(values) == expected and not trace["truncated"], "wrong or missing observation"
        )
        row = await graph.entities.get(section.row(2))
        require(json.loads(row.properties["payload"])["text"] == section.rows[2], "source mismatch")
        paths.append({"records": records, "trace": trace})
    return dict(entities=entities, relations=relations, paths=paths)


async def exercise(name, log):
    fixture = Path("tests/fixtures/gate.json").read_bytes()
    sections = [
        Section(
            sha256(fixture).hexdigest(),
            trial,
            "Adverse Events",
            sha256(canonical(rows).encode()).hexdigest(),
            tuple(rows),
        )
        for trial, rows in json.loads(fixture).items()
    ]

    def fixed_vectors(texts):
        # Test independence of V from edge deletion, never used for a benchmark.
        return [[1.0, t.lower().count("fatigue")] for t in texts]

    vector = Index({(s.trial, s.name): s for s in sections}, fixed_vectors, 1)
    query = Question("fixture", "Single", "Adverse Events", (sections[0].trial,), "Fatigue")
    previous = vector.rank(query, 4)
    async with connect(name) as (graph, extractor):
        for section in sections:
            log("insert", await ingest(graph, extractor, section))
        original = await snapshot(graph, sections)
        log("before_restart", original)
    docker("restart", name)
    ready()
    async with connect(name) as (graph, extractor):
        after = await snapshot(graph, sections)
        log("after_restart", after)
        require(original == after, "restart changed graph")
        for section in sections:
            log("reinsert", await ingest(graph, extractor, section))
        again = await snapshot(graph, sections)
        log("after_reinsert", again)
        require(original == again, "non-idempotent ingest")
        trace = original["paths"][0]["trace"]
        fid = trace["paths"][0]["binding"]
        edge_id = next(k for k, v in trace["edges"].items() if v[1:] == ["REPORTS", fid])
        await graph.relations.delete(edge_id)
        found, trace = await walk(graph, sections[0], [2, 6])
        log("ablation", trace)
        require(fid not in found and len(found) == 1, "ablation failed")
        require(previous and vector.rank(query, 4) == previous, "V changed during ablation")
        log("unchanged_vector_rows", [hit.key for hit in previous])


def main():
    name = "tp-" + uuid4().hex
    run = Path("runs") / name
    run.mkdir(parents=True)
    manifest = {
        "namespace": name,
        "purpose": "synthetic integration",
        "status": "incomplete",
        "started": datetime.now(timezone.utc).isoformat(),
        "sdk": SDK,
        "node": NODE,
    }

    def save():
        path = run / "manifest.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(canonical(manifest))
        temp.replace(path)

    save()

    def log(stage, detail):
        with (run / "events.jsonl").open("a") as out:
            print(canonical({"stage": stage, "detail": detail}), file=out)
        print(stage, run)

    started = False
    try:
        require(version("selfgraph") == SDK, "SDK pin mismatch")
        cid = launch(name)
        started = True
        log(
            "node",
            dict(
                container=cid,
                image=docker("inspect", "--format", "{{.Image}}", name),
                sdk=SDK,
                node=NODE,
            ),
        )
        ready()
        asyncio.run(exercise(name, log))
        log("passed", True)
        manifest.update(status="passed")
    except Exception as exc:
        frames = traceback.extract_tb(exc.__traceback__)
        log(
            "failed",
            {
                "class": type(exc).__name__,
                "frames": [[Path(f.filename).name, f.name, f.lineno] for f in frames],
            },
        )
        manifest.update(status="failed", error=type(exc).__name__)
        raise SystemExit(
            f"Integration incomplete ({type(exc).__name__}). Check dependencies and node."
        ) from None
    finally:
        manifest["finished"] = datetime.now(timezone.utc).isoformat()
        save()
        if started:
            docker("stop", name)


if __name__ == "__main__":
    main()
