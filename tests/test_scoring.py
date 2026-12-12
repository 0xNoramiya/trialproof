import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.common import EVENTS, NAME, T1, T2, Fake, answer, budget, question
from trialproof.contracts import canonical
from trialproof.eval.report import report
from trialproof.eval.run import schedule, stratified
from trialproof.eval.score import components, measure, paired
from trialproof.pack import pack
from trialproof.verify import verify


class Scores(unittest.TestCase):
    def setUp(self):
        self.q = {str(i): question(str(i)) for i in range(4)}
        self.gold = {i: {"Label": "Entailment", "Primary_evidence_index": [2]} for i in self.q}
        self.traces = {}
        s = EVENTS[T1, NAME]
        for arm, labels in (("V", "1100"), ("G", "1010")):
            records = {}
            for (uid, q), label, pos in zip(self.q.items(), labels, [[2], [2, 6], [6], []]):
                p = pack(q, EVENTS, [], len, 9000)
                raw = answer(
                    [s.row(i) for i in pos], "Entailment" if label == "1" else "Contradiction"
                )
                fake = Fake(raw) if pos else Fake("bad", "bad")
                trace = verify(q, EVENTS, p, fake, budget())
                trace.update(arm=arm, latency=1)
                records[uid] = trace
            self.traces[arm] = records

    def test_manual_counts(self):
        v, vc = measure(self.q, self.gold, self.traces["V"], "0.004")
        g, gc = measure(self.q, self.gold, self.traces["G"])
        self.assertEqual(v["accuracy"], 0.5)
        self.assertEqual(v["correct_and_exact"], 0.25)
        self.assertEqual(v["failures"], 1)
        self.assertEqual((v["tp"], v["fp"], v["fn"]), (2, 2, 2))
        self.assertEqual(v["evidence_micro_f1"], 0.5)
        self.assertEqual(v["retrieval_recall"], 1)
        self.assertEqual(v["online_usd"], "0.00055")
        self.assertEqual(v["loaded_usd"], "0.0011375")
        self.assertIsNone(g["loaded_usd"])
        p, o = paired(self.q, vc, gc)
        self.assertEqual(set(o.values()), {"V_only", "G_only", "both_correct", "both_wrong"})
        self.assertEqual(p["delta_pp"], 0)
        self.assertTrue(p["unstable"])
        self.assertEqual(p["components"], 1)
        self.assertEqual(measure(self.q, self.gold, {})[0]["failures"], 4)

    def test_replay_and_integrity(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            manifest = {
                "arms": ["V", "G"],
                "split": "synthetic",
                "ids": list(self.q),
                "build_usd": {},
            }
            (run / "manifest.json").write_text(canonical(manifest))
            for arm, records in self.traces.items():
                (run / f"{arm}.jsonl").write_text(
                    "".join(canonical(t) + "\n" for t in records.values())
                )
            report(run, self.q, self.gold, run / "report")
            report(run, self.q, self.gold, run / "second", True)
            for name in ("paired.csv", "metrics.json"):
                self.assertEqual(
                    (run / "report" / name).read_bytes(), (run / "second" / name).read_bytes()
                )
            self.assertIn("Replay", (run / "second/report.md").read_text())
            path = run / "G.jsonl"
            path.write_text(path.read_text() * 2)
            with self.assertRaises(ValueError):
                report(run, self.q, self.gold, run / "dupe")
            path.unlink()
            with self.assertRaises(ValueError):
                report(run, self.q, self.gold, run / "partial")
            self.assertFalse((run / "partial/report.md").exists())
            self.assertEqual(
                json.loads((run / "partial/incomplete.json").read_text())["G"], list(self.q)
            )

    def test_component_bridge_and_order(self):
        q = dict(self.q)
        q["5"] = question("5", (T2,))
        self.assertEqual(len(components(q)), 2)
        q["6"] = question("6", (T1, T2))
        self.assertEqual(len(components(q)), 1)
        self.assertEqual(stratified(q, 4), stratified(dict(reversed(q.items())), 4))
        self.assertEqual(list(schedule(q, ["V", "G"])), list(schedule(reversed(q), ["G", "V"])))
