"""Shared immutable types. There is deliberately no answer type in this module."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256

NCT = re.compile(r"NCT[0-9]{8}")


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def identity(kind, *parts):
    return kind.lower() + ":" + sha256(canonical(parts).encode()).hexdigest()


@dataclass(frozen=True)
class Question:
    uid: str
    kind: str
    section: str
    trials: tuple[str, ...]
    statement: str

    def __post_init__(self):
        if (
            not self.uid
            or not self.section
            or not self.statement.strip()
            or len(self.trials) != {"Single": 1, "Comparison": 2}.get(self.kind)
            or not all(NCT.fullmatch(t) for t in self.trials)
        ):
            raise ValueError("invalid public input")

    @property
    def roles(self):
        return dict(zip(("Primary", "Secondary"), self.trials))

    @classmethod
    def project(cls, uid, item):
        trials = (item["Primary_id"],)
        if item["Type"] == "Comparison":
            trials += (item["Secondary_id"],)
        return cls(uid, item["Type"], item["Section_id"], trials, item["Statement"])

    def public(self):
        return {
            "Type": self.kind,
            "Section_id": self.section,
            "Statement": self.statement,
            **{role + "_id": t for role, t in self.roles.items()},
        }


@dataclass(frozen=True)
class Section:
    archive: str
    trial: str
    name: str
    source_sha: str
    rows: tuple[str, ...]

    def __post_init__(self):
        if (
            not NCT.fullmatch(self.trial)
            or not self.name
            or not isinstance(self.rows, tuple)
            or not all(isinstance(row, str) for row in self.rows)
        ):
            raise ValueError("invalid section")

    @property
    def scope(self):
        return self.archive, self.trial, self.name

    @property
    def key(self):
        return identity("Section", *self.scope)

    def row(self, i):
        if type(i) is not int or not 0 <= i < len(self.rows):
            raise ValueError("row out of range")
        return identity("Row", *self.scope, i)

    def marked(self):
        return "\n".join(canonical([i, row]) for i, row in enumerate(self.rows))


def scoped(question, sections):
    selected = [sections[t, question.section] for t in question.trials]
    if len({s.archive for s in selected}) != 1 or any(
        s.trial != t or s.name != question.section for s, t in zip(selected, question.trials)
    ):
        raise ValueError("inconsistent snapshot or scope")
    return selected
