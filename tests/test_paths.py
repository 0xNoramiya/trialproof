"""SDK response contract tests only. No report or live result is generated here."""

import unittest
from types import SimpleNamespace as Record
from unittest.mock import AsyncMock

from tests.common import (
    EVENTS,
    NAME,
    T1,
    T2,
    Fake,
    answer,
    budget,
    fake_encode,
    question,
)
from trialproof.contracts import canonical, identity
from trialproof.eval.run import predict
from trialproof.graph.extract import facts
from trialproof.graph.traverse import walk
from trialproof.pack import pack
from trialproof.vector import Index


def mock_reads(source, missing=None, corrupt=False):
    data = facts(source)
    nodes = {e["id"]: Record(**e) for e in data["entities"]}
    if corrupt:
        nodes[source.row(2)].properties["payload"] = canonical({"text": "tampered"})

    async def reply(key, *, depth, limit):
        related, links = {}, []
        for i, edge in enumerate(data["relations"]):
            a, b = edge["from_entity"], edge["to_entity"]
            if key not in (a, b) or (edge["type"], a, b) == missing:
                continue
            other = b if key == a else a
            related[other] = Record(entity=nodes[other])
            if len(related) <= limit:
                links.append(Record(id=str(i), **edge))
        return Record(
            start=nodes[key],
            neighbors=list(related.values())[:limit],
            relations=links,
            truncated=len(related) > limit,
        )

    return Record(neighbors=AsyncMock(side_effect=reply))


class Paths(unittest.IsolatedAsyncioTestCase):
    async def test_deleted_group_and_evidence_links(self):
        s = EVENTS[T1, NAME]
        found, trace = await walk(mock_reads(s), s, [2], enumerate_groups=True)
        self.assertEqual(len(found), 2)
        fid = next(iter(found))
        self.assertEqual(len(trace["paths"]), 2)
        self.assertFalse(trace["truncated"])
        for removed in (
            ("REPORTS", identity("Group", s.key, 0), fid),
            ("EVIDENCED_BY", fid, s.row(0)),
        ):
            reduced, trace = await walk(mock_reads(s, removed), s, [2, 6])
            self.assertNotIn(fid, reduced)
            self.assertEqual(len(reduced), 1)
            self.assertTrue(trace["rejected"])
        with self.assertRaises(ValueError):
            await walk(mock_reads(s, corrupt=True), s, [2])

    async def test_depth_and_cap(self):
        s = EVENTS[T1, NAME]
        for limits in ({"cap": 2}, {"depth": 1}):
            found, trace = await walk(mock_reads(s), s, [2, 6], **limits)
            self.assertTrue(trace["truncated"])
            self.assertLessEqual(trace["nodes"], limits.get("cap", 256))
            self.assertFalse(found)

    async def test_flat_and_graph_seed_parity(self):
        s = EVENTS[T1, NAME]
        query = question()
        graph = mock_reads(s)
        hits = Index(EVENTS, fake_encode, 1)
        traces = []
        for arm in ("V", "G"):
            traces.append(
                await predict(
                    query,
                    EVENTS,
                    arm,
                    hits,
                    Fake(answer([s.row(2)])),
                    budget(),
                    len,
                    k=4,
                    limit=9000,
                    graph=graph,
                )
            )
        self.assertEqual(traces[0]["seeds"], traces[1]["seeds"])
        flat = {s.key: traces[1]["bindings"]}
        self.assertEqual(len(flat[s.key]), 2)
        graph.neighbors.reset_mock()
        a = await predict(
            query,
            EVENTS,
            "A",
            Index(EVENTS, fake_encode, 1, flat),
            Fake(answer([s.row(2)])),
            budget(),
            len,
            k=20,
            limit=9000,
            flat=flat,
            graph=graph,
        )
        self.assertEqual(a["bindings"], traces[1]["bindings"])
        graph.neighbors.assert_not_awaited()

    async def test_no_foreign_section_fact(self):
        s = EVENTS[T2, NAME]
        found, _ = await walk(mock_reads(s), s, [2])
        with self.assertRaises(ValueError):
            pack(question(), EVENTS, [], len, 9000, {"Primary": found})

    async def test_reconnect_only_for_graph_request(self):
        from contextlib import asynccontextmanager
        from unittest.mock import patch

        from selfgraph.errors import StoreError

        from trialproof.eval.worker import request

        opened = []

        @asynccontextmanager
        async def connect(name):
            client = mock_reads(EVENTS[T1, NAME])
            if not opened:
                client.neighbors.side_effect = StoreError("expired")
            opened.append(name)
            yield client, None

        provider = Fake(*(answer([EVENTS[T1, NAME].row(2)]) for _ in range(3)))
        provider.count = len
        with patch("trialproof.eval.worker.connect", connect):
            for arm in ("V", "G", "F"):
                result = await request(
                    "fixture",
                    arm,
                    question(),
                    EVENTS,
                    Index(EVENTS, fake_encode, 1),
                    provider,
                    budget(),
                    None,
                    {"k": 8, "limit": 3000, "depth": 4, "cap": 256},
                )
                self.assertIsNotNone(result["result"])
                if arm == "G":
                    self.assertEqual(result["graph_errors"], ["StoreError"])
        self.assertEqual(opened, ["fixture", "fixture"])
        self.assertEqual(len(provider.messages), 3)

    async def test_arm_integrity_controls(self):
        from trialproof.eval.integrity import check_retrieval

        q = question()
        s = EVENTS[T1, NAME]
        spec = {"k": 4, "limit": 3000}
        for arm in ("F", "G"):
            trace = await predict(
                q,
                EVENTS,
                arm,
                Index(EVENTS, fake_encode, 1),
                Fake(answer([s.row(2)])),
                budget(),
                len,
                graph=mock_reads(s),
                **spec,
            )
            check_retrieval(q, EVENTS, trace, spec)
            if arm == "G":
                with self.assertRaises(ValueError):
                    check_retrieval(q, EVENTS, trace, {"k": 4, "limit": 10})
                trace["paths"] = {}
            else:
                missing = trace["retrieved"].pop()
                trace["omitted"]["Primary"].append(missing["index"])
            with self.assertRaises(ValueError):
                check_retrieval(q, EVENTS, trace, spec)
