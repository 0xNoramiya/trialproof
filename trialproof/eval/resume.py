"""Explicit recovery of a stopped prediction batch without editing its artifacts."""

import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

from trialproof.contracts import canonical
from trialproof.graph.node import docker, ready

from .integrity import check_trace
from .report import digest
from .run import schedule

BATCH = re.compile(r"tp-[0-9a-f]{32}")


def read(path):
    return json.loads(path.read_text())


def stopped(name, split="test"):
    if not BATCH.fullmatch(name):
        raise ValueError("invalid batch ID")
    original = Path("runs") / name
    manifest = read(original / "manifest.json")
    if (
        manifest.get("split") != split
        or manifest.get("purpose")
        not in ({"frozen-test"} if split == "test" else {"stratified", "dev-matrix", "full-dev"})
        or manifest.get("status") not in {"incomplete", "running"}
        or "batch" in manifest
        or not BATCH.fullmatch(manifest["index"])
        or not (original / "inference/plan.json").is_file()
        or any(original.parent.glob(name + "-*"))
    ):
        raise ValueError("resume requires a stopped, unscored prediction batch")
    for path in original.parent.glob("tp-*/manifest.json"):
        if read(path).get("resumed_from") == name:
            raise ValueError("resume the most recent descendant instead")
    return original, manifest


@contextmanager
def restart(index, split="test"):
    node = read(index / "manifest.json")
    if node["status"] != "ready" or node["split"] != split or not BATCH.fullmatch(index.name):
        raise ValueError("unavailable graph")
    container = json.loads(docker("inspect", "--format", "{{json .State}}", index.name))
    if (
        container["Status"] != "exited"
        or docker("inspect", "--format", "{{.Image}}", index.name) != node["image"]
    ):
        raise ValueError("original graph must be stopped and match the recorded image")
    token = Path(".hydradb") / index.name / "token"
    os.environ.update(
        SELFGRAPH_STORE="hydradb",
        SELFGRAPH_URI="bolt://127.0.0.1:17689",
        SELFGRAPH_AUTH=token.read_text(),
    )
    docker("start", index.name)
    try:
        ready(19092)
        yield
    finally:
        docker("stop", index.name)


def restore(original, old, scratch, current, questions, sections):
    for key in (
        "revision",
        "archive",
        "input_sha256",
        "model",
        "freeze_sha256",
        "index",
        "flat_sha256",
        "graph_build",
        "sdk",
        "node",
        "split",
        "purpose",
        "arms",
        "variants",
        "ids",
    ):
        if key == "freeze_sha256" and current["split"] == "dev":
            continue
        if old[key] != current[key]:
            raise ValueError("changed resume input " + key)
    src = original / "inference"
    plan = read(src / "plan.json")
    plan.pop("skip", None)
    if plan != {key: current[key] for key in ("ids", "arms", "variants")}:
        raise ValueError("changed schedule")
    # Only an unbroken prefix of the seeded sequence is reusable. A completed
    # invalid prediction is terminal too. Never select retries based on answers.
    jobs = {f"{v}-{a}": (v, a) for v in plan["variants"] for a in plan["arms"]}
    queue = list(schedule(plan["ids"], jobs))
    for variant in plan["variants"]:
        if not re.fullmatch("test|w[0-9]+k[0-9]+", variant):
            raise ValueError("unsafe recovery path")
        (scratch / variant / "traces").mkdir(parents=True)
    past = {job: [] for job in jobs}
    gap = False
    count = 0
    for uid, job in queue:
        variant, arm = jobs[job]
        path = src / variant / "traces" / f"{uid}-{arm}.json"
        if not path.exists():
            gap = True
            continue
        if gap:
            raise ValueError("non-contiguous prediction history")
        record = read(path)
        if record["uid"] != uid or record["arm"] != arm:
            raise ValueError("foreign terminal")
        check_trace(questions[uid], sections, record)
        raw = canonical(record)
        (scratch / variant / "traces" / path.name).write_text(raw)
        past[job].append(raw + "\n")
        count += 1
    if len(list(src.glob("*/traces/*.json"))) != count:
        raise ValueError("extra trace")
    for job, rows in past.items():
        variant, arm = jobs[job]
        log = src / variant / (arm + ".jsonl")
        prior = log.read_bytes() if log.exists() else b""
        complete = "".join(rows).encode()
        # A crash may have interrupted the append after the final trace.
        if not complete.startswith(prior) or len(prior) < len("".join(rows[:-1]).encode()):
            raise ValueError("terminal log differs from recorded traces")
        (scratch / variant / log.name).write_bytes(complete)
    current.update(
        resumed_from=original.name,
        previous_manifest_sha256=digest(original / "manifest.json"),
        reused_terminals=count,
        previous_embedding_seconds=read(src / "embedding.json")
        if (src / "embedding.json").exists()
        else {},
    )
    return count
