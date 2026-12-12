"""One-hop SDK reads over stored relationships. No extraction or inferred edges on read."""

import json
from hashlib import sha256

from trialproof.contracts import identity


async def walk(graph, section, seeds, *, enumerate_groups=False, cap=256, depth=4):
    if not 1 <= depth <= 4 or cap < 1:
        raise ValueError("invalid traversal limits")
    visited, edges, nodes, result = {}, {}, {}, {}
    trace = {"truncated": False, "rejected": [], "paths": []}

    async def read(key, distance):
        if key in visited:
            return visited[key]
        remaining = cap - len(nodes) - int(key not in nodes)
        if distance >= depth or remaining < 1:
            trace["truncated"] = True
            return []
        hop = await graph.neighbors(key, depth=1, limit=remaining)
        if hop.start.id != key or len(hop.neighbors) > remaining:
            raise ValueError("unexpected traversal response")
        trace["truncated"] |= hop.truncated
        nodes[key] = hop.start
        for item in hop.neighbors:
            nodes[item.entity.id] = item.entity
        for edge in hop.relations:
            edges[edge.id] = edge
        visited[key] = [e for e in hop.relations if key in (e.from_entity, e.to_entity)]
        return visited[key]

    def payload(key):
        return json.loads(nodes[key].properties["payload"])

    candidates = {}
    for i in seeds:
        rid = section.row(i)
        for e in await read(rid, 0):
            if e.type == "EVIDENCED_BY" and e.to_entity == rid:
                if nodes[e.from_entity].type in ("Observation", "Criterion", "Regimen"):
                    candidates[e.from_entity] = 1
    if enumerate_groups:
        for edge in await read(section.key, 0):
            if edge.type == "HAS_GROUP":
                for e in await read(edge.to_entity, 1):
                    if e.type in ("REPORTS", "RECEIVES") and e.from_entity == edge.to_entity:
                        candidates.setdefault(e.to_entity, 2)
            if edge.type == "HAS_RULE":
                candidates.setdefault(edge.to_entity, 1)
    for fid, distance in candidates.items():
        links = await read(fid, distance)
        fact = payload(fid)
        indices = fact["positions"]
        if fact["section"] != section.key or not indices or indices != sorted(set(indices)):
            raise ValueError("corrupt or foreign binding")
        group = fact["group"]
        kind = nodes[fid].type
        if fid != identity(kind, *section.scope, group, kind, indices) or group not in indices:
            raise ValueError("incorrect binding identity")
        required = {section.row(i) for i in indices}
        evidence = {
            e.to_entity: e for e in links if e.type == "EVIDENCED_BY" and e.from_entity == fid
        }
        path = []
        if required != evidence.keys():
            trace["rejected"].append([fid, "missing evidence link"])
            continue
        for i in indices:
            rid = section.row(i)
            raw = payload(rid)
            text = section.rows[i]
            if (
                raw["text"] != text
                or raw["index"] != i
                or raw["section"] != section.key
                or raw["sha256"] != sha256(text.encode()).hexdigest()
            ):
                raise ValueError("stored quote differs from snapshot")
            path.append(evidence[rid].id)
        relation = {"Criterion": "HAS_RULE", "Regimen": "RECEIVES", "Observation": "REPORTS"}[kind]
        owner = section.key if kind == "Criterion" else identity("Group", section.key, group)
        parents = [
            e for e in links if (e.from_entity, e.type, e.to_entity) == (owner, relation, fid)
        ]
        if not parents:
            trace["rejected"].append([fid, "missing owner link"])
            continue
        if kind != "Criterion":
            if payload(owner) != {"heading": section.rows[group].strip(), "index": group}:
                raise ValueError("wrong stored group")
            ancestry = [
                e
                for e in await read(owner, distance + 1)
                if (e.from_entity, e.type, e.to_entity) == (section.key, "HAS_GROUP", owner)
            ]
            if not ancestry:
                trace["rejected"].append([fid, "missing group"])
                continue
            path.append(ancestry[0].id)
        path.append(parents[0].id)
        fields = fact["fields"]
        target = (
            "MEASURES"
            if fields.get("endpoint")
            else "ABOUT"
            if kind == "Criterion" or "event" in fields
            else "HAS_PHASE"
            if kind == "Regimen"
            else None
        )
        if target:
            out = [e for e in links if e.type == target and e.from_entity == fid]
            if len(out) != 1:
                trace["rejected"].append([fid, "missing target"])
                continue
            target_key = out[0].to_entity
            expected_kind, attr, value = {
                "MEASURES": ("Endpoint", "text", fields.get("endpoint")),
                "ABOUT": ("Concept", "text", fields.get("rule"))
                if kind == "Criterion"
                else ("Event", "name", fields.get("event")),
                "HAS_PHASE": ("Phase", "text", fields.get("phase")),
            }[target]
            if target_key != identity(expected_kind, fid) or payload(target_key)[attr] != value:
                raise ValueError("target differs from binding")
            path.append(out[0].id)
            if fields.get("time"):
                times = [
                    e
                    for e in await read(out[0].to_entity, distance + 1)
                    if e.type == "AT_TIME" and e.from_entity == out[0].to_entity
                ]
                if len(times) != 1 or payload(times[0].to_entity)["text"] != fields["time"]:
                    trace["rejected"].append([fid, "missing time"])
                    continue
                path.append(times[0].id)
        result[fid] = fact
        trace["paths"].append({"binding": fid, "rows": sorted(required), "edges": path})
    trace["edges"] = {k: [e.from_entity, e.type, e.to_entity] for k, e in edges.items()}
    trace["nodes"] = len(nodes)
    return result, trace
