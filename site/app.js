"use strict";
// TrialProof review explorer. All content is built with DOM text nodes; nothing from the
// data files is ever parsed as HTML.

const ARMS = ["V", "G", "F", "A"];
const ARM_SHORT = { V: "Dense", G: "Graph", F: "Full section", A: "Ablation" };
const state = { index: null, docs: {}, filters: { run: "", section: "", agree: "", key: "", review: "" }, focus: {} };

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : String(v));
    }
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

async function getJSON(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

async function loadDoc(slug) {
  if (!state.docs[slug]) state.docs[slug] = await getJSON(`data/runs/${encodeURIComponent(slug)}.json`);
  return state.docs[slug];
}

function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 2600);
}

function fmt(n, digits = 4) {
  if (n === null || n === undefined) return "n/a";
  if (typeof n === "number") return Number.isInteger(n) ? String(n) : n.toFixed(digits);
  return String(n);
}
function ratio(n) { return n === null || n === undefined ? "n/a" : Number(n).toFixed(4); }
function secs(n) { return n === null || n === undefined ? "n/a" : `${n.toFixed(1)} s`; }
function shortId(id) { return id ? id.slice(0, 8) : ""; }

function runLabel(run) {
  return h("div", { class: "runlabel" },
    h("span", { class: "tag tag-split" }, run.split),
    h("span", { class: "tag " + (run.complete ? "tag-ok" : "tag-partial") }, run.status_text),
    h("span", { class: "runlabel-id" }, run.id),
    h("span", { class: "runlabel-model" }, run.model || "model unknown"));
}

// Verdict glyphs pair an icon with text so status never depends on colour alone.
function verdictBadge(verdict) {
  const cls = verdict === "Needs review" ? "v-review" : verdict === "Entailment" ? "v-ent" : verdict === "Contradiction" ? "v-con" : "v-none";
  const glyph = verdict === "Needs review" ? "!" : verdict === "Entailment" ? "=" : verdict === "Contradiction" ? "≠" : "?";
  return h("span", { class: "verdict " + cls }, h("span", { class: "glyph", "aria-hidden": "true" }, glyph), verdict || "No valid response");
}

function keyMark(arm) {
  if (arm.correct === undefined) return h("span", { class: "muted" }, "no key");
  return arm.correct
    ? h("span", { class: "km km-yes" }, h("span", { "aria-hidden": "true" }, "✓ "), "matches key")
    : h("span", { class: "km km-no" }, h("span", { "aria-hidden": "true" }, "✗ "), arm.valid ? "differs from key" : "invalid, scored wrong");
}

// ---------- claims ----------

function allClaims() {
  const out = [];
  for (const run of state.index.runs) {
    const doc = state.docs[run.slug];
    if (!doc) continue;
    for (const c of doc.claims) out.push({ run, doc, c });
  }
  return out;
}

function passes(item) {
  const f = state.filters, c = item.c;
  if (f.run && item.run.slug !== f.run) return false;
  if (f.section && c.section !== f.section) return false;
  if (f.agree && c.agreement !== f.agree) return false;
  const arms = Object.values(c.arms);
  if (f.key === "all-right" && !arms.every((a) => a.correct)) return false;
  if (f.key === "any-wrong" && !arms.some((a) => a.correct === false)) return false;
  if (f.review === "yes" && !c.needs_review) return false;
  if (f.review === "no" && c.needs_review) return false;
  return true;
}

function select(label, key, options) {
  const id = "f-" + key;
  const sel = h("select", { id, onchange: (e) => { state.filters[key] = e.target.value; renderList(); } },
    options.map(([v, t]) => h("option", { value: v, selected: state.filters[key] === v }, t)));
  return h("label", { class: "filter", for: id }, h("span", null, label), sel);
}

function renderFilters(items) {
  const sections = [...new Set(items.map((i) => i.c.section))].sort();
  return h("form", { class: "filters", onsubmit: (e) => e.preventDefault(), "aria-label": "Filter claims" },
    select("Run", "run", [["", "All runs"], ...state.index.runs.map((r) => [r.slug, `${r.variant} (${r.predictions}/${r.expected})`])]),
    select("Section", "section", [["", "All sections"], ...sections.map((s) => [s, s])]),
    select("Arm agreement", "agree", [["", "Any"], ["agree", "All arms agree"], ["disagree", "Arms disagree"]]),
    select("Against dev key", "key", [["", "Any"], ["all-right", "Every arm matches"], ["any-wrong", "Some arm differs"]]),
    select("Review flag", "review", [["", "Any"], ["yes", "Needs review"], ["no", "No flag"]]));
}

function claimItem(item, active) {
  const c = item.c;
  const href = `#/claim/${encodeURIComponent(item.run.slug)}/${encodeURIComponent(c.uid)}`;
  return h("li", null, h("a", { class: "ci" + (active ? " ci-active" : ""), href, "aria-current": active ? "true" : null },
    h("span", { class: "ci-text" }, c.statement),
    h("span", { class: "ci-meta" }, `${c.primary}${c.secondary ? " vs " + c.secondary : ""}, ${c.section}. Run ${item.run.variant}${item.run.complete ? "" : " (partial)"}`),
    h("span", { class: "ci-arms" }, ARMS.filter((a) => c.arms[a]).map((a) => {
      const arm = c.arms[a];
      const mark = arm.correct === undefined ? "" : arm.correct ? "✓" : "✗";
      return h("span", { class: "ca " + (arm.correct ? "ca-yes" : arm.correct === false ? "ca-no" : ""), title: `${a}: ${arm.label || "invalid"}${arm.correct === undefined ? "" : arm.correct ? ", matches dev key" : ", differs from dev key"}` }, a, h("span", { "aria-hidden": "true" }, mark));
    }), c.needs_review ? h("span", { class: "ci-flag" }, "Needs review") : null)));
}

function renderList() {
  const box = document.getElementById("claimlist");
  if (!box) return;
  const items = allClaims().filter(passes);
  const cur = state.current;
  box.replaceChildren(
    h("p", { class: "count" }, `${items.length} claim${items.length === 1 ? "" : "s"} shown`),
    items.length ? h("ul", { class: "claims" }, items.map((i) => claimItem(i, cur && cur.uid === i.c.uid && cur.slug === i.run.slug)))
      : h("p", { class: "empty" }, "No stored claim matches these filters. Clear a filter to see more."));
}

async function renderClaims(slug, uid) {
  const main = document.getElementById("main");
  await Promise.all(state.index.runs.map((r) => loadDoc(r.slug)));
  const items = allClaims();
  if (!slug && items.length) {
    const first = items.find((i) => i.c.uid === "1adc970c-d433-44d0-aa09-d3834986f7a2") || items[0];
    if (window.matchMedia("(min-width: 960px)").matches) { slug = first.run.slug; uid = first.c.uid; }
  }
  state.current = slug ? { slug, uid } : null;
  const ws = h("div", { class: "workspace" + (slug ? " has-claim" : "") });
  const aside = h("aside", { class: "listpane", "aria-label": "Claims" },
    h("h1", { class: "pane-title" }, "Stored claim reviews"),
    h("p", { class: "lede" }, "Each claim from the NLI4CT 2023 dev split was checked by four retrieval arms sharing one local verifier. Pick a claim to see which source rows each arm cited."),
    renderFilters(items), h("div", { id: "claimlist" }));
  ws.append(aside);
  const detail = h("section", { class: "detail", "aria-label": "Claim review" });
  ws.append(detail);
  main.replaceChildren(ws);
  renderList();
  if (slug) {
    const doc = state.docs[slug];
    const c = doc && doc.claims.find((x) => x.uid === uid);
    if (!c) detail.append(h("p", { class: "empty" }, "That claim is not in the exported runs. Pick one from the list."));
    else renderClaim(detail, doc, c);
  }
}

function rowRef(doc, c, role, i) {
  const src = c.sources.find((s) => s.role === role);
  return src ? doc.sources[`${src.trial}|${src.section}`].rows[i] : null;
}

function chip(doc, c, r) {
  if (r.i === null || r.i === undefined) return h("span", { class: "chip chip-bad" }, "unresolved");
  const label = `${r.role === "Secondary" ? "S" : "P"}${r.i}`;
  const row = rowRef(doc, c, r.role, r.i);
  return h("a", { class: "chip", href: "#", title: row ? row.q.trim() : "", onclick: (e) => { e.preventDefault(); jumpTo(r.role, r.i); } }, label);
}

function jumpTo(role, i) {
  const el = document.getElementById(`row-${role}-${i}`);
  if (!el) return;
  el.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
  el.focus({ preventScroll: true });
}

function statementWithClauses(c, arm) {
  const s = c.statement;
  // Several clauses can share one span (e.g. one per cohort); a span with differing statuses is shown as mixed.
  const spans = new Map();
  for (const cl of (arm && arm.clauses) || []) {
    const k = `${cl.start}-${cl.end}`;
    if (!spans.has(k)) spans.set(k, { start: cl.start, end: cl.end, statuses: [] });
    spans.get(k).statuses.push(cl.status);
  }
  const parts = [];
  let pos = 0;
  for (const sp of [...spans.values()].sort((x, y) => x.start - y.start)) {
    if (sp.start < pos || sp.end > s.length || sp.end <= sp.start) continue;
    if (sp.start > pos) parts.push(s.slice(pos, sp.start));
    const uniq = [...new Set(sp.statuses)];
    const status = uniq.length === 1 ? uniq[0] : "mixed";
    parts.push(h("mark", { class: "clause cl-" + status, title: `Clause ${sp.statuses.join(" / ")}` }, s.slice(sp.start, sp.end)));
    pos = sp.end;
  }
  parts.push(s.slice(pos));
  return parts;
}

function renderClaim(box, doc, c) {
  const run = doc.run;
  const present = ARMS.filter((a) => c.arms[a]);
  const key = `${run.slug}/${c.uid}`;
  if (!state.focus[key] || !c.arms[state.focus[key]]) state.focus[key] = present.includes("G") ? "G" : present[0];
  const focus = state.focus[key];
  const arm = c.arms[focus];

  const back = h("a", { class: "back", href: "#/" }, "Back to claims");
  const head = h("header", { class: "claim-head" },
    back, runLabel(run),
    h("p", { class: "claim-ids" }, `Claim ${c.uid}. ${c.type}, ${c.section}. ${c.primary}${c.secondary ? " (primary) and " + c.secondary + " (secondary)" : ""}.`),
    h("blockquote", { class: "statement" }, statementWithClauses(c, arm)),
    h("p", { class: "statement-note" }, `Original wording. Marked spans are the clauses arm ${focus} checked; `,
      h("span", { class: "legend-sw cl-supported" }, "supported"), ", ", h("span", { class: "legend-sw cl-contradicted" }, "contradicted"), ", ", h("span", { class: "legend-sw cl-unknown" }, "unknown"), ", ", h("span", { class: "legend-sw cl-mixed" }, "mixed across cohorts"), "."),
    c.gold ? h("p", { class: "gold" }, "Official dev key: ", h("strong", null, c.gold.label), ". Shown for evaluation only; arms never saw it.") : null);

  const table = h("table", { class: "verdicts" },
    h("caption", null, "Per-arm result. The review verdict is the product signoff; the forced label is what the benchmark scores."),
    h("thead", null, h("tr", null, ["Arm", "Review verdict", "Forced label", "Against dev key", "Coverage", "Cited rows", "Latency"].map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", null, present.map((a) => {
      const x = c.arms[a];
      return h("tr", { class: a === focus ? "focus-row" : "" },
        h("th", { scope: "row" }, h("button", { class: "armbtn arm-" + a, "aria-pressed": a === focus ? "true" : "false", onclick: () => { state.focus[key] = a; renderClaim(box, doc, c); } }, h("span", { class: "armletter" }, a), " ", ARM_SHORT[a])),
        h("td", { "data-label": "Review verdict" }, verdictBadge(x.review.verdict)),
        h("td", { "data-label": "Forced label" }, x.label || "invalid"),
        h("td", { "data-label": "Against dev key" }, keyMark(x)),
        h("td", { "data-label": "Coverage" }, x.coverage),
        h("td", { class: "num", "data-label": "Cited rows" }, String(x.cited.length)),
        h("td", { class: "num", "data-label": "Latency" }, secs(x.latency_s)));
    })));

  box.replaceChildren(head,
    h("div", { class: "tablewrap" }, table),
    h("div", { class: "actions" },
      h("button", { class: "btn", onclick: () => copyNote(doc, c) }, "Copy evidence note"),
      h("span", { class: "muted" }, "Markdown with snapshot, trial IDs, citations and unresolved issues.")),
    h("div", { class: "split" },
      h("div", { class: "proofcol" }, renderProof(doc, c, focus, arm)),
      h("div", { class: "sourcecol" }, renderSources(doc, c, focus))));
}

function renderProof(doc, c, a, arm) {
  const out = [h("h2", { class: "sec-title" }, `Arm ${a}: ${doc.arm_names[a]}`)];
  const issues = arm.review.issues || [];
  out.push(h("div", { class: "review-box " + (arm.review.verdict === "Needs review" ? "rb-review" : "rb-ok") },
    verdictBadge(arm.review.verdict),
    h("p", null, arm.review.explanation || "No explanation recorded."),
    issues.length ? h("ul", { class: "issues" }, issues.map((i) => h("li", null, i))) : h("p", { class: "muted" }, "No unresolved issues recorded by the review layer.")));
  if (!arm.valid) out.push(h("p", { class: "warn" }, "This arm returned no valid grounded response. It counts as wrong in custom accuracy."));
  if (arm.missing_roles && arm.missing_roles.length) out.push(h("p", { class: "warn" }, `Missing coverage: ${arm.missing_roles.join(", ")} record has no resolved citation.`));

  out.push(h("h3", null, "Clauses and cited rows"));
  if (!arm.clauses.length) out.push(h("p", { class: "muted" }, "No clauses."));
  for (const cl of arm.clauses) {
    out.push(h("div", { class: "clausebox" },
      h("p", { class: "cl-text" }, h("span", { class: "cl-status cl-" + cl.status }, cl.status), " ", `“${cl.text}”`),
      h("p", { class: "chips" }, "Rows: ", cl.rows.length ? cl.rows.map((r) => chip(doc, c, r)) : h("span", { class: "muted" }, "none")),
      cl.missing_fields.length ? h("p", { class: "warn small" }, "Missing: " + cl.missing_fields.join("; ")) : null));
  }

  const calcs = arm.clauses.filter((cl) => cl.calculation);
  out.push(h("h3", null, "Calculations"),
    h("p", { class: "sub" }, "Computed by the shared deterministic checks from the cited rows. Separate from stored relationships."));
  if (!calcs.length) out.push(h("p", { class: "muted" }, "No calculation for this arm."));
  for (const cl of calcs) {
    const k = cl.calculation;
    out.push(h("div", { class: "calc" },
      h("span", { class: "calc-op" }, k.operation), h("span", { class: "calc-eq" }, " = "), h("strong", null, `${k.result} ${k.unit || ""}`),
      h("p", { class: "chips" }, "From rows: ", k.inputs.map((r) => chip(doc, c, r)))));
  }

  const roles = Object.keys(arm.paths || {});
  if (roles.length) {
    out.push(h("h3", null, "Graph path from HydraDB"),
      h("p", { class: "sub" }, "Stored edges this arm traversed from the shared seeds. Node IDs are truncated hashes; rows are the EVIDENCED_BY targets."));
    for (const role of roles) {
      const p = arm.paths[role];
      out.push(h("p", { class: "pathmeta" }, `${role}: ${p.paths.length} path${p.paths.length === 1 ? "" : "s"}, ${p.nodes} nodes, ${p.edge_count} edges${p.truncated ? ", truncated" : ""}${p.rejected.length ? `, ${p.rejected.length} rejected` : ""}.`));
      const shown = h("div"), more = h("details", { class: "morepaths" }, h("summary", null, `Show ${Math.max(p.paths.length - 3, 0)} more paths`));
      p.paths.forEach((path, n) => {
        const nodes = [];
        path.chain.forEach((e, idx) => {
          if (e.missing_edge) { nodes.push(h("span", { class: "pnode bad" }, "missing edge")); return; }
          if (idx === 0) nodes.push(h("span", { class: "pnode" }, h("b", null, e.from[0]), " ", e.from[1]));
          nodes.push(h("span", { class: "prel" }, e.rel), h("span", { class: "pnode" }, h("b", null, e.to[0]), " ", e.to[1]));
        });
        const ev = [...new Map(path.evidence.filter((e) => e.i !== undefined).map((e) => [`${e.role}-${e.i}`, e])).values()];
        (n < 3 ? shown : more).append(h("div", { class: "path" }, h("div", { class: "pchain" }, nodes),
          h("p", { class: "chips" }, "Evidenced by: ", ev.length ? ev.map((r) => chip(doc, c, r)) : h("span", { class: "muted" }, "none"))));
      });
      out.push(shown);
      if (p.paths.length > 3) out.push(more);
    }
  }

  if (arm.bindings.length) {
    out.push(h("h3", null, "Bindings received"),
      h("p", { class: "sub" }, "Stored facts packed into this arm's evidence, as extracted from the source rows."));
    for (const b of arm.bindings) {
      out.push(h("details", { class: "binding" },
        h("summary", null, `${b.kind} ${b.id.split(":")[1].slice(0, 10)}, ${b.role} group ${b.group ?? "n/a"}${b.fields.heading ? ", " + b.fields.heading : ""}`),
        h("dl", null, Object.entries(b.fields).flatMap(([k, v]) => [h("dt", null, k), h("dd", null, String(v))])),
        h("p", { class: "chips" }, "Rows: ", b.positions.map((i) => chip(doc, c, { role: b.role, i })))));
    }
  }

  const last = arm.attempts[arm.attempts.length - 1];
  out.push(h("details", { class: "raw" },
    h("summary", null, `Verifier output (${arm.attempts.length} attempt${arm.attempts.length === 1 ? "" : "s"}, ${arm.evidence_tokens ?? "n/a"} evidence tokens)`),
    last ? h("pre", null, last.raw || last.error || "") : h("p", null, "No attempt recorded."),
    h("p", { class: "muted small" }, arm.trace_matches_log ? "Trace file matches the terminal log line." : "Trace file missing or differs from the terminal log line.")));
  return out;
}

function renderSources(doc, c, focus) {
  const present = ARMS.filter((a) => c.arms[a]);
  const out = [h("h2", { class: "sec-title" }, "Source sections"),
    h("p", { class: "sub" }, "Full section from the frozen dev snapshot, original zero-based row indices, headings kept. ",
      h("span", { class: "lg lg-cited" }, "●"), " cited, ", h("span", { class: "lg lg-ret" }, "○"), " retrieved, ",
      h("span", { class: "lg lg-key" }, "K"), " dev key evidence row.")];
  for (const src of c.sources) {
    const sec = doc.sources[`${src.trial}|${src.section}`];
    const sets = {};
    for (const a of present) {
      const x = c.arms[a];
      sets[a] = {
        cited: new Set(x.cited.filter((r) => r.role === src.role).map((r) => r.i)),
        ret: new Set(x.retrieved.filter((r) => r.role === src.role).map((r) => r.i)),
      };
    }
    const keyRows = new Set(c.gold ? (src.role === "Primary" ? c.gold.primary_rows : c.gold.secondary_rows) : []);
    out.push(h("div", { class: "srchead" }, h("strong", null, `${src.role}: ${src.trial}`), ` ${src.section}, ${sec.rows.length} rows`,
      h("a", { class: "ext", href: `https://clinicaltrials.gov/study/${encodeURIComponent(src.trial)}`, target: "_blank", rel: "noopener noreferrer" }, "Current registry record (may have changed since the snapshot)")));
    const tbl = h("table", { class: "source" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Row"), present.map((a) => h("th", { scope: "col", class: "gcol arm-" + a + (a === focus ? " gfocus" : "") }, a)), h("th", { scope: "col", class: "gcol" }, "K"), h("th", { scope: "col" }, "Text"))),
      h("tbody", null, sec.rows.map((r) => {
        const focused = sets[focus] && sets[focus].cited.has(r.i);
        return h("tr", { id: `row-${src.role}-${r.i}`, tabindex: "-1", class: (r.h ? "hrow " : "") + (focused ? "cited-focus" : "") },
          h("td", { class: "ri" }, String(r.i)),
          present.map((a) => {
            const s = sets[a];
            const v = s.cited.has(r.i) ? "●" : s.ret.has(r.i) ? "○" : "";
            const lab = s.cited.has(r.i) ? `cited by ${a}` : s.ret.has(r.i) ? `retrieved by ${a}` : null;
            return h("td", { class: "g arm-" + a + (a === focus ? " gfocus" : ""), "aria-label": lab, title: lab }, v);
          }),
          h("td", { class: "g gk", title: keyRows.has(r.i) ? "dev key evidence row" : null }, keyRows.has(r.i) ? "K" : ""),
          h("td", { class: "rt" }, r.q));
      })));
    out.push(h("div", { class: "tablewrap" }, tbl));
  }
  return out;
}

function noteFor(doc, c) {
  const run = doc.run, snap = doc.snapshot;
  const L = [];
  L.push(`# TrialProof evidence note`, ``);
  L.push(`**Claim** (${c.uid}): "${c.statement}"`, ``);
  L.push(`- Trials: ${c.primary} (primary)${c.secondary ? `, ${c.secondary} (secondary)` : ""}`);
  L.push(`- Section: ${c.section}; type: ${c.type}`);
  L.push(`- Snapshot: NLI4CT 2023 archive sha256 ${snap.archive_sha256}; dev SQLite sha256 ${snap.dev_sqlite_sha256}; index ${snap.index}`);
  L.push(`- Run: ${run.id} (${run.split}, ${run.status_text}); verifier ${run.model}; replayed from stored artifacts`);
  if (c.gold) L.push(`- Official dev key: ${c.gold.label}`);
  L.push(``);
  for (const a of ARMS.filter((x) => c.arms[x])) {
    const x = c.arms[a];
    L.push(`## Arm ${a}: ${doc.arm_names[a]}`, ``);
    L.push(`- Review verdict: ${x.review.verdict}; forced label: ${x.label || "invalid"}; coverage: ${x.coverage}${x.correct === undefined ? "" : x.correct ? "; matches dev key" : "; differs from dev key"}`);
    if (x.review.explanation) L.push(`- Explanation: ${x.review.explanation}`);
    for (const cl of x.clauses) {
      L.push(`- Clause "${cl.text}" is ${cl.status}.`);
      if (cl.calculation) L.push(`  - Calculation: ${cl.calculation.operation} = ${cl.calculation.result} ${cl.calculation.unit || ""} from rows ${cl.calculation.inputs.map((r) => `${r.role === "Secondary" ? c.secondary : c.primary} ${c.section} row ${r.i}`).join(", ")}`);
    }
    if (x.cited.length) {
      L.push(`- Citations:`);
      for (const r of x.cited) {
        const row = rowRef(doc, c, r.role, r.i);
        L.push(`  - ${r.role === "Secondary" ? c.secondary : c.primary} ${c.section} row ${r.i}: "${row ? row.q.trim() : "unresolved"}"`);
      }
    }
    const issues = x.review.issues || [];
    L.push(issues.length ? `- Unresolved issues: ${issues.join("; ")}` : `- Unresolved issues: none recorded`);
    L.push(``);
  }
  L.push(`Research review aid requiring human signoff. Missing evidence is unknown, not proof of absence. Not for treatment decisions.`);
  return L.join("\n");
}

async function copyNote(doc, c) {
  const text = noteFor(doc, c);
  try {
    await navigator.clipboard.writeText(text);
    toast("Evidence note copied as Markdown.");
  } catch {
    const ta = h("textarea", { class: "copyfallback", readonly: true, "aria-label": "Evidence note" });
    ta.value = text;
    document.body.append(ta); ta.select();
    const ok = document.execCommand && document.execCommand("copy");
    ta.remove();
    toast(ok ? "Evidence note copied as Markdown." : "Copy blocked by the browser. Select the note text manually.");
  }
}

// ---------- benchmark ----------

function metricTable(m, arms) {
  const rows = [
    ["Correct / N", (x) => `${x.all.correct} / ${x.all.n}`],
    ["Custom accuracy", (x) => ratio(x.all.accuracy)],
    ["Evidence micro-F1", (x) => ratio(x.all.evidence_micro_f1)],
    ["Cited TP / FP / FN", (x) => `${x.all.tp} / ${x.all.fp} / ${x.all.fn}`],
    ["Retrieval recall", (x) => ratio(x.all.retrieval_recall)],
    ["Citation resolution", (x) => ratio(x.all.citation_resolution)],
    ["Official NLI F1", (x) => ratio(x.official.nli.F1)],
    ["Official evidence F1", (x) => ratio(x.official.evidence.F1)],
    ["Invalid / timeouts", (x) => `${x.all.failures} / ${x.all.timeouts}`],
    ["Mean input / output tokens", (x) => `${fmt(x.all.mean_input_tokens, 1)} / ${fmt(x.all.mean_output_tokens, 1)}`],
    ["p50 / p95 latency", (x) => `${secs(x.all.p50_seconds)} / ${secs(x.all.p95_seconds)}`],
    ["Online / build USD", (x) => `${x.all.online_usd} / ${x.all.build_usd}`],
  ];
  return h("div", { class: "tablewrap" }, h("table", { class: "metrics" },
    h("thead", null, h("tr", null, h("th", { scope: "col" }, "Metric"), arms.map((a) => h("th", { scope: "col", class: "num" }, `${a}: ${ARM_SHORT[a]}`)))),
    h("tbody", null, rows.map(([name, f]) => h("tr", null, h("th", { scope: "row" }, name), arms.map((a) => h("td", { class: "num" }, m.arms[a] ? f(m.arms[a]) : "n/a")))))));
}

function runCard(doc) {
  const run = doc.run, man = doc.manifest, rep = doc.report;
  const parts = [h("h2", null, `${run.variant} ${run.purpose ? "(" + run.purpose + ")" : ""}`), runLabel(run)];
  const set = run.setting ? `width ${run.setting.width}, top-k ${run.setting.k}, evidence ceiling ${run.setting.limit} tokens, graph depth ${run.setting.depth}, node cap ${run.setting.cap}` : "setting not recorded";
  parts.push(h("p", { class: "sub" }, `Setting: ${set}. Arms: ${run.arms.join(", ")}. Inference revision ${shortId(run.revision)}${run.runner_revision ? ", runner " + shortId(run.runner_revision) : ""}. Started ${run.started || "n/a"}${run.finished ? ", finished " + run.finished : ""}.`));
  if (run.resumed_from) parts.push(h("p", { class: "sub" }, `Resumed from ${run.resumed_from}, reusing ${run.reused_terminals} recorded terminals.`));
  if (man.graph_build) {
    const g = man.graph_build;
    parts.push(h("p", { class: "sub" }, `Graph index ${man.index}: ${g.sections} sections, ${g.facts} facts, ${g.bound} of ${g.rows} rows bound, ${g.failures.length} failed sections, ${fmt(g.seconds, 1)} s build, ${g.tokens} chat tokens.`));
  }
  if (rep && run.complete) {
    const m = rep.metrics, p = m.paired;
    parts.push(metricTable(m, run.arms));
    parts.push(h("p", null, `Paired V/G on ${p.n} claims: both correct ${p.both_correct}, both wrong ${p.both_wrong}, G only ${p.G_only}, V only ${p.V_only}. G minus V = ${p.delta_pp >= 0 ? "+" : ""}${Number(p.delta_pp).toFixed(2)} percentage points, 95% interval [${p.ci95_pp.map((v) => Number(v).toFixed(2)).join(", ")}] from ${p.components} trial components${p.unstable ? "; too few clusters, the interval is unstable" : ""}.`));
    parts.push(h("p", { class: "note" }, `This is a ${p.n}-claim diagnostic sample. It does not establish a graph advantage.`));
    parts.push(h("p", { class: "sub" }, rep.identical_replays.length
      ? `Replay check: ${rep.identical_replays.join(", ")} recomputed metrics.json byte-identical to this report (sha256 ${rep.metrics_sha256.slice(0, 16)}).`
      : "No byte-identical replay found for this report."));
    if (rep.report_md) parts.push(h("details", { class: "raw" }, h("summary", null, "Full report.md"), h("pre", null, rep.report_md)));
  } else {
    parts.push(h("p", { class: "note" }, "No headline accuracy: this run is incomplete. Per-claim results are browsable, but a partial sample is not a benchmark result."));
    parts.push(h("div", { class: "tablewrap" }, h("table", { class: "metrics" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Arm"), h("th", { scope: "col", class: "num" }, "Terminal predictions"), h("th", { scope: "col", class: "num" }, "Planned"))),
      h("tbody", null, run.arms.map((a) => h("tr", null, h("th", { scope: "row" }, `${a}: ${doc.arm_names[a]}`), h("td", { class: "num" }, String(run.per_arm[a] || 0)), h("td", { class: "num" }, String(run.claims_planned))))))));
  }
  parts.push(h("p", null, h("a", { href: `#/?run=${encodeURIComponent(run.slug)}`, onclick: (e) => { e.preventDefault(); state.filters.run = run.slug; location.hash = "#/"; } }, `Browse the ${run.claims_with_predictions} claims in this run`)));
  return h("article", { class: "runcard" }, parts);
}

async function renderBenchmark() {
  const main = document.getElementById("main");
  await Promise.all(state.index.runs.map((r) => loadDoc(r.slug)));
  main.replaceChildren(h("div", { class: "page" },
    h("h1", { class: "pane-title" }, "Benchmark status"),
    h("div", { class: "status-box" },
      h("p", null, h("strong", null, "No test result yet. "), "This explorer exports dev-split runs only. The frozen test evaluation has not been published, so nothing here says how V and G compare on test."),
      state.index.runs.map((r) => h("p", null, `${r.id}: ${r.status_text}${r.complete ? "" : r.manifest_status === "running" || r.manifest_status === "incomplete" ? `; manifest status "${r.manifest_status}"` : ""}${r.resumed_from ? `; resumed from ${r.resumed_from}` : ""}.`)),
      h("p", null, "Headline metrics appear only for complete, scored runs. Partial runs show their real denominators.")),
    state.index.runs.map((r) => runCard(state.docs[r.slug])),
    h("p", { class: "sub" }, `Exported ${state.index.generated}. Custom accuracy counts every invalid or absent prediction as wrong. Evidence micro-F1 counts unique (question, role, row) triples. The official NLI script treats any non-Entailment output as negative, so its F1 is 0 when no Entailment is predicted correctly.`)));
}

// ---------- about ----------

function renderAbout() {
  const code = (t) => h("pre", { class: "code" }, t);
  document.getElementById("main").replaceChildren(h("div", { class: "page prose" },
    h("h1", { class: "pane-title" }, "Run it live"),
    h("p", null, "This site replays stored reviews. Live checking of a new claim needs the full local stack: a HydraDB node in Docker, the SelfGraph index and the Qwen3-1.7B verifier on llama.cpp. None of that can run on a static host, so the deployed explorer shows only what those runs recorded."),
    h("h2", null, "How a claim is checked"),
    h("p", null, "TrialProof takes one claim and the named section of one or two trial records from the NLI4CT 2023 snapshot, and asks whether each cited number belongs to the cited arm, outcome and time. Four arms retrieve evidence for the same shared verifier:"),
    h("dl", { class: "armlist" },
      h("dt", null, "V"), h("dd", null, "Dense retrieval: all-MiniLM-L6-v2 windows with headings and neighbours."),
      h("dt", null, "G"), h("dd", null, "Graph traversal: SelfGraph 0.3.0 facts persisted in HydraDB 0.5.0, walked from the same seeds as V along stored edges (section, group, observation, endpoint, time) back to source rows."),
      h("dt", null, "F"), h("dd", null, "The full named section."),
      h("dt", null, "A"), h("dd", null, "Ablation: raw windows plus flat facts returned by the SDK, with no adjacency.")),
    h("p", null, "The verifier answers with a label, coverage, clauses and cited row IDs. The backend rejects unseen rows and malformed arithmetic, and a separate review layer marks a verdict Needs review when evidence is missing or a number cannot be confirmed."),
    h("h2", null, "Local setup"),
    h("p", null, "Linux x86-64, Python 3.11 to 3.13, uv, Git, Make, curl, Bubblewrap with user namespaces and a local Docker daemon. Models run on the CPU; no paid service is needed."),
    code("make setup\nmake data\nmake test\nmake doctor\nmake smoke"),
    h("p", null, "Reproduce a comparison and recompute scores from stored traces without model calls:"),
    code("make dev\nmake replay RUN=<completed-child-run-id>"),
    h("p", null, "Rebuild this explorer from your own runs:"),
    code(".venv/bin/python -m trialproof.web.export --out site <run-id> [<run-id> ...]"),
    h("h2", null, "Limits"),
    h("ul", null,
      h("li", null, "A research review aid that needs human signoff. Not for treatment decisions."),
      h("li", null, "Public NLI4CT 2023 breast cancer trial records only. Do not enter patient information."),
      h("li", null, "Missing evidence is unknown, not proof of absence. A valid row ID alone does not prove an explanation is correct."),
      h("li", null, "Source rows come from a frozen 2023 snapshot. Registry links open the current record, which may have changed."),
      h("li", null, "Results are from the dev split and small samples. They do not establish a graph advantage.")),
    h("h2", null, "Sources"),
    h("ul", null,
      h("li", null, h("a", { href: "https://github.com/ai-systems/nli4ct", rel: "noopener noreferrer" }, "NLI4CT"), " and ", h("a", { href: "https://aclanthology.org/2023.semeval-1.307/", rel: "noopener noreferrer" }, "SemEval 2023 Task 7")),
      h("li", null, h("a", { href: "https://pypi.org/project/selfgraph/0.3.0/", rel: "noopener noreferrer" }, "SelfGraph 0.3.0"), " and ", h("a", { href: "https://github.com/hydra-db/hydradb", rel: "noopener noreferrer" }, "HydraDB")),
      h("li", null, h("a", { href: "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2", rel: "noopener noreferrer" }, "all-MiniLM-L6-v2"), " and ", h("a", { href: "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF", rel: "noopener noreferrer" }, "Qwen3-1.7B GGUF"), " on llama.cpp b13171"))));
}

// ---------- router ----------

async function route() {
  const hash = location.hash || "#/";
  const parts = hash.slice(2).split("?")[0].split("/").map(decodeURIComponent);
  const page = parts[0] || "claims";
  document.querySelectorAll("[data-nav]").forEach((a) => a.setAttribute("aria-current", a.dataset.nav === (page === "claim" ? "claims" : page) ? "page" : "false"));
  try {
    if (page === "benchmark") await renderBenchmark();
    else if (page === "about") renderAbout();
    else if (page === "claim") await renderClaims(parts[1], parts[2]);
    else await renderClaims();
  } catch (err) {
    document.getElementById("main").replaceChildren(h("div", { class: "page" }, h("p", { class: "warn" }, `Could not load stored run data: ${err.message}. Reload the page; if it persists, re-run the exporter.`)));
  }
  if (page !== "claim") window.scrollTo(0, 0);
  else if (!window.matchMedia("(min-width: 960px)").matches) window.scrollTo(0, 0);
}

async function init() {
  state.index = await getJSON("data/index.json");
  const complete = state.index.runs.filter((r) => r.complete).length;
  document.getElementById("mode").replaceChildren(
    h("span", { class: "tag tag-replay" }, "Replay"),
    h("span", { class: "mode-text" }, `dev split, ${state.index.runs.length} run${state.index.runs.length === 1 ? "" : "s"}, ${complete} scored`));
  window.addEventListener("hashchange", route);
  route();
}

init().catch((err) => {
  document.getElementById("main").replaceChildren(h("div", { class: "page" }, h("p", { class: "warn" }, `Could not load data/index.json: ${err.message}`)));
});
