"""Time real text ingestion and retain only the SDK-returned facts for arm A."""

from pathlib import Path
from time import monotonic

from trialproof.contracts import canonical

from .store import ingest


async def build(client, sections, target):
    root = Path(target)
    root.mkdir(parents=True, exist_ok=True)
    start = monotonic()
    bound = total = 0
    failures = []
    flat = {}
    with (root / "ingest.jsonl").open("x") as log:
        for n, section in enumerate(sections.values(), 1):
            tick = monotonic()
            errors = []
            for attempt in range(2):
                try:
                    inserted = await ingest(*client, section)
                    break
                except Exception as e:
                    errors.append(type(e).__name__)
                    if attempt:
                        failures.append(section.key)
                        print(
                            canonical({"section": section.key, "errors": errors}),
                            file=log,
                            flush=True,
                        )
                        raise
            flat[section.key] = inserted.pop("flat")
            used = {i for b in flat[section.key].values() for i in b["positions"]}
            total += len(section.rows)
            bound += len(used)
            record = dict(
                section=section.key,
                trial=section.trial,
                name=section.name,
                rows=len(section.rows),
                bound=len(used),
                facts=len(flat[section.key]),
                unparsed=sorted(set(range(len(section.rows))) - used),
                errors=errors,
                seconds=monotonic() - tick,
                **inserted,
            )
            print(canonical(record), file=log, flush=True)
            if n % 10 == 0 or n < 5:
                print(
                    "Ingested",
                    n,
                    "of",
                    len(sections),
                    "elapsed",
                    round(monotonic() - start, 2),
                    flush=True,
                )
    metrics = dict(
        seconds=monotonic() - start,
        rows=total,
        bound=bound,
        failures=failures,
        sections=len(sections),
        facts=sum(map(len, flat.values())),
        tokens=0,
        usd="0",
    )
    (root / "flat.json").write_text(canonical(flat))
    (root / "ingest.json").write_text(canonical(metrics))
    return flat, metrics
