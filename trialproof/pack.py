"""Serialize the exact evidence shown to the model. Budget includes all bindings."""

from dataclasses import dataclass

from .contracts import scoped
from .vector import interleave


@dataclass
class Pack:
    rows: dict
    bindings: dict
    omitted: dict
    missing_groups: dict
    tokens: int

    @property
    def text(self):
        return serialize(self.rows, self.bindings)


def alias(row):
    return row["role"][0] + str(row["index"])


def serialize(rows, facts):
    # Short, role-qualified source addresses are reversible inside this question.
    ordered = sorted(rows.values(), key=lambda r: (r["role"], r["index"]))
    raw = {alias(row): row["quote"] for row in ordered}
    links = []
    for fact in facts.values():
        fields = fact["fields"]
        prefix = fact["role"][0]
        attrs = {
            k: v
            for k, v in fields.items()
            if v
            and k
            in (
                "unit",
                "sample_size",
                "time",
                "estimate",
                "lower",
                "upper",
                "count",
                "denominator",
                "rate",
                "category",
                "dispersion",
                "event",
                "cycles",
                "interval",
                "route",
                "polarity",
                "thresholds",
                "negation",
            )
        }
        links.append(
            [prefix + str(fact["group"]), [prefix + str(i) for i in fact["positions"]], attrs]
        )
    import json

    return json.dumps({"rows": raw, "bindings": links}, ensure_ascii=False, separators=(",", ":"))


def pack(question, sections, hits, token_count, limit, facts=None, *, full=False):
    sources = dict(zip(question.roles, scoped(question, sections)))
    all_rows, chosen, selected = {}, {}, {}
    for role, source in sources.items():
        for i, text in enumerate(source.rows):
            rid = source.row(i)
            if rid in all_rows:
                raise ValueError("ambiguous repeated trial")
            all_rows[rid] = dict(
                role=role, trial=source.trial, section=source.name, index=i, key=rid, quote=text
            )

    def fits(rows, bindings):
        return full or token_count(serialize(rows, bindings)) <= limit

    def include(role, indices, fid=None, fact=None):
        new = chosen.copy()
        for index in indices:
            rid = sources[role].row(index)
            new[rid] = all_rows[rid]
        additions = {fid: {**fact, "role": role}} if fid else {}
        if (additions or len(new) > len(chosen)) and fits(new, selected | additions):
            chosen.update(new)
            selected.update(additions)

    if not fits({}, {}):
        raise ValueError("budget smaller than empty envelope")
    facts = facts or {}
    groups = {role: set() for role in sources}
    if fits(all_rows, {}):
        chosen.update(all_rows)
    if not full:
        queues = []
        for role, source in sources.items():
            first, rest = [], []
            for fid, fact in facts.get(role, {}).items():
                if source.key != fact["section"] or not fact["positions"]:
                    raise ValueError("foreign or empty fact")
                group = fact["group"]
                (rest if group in groups[role] else first).append(
                    (role, fact["positions"], fid, fact)
                )
                groups[role].add(group)
            queues.append(first + rest)
        for entry in interleave(queues):
            include(*entry)
        for hit in hits:
            include(hit.role, hit.positions)
        for hit in hits:
            for i in (min(hit.positions) - 1, max(hit.positions) + 1):
                if 0 <= i < len(sources[hit.role].rows):
                    include(hit.role, [i])
    omitted = {
        role: [i for i in range(len(s.rows)) if s.row(i) not in chosen]
        for role, s in sources.items()
    }
    for fact in selected.values():
        for role, source in sources.items():
            if source.key == fact["section"]:
                groups[role].discard(fact["group"])
    return Pack(
        chosen,
        selected,
        omitted,
        {role: sorted(g) for role, g in groups.items()},
        token_count(serialize(chosen, selected)),
    )
