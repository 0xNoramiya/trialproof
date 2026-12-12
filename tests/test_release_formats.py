import json
import unittest

from tests.common import T1, question
from trialproof.citations import validate
from trialproof.contracts import Section, canonical
from trialproof.graph.extract import bindings
from trialproof.pack import pack
from trialproof.resolve import resolve


class Formats(unittest.TestCase):
    def test_subgroups(self):
        s = Section(
            "hash",
            T1,
            "Results",
            "doc",
            (
                "Outcome Measurement:",
                "Response",
                "Time Frame: 3 months",
                "Results 1:",
                "Arm/Group Title: X",
                "Overall Number of Participants Analyzed: 100",
                "Measure Type: Number",
                "Unit of Measure: Participants  Complete response: 25  25.0%",
                "Partial response: 12  12.0%",
                "Unknown: 3",
            ),
        )
        a, b, c = bindings(s)
        self.assertEqual(a.fields["estimate"], "25")
        self.assertEqual(b.fields["rate"], "12.0")
        self.assertEqual(c.fields["sample_size"], "100")
        self.assertNotEqual(a.fields["endpoint"], b.fields["endpoint"])
        self.assertEqual(c.fields["category"], "Unknown")
        self.assertIn(7, c.positions)

    def test_spread(self):
        s = Section(
            "hash",
            T1,
            "Results",
            "doc",
            (
                "Outcome Measurement:",
                "Score",
                "Results 1:",
                "Group X",
                "Mean (Standard Deviation)",
                "Unit of Measure: score  -1.1    (1.9)",
            ),
        )
        (obs,) = bindings(s)
        self.assertEqual(obs.fields["dispersion"], "1.9")
        self.assertIsNone(obs.fields["lower"])
        self.assertIsNone(obs.fields["upper"])

    def test_edits_recalculate(self):
        s = Section(
            "hash",
            T1,
            "Results",
            "doc",
            (
                "Outcome Measurement:",
                "Response",
                "Time frame: 3 months",
                "Results 1:",
                "Group X",
                "Unit of Measure: percentage of participants  70  (65 to 75)",
                "Results 2:",
                "Group Y",
                "Unit of Measure: percentage of participants  78  (70 to 80)",
            ),
        )
        docs = {(T1, s.name): s}
        for amount, expected in [(8, "Entailment"), (5, "Contradiction")]:
            q = question(
                section=s.name, statement=f"There is an {amount}% difference between the groups."
            )
            p = pack(q, docs, [], len, 5000)
            raw = canonical(
                {
                    "label": "Entailment",
                    "rows": ["P5", "P8"],
                    "missing": False,
                    "phrase": "difference",
                    "reason": "Fixture",
                }
            )
            result = validate(q, docs, p, resolve(q, docs, p, raw))
            self.assertEqual(result["display"], expected)
            self.assertEqual(result["answer"]["clauses"][0]["calculation"]["result"], "8")
            with self.assertRaises(KeyError):
                resolve(q, docs, p, canonical({**json.loads(raw), "rows": ["S1"]}))


class Signoff(unittest.TestCase):
    def test_unreported_followup_preserves_forced_label(self):
        from trialproof.review import decision

        q = question(
            section="Intervention",
            statement="Both groups receive a total of 6 cycles, each lasting 2 weeks.",
        )
        s = Section(
            "hash",
            T1,
            q.section,
            "doc",
            (
                "INTERVENTION 1:",
                "First",
                "Cycles 1-6 (2-week cycles)",
                "INTERVENTION 2:",
                "Second",
                "Cycles 1-3 (2-week cycles)",
            ),
        )
        docs = {(s.trial, s.name): s}
        p = pack(q, docs, [], len, 5000)
        raw = canonical(
            {
                "label": "Contradiction",
                "rows": ["P2", "P5"],
                "missing": False,
                "phrase": "6 cycles",
                "reason": "Fixture",
            }
        )
        result = validate(q, docs, p, resolve(q, docs, p, raw))
        self.assertEqual(decision({"result": result})["verdict"], "Needs review")
        self.assertEqual(result["answer"]["label"], "Contradiction")
