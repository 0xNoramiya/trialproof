"""Lossless marked section input and deterministic, conservative SelfGraph extraction."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256

from trialproof.contracts import Section, canonical, identity

VERSION = "rows-4"
TYPES = (
    "Trial Section Row Group Observation Endpoint Timepoint Event Regimen Phase Criterion Concept"
)
EDGES = "HAS_SECTION HAS_ROW HAS_GROUP REPORTS MEASURES AT_TIME ABOUT RECEIVES HAS_PHASE HAS_RULE EVIDENCED_BY"
SCHEMA = {
    "entities": [
        {"name": n, "properties": [{"name": "payload", "type": "string"}]} for n in TYPES.split()
    ],
    "relations": [{"type": n} for n in EDGES.split()],
}
GROUP = re.compile(
    r"^(?:results?|adverse events?|intervention|arm|cohort|group)\s*#?\s*\d+\s*[:.\-]?", re.I
)
RULE = re.compile(
    r"^(inclusion|exclusion|ineligibility)\s+criteria(?:\s*[:(\-–]|\s+(?:phase|for|part|cohort)\b|\s*$)",
    re.I,
)
TIME = re.compile(r"^time\s*frame\s*:\s*(.*)", re.I)
RATE = re.compile(r"(?<![\d.,])([\d,]+)\s*/\s*([\d,]+)(?:\s*\(([\d.]+)%\))?")
NUMBER = r"-?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
ESTIMATE = re.compile(
    r"^(?:estimate\s*:\s*)?("
    + NUMBER
    + r")\s*(%|percent)?(?:\s*\(\s*("
    + NUMBER
    + r")\s*(?:to|,|[-–])\s*("
    + NUMBER
    + r")\s*\))?$",
    re.I,
)


@dataclass(frozen=True)
class Binding:
    id: str
    kind: str
    group: int | None
    positions: tuple[int, ...]
    fields: dict


def headings(section):
    """Carry shared outcomes and reset local polarity/group headers at each boundary."""
    shared, local = [], []
    for i, raw in enumerate(section.rows):
        line = raw.strip()
        nested_label = (
            local
            and raw != raw.lstrip()
            and re.match(r"^(?:arm|cohort|group)\s*\d+", line, re.I)
            and re.match(
                r"^(?:adverse events?|results?|intervention)", section.rows[local[0]].strip(), re.I
            )
        )
        if section.name == "Eligibility" and (
            RULE.match(line)
            or i == 0
            or (
                line.isupper()
                and line.endswith(":")
                and (not local or not RULE.match(section.rows[local[0]].strip()))
            )
        ):
            local = [i]
        elif section.name != "Eligibility" and GROUP.match(line) and not nested_label:
            local = [i]
        elif line.lower().startswith("outcome measurement"):
            shared, local = [i], []
        elif section.name == "Results" and not local and line:
            shared.append(i)
        elif (
            local
            and i == local[0] + 1
            and line
            and (section.name != "Adverse Events" or not RATE.search(line))
        ):
            if section.name != "Eligibility" and not ESTIMATE.match(line):
                local.append(i)
        yield tuple(shared), tuple(local)


def bindings(section):
    for i, (shared, local) in enumerate(headings(section)):
        line = section.rows[i].strip()
        if not line or not local or i == local[0]:
            continue
        g = local[0]
        header = section.rows[g].strip()
        rows = list(shared + local)
        fields = {"heading": header}
        if len(local) > 1:
            title = section.rows[local[1]].strip()
            arm = re.match(r"Arm/Group Title:\s*(.+)", title, re.I)
            if arm:
                fields["arm"] = arm[1]
        if section.name == "Eligibility":
            match = RULE.match(header)
            polarity = match[1].lower() if match else "unspecified"
            kind = "Criterion"
            fields.update(
                polarity="exclusion" if polarity == "ineligibility" else polarity,
                rule=line,
                negation=re.findall(r"\b(?:no|not|without|never|except|unless)\b", line, re.I),
                thresholds=re.findall(r"(?:[<>≤≥=]+|at least|at most)\s*[0-9.]+", line, re.I),
            )
            if i > g + 1 and re.match(r"^(except|unless|and |or |provided)", line, re.I):
                rows.append(i - 1)
        elif section.name == "Intervention":
            kind = "Regimen"
            # Qualifying introductions are part of the regimen, including
            # which participants and treatment interval a phase applies to.
            for k in range(i - 1, g, -1):
                if section.rows[k].strip().endswith(":"):
                    rows.append(k)
                    break
            fields["phase"] = line
            fields["interval"] = re.findall(r"\d+[- ]weeks?", line, re.I)
            fields["route"] = re.findall(
                r"\b(?:IV|oral(?:ly)?|intravenous(?:ly)?|subcutaneous(?:ly)?)\b", line, re.I
            )
            fields["cycles"] = re.findall(r"\bcycles?\s+(\d+\s*(?:to|[-–])\s*\d+)", line, re.I)
        elif section.name == "Adverse Events":
            m = RATE.search(line)
            if not m:
                total = re.fullmatch(r"(Total):\s*(\d+)", line, re.I)
                if total:
                    positions = tuple(sorted(set([*rows, i])))
                    fields.update(event=total[1], count=total[2], denominator=None, rate=None)
                    yield Binding(
                        identity("Observation", *section.scope, g, "Observation", positions),
                        "Observation",
                        g,
                        positions,
                        fields,
                    )
                continue
            name = line[: m.start()].strip(" :")
            if not name and i > g + 1 and not RATE.search(section.rows[i - 1]):
                name = section.rows[i - 1].strip()
                rows.append(i - 1)
            if not name:
                continue
            kind = "Observation"
            fields.update(event=name, count=m[1], denominator=m[2], rate=m[3])
            seriousness = re.search(r"\b(?:non[- ]?)?serious\b", name, re.I)
            if seriousness:
                fields["seriousness"] = seriousness[0]
        elif section.name == "Results":
            # A unit row often contains the first estimate. Further response
            # categories inherit that unit only inside the same numbered group.
            unit = None
            for k in range(i, g, -1):
                unit_line = re.match(r"units? of measure:\s*(.+)", section.rows[k].strip(), re.I)
                if unit_line:
                    split = re.split(r"\s{2,}", unit_line[1], maxsplit=1)
                    unit = split[0]
                    rows.append(k)
                    if k == i:
                        if len(split) == 1:
                            line = ""
                        else:
                            line = split[1]
                    break
            label, sep, value = line.rpartition(":")
            # Do not turn sample size, arm title or arbitrary metadata into an outcome.
            if not unit and sep and label.lower() != "estimate":
                continue
            category = label.strip() if sep and label.lower() != "estimate" else ""
            value = value.strip()
            paired = re.fullmatch(r"([0-9,]+)\s+([0-9.]+)%", value)
            spread = re.fullmatch(r"(" + NUMBER + r")\s+\((" + NUMBER + r")\)", value)
            sample = re.fullmatch(r"(\d+) participants?", value, re.I)
            if sample:
                # A subgroup denominator is not an outcome.
                continue
            if paired:
                fields.update(count=paired[1], rate=paired[2])
                value = paired[1]
            if spread:
                fields.update(dispersion=spread[2])
                value = spread[1]
            m = ESTIMATE.fullmatch(value)
            if not m:
                continue
            kind = "Observation"
            context = [section.rows[k].strip() for k in shared]
            endpoint = [
                x for x in context if not TIME.match(x) and x.lower() != "outcome measurement:"
            ]
            if category:
                endpoint.append(category)
                fields["category"] = category
            times = [TIME.match(x)[1] for x in context if TIME.match(x)]
            fields.update(
                endpoint=" ".join(endpoint),
                time=" ".join(times),
                estimate=m[1],
                unit=m[2] or unit,
                lower=m[3],
                upper=m[4],
            )
            # Preserve the group description and its continuation rows up to
            # the first analysis field. Never carry a different outcome value.
            in_description = False
            for k in range(g + 1, i):
                desc = section.rows[k].strip()
                if re.search(
                    r"participants? analyzed|number analyzed|measure type|units? of measure|estimate:|^\d",
                    desc,
                    re.I,
                ):
                    break
                if re.match(r"Arm/Group Description:", desc, re.I):
                    in_description = True
                if in_description and desc:
                    rows.append(k)
            for k in range(i - 1, g, -1):
                desc = section.rows[k].strip()
                if (
                    re.fullmatch(r"(?:mean|median)\s*\(.+\)|measure type:.+", desc, re.I)
                    and "measure_type" not in fields
                ):
                    fields["measure_type"] = desc
                    rows.append(k)
                size = re.search(
                    r"(?:participants? analyzed|number analyzed)\s*:\s*([0-9,]+)", desc, re.I
                )
                if size and "sample_size" not in fields:
                    fields["sample_size"] = size[1]
                    rows.append(k)
        else:
            continue
        positions = tuple(sorted(set([*rows, i])))
        yield Binding(
            identity(kind, *section.scope, g, kind, positions), kind, g, positions, fields
        )


def facts(section):
    entities, relations = {}, {}

    def node(kind, key, **attributes):
        record = dict(id=key, type=kind, name=key, properties={"payload": canonical(attributes)})
        if entities.setdefault(key, record) != record:
            raise ValueError("conflicting entity")
        return key

    def edge(a, kind, b):
        if a not in entities or b not in entities or kind not in EDGES.split():
            raise ValueError("unresolved edge")
        relations[a, kind, b] = dict(from_entity=a, type=kind, to_entity=b)

    trial = node(
        "Trial",
        identity("Trial", *section.scope[:2]),
        trial=section.trial,
        archive=section.archive,
        sha256=section.source_sha,
    )
    sid = node("Section", section.key, scope=section.scope)
    edge(trial, "HAS_SECTION", sid)
    for i, text in enumerate(section.rows):
        rid = node(
            "Row",
            section.row(i),
            index=i,
            text=text,
            section=sid,
            sha256=sha256(text.encode()).hexdigest(),
        )
        edge(sid, "HAS_ROW", rid)
    for binding in bindings(section):
        g, kind, fields = binding.group, binding.kind, binding.fields
        fid = node(
            kind, binding.id, section=sid, group=g, positions=binding.positions, fields=fields
        )
        for i in binding.positions:
            edge(fid, "EVIDENCED_BY", section.row(i))
        if kind == "Criterion":
            edge(sid, "HAS_RULE", fid)
            edge(fid, "ABOUT", node("Concept", identity("Concept", fid), text=fields["rule"]))
            continue
        gid = node("Group", identity("Group", sid, g), heading=fields["heading"], index=g)
        edge(sid, "HAS_GROUP", gid)
        edge(gid, "EVIDENCED_BY", section.row(g))
        edge(gid, "RECEIVES" if kind == "Regimen" else "REPORTS", fid)
        if kind == "Regimen":
            edge(fid, "HAS_PHASE", node("Phase", identity("Phase", fid), text=fields["phase"]))
        elif "event" in fields:
            edge(fid, "ABOUT", node("Event", identity("Event", fid), name=fields["event"]))
        elif fields["endpoint"]:
            eid = node("Endpoint", identity("Endpoint", fid), text=fields["endpoint"])
            edge(fid, "MEASURES", eid)
            if fields["time"]:
                edge(
                    eid,
                    "AT_TIME",
                    node("Timepoint", identity("Timepoint", eid), text=fields["time"]),
                )
    return {"entities": list(entities.values()), "relations": list(relations.values())}


def decode(document):
    meta = document.metadata
    marked = [json.loads(line) for line in document.text.split("\n")] if document.text else []
    section = Section(
        meta["archive"],
        meta["trial"],
        meta["section"],
        meta["sha256"],
        tuple(text for _, text in marked),
    )
    if (
        section.marked() != document.text
        or sha256(document.text.encode()).hexdigest() != meta["marked_sha"]
    ):
        raise ValueError("row markers or source changed")
    return section


class TrialExtractor:
    def __init__(self):
        self.calls = 0

    async def extract(self, document):
        from selfgraph import Extraction

        section = decode(document)
        result = Extraction.model_validate(facts(section))
        self.calls += 1
        return result
