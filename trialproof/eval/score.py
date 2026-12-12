"""Scorer-only custom metrics. Invalid predictions have no label or citations."""

from decimal import Decimal

import numpy as np


def ratio(a, b):
    return a / b if b else None


def exact_total(costs):
    return None if None in costs else sum(map(Decimal, costs), Decimal(0))


def measure(questions, gold, records, build_usd=None):
    tp = fp = fn = retrieved = exact = joint = failures = timeouts = 0
    resolved = submitted = 0
    correct, durations, costs, inputs, outputs = {}, [], [], [], []
    for uid, question in questions.items():
        trace = records.get(uid, {})
        result = trace.get("result")
        target = gold[uid]
        truth = {(role, i) for role in question.roles for i in target[role + "_evidence_index"]}
        correct[uid] = bool(
            result and result["claim_id"] == uid and result["answer"]["label"] == target["Label"]
        )
        failures += int(not result)
        cited = set()
        if result:
            if result["claim_id"] != uid:
                raise ValueError("mismatched trace")
            keys = {key for clause in result["answer"]["clauses"] for key in clause["row_keys"]}
            submitted += len(keys)
            for key in keys:
                row = result["citations"].get(key)
                if (
                    row
                    and row["key"] == key
                    and question.roles.get(row["role"]) == row["trial"]
                    and row["section"] == question.section
                ):
                    resolved += 1
                    cited.add((row["role"], row["index"]))
        tp += len(cited & truth)
        fp += len(cited - truth)
        fn += len(truth - cited)
        retrieved += len(
            {(row["role"], row["index"]) for row in trace.get("retrieved", [])} & truth
        )
        exact += int(bool(result) and truth == cited)
        joint += int(correct[uid] and truth == cited)
        if "latency" in trace:
            durations.append(trace["latency"])
        attempts = trace.get("attempts", [])
        costs.append(exact_total([a["usd"] for a in attempts]) if attempts else None)
        timeouts += sum(a.get("error") == "TimeoutError" for a in attempts)
        usage = [a.get("usage", {}) for a in attempts if a["sent"]]
        for field, totals in (("inputs", inputs), ("outputs", outputs)):
            totals.append(
                sum(u[field] for u in usage)
                if attempts and all(field in u for u in usage)
                else None
            )

    n, online = len(questions), exact_total(costs)
    metrics = dict(
        n=n,
        correct=sum(correct.values()),
        accuracy=ratio(sum(correct.values()), n),
        tp=tp,
        fp=fp,
        fn=fn,
        evidence_micro_f1=ratio(2 * tp, 2 * tp + fp + fn),
        exact=ratio(exact, n),
        correct_and_exact=ratio(joint, n),
        citation_resolution=ratio(resolved, submitted),
        retrieval_recall=ratio(retrieved, tp + fn),
        failures=failures,
        timeouts=timeouts,
        p50_seconds=float(np.percentile(durations, 50)) if durations else None,
        p95_seconds=float(np.percentile(durations, 95)) if durations else None,
        mean_input_tokens=None if None in inputs else ratio(sum(inputs), n),
        mean_output_tokens=None if None in outputs else ratio(sum(outputs), n),
        online_usd=None if online is None else str(online),
        mean_usd=None if online is None or not n else str(online / n),
        build_usd=build_usd,
        loaded_usd=None
        if None in (online, build_usd) or not n
        else str((online + Decimal(build_usd)) / n),
    )
    return metrics, correct


def components(questions):
    parent = {uid: uid for uid in questions}

    def root(uid):
        while parent[uid] != uid:
            parent[uid] = parent[parent[uid]]
            uid = parent[uid]
        return uid

    owner = {}
    for uid, q in sorted(questions.items()):
        for trial in q.trials:
            parent[root(uid)] = root(owner.setdefault(trial, uid))
    grouped = {}
    for uid in sorted(questions):
        grouped.setdefault(root(uid), []).append(uid)
    return list(grouped.values())


def paired(questions, v, g):
    if not questions or set(questions) != v.keys() or v.keys() != g.keys():
        raise ValueError("different or empty paired inputs")
    outcomes = {
        uid: ("both_correct" if v[uid] else "both_wrong")
        if g[uid] == v[uid]
        else ("G_only" if g[uid] else "V_only")
        for uid in questions
    }
    counts = {
        name: list(outcomes.values()).count(name)
        for name in ("G_only", "V_only", "both_correct", "both_wrong")
    }
    groups = components(questions)
    sizes = np.array([len(c) for c in groups])
    deltas = np.array([sum(int(g[i]) - int(v[i]) for i in c) for c in groups])
    rng = np.random.default_rng(42)
    samples = []
    for _ in range(100):
        pick = rng.integers(0, len(groups), size=(100, len(groups)))
        samples.extend(100 * deltas[pick].sum(axis=1) / sizes[pick].sum(axis=1))
    return dict(
        **counts,
        n=len(questions),
        delta_pp=100 * int(deltas.sum()) / len(questions),
        components=len(groups),
        unstable=len(groups) < 20,
        ci95_pp=np.percentile(samples, [2.5, 97.5]).tolist(),
    ), outcomes
