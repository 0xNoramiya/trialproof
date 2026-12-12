import json
from decimal import Decimal
from pathlib import Path

from trialproof.contracts import Question, Section, canonical
from trialproof.verify import Budget, Pricing

T1, T2 = "NCT90000001", "NCT90000002"
NAME = "Adverse Events"
EVENTS = {
    (t, NAME): Section("fixture", t, NAME, "source", tuple(rows))
    for t, rows in json.loads(Path("tests/fixtures/gate.json").read_text()).items()
}


def question(uid="q01", trials=(T1,), section=NAME, statement="Both groups reported fatigue."):
    return Question(uid, "Single" if len(trials) == 1 else "Comparison", section, trials, statement)


def fake_encode(texts):
    return [[1, t.lower().count("fatigue"), t.count("0/23")] for t in texts]


def answer(keys, label="Entailment"):
    return {
        "label": label,
        "coverage": "complete",
        "explanation": "Synthetic fixture.",
        "clauses": [
            {
                "start": 0,
                "end": 4,
                "status": "supported" if label == "Entailment" else "contradicted",
                "row_keys": list(keys),
                "binding_ids": [],
                "calculation": None,
                "missing_fields": [],
            }
        ],
        "review_required": False,
    }


def budget(cap="1"):
    return Budget(
        Decimal(cap),
        Pricing("fake", "synthetic", "2020-01-01", Decimal(1), Decimal(".5"), Decimal(2)),
    )


class Fake:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.messages = []

    def upper_bound(self, messages, schema):
        return 10000, 1000

    def complete(self, messages, schema, request_id):
        self.messages.append(messages)
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return {
            "id": request_id,
            "model": "fake",
            "usage": {"inputs": 100, "cached": 20, "outputs": 10},
            "content": reply if isinstance(reply, str) else canonical(reply),
        }
