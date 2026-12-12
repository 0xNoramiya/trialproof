"""Only the SelfGraph HydraDB adapter may serve the graph arm."""

import json
import os
import re
from contextlib import asynccontextmanager
from hashlib import sha256
from importlib.metadata import version

from trialproof.contracts import identity

from .extract import SCHEMA, VERSION, TrialExtractor

SDK = "0.3.0"
NODE = "0.5.0"


def connection():
    if os.getenv("SELFGRAPH_STORE") != "hydradb":
        raise ValueError("SELFGRAPH_STORE must be hydradb")
    uri = os.getenv("SELFGRAPH_URI", "")
    if not re.fullmatch(r"bolt://127\.0\.0\.1:[0-9]{1,5}", uri):
        raise ValueError("explicit loopback Bolt required")
    auth = os.environ.get("SELFGRAPH_AUTH", "")
    if not auth:
        raise ValueError("missing SELFGRAPH_AUTH")
    if any(k.startswith("SELFGRAPH_LLM_") and v for k, v in os.environ.items()):
        raise ValueError("disable implicit LLM configuration")
    return auth if ":" in auth else "neo4j:" + auth


@asynccontextmanager
async def connect(namespace):
    auth = connection()
    if version("selfgraph") != SDK:
        raise RuntimeError(f"requires selfgraph {SDK}")
    from selfgraph import HydraDBStore, SelfGraph

    # from_env takes connection settings. The extractor belongs on the client.
    base = SelfGraph.from_env(namespace=namespace, auth=auth)
    if not isinstance(base.store, HydraDBStore):
        raise RuntimeError("unexpected store")
    extractor = TrialExtractor()
    async with SelfGraph(
        store=base.store,
        namespace=namespace,
        extractor=extractor,
        schema=SCHEMA,
        schema_mode="strict",
        contradiction="off",
    ) as graph:
        yield graph, extractor


def metadata(section):
    return dict(
        archive=section.archive,
        trial=section.trial,
        section=section.name,
        sha256=section.source_sha,
        marked_sha=sha256(section.marked().encode()).hexdigest(),
        parser=VERSION,
    )


async def ingest(graph, extractor, section):
    meta = metadata(section)
    source = identity("source", meta, SCHEMA, SDK, "deterministic")
    before = extractor.calls
    result = await graph.insert.text(section.marked(), source_id=source, metadata=meta)
    if extractor.calls == before or not result.relations:
        raise RuntimeError("empty or bypassed extraction")
    if not {section.row(i) for i in range(len(section.rows))} <= {e.id for e in result.entities}:
        raise RuntimeError("SelfGraph changed or dropped row IDs")
    return dict(
        flat={
            e.id: json.loads(e.properties["payload"])
            for e in result.entities
            if e.type in ("Criterion", "Observation", "Regimen")
        },
        source=source,
        entities=[e.id for e in result.entities],
        relations=[r.id for r in result.relations],
        warnings=[str(w) for w in result.warnings],
    )
