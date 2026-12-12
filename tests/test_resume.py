import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.common import EVENTS, NAME, T1, Fake, answer, budget, fake_encode, question
from trialproof.contracts import canonical
from trialproof.eval.resume import restore, stopped
from trialproof.eval.run import predict, schedule
from trialproof.vector import Index


class Recovery(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.parent = Path(root.name) / "failed"
        folder = self.parent / "inference"
        self.source = folder / "test"
        (self.source / "traces").mkdir(parents=True)
        self.dest = Path(root.name) / "new"
        self.questions = {uid: question(uid) for uid in ("q1", "q2", "q3")}
        plan = dict(ids=list(self.questions), arms=["V", "F"], variants={"test": {}})
        self.manifest = {
            **plan,
            "revision": "abc",
            "archive": "fixture",
            "input_sha256": "sha",
            "model": {},
            "freeze_sha256": "frozen",
            "index": "node",
            "flat_sha256": "flat",
            "graph_build": {},
            "sdk": "sim",
            "node": "sim",
            "split": "test",
            "purpose": "frozen-test",
        }
        (self.parent / "manifest.json").write_text(canonical(self.manifest))
        (folder / "plan.json").write_text(canonical(plan))
        index = Index(EVENTS, fake_encode, 1)
        self.order = list(schedule(plan["ids"], ["test-" + a for a in plan["arms"]]))
        for i, (uid, job) in enumerate(self.order[:3]):
            arm = job[-1]
            provider = Fake("bad", "bad") if i == 0 else Fake(answer([EVENTS[T1, NAME].row(2)]))
            trace = await predict(
                self.questions[uid], EVENTS, arm, index, provider, budget(), len, k=8, limit=2048
            )
            raw = canonical(trace)
            (self.source / "traces" / f"{uid}-{arm}.json").write_text(raw)
            with (self.source / f"{arm}.jsonl").open("a") as f:
                f.write(raw + "\n" if i < 2 else raw[:20])

    def recover(self, **changed):
        current = {**self.manifest, **changed}
        return restore(self.parent, self.manifest, self.dest, current, self.questions, EVENTS)

    def test_retain_invalid_and_recover_trailing_append(self):
        self.assertEqual(self.recover(), 3)
        uid, job = self.order[0]
        first = json.loads((self.dest / "test/traces" / f"{uid}-{job[-1]}.json").read_text())
        self.assertIsNone(first["result"])
        rows = [
            json.loads(line)
            for path in (self.dest / "test").glob("*.jsonl")
            for line in path.read_text().splitlines()
        ]
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(list((self.source / "traces").iterdir())), 3)

    def test_require_matching_inputs(self):
        for key in (
            "model",
            "revision",
            "freeze_sha256",
            "input_sha256",
            "flat_sha256",
            "index",
            "variants",
            "ids",
        ):
            with self.assertRaisesRegex(ValueError, "changed resume input"):
                self.recover(**{key: "changed"})
        with self.assertRaises(ValueError):
            stopped("../runs")

    def test_reject_gap_and_conflicting_log(self):
        uid, job = self.order[1]
        (self.source / "traces" / f"{uid}-{job[-1]}.json").unlink()
        with self.assertRaisesRegex(ValueError, "non-contiguous"):
            self.recover()

    def test_reject_conflicting_log(self):
        (self.source / "V.jsonl").write_text("different")
        with self.assertRaisesRegex(ValueError, "terminal log"):
            self.recover()
