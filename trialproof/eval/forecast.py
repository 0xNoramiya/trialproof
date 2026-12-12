"""CPU planning from completed development measurements, before launching test."""

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

WITA = timezone(timedelta(hours=8))
DEADLINE = datetime(2026, 12, 15, 11, 30, tzinfo=WITA)


def forecast(run, arms=("V", "G", "F", "A")):
    run = Path(run)
    m = json.loads((run / "manifest.json").read_text())
    if m["status"] != "complete" or m["split"] != "dev" or not set(arms) <= set(m["arms"]):
        raise ValueError("requires a complete dev measurement")
    n = len(m["ids"])
    records = [
        json.loads(line) for arm in arms for line in (run / f"{arm}.jsonl").read_text().splitlines()
    ]
    if len(records) != n * len(arms):
        raise ValueError("missing development rows")
    attempts = [a for t in records for a in t["attempts"] if a["sent"]]
    times = sum(t["latency"] for t in records)
    index = m["graph_build"]["seconds"] + sum(m["embedding_seconds"].values())
    projected_index = index * 249 / 100
    observed = times * 500 / n
    # Durations include actual retries. Add 25% for slower inputs, new retries and I/O.
    allowance = (observed + projected_index) * 0.25
    total = observed + projected_index + allowance
    start = DEADLINE - timedelta(seconds=total, hours=4)
    cost = (
        None
        if any(a["usd"] is None for a in attempts)
        else str(sum(Decimal(a["usd"]) for a in attempts) * 500 / n)
    )
    return dict(
        source=run.name,
        arms=arms,
        initial_calls=500 * len(arms),
        estimated_calls=len(attempts) * 500 / n,
        input_tokens=sum(a["usage"]["inputs"] for a in attempts) * 500 / n
        if all("usage" in a for a in attempts)
        else None,
        output_tokens=sum(a["usage"]["outputs"] for a in attempts) * 500 / n
        if all("usage" in a for a in attempts)
        else None,
        mean_seconds_per_question_arm=times / len(records),
        index_seconds=projected_index,
        estimated_seconds=total,
        extra_allowance_seconds=allowance,
        buffer_hours=4,
        latest_start_wita=start.isoformat(timespec="seconds"),
        usd=cost,
        concurrency=1,
        rate_limit="single local llama.cpp slot",
    )
