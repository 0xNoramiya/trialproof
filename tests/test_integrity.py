import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.common import EVENTS, NAME, T1, Fake, answer, budget, fake_encode, question
from trialproof.eval.forecast import forecast
from trialproof.eval.freeze import fingerprint, validate_dev
from trialproof.eval.integrity import check_trace
from trialproof.eval.pipeline import strongest
from trialproof.eval.run import predict
from trialproof.vector import Index


class Integrity(unittest.IsolatedAsyncioTestCase):
    async def test_replay_confirms_unmodified_citations(self):
        q = question()
        key = EVENTS[T1, NAME].row(2)
        trace = await predict(
            q,
            EVENTS,
            "V",
            Index(EVENTS, fake_encode, 1),
            Fake(answer([key])),
            budget(),
            len,
            k=8,
            limit=2048,
        )
        trace = json.loads(json.dumps(trace))
        check_trace(q, EVENTS, trace)
        check_trace(q, EVENTS, trace, replay=True)
        trace["result"]["citations"][key]["quote"] = "invented"
        for replay in (True, False):
            with self.assertRaises(ValueError):
                check_trace(q, EVENTS, trace, replay=replay)

    def test_forecast_has_buffer(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            m = dict(
                status="complete",
                split="dev",
                arms=["V", "G"],
                ids=["a"],
                graph_build={"seconds": 100},
                embedding_seconds={"shared": 20},
            )
            (root / "manifest.json").write_text(json.dumps(m))
            for arm in m["arms"]:
                (root / f"{arm}.jsonl").write_text(
                    json.dumps(dict(latency=2, attempts=[dict(sent=True, usd="0")]))
                )
            data = forecast(root, ("V", "G"))
            self.assertEqual(data["initial_calls"], 1000)
            self.assertEqual(data["buffer_hours"], 4)
            self.assertEqual(data["estimated_seconds"], 1.25 * (2000 + 120 * 2.49))
            self.assertEqual(data["usd"], "0")
            self.assertIsNone(data["input_tokens"])

    def test_selection_priorities(self):
        def candidate(a, f, c):
            return {"arms": {"V": {"all": {"accuracy": a, "evidence_micro_f1": f, "mean_usd": c}}}}

        scores = {
            "a": candidate(0.58, 0.8, "0"),
            "b": candidate(0.59, 0.5, "0.1"),
            "c": candidate(0.59, 0.6, "0.2"),
            "d": candidate(0.59, 0.6, "0.1"),
        }
        with patch("trialproof.eval.pipeline.scores", side_effect=scores.get):
            self.assertEqual(strongest({k: k for k in scores}, "V"), "d")

    def test_freeze_requires_real_matrix(self):
        contract = fingerprint()
        self.assertIn("uv.lock", contract["files"])
        self.assertIn("trialproof/graph/extract.py", contract["files"])
        self.assertIn("trialproof/verify.py", contract["files"])
        with (
            patch("trialproof.eval.freeze.load", return_value=({}, {})),
            self.assertRaises(ValueError),
        ):
            validate_dev({"full": {}, "matrix": {}})

    def test_freeze_rejects_modified_arm_or_budget(self):
        from trialproof.eval.freeze import check
        from trialproof.eval.pipeline import spec

        contract = fingerprint()
        selection = dict(setting=spec(1, 8), full={"w1k8": "run"}, run="run", selection="w1k8")
        contract.update(selection=selection, arms=["V", "G", "F", "A"])
        with TemporaryDirectory() as temp:
            path = Path(temp) / "frozen.json"
            with patch("trialproof.eval.freeze.FROZEN", path):
                path.write_text(json.dumps(contract))
                self.assertEqual(check()["arms"], contract["arms"])
                contract["arms"].pop()
                path.write_text(json.dumps(contract))
                with self.assertRaisesRegex(ValueError, "arm set"):
                    check()
                contract["arms"].append("A")
                selection["setting"]["limit"] = 100
                path.write_text(json.dumps(contract))
                with self.assertRaisesRegex(ValueError, "invalid frozen selection"):
                    check()
