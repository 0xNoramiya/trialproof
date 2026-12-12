import unittest
from decimal import Decimal
from unittest.mock import patch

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
from trialproof.citations import validate
from trialproof.contracts import Section, canonical
from trialproof.doctor import configured_budget
from trialproof.eval.run import predict
from trialproof.graph.extract import bindings
from trialproof.math_checks import cycles, difference, rate
from trialproof.pack import pack
from trialproof.vector import Index
from trialproof.verify import verify


class Verification(unittest.TestCase):
    def setUp(self):
        self.q = question(trials=(T1, T2))
        self.evidence = pack(self.q, EVENTS, [], len, 10000)
        self.keys = [EVENTS[t, NAME].row(2) for t in (T1, T2)]

    def test_rate_rounding_and_cycles(self):
        self.assertEqual(rate("0", "167"), Decimal(0))
        self.assertEqual(rate("1", "32"), Decimal("3.13"))
        for args in (("1", "0"), ("2", "1"), ("1", None)):
            with self.assertRaises(ValueError):
                rate(*args)
        self.assertEqual(cycles([(1, 12), (10, 17)]), 17)
        self.assertEqual(cycles([(5, 8), (1, 2)]), 6)
        with self.assertRaises(ValueError):
            cycles([])

    def test_estimate_bounds(self):
        s = Section(
            "a",
            T1,
            "Results",
            "b",
            (
                "Outcome Measurement:",
                "Survival",
                "Time Frame: 5 years",
                "Results 1:",
                "Arm A",
                "Participants Analyzed: 3,789",
                "88% (87 to 89)",
                "Results 2:",
                "Arm B",
                "Participants Analyzed: 3,787",
                "89% (88 to 90)",
            ),
        )
        a, b = [x.fields for x in bindings(s)]
        self.assertEqual(a["sample_size"], "3,789")
        self.assertEqual(a["upper"], "89")
        self.assertEqual(difference(a, b), (Decimal(-1), "percentage points"))
        self.assertEqual(difference(b, a)[0], 1)
        self.assertNotEqual(difference(b, a, relative=True)[0], 1)
        for change in ({"endpoint": "Different"}, {"time": "1 month"}, {"unit": None}):
            with self.assertRaises(ValueError):
                difference(a, b | change)

    def test_missing_role(self):
        result = validate(self.q, EVENTS, self.evidence, canonical(answer(self.keys[:1])))
        self.assertEqual(result["display"], "Needs review")
        self.assertEqual(result["missing_roles"], ["Secondary"])

    def test_tampering(self):
        with self.assertRaises(KeyError):
            validate(self.q, EVENTS, self.evidence, canonical(answer(["fake"])))
        a = answer(self.keys)
        a["clauses"][0]["quote"] = "invented"
        with self.assertRaises(ValueError):
            validate(self.q, EVENTS, self.evidence, canonical(a))
        self.evidence.rows[self.keys[0]]["quote"] = "forged"
        with self.assertRaises(ValueError):
            validate(self.q, EVENTS, self.evidence, canonical(answer(self.keys)))

    def test_fake_calculation(self):
        s = EVENTS[T1, NAME]
        b = next(bindings(s))
        fact = {"section": s.key, "positions": b.positions, "group": b.group, "fields": b.fields}
        q = question(statement="Fatigue was reported in Arm 1.")
        p = pack(q, EVENTS, [], len, 9000, {"Primary": {b.id: fact}})
        a = answer([s.row(i) for i in b.positions])
        clause = a["clauses"][0]
        clause.update(
            binding_ids=[b.id],
            calculation={"operation": "rate", "inputs": [b.id], "unit": "%", "result": "42"},
        )
        with self.assertRaises(ValueError):
            validate(q, EVENTS, p, canonical(a))
        clause["calculation"]["result"] = "11.76"
        self.assertEqual(validate(q, EVENTS, p, canonical(a))["display"], "Entailment")
        clause["row_keys"].remove(s.row(0))
        with self.assertRaises(ValueError):
            validate(q, EVENTS, p, canonical(a))

    def test_invalid_json_timeout_and_cap(self):
        for first in ("bad JSON", TimeoutError()):
            b = budget()
            f = Fake(first, answer(self.keys))
            trace = verify(self.q, EVENTS, self.evidence, f, b)
            self.assertTrue(trace["result"])
            self.assertEqual(len(trace["attempts"]), 2)
            self.assertNotIn(self.q.uid, canonical(f.messages))
            if isinstance(first, TimeoutError):
                self.assertIsNone(trace["attempts"][0]["usd"])
                self.assertEqual(b.remaining, Decimal("0.98789"))
            else:
                self.assertEqual(b.remaining, Decimal("0.99978"))
        invalid = verify(self.q, EVENTS, self.evidence, Fake("bad", "bad"), budget())
        self.assertIsNone(invalid["result"])
        f = Fake()
        self.assertIsNone(verify(self.q, EVENTS, self.evidence, f, budget("0"))["result"])
        self.assertFalse(f.messages)
        with patch.dict("os.environ", {}, clear=True), self.assertRaises(ValueError):
            configured_budget()


class Arms(unittest.IsolatedAsyncioTestCase):
    async def test_no_graph_substitution(self):
        q = question()
        index = Index(EVENTS, fake_encode, 1)
        with self.assertRaises(ValueError):
            await predict(q, EVENTS, "G", index, Fake(), budget(), len, k=2, limit=9000)
        for arm in ("V", "F"):
            trace = await predict(
                q,
                EVENTS,
                arm,
                index,
                Fake(answer([EVENTS[T1, NAME].row(2)])),
                budget(),
                len,
                k=2,
                limit=9000,
            )
            self.assertEqual(trace["result"]["claim_id"], q.uid)
            self.assertEqual(len(trace["retrieved"]), 7)


class RawCalculations(unittest.TestCase):
    def test_all_arms_can_cite_raw_operands(self):
        s = EVENTS[T1, NAME]
        q = question(statement="Fatigue was reported in 11.76% of Arm 1.")
        p = pack(q, EVENTS, [], len, 10000)
        a = answer([s.row(i) for i in (0, 1, 2)])
        clause = a["clauses"][0]
        clause["calculation"] = {
            "operation": "rate",
            "inputs": [s.row(2)],
            "unit": "%",
            "result": "11.76",
        }
        self.assertEqual(validate(q, EVENTS, p, canonical(a))["display"], "Entailment")
        clause["row_keys"].remove(s.row(0))
        with self.assertRaises(KeyError):
            validate(q, EVENTS, p, canonical(a))

    def test_raw_estimates_and_units(self):
        s = Section(
            "a",
            T1,
            "Results",
            "b",
            (
                "Outcome Measurement:",
                "Survival",
                "Time Frame: 5 years",
                "Results 1:",
                "Arm A",
                "Participants Analyzed: 3,789",
                "Unit of Measure: Percentage",
                "88 (87 to 89)",
                "Results 2:",
                "Arm B",
                "Participants Analyzed: 3,787",
                "Unit of Measure: Percentage",
                "89 (88 to 90)",
            ),
        )
        a, b = list(bindings(s))
        self.assertIn(6, a.positions)
        self.assertEqual(a.fields["sample_size"], "3,789")
        self.assertEqual(difference(b.fields, a.fields)[0], 1)


class Coverage(unittest.TestCase):
    def test_single_trial_universal_needs_both_group_headers(self):
        q = question()
        s = EVENTS[T1, NAME]
        p = pack(q, EVENTS, [], len, 10000)
        a = answer([s.row(i) for i in [0, 1, 2]])
        self.assertEqual(validate(q, EVENTS, p, canonical(a))["display"], "Needs review")

    def test_refutation_requires_a_resolved_counterexample(self):
        q = question(trials=(T1, T2), statement="Both trials reported fatigue in every group.")
        s = EVENTS[T1, NAME]
        b = list(bindings(s))[1]
        fact = {"section": s.key, "positions": b.positions, "group": b.group, "fields": b.fields}
        p = pack(q, EVENTS, [], len, 10000, {"Primary": {b.id: fact}})
        a = answer([s.row(i) for i in b.positions], "Contradiction")
        self.assertEqual(validate(q, EVENTS, p, canonical(a))["display"], "Needs review")
        a["clauses"][0]["binding_ids"] = [b.id]
        result = validate(q, EVENTS, p, canonical(a))
        self.assertEqual(result["display"], "Contradiction")
        self.assertEqual(result["missing_roles"], ["Secondary"])
