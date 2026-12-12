"""Sequential per-question inference. No imports from the preparation or scorer processes."""

import random
from collections import defaultdict
from time import monotonic

from trialproof.contracts import scoped
from trialproof.graph.traverse import walk
from trialproof.pack import pack
from trialproof.verify import parse, verify


def stratified(questions, size=32, seed=42):
    buckets = defaultdict(list)
    for uid, q in sorted(questions.items()):
        buckets[q.kind, q.section].append(uid)
    if not 0 < size <= len(questions):
        raise ValueError("invalid sample size")
    rng = random.Random(seed)
    selected = []
    for bucket in buckets.values():
        rng.shuffle(bucket)
    while len(selected) < size:
        for key in sorted(buckets):
            if buckets[key] and len(selected) < size:
                selected.append(buckets[key].pop())
    rng.shuffle(selected)
    return selected


def schedule(ids, arms, seed=42):
    rng = random.Random(seed)
    ids = sorted(ids)
    rng.shuffle(ids)
    for uid in ids:
        order = sorted(arms)
        rng.shuffle(order)
        for arm in order:
            yield uid, arm


async def predict(
    question,
    sections,
    arm,
    index,
    provider,
    budget,
    count,
    *,
    k,
    limit,
    graph=None,
    flat=None,
    depth=4,
    cap=256,
):
    started = monotonic()
    if arm not in ("V", "G", "F", "A"):
        raise ValueError("invalid arm")
    hits = [] if arm == "F" else index.rank(question, k)
    facts, paths = {}, {}
    for role, section in zip(question.roles, scoped(question, sections)):
        local = [hit for hit in hits if hit.role == role]
        if arm == "G":
            if graph is None:
                raise ValueError("live graph required")
            seeds = list(dict.fromkeys(i for h in local for i in h.positions))
            facts[role], paths[role] = await walk(
                graph,
                section,
                seeds,
                cap=cap,
                depth=depth,
                enumerate_groups=bool(parse(question.statement)["quantifiers"]),
            )
        elif arm == "A":
            facts[role] = {h.binding: flat[section.key][h.binding] for h in local if h.binding}
    evidence = pack(question, sections, hits, count, limit, facts, full=arm == "F")
    trace = verify(question, sections, evidence, provider, budget, started=started)
    if trace["result"] and any(p["truncated"] or p["rejected"] for p in paths.values()):
        trace["result"]["display"] = "Needs review"
        trace["result"]["issues"].append("incomplete graph path")
    trace.update(arm=arm, paths=paths, seeds=[h.__dict__ for h in hits])
    return trace
