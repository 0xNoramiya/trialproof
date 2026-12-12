"""Resolve model-selected rows. Only use deterministic checks with complete, matched inputs."""

import re
from decimal import Decimal
from typing import Literal

from pydantic import Field

from .citations import Strict
from .contracts import canonical, scoped
from .graph.extract import bindings
from .math_checks import cycles, difference
from .pack import alias


class Choice(Strict):
    label: Literal["Entailment", "Contradiction"]
    rows: list[str] = Field(min_length=1)
    missing: bool
    phrase: str
    reason: str = Field(min_length=1)


def checked_comparison(q, s, pack):
    """Check only unqualified absolute differences or explicit whole-course cycle counts."""
    if len(q.trials) != 1 or any(pack.omitted.values()):
        return
    statement = q.statement
    parsed = list(bindings(s))
    if q.section == "Results" and len(parsed) == 2 and parsed[0].group != parsed[1].group:
        claim = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:%|percentage points?)\s*(?:absolute )?difference\b",
            statement,
            re.I,
        )
        if not claim or not re.search(r"\b(?:arms|cohorts|groups)\b", statement, re.I):
            return
        if (
            re.search(
                r"\b(relative|not|less|more|over|under|at least|significant|higher|lower|and|or)\b",
                statement,
                re.I,
            )
            or len(re.findall(r"\d+(?:\.\d+)?", statement)) != 1
        ):
            return
        try:
            a, b = sorted(parsed, key=lambda f: Decimal(f.fields["estimate"]), reverse=True)
            delta, unit = difference(a.fields, b.fields)
        except (ValueError, KeyError):
            return
        calc = dict(
            operation="difference",
            inputs=[s.row(x.positions[-1]) for x in (a, b)],
            result=str(delta),
            unit=unit,
        )
        note = f"The reported estimates are {parsed[0].fields['estimate']}% and {parsed[1].fields['estimate']}%, a difference of {delta} percentage point{'s' if delta != 1 else ''}."
        return claim, delta == Decimal(claim[1]), note, [(parsed, calc)]
    if q.section == "Intervention" and re.search(
        r"\bboth (cohorts|groups|arms)\b", statement, re.I
    ):
        claim = re.search(r"\btotal of (\d+) cycles\b", statement, re.I)
        duration = re.search(r"\beach lasting (\d+) weeks\b", statement, re.I)
        if (
            not claim
            or not duration
            or re.search(r"\b(?:not|except|and|or|at least|at most)\b", statement, re.I)
        ):
            return
        groups = sorted({f.group for f in parsed})
        if len(groups) != 2:
            return
        parts = []
        totals = []
        for group in groups:
            phases = [f for f in parsed if f.group == group and f.fields["cycles"]]
            if not phases or not all(
                re.search(r"\b" + duration[1] + r"[- ]week", f.fields["phase"], re.I)
                for f in phases
            ):
                return
            spans = [
                tuple(map(int, re.split(r"\s*(?:to|[-–])\s*", v)))
                for f in phases
                for v in f.fields["cycles"]
            ]
            n = cycles(spans)
            if min(a for a, _ in spans) != 1 or max(b for _, b in spans) != n:
                return
            totals.append(n)
            parts.append(
                (
                    phases,
                    dict(
                        operation="cycles",
                        inputs=[s.row(f.positions[-1]) for f in phases],
                        result=str(n),
                        unit="cycles",
                    ),
                )
            )
        note = f"The listed {duration[1]}-week phases span {totals[0]} cycles in the first cohort and {totals[1]} in the second."
        return claim, all(n == int(claim[1]) for n in totals), note, parts


def resolve(q, sections, pack, raw):
    choice = Choice.model_validate_json(raw)
    keys = {alias(row): key for key, row in pack.rows.items()}
    cited = list(dict.fromkeys(keys[k] for k in choice.rows))
    sources = scoped(q, sections)
    checked = checked_comparison(q, sources[0], pack)
    if checked:
        match, ok, note, parts = checked
        clauses = []
        for items, calc in parts:
            supported = (
                ok if calc["operation"] == "difference" else int(calc["result"]) == int(match[1])
            )
            clauses.append(
                dict(
                    start=match.start(),
                    end=match.end(),
                    status="supported" if supported else "contradicted",
                    row_keys=[
                        sources[0].row(i) for i in sorted({i for f in items for i in f.positions})
                    ],
                    binding_ids=[f.id for f in items if f.id in pack.bindings],
                    calculation=calc,
                    missing_fields=[],
                )
            )
        return canonical(
            dict(
                label="Entailment" if ok else "Contradiction",
                coverage="complete",
                clauses=clauses,
                explanation=note,
                review_required=False,
            )
        )
    start = q.statement.find(choice.phrase) if choice.phrase.strip() else -1
    end = start + len(choice.phrase) if start >= 0 else len(q.statement)
    selected = []
    for fid, fact in pack.bindings.items():
        source = next(s for s in sources if s.key == fact["section"])
        if all(source.row(i) in cited for i in fact["positions"]):
            selected.append(fid)
    clause = dict(
        start=max(0, start),
        end=end,
        status="supported" if choice.label == "Entailment" else "contradicted",
        row_keys=cited,
        binding_ids=selected,
        calculation=None,
        missing_fields=["Model flagged missing evidence"] if choice.missing else [],
    )
    return canonical(
        dict(
            label=choice.label,
            coverage="partial" if choice.missing else "complete",
            clauses=[clause],
            explanation=choice.reason,
            review_required=choice.missing or start < 0,
        )
    )
