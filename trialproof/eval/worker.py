"""Isolated inference. No keys, scored artifacts, or archive are mounted."""

import asyncio
import json
import sys
from pathlib import Path
from time import monotonic

from trialproof.contracts import canonical
from trialproof.graph.build import build
from trialproof.graph.store import connect
from trialproof.local import Llama, budget
from trialproof.snapshot import load
from trialproof.vector import Index, local_encoder

from .run import predict, schedule


def write(path, value):
    with path.open("x") as out:
        out.write(canonical(value))


async def predictions(graph, q, sections, root, plan):
    if "fixtures" in plan["variants"]:
        trials = {t for uid in plan["ids"] for t in q[uid].trials}
        sections = {k: v for k, v in sections.items() if k[0] in trials}
    encoder = local_encoder(json.loads(Path("configs/dev.json").read_text()))
    model = Llama()
    funds = budget()
    flat = json.loads(Path("index/flat.json").read_text()) if "A" in plan["arms"] else None
    indexes = {}
    times = {}
    for name, spec in plan["variants"].items():
        for arm in plan["arms"]:
            if arm == "F":
                continue
            key = (spec["width"], arm == "A")
            if key not in indexes:
                start = monotonic()
                indexes[key] = Index(sections, encoder, key[0], flat if key[1] else None)
                times[str(key)] = monotonic() - start
    write(root / "embedding.json", times)
    jobs = {f"{name}-{arm}": (name, arm) for name in plan["variants"] for arm in plan["arms"]}
    queue = list(schedule(plan["ids"], jobs))
    for n, (uid, job) in enumerate(queue, 1):
        name, arm = jobs[job]
        target = root / name
        target.mkdir(exist_ok=True)
        traces = target / "traces"
        traces.mkdir(exist_ok=True)
        spec = plan["variants"][name]
        result = await predict(
            q[uid],
            sections,
            arm,
            indexes.get((spec["width"], arm == "A")),
            model,
            funds,
            model.count,
            k=spec["k"],
            limit=spec["limit"],
            graph=graph,
            flat=flat,
            depth=spec["depth"],
            cap=spec["cap"],
        )
        write(traces / (uid + "-" + arm + ".json"), result)
        with (target / (arm + ".jsonl")).open("a") as out:
            print(canonical(result), file=out)
        print(
            f"{n}/{len(queue)} {job} {result['latency']:.2f} sec valid={result['result'] is not None}",
            flush=True,
        )


async def main(action, namespace, *options):
    if any(
        Path(p).exists() for p in ["data/raw", "data/scorer", "runs", "trialproof_audit.py"]
    ) or list(Path("data").glob("*/scorer")):
        raise RuntimeError("unsafe inference mount")
    q, sections = load(Path("public.sqlite"))
    print("Public input only", len(q), len(sections))
    root = Path("out")
    async with connect(namespace) as client:
        if action == "build":
            if options:
                trials = {t for uid in options for t in q[uid].trials}
                sections = {key: s for key, s in sections.items() if s.trial in trials}
            await build(client, sections, root)
        elif action == "predict":
            plan = json.loads((root / "plan.json").read_text())
            await predictions(client[0], q, sections, root, plan)
        else:
            raise ValueError(action)


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
