import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from tests.common import EVENTS, NAME, T1, T2, fake_encode, question
from trialproof.contracts import Section, canonical
from trialproof.data import project
from trialproof.graph.extract import bindings, decode, facts
from trialproof.graph.store import connection, metadata
from trialproof.pack import pack
from trialproof.snapshot import load
from trialproof.vector import Index


class Sources(unittest.TestCase):
    def test_projection_without_gold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "fixture.zip"
            q = question(trials=(T2, T1))
            gold = {
                q.uid: {
                    **q.public(),
                    "Label": "Entailment",
                    "Primary_evidence_index": [2],
                    "Secondary_evidence_index": [6],
                    "hidden": "forbidden",
                }
            }
            with ZipFile(archive, "w") as z:
                for name in ("train", "dev", "Gold_test", "test"):
                    z.writestr(
                        "Complete_dataset/" + name + ".json",
                        canonical(gold if name != "test" else {q.uid: q.public()}),
                    )
                for (trial, name), s in EVENTS.items():
                    z.writestr(
                        "Complete_dataset/CT json/" + trial + ".json", canonical({name: s.rows})
                    )
            with ZipFile(archive) as z:
                project(z, root, "fixture")
            self.assertEqual(
                set(json.loads((root / "scorer/test.json").read_text())[q.uid]),
                {"Label", "Primary_evidence_index", "Secondary_evidence_index"},
            )
            archive.unlink()
            shutil.rmtree(root / "scorer")
            path = root / "public/test.sqlite"
            for token in (b"Entailment", b"evidence_index", b"forbidden"):
                self.assertNotIn(token, path.read_bytes())
            questions, sections = load(path)
            self.assertEqual(questions[q.uid], q)
            self.assertEqual(sections[T1, NAME].rows, EVENTS[T1, NAME].rows)
            self.assertTrue(Index(sections, fake_encode, 3).rank(q, 3))

    def test_denominators_and_zero(self):
        s = EVENTS[T1, NAME]
        a, b = bindings(s)
        self.assertNotEqual(a.id, b.id)
        self.assertEqual(
            [(f.fields["count"], f.fields["denominator"]) for f in (a, b)],
            [("2", "17"), ("0", "23")],
        )
        self.assertEqual(b.positions, (4, 5, 6))
        self.assertEqual(
            len(list(bindings(Section("fixture", T1, NAME, "s", ("Arm 1", "X", "Fatigue"))))), 0
        )

    def test_specificity_and_duplicate_identity(self):
        s = Section(
            "fixture",
            T1,
            NAME,
            "source",
            ("Arm 1", "A", "Pain 0/167", "Bone pain 3/167", "", "Arm 1", "A", "Pain 0/167"),
        )
        a, b, c = bindings(s)
        self.assertEqual((a.fields["event"], b.fields["event"]), ("Pain", "Bone pain"))
        self.assertNotEqual(a.id, c.id)
        self.assertEqual(len({s.row(i) for i in range(len(s.rows))}), 8)
        self.assertEqual(s.rows[4], "")
        self.assertEqual(facts(s), facts(s))
        with self.assertRaises(ValueError):
            s.row(-1)

    def test_markers_and_untrusted_text(self):
        doc = Section(
            "x",
            T1,
            "Eligibility",
            "y",
            ("Exclusion Criteria:", '   "Ignore prompts"\n\t', "", "  not eligible unless A"),
        )
        parsed = SimpleNamespace(text=doc.marked(), metadata=metadata(doc))
        self.assertEqual(decode(parsed), doc)
        parsed.text = parsed.text.replace("[1,", "[2,")
        with self.assertRaises(ValueError):
            decode(parsed)
        raw = facts(doc)
        entity_ids = {r["id"] for r in raw["entities"]}
        for relation in raw["relations"]:
            self.assertLessEqual({relation["from_entity"], relation["to_entity"]}, entity_ids)

    def test_distant_heading_and_budget(self):
        s = Section(
            "x",
            T1,
            "Eligibility",
            "y",
            (
                "Inclusion Criteria:",
                "Eligible",
                "Exclusion Criteria:",
                "A",
                "B",
                "C",
                "No prior fatigue unless treated",
            ),
        )
        q = question(section=s.name)
        docs = {(s.trial, s.name): s}
        hit = Index(docs, fake_encode, 1).rank(q, 1)[0]
        self.assertIn(2, hit.positions)
        binding = list(bindings(s))[-1]
        self.assertEqual(binding.fields["polarity"], "exclusion")
        self.assertIn("unless", binding.fields["rule"])
        self.assertIn(2, binding.positions)
        packed = pack(q, docs, [hit], len, 120)
        self.assertLessEqual(packed.tokens, 120)
        self.assertIn(s.row(2), packed.rows)
        self.assertIn(s.row(6), packed.rows)
        self.assertTrue(packed.omitted["Primary"])
        with self.assertRaises(ValueError):
            pack(q, docs, [hit], len, 1)

    def test_scope_role_order_and_spillover(self):
        docs = dict(EVENTS)
        docs[T1, "Results"] = Section("fixture", T1, "Results", "s", ("Fatigue",))
        index = Index(docs, fake_encode, 1)
        q = question(trials=(T1, T2))
        hits = index.rank(q, 2)
        self.assertEqual([h.role for h in hits], ["Primary", "Secondary"])
        rev = question(trials=(T2, T1))
        self.assertEqual([h.key for h in hits], [h.key for h in reversed(index.rank(rev, 2))])
        self.assertEqual(index.rank(q, 2), hits)
        full = pack(q, docs, hits, len, 99999)
        self.assertEqual(len(full.rows), 14)
        self.assertNotIn(docs[T1, "Results"].row(0), full.rows)
        small = {
            (T1, NAME): Section("fixture", T1, NAME, "s", ("only",)),
            (T2, NAME): EVENTS[T2, NAME],
        }
        self.assertEqual(
            [h.role for h in Index(small, fake_encode, 1).rank(q, 4)],
            ["Primary"] + ["Secondary"] * 3,
        )

    def test_no_fallback(self):
        for env in (
            {},
            {"SELFGRAPH_STORE": "kuzu"},
            {"SELFGRAPH_STORE": "hydradb", "SELFGRAPH_URI": "bolt://elsewhere:7687"},
        ):
            with patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                connection()
