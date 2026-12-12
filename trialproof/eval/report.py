"""A replay never overwrites the original. A partial run has no headline metrics."""

import argparse
import csv
import json
import re
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from trialproof.contracts import canonical
from trialproof.snapshot import load

from .analysis import analyze, tables
from .integrity import audit_records
from .official import evaluate
from .score import measure, paired


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def report(run, questions, gold, destination, replay=False):
    manifest = json.loads((run / "manifest.json").read_text())
    arms = manifest["arms"]
    if not {"V", "G"} <= set(arms) <= {"V", "G", "F", "A"} or len(set(arms)) != len(arms):
        raise ValueError("invalid arm list")
    if (
        sorted(questions) != sorted(manifest["ids"])
        or not questions
        or not questions.keys() <= gold.keys()
    ):
        raise ValueError("input mismatch")
    traces = {}
    for arm in arms:
        records = {}
        path = run / f"{arm}.jsonl"
        if path.exists():
            for line in path.read_text().splitlines():
                record = json.loads(line)
                uid = record["uid"]
                if uid not in questions or uid in records or record["arm"] != arm:
                    raise ValueError("duplicate, unknown or wrong-arm terminal")
                records[uid] = record
        traces[arm] = records
    missing = {a: sorted(questions.keys() - rows.keys()) for a, rows in traces.items()}
    destination.mkdir(parents=True, exist_ok=False)
    if any(missing.values()):
        (destination / "incomplete.json").write_text(canonical(missing))
        raise ValueError("incomplete, no report")
    data = {"arms": {}, "split": manifest["split"]}
    correct = {}
    for arm, records in traces.items():
        cost = manifest["build_usd"].get(arm)
        overall, correct[arm] = measure(questions, gold, records, cost)
        slices = {}
        for field in ("kind", "section"):
            for value in sorted({getattr(q, field) for q in questions.values()}):
                subset = {uid: q for uid, q in questions.items() if getattr(q, field) == value}
                slices[value] = measure(subset, gold, records)[0]
        data["arms"][arm] = {"all": overall, "slices": slices}
        if manifest.get("official"):
            data["arms"][arm]["official"] = evaluate(questions, gold, records)
    data["paired"], outcomes = paired(questions, correct["V"], correct["G"])
    if replay:
        prior = run / "report" / "metrics.json"
        if prior.exists() and json.loads(prior.read_text()) != data:
            raise ValueError("replay mismatch")
    with (destination / "paired.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["uid", "kind", "section", "outcome", *arms])
        for uid, q in sorted(questions.items()):
            writer.writerow(
                [uid, q.kind, q.section, outcomes[uid], *[int(correct[a][uid]) for a in arms]]
            )
    analyze(questions, gold, traces, outcomes, destination)
    (destination / "metrics.json").write_text(canonical(data))
    title = "Replay" if replay else "Scored predictions"
    lines = [
        f"# {title} · {manifest['split']} · custom metrics",
        "",
        "| Arm | Correct / N | Evidence micro-F1 | Retrieval recall | p95 s | Loaded USD/question |",
        "|---|---|---|---|---|---|",
    ]
    for arm in arms:
        m = data["arms"][arm]["all"]
        lines.append(
            f"| {arm} | {m['correct']} / {m['n']} | {m['evidence_micro_f1']} | "
            f"{m['retrieval_recall']} | {m['p95_seconds']} | {m['loaded_usd'] or 'unknown'} |"
        )
    p = data["paired"]
    lines += [
        "",
        f"G minus V = {p['delta_pp']:+.2f} percentage points. G alone won {p['G_only']}, "
        f"V alone won {p['V_only']}. Both correct {p['both_correct']}, both wrong {p['both_wrong']}.",
        f"Paired 95% interval {p['ci95_pp']} from {p['components']} trial components "
        "(10,000 draws, seed 42)." + (" Few clusters, unstable interval." if p["unstable"] else ""),
    ]
    lines.extend(tables(data, manifest))
    (destination / "report.md").write_text("\n".join(lines) + "\n")
    return data


def replay(name):
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,99}", name):
        raise ValueError("invalid run")
    root = Path("runs") / name
    manifest = json.loads((root / "manifest.json").read_text())
    split, archive = manifest["split"], manifest["archive"]
    if split not in ("dev", "test") or not re.fullmatch("[0-9a-f]{64}", archive):
        raise ValueError("invalid split or archive")
    base = Path("data") / archive
    source, key = base / "public" / (split + ".sqlite"), base / "scorer" / (split + ".json")
    if digest(source) != manifest["input_sha256"] or digest(key) != manifest["key_sha256"]:
        raise ValueError("input changed")
    audit_records(root, manifest, replay=True)
    questions, _ = load(source)
    ids = manifest["ids"]
    if split == "test" and (len(ids) != 500 or set(ids) != questions.keys()):
        raise ValueError("incomplete test manifest")
    dest = Path("runs") / ("replay-" + uuid4().hex)
    report(root, {i: questions[i] for i in ids}, json.loads(key.read_text()), dest, True)
    print(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    replay(parser.parse_args().name)
