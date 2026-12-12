"""Resolve quotes from the public snapshot only and fail closed for unsupported output."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .contracts import scoped
from .graph.extract import bindings, headings
from .math_checks import calculate


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Calculation(Strict):
    operation: Literal["rate", "difference", "relative", "cycles"]
    inputs: list[str] = Field(min_length=1)
    result: str
    unit: str


class Clause(Strict):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    status: Literal["supported", "contradicted", "unknown"]
    row_keys: list[str]
    binding_ids: list[str]
    calculation: Calculation | None
    missing_fields: list[str]


class Answer(Strict):
    label: Literal["Entailment", "Contradiction"]
    coverage: Literal["complete", "partial", "none"]
    clauses: list[Clause] = Field(min_length=1)
    explanation: str = Field(min_length=1)
    review_required: bool


def row_operands(sources, clause):
    # A raw estimate/count row may be an operand on any arm, including F and V.
    # Require every dependency of the deterministic parse among this clause's citations.
    cited = set(clause.row_keys)
    operands = {}
    for source in sources.values():
        for fact in bindings(source):
            if not all(source.row(i) in cited for i in fact.positions):
                continue
            key = source.row(fact.positions[-1])
            operands[key] = {"section": source.key, "group": fact.group, "fields": fact.fields}
    return operands


def validate(question, sections, pack, raw):
    answer = Answer.model_validate_json(raw)
    sources = dict(zip(question.roles, scoped(question, sections)))
    cited = {}
    problems = []
    disproved = False
    for clause in answer.clauses:
        if not clause.start < clause.end <= len(question.statement):
            raise ValueError("invalid span")
        if clause.status != "unknown" and not clause.row_keys:
            raise ValueError("unsupported clause")
        if clause.status == "unknown" or clause.missing_fields:
            problems.append("incomplete clause")
        if clause.status == "contradicted":
            disproved = True
        for key in clause.row_keys:
            row = pack.rows[key]
            source = sources[row["role"]]
            i = row["index"]
            if (
                key != source.row(i)
                or key != row["key"]
                or source.trial != row["trial"]
                or row["section"] != source.name
                or row["quote"] != source.rows[i]
            ):
                raise ValueError("citation mismatch")
            cited[key] = row
        for fid in clause.binding_ids:
            fact = pack.bindings[fid]
            matching = [s for s in sources.values() if s.key == fact["section"]]
            if len(matching) != 1 or any(
                matching[0].row(i) not in clause.row_keys for i in fact["positions"]
            ):
                raise ValueError("incomplete provenance")
        if clause.calculation:
            keys = set(clause.calculation.inputs)
            if keys <= set(clause.binding_ids):
                calculate(clause.calculation, pack.bindings)
            elif keys <= set(clause.row_keys):
                calculate(clause.calculation, row_operands(sources, clause))
            else:
                raise ValueError("uncited operands")
    missing = sorted(set(question.roles) - {r["role"] for r in cited.values()})
    universal = re.search(r"\b(both|neither|all|each)\b", question.statement, re.I)
    counterexample = (
        universal
        and disproved
        and answer.label == "Contradiction"
        and any(
            c.status == "contradicted" and c.binding_ids and not c.missing_fields
            for c in answer.clauses
        )
    )
    if universal and len(sources) == 1 and not counterexample:
        source = sources["Primary"]
        groups = {local[0] for _, local in headings(source) if local}
        if any(source.row(i) not in cited for i in groups):
            problems.append("uncited group heading")
    if (missing or any(pack.missing_groups.values())) and not counterexample:
        problems.append("missing evidence coverage")
    if (answer.label == "Contradiction") != disproved:
        problems.append("verdict and clauses disagree")
    if answer.coverage != "complete" or answer.review_required:
        problems.append("review requested")
    return {
        "claim_id": question.uid,
        "answer": answer.model_dump(),
        "citations": cited,
        "missing_roles": missing,
        "issues": problems,
        "display": "Needs review" if problems else answer.label,
    }
