"""Report paired failures and retrieval coverage without assigning unsupported causes."""

import csv
import json


def analyze(questions, gold, traces, outcomes, dest):
    with (dest / "errors.csv").open("x", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "uid",
                "section",
                "kind",
                "outcome",
                "arm",
                "valid",
                "predicted",
                "expected",
                "missing_evidence",
                "extra_citations",
                "missing_retrieval",
                "missing_roles",
                "graph_truncated",
                "rejected_path_count",
                "review",
            ]
        )
        for uid, q in sorted(questions.items()):
            target = gold[uid]
            expected = {(role, i) for role in q.roles for i in target[role + "_evidence_index"]}
            for arm, records in traces.items():
                trace = records[uid]
                result = trace.get("result")
                rows = list(result["citations"].values()) if result else []
                cited = {(r["role"], r["index"]) for r in rows}
                retrieved = {(r["role"], r["index"]) for r in trace.get("retrieved", [])}
                label = result["answer"]["label"] if result else ""
                if expected == cited and label == target["Label"]:
                    continue
                paths = trace.get("paths", {}).values()
                writer.writerow(
                    [
                        uid,
                        q.section,
                        q.kind,
                        outcomes[uid],
                        arm,
                        bool(result),
                        label,
                        target["Label"],
                        json.dumps(sorted(expected - cited)),
                        json.dumps(sorted(cited - expected)),
                        json.dumps(sorted(expected - retrieved)),
                        json.dumps(sorted(set(q.roles) - {r[0] for r in cited})),
                        any(p["truncated"] for p in paths),
                        sum(len(p["rejected"]) for p in paths),
                        not result or result.get("display") == "Needs review",
                    ]
                )


def tables(data, manifest):
    lines = [
        "",
        "## Per-arm measurements",
        "",
        "| Arm | Mean input | Mean output | p50 s | p95 s | Invalid | Timeouts | Online USD/q | Build USD |",
        "|---|---|---|---|---|---|---|---|---|",
    ]

    def fmt(value):
        if value is None:
            return "unknown"
        if isinstance(value, float):
            return f"{value:.4f}"
        return str(value)

    def row(*cells):
        return "| " + " | ".join(map(fmt, cells)) + " |"

    for arm, info in data["arms"].items():
        m = info["all"]
        lines.append(
            row(
                arm,
                *(
                    m[k]
                    for k in (
                        "mean_input_tokens",
                        "mean_output_tokens",
                        "p50_seconds",
                        "p95_seconds",
                        "failures",
                        "timeouts",
                        "mean_usd",
                        "build_usd",
                    )
                ),
            )
        )
    lines += [
        "",
        "## Evidence by scope",
        "",
        "| Arm | Scope | N | Accuracy | Micro-F1 | Exact | Correct and exact | Citation resolution | Retrieval recall |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for arm, info in data["arms"].items():
        for scope, m in [("All", info["all"]), *sorted(info["slices"].items())]:
            lines.append(
                row(
                    arm,
                    scope,
                    *(
                        m[k]
                        for k in (
                            "n",
                            "accuracy",
                            "evidence_micro_f1",
                            "exact",
                            "correct_and_exact",
                            "citation_resolution",
                            "retrieval_recall",
                        )
                    ),
                )
            )
    if manifest.get("official"):
        lines += [
            "",
            "## Organizer evaluation",
            "",
            "The official NLI script treats any response other than Entailment as negative. "
            "Custom accuracy counts every invalid terminal as wrong. Evidence uses unique cited rows.",
            "",
            "| Arm | Task | Precision | Recall | F1 |",
            "|---|---|---|---|---|",
        ]
        for arm, info in data["arms"].items():
            for task in ["nli", "evidence"]:
                scores = info["official"][task]
                lines.append(
                    row(
                        arm,
                        task,
                        *(scores.get(k) for k in ("precision_score", "recall_score", "F1")),
                    )
                )
    if "graph_build" in manifest:
        build = manifest["graph_build"]
        lines += [
            "",
            "## Indexing and limitations",
            "",
            f"SelfGraph processed {build['sections']} sections in {build['seconds']:.2f} s. "
            f"{build['bound']} of {build['rows']} rows have bindings. "
            f"It returned {build['facts']} facts. {len(build['failures'])} sections failed.",
            "",
            "Dense index build times include local CPU encoding. The vector index is shared by V and G.",
            "",
            "| Window and flat-fact flag | Seconds |",
            "|---|---|",
        ]
        for key, seconds in manifest.get("embedding_seconds", {}).items():
            lines.append(row(key, seconds))
        lines += [
            "",
            "All API rates are zero for these local runs. Hardware and energy are unpriced. "
            "There is no online API saving to offset indexing time. "
            "See errors.csv for missing citations, lost retrieval and graph truncation.",
            "",
        ]
        compare = data["arms"]
        for other in ["V", "F", "A"]:
            if other in compare:
                d = compare["G"]["all"]["correct"] - compare[other]["all"]["correct"]
                lines.append(
                    f"- G versus {other} yielded {d:+d} correct answers across the same questions."
                )
                if other == "A" and d == 0:
                    lines.append("  No net accuracy benefit from traversal was measured.")
        if "F" in compare and all(
            compare["F"]["all"]["correct"] > v["all"]["correct"]
            for k, v in compare.items()
            if k != "F"
        ):
            lines.insert(0, "\n**Full scope achieved the highest measured accuracy.**")
    return lines
