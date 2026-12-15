"use strict";
// TrialProof hosted demo. It replays checks recorded by the local engine and never produces a
// verdict of its own. All data is inserted as DOM text; nothing from the data files is parsed as HTML.

const ARMS = ["V", "G", "F", "A"];
const ARM_SHORT = { V: "Dense", G: "Graph", F: "Full section", A: "Ablation" };
const SECTIONS = ["Eligibility", "Intervention", "Results", "Adverse Events"];
const EXAMPLES = [
  "1adc970c-d433-44d0-aa09-d3834986f7a2",
  "43ce26e5-03fa-4e9d-b0eb-6ea356295753",
  "c7dc582a-4a58-4cb5-b980-b2d2b6a128c3",
  "7271e0db-bb82-423f-ad95-5ffa84fab97e",
  "961a956e-fece-4baa-a2ad-d3a5320bd9d2",
  "62e449ad-16b3-479d-94a5-ffc435b5e99c",
];
const HISTORY_KEY = "trialproof.history.v1";
const NCT = /^NCT\d{8}$/;
const MAX_CLAIM = 1000;
const state = { index: null, checks: {}, runs: {}, arm: "G", tab: "evidence", busy: false, form: { primary: "", secondary: "", section: "", claim: "", compare: false } };

// ---------- helpers ----------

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
const SVGNS = "http://www.w3.org/2000/svg";
function s(tag, attrs, ...kids) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, String(v));
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined) el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return el;
}

async function getJSON(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}
async function loadCheck(uid) {
  if (!state.checks[uid]) state.checks[uid] = await getJSON(`data/checks/${encodeURIComponent(uid)}.json`);
  return state.checks[uid];
}
async function loadRun(slug) {
  if (!state.runs[slug]) state.runs[slug] = await getJSON(`data/runs/${encodeURIComponent(slug)}.json`);
  return state.runs[slug];
}

function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 2600);
}
const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const secs = (n) => (n === null || n === undefined ? "n/a" : `${Number(n).toFixed(1)} s`);
const ratio = (n) => (n === null || n === undefined ? "n/a" : Number(n).toFixed(4));
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
function norm(t) {
  return (t || "").toLowerCase().replace(/[‘’]/g, "'").replace(/[^a-z0-9%.<>=']+/g, " ").replace(/\s+/g, " ").replace(/[ .]+$/, "").trim();
}
function words(t) { return new Set(norm(t).split(" ").filter((w) => w.length > 2)); }
function similarity(a, b) {
  const A = words(a), B = words(b);
  if (!A.size || !B.size) return 0;
  let n = 0;
  for (const w of A) if (B.has(w)) n++;
  return n / (A.size + B.size - n);
}

// Reviewer language for the recorded review decision. The exporter already maps it; this only styles it.
const VERDICT = {
  Supported: { cls: "vd-sup", glyph: "✓", line: "The cited source rows support this claim." },
  Contradicted: { cls: "vd-con", glyph: "✗", line: "The cited source rows contradict this claim." },
  "Needs review": { cls: "vd-rev", glyph: "!", line: "The engine could not ground every part of this claim. A reviewer must resolve the open issues." },
};
function reviewerVerdict(arm) {
  if (!arm || !arm.valid) return "Needs review";
  return { Entailment: "Supported", Contradiction: "Contradicted" }[arm.review.verdict] || "Needs review";
}

// ---------- history ----------

function history() {
  try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || []; } catch { return []; }
}
function pushHistory(chk) {
  const list = history().filter((x) => x.uid !== chk.uid);
  list.unshift({ uid: chk.uid, statement: chk.statement, verdict: chk.verdict, trial: chk.primary, at: new Date().toISOString() });
  try { localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, 20))); } catch { /* storage full or disabled */ }
  renderHistory();
}
function renderHistory() {
  const box = document.getElementById("history");
  if (!box) return;
  const list = history();
  box.replaceChildren(
    h("div", { class: "side-head" }, h("h2", null, "This session"),
      list.length ? h("button", { class: "linkbtn", type: "button", onclick: () => { localStorage.removeItem(HISTORY_KEY); renderHistory(); } }, "Clear") : null),
    list.length
      ? h("ol", { class: "hist" }, list.map((x) => h("li", null, h("a", { href: `#/check/${encodeURIComponent(x.uid)}`, class: "hist-item" },
          h("span", { class: "hist-v " + (VERDICT[x.verdict] || VERDICT["Needs review"]).cls }, x.verdict),
          h("span", { class: "hist-t" }, x.statement),
          h("span", { class: "hist-m" }, `${x.trial}, ${new Date(x.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`)))))
      : h("p", { class: "muted small" }, "Checks you run appear here. They stay in this browser only."));
}

// ---------- check form ----------

function trialOptions() {
  const set = new Set();
  for (const c of state.index.checks) { set.add(c.primary); if (c.secondary) set.add(c.secondary); }
  return [...set].sort();
}

function renderForm() {
  const f = state.form;
  const trials = trialOptions();
  const err = h("p", { class: "formerr", id: "formerr", role: "alert" });
  const claim = h("textarea", { id: "claim", name: "claim", rows: 5, maxlength: MAX_CLAIM, required: true, placeholder: "e.g. Event-free survival at 5 years differs by 13.2% between the two cohorts", oninput: (e) => { f.claim = e.target.value; } });
  claim.value = f.claim;
  const prim = h("input", { id: "primary", name: "primary", list: "trial-list", autocomplete: "off", spellcheck: "false", required: true, placeholder: "NCT00000000", value: f.primary, oninput: (e) => { f.primary = e.target.value.trim().toUpperCase(); } });
  const sec = h("input", { id: "secondary", name: "secondary", list: "trial-list", autocomplete: "off", spellcheck: "false", placeholder: "NCT00000000", value: f.secondary, oninput: (e) => { f.secondary = e.target.value.trim().toUpperCase(); } });
  const secWrap = h("div", { class: "field", id: "secwrap", hidden: !f.compare }, h("label", { for: "secondary" }, "Secondary trial"), sec);
  const form = h("form", { class: "checkform", novalidate: true, onsubmit: (e) => { e.preventDefault(); submitCheck(); } },
    h("h1", { class: "form-title" }, "New check"),
    h("datalist", { id: "trial-list" }, trials.map((t) => h("option", { value: t }))),
    h("div", { class: "field" }, h("label", { for: "primary" }, "Trial"), prim,
      h("p", { class: "hint" }, `${trials.length} trials have recorded checks in this demo.`)),
    h("label", { class: "checkline" }, h("input", { type: "checkbox", checked: f.compare, onchange: (e) => { f.compare = e.target.checked; secWrap.hidden = !f.compare; if (!f.compare) f.secondary = ""; } }), "Compare with a second trial"),
    secWrap,
    h("div", { class: "field" }, h("label", { for: "section" }, "Section"),
      h("select", { id: "section", name: "section", required: true, onchange: (e) => { f.section = e.target.value; } },
        h("option", { value: "", selected: !f.section }, "Choose a section"),
        SECTIONS.map((x) => h("option", { value: x, selected: f.section === x }, x)))),
    h("div", { class: "field" }, h("label", { for: "claim" }, "Claim"), claim),
    err,
    h("button", { class: "btn btn-primary", type: "submit", id: "checkbtn" }, "Check claim"));
  return form;
}

function renderExamples() {
  const ids = EXAMPLES.filter((u) => state.index.checks.some((c) => c.uid === u));
  const list = ids.length ? ids.map((u) => state.index.checks.find((c) => c.uid === u)) : state.index.checks.slice(0, 6);
  return h("div", { class: "examples" }, h("h2", null, "Try an example"),
    h("ul", { class: "chips-ex" }, list.map((c) => h("li", null, h("button", { type: "button", class: "exchip", onclick: () => useExample(c) },
      h("span", { class: "ex-t" }, c.statement), h("span", { class: "ex-m" }, `${c.primary}${c.secondary ? " + " + c.secondary : ""}, ${c.section}`))))));
}

function fillForm(c) {
  Object.assign(state.form, { primary: c.primary, secondary: c.secondary || "", compare: !!c.secondary, section: c.section, claim: c.statement });
  const side = document.getElementById("formbox");
  if (side) side.replaceChildren(renderForm());
}

function useExample(c) {
  fillForm(c);
  submitCheck();
}

function findMatch(f) {
  const n = norm(f.claim);
  return state.index.checks.find((c) => c.primary === f.primary && (c.secondary || "") === (f.compare ? f.secondary : "") && c.section === f.section && norm(c.statement) === n);
}

async function submitCheck() {
  if (state.busy) return;
  const f = state.form;
  const err = document.getElementById("formerr");
  const problems = [];
  if (!NCT.test(f.primary)) problems.push("Enter a trial ID in the form NCT followed by 8 digits.");
  if (f.compare && !NCT.test(f.secondary)) problems.push("Enter the secondary trial ID, or untick the comparison.");
  if (f.compare && f.secondary === f.primary) problems.push("The secondary trial must differ from the primary trial.");
  if (!f.section) problems.push("Choose the section the claim refers to.");
  if (!f.claim.trim()) problems.push("Enter the claim to check.");
  if (err) err.textContent = problems.join(" ");
  if (problems.length) return;
  const match = findMatch(f);
  const box = document.getElementById("result");
  if (!match) { renderNoMatch(box, f); return; }
  state.busy = true;
  const btn = document.getElementById("checkbtn");
  if (btn) { btn.disabled = true; btn.textContent = "Checking…"; }
  try {
    const chk = await loadCheck(match.uid);
    state.arm = "G"; state.tab = "evidence";
    await playSteps(box, chk);
    renderResult(box, chk);
    pushHistory(chk);
    state.silent = true;
    location.hash = `#/check/${encodeURIComponent(chk.uid)}`;
  } finally {
    state.busy = false;
    const b = document.getElementById("checkbtn");
    if (b) { b.disabled = false; b.textContent = "Check claim"; }
  }
}

function renderNoMatch(box, f) {
  const sameTrial = state.index.checks.filter((c) => c.primary === f.primary || c.secondary === f.primary);
  const ranked = sameTrial.map((c) => ({ c, score: similarity(c.statement, f.claim) + (c.section === f.section ? 0.2 : 0) })).sort((a, b) => b.score - a.score).slice(0, 4);
  box.replaceChildren(h("div", { class: "nomatch" },
    h("h2", null, "No recorded check for this claim"),
    h("p", null, "This hosted demo replays checks recorded on the NLI4CT dev snapshot. New claims run on the local engine (HydraDB + verifier); see ", h("a", { href: "#/local" }, "Run locally"), ". No verdict is shown, because none was recorded for this exact claim, trial and section."),
    ranked.length
      ? [h("h3", null, `Closest recorded claims for ${f.primary}`), h("ul", { class: "chips-ex" }, ranked.map(({ c }) => h("li", null, h("button", { type: "button", class: "exchip", onclick: () => useExample(c) },
          h("span", { class: "ex-t" }, c.statement), h("span", { class: "ex-m" }, `${c.primary}${c.secondary ? " + " + c.secondary : ""}, ${c.section}`)))))]
      : h("p", { class: "muted" }, `No checks were recorded for ${f.primary}. Pick a trial from the list, or try an example.`)));
  box.focus();
}

// ---------- step replay ----------

async function playSteps(box, chk) {
  const g = chk.arms.G;
  const npaths = Object.values(g.paths || {}).reduce((n, p) => n + p.paths.length, 0);
  const nodes = Object.values(g.paths || {}).reduce((n, p) => n + (p.nodes || 0), 0);
  const usage = g.attempts.reduce((u, a) => ({ i: u.i + ((a.usage && a.usage.inputs) || 0), o: u.o + ((a.usage && a.usage.outputs) || 0) }), { i: 0, o: 0 });
  const issues = (g.review.issues || []).length;
  const steps = [
    ["Retrieve seed rows (dense)", `${plural(g.seeds.length, "seed")} from MiniLM, ${plural(g.retrieved.length, "row")} in scope`],
    ["Traverse HydraDB graph", `${plural(npaths, "path")}, ${plural(g.bindings.length, "binding")}, ${plural(nodes, "node")} visited`],
    ["Verify with Qwen3-1.7B", `${usage.i} input and ${usage.o} output tokens, ${plural(g.attempts.length, "attempt")}`],
    ["Review: grounding and coverage checks", `${plural(g.cited.length, "cited row")} resolved, ${plural(issues, "open issue")}`],
  ];
  // Total replay time scales with the recorded latency, bounded to 2 to 4 seconds.
  const total = reduced() ? 400 : Math.min(4000, Math.max(2000, 1500 + (g.latency_s || 0) * 60));
  const share = [0.2, 0.3, 0.35, 0.15];
  const items = steps.map(([t, d]) => h("li", { class: "step" }, h("span", { class: "step-ic", "aria-hidden": "true" }), h("span", { class: "step-t" }, t), h("span", { class: "step-d" }, d)));
  box.replaceChildren(h("div", { class: "steps-wrap" },
    h("p", { class: "steps-head" }, `Replaying the recorded check. The original run took ${secs(g.latency_s)} on a local CPU.`),
    h("p", { class: "steps-claim" }, chk.statement),
    h("ol", { class: "steps" }, items)));
  if (!window.matchMedia("(min-width: 960px)").matches) box.scrollIntoView({ block: "start", behavior: reduced() ? "auto" : "smooth" });
  for (let i = 0; i < items.length; i++) {
    items[i].classList.add("running");
    items[i].setAttribute("aria-current", "step");
    await wait(total * share[i]);
    items[i].classList.remove("running");
    items[i].removeAttribute("aria-current");
    items[i].classList.add("done");
  }
  await wait(reduced() ? 0 : 250);
}

// ---------- result ----------

function rowRef(chk, role, i) {
  const src = chk.sources.find((x) => x.role === role);
  return src ? chk.source_sections[`${src.trial}|${src.section}`].rows[i] : null;
}
function trialOf(chk, role) { return role === "Secondary" ? chk.secondary : chk.primary; }

function chip(chk, r) {
  if (r.i === null || r.i === undefined) return h("span", { class: "chip chip-bad" }, "unresolved");
  const row = rowRef(chk, r.role, r.i);
  const label = `${chk.secondary ? (r.role === "Secondary" ? "S" : "P") + " " : ""}row ${r.i}`;
  return h("button", { type: "button", class: "chip", title: row ? row.q.trim() : "", onclick: () => jumpTo(r.role, r.i) }, label);
}

function jumpTo(role, i) {
  const el = document.getElementById(`row-${role}-${i}`);
  if (!el) return;
  el.scrollIntoView({ behavior: reduced() ? "auto" : "smooth", block: "center" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
  el.focus({ preventScroll: true });
}

function claimSpans(chk, arm) {
  const st = chk.statement;
  const spans = new Map();
  for (const cl of (arm && arm.clauses) || []) {
    const k = `${cl.start}-${cl.end}`;
    if (!spans.has(k)) spans.set(k, { start: cl.start, end: cl.end, statuses: [] });
    spans.get(k).statuses.push(cl.status);
  }
  const parts = [];
  let pos = 0;
  for (const sp of [...spans.values()].sort((a, b) => a.start - b.start)) {
    if (sp.start < pos || sp.end > st.length || sp.end <= sp.start) continue;
    if (sp.start > pos) parts.push(st.slice(pos, sp.start));
    const u = [...new Set(sp.statuses)];
    const status = u.length === 1 ? u[0] : "mixed";
    parts.push(h("mark", { class: "span sp-" + status, title: `Checked span: ${sp.statuses.join(" / ")}` }, st.slice(sp.start, sp.end)));
    pos = sp.end;
  }
  parts.push(st.slice(pos));
  return parts;
}

function recordedBadge(chk) {
  const r = chk.run, m = chk.model, hw = chk.hardware;
  return h("details", { class: "recbadge" },
    h("summary", null, `Recorded run · ${r.split} · ${r.id}`),
    h("dl", null,
      h("dt", null, "Run"), h("dd", null, `${r.id} (${r.status_text})`),
      h("dt", null, "Verifier"), h("dd", null, `${m.model} on ${m.server}, ${m.provider}, temperature ${m.temperature}`),
      h("dt", null, "Engine arm"), h("dd", null, chk.arm_names.G),
      h("dt", null, "Hardware"), h("dd", null, `${hw.hardware || "n/a"}, ${hw.threads || "?"} threads`),
      h("dt", null, "Snapshot"), h("dd", null, `NLI4CT 2023 archive ${chk.snapshot.archive_sha256.slice(0, 16)}, dev SQLite ${chk.snapshot.dev_sqlite_sha256.slice(0, 16)}, index ${chk.snapshot.index}`),
      h("dt", null, "Recorded"), h("dd", null, `${r.started || "n/a"}${r.finished ? " to " + r.finished : ""}`),
      (r.operator_notes || []).length ? [h("dt", null, "Operator note"), h("dd", null, r.operator_notes.join(" "))] : null,
      chk.gold ? [h("dt", null, "Dev answer key"), h("dd", null, `${chk.gold.label} (public dev key, shown for evaluation only)`)] : null));
}

function renderResult(box, chk) {
  const arm = chk.arms[state.arm] || chk.arms.G;
  const verdict = state.arm === "G" ? chk.verdict : reviewerVerdict(arm);
  const v = VERDICT[verdict];
  const issues = arm.review.issues || [];
  const card = h("section", { class: "verdict-card " + v.cls, "aria-label": "Verdict" },
    h("div", { class: "vc-main" },
      h("span", { class: "vc-glyph", "aria-hidden": "true" }, v.glyph),
      h("div", null,
        h("p", { class: "vc-word" }, verdict),
        h("p", { class: "vc-line" }, verdict === "Needs review" && issues.length ? `${v.line} ${plural(issues.length, "open issue")} below.` : v.line))),
    h("p", { class: "vc-expl" }, arm.review.explanation || ""),
    h("p", { class: "vc-meta" }, `Benchmark label (forced): ${arm.label || "invalid"}. Coverage: ${arm.coverage}. ${plural(arm.cited.length, "cited row")}.`,
      state.arm !== "G" ? h("span", { class: "vc-arm" }, ` Showing the ${ARM_SHORT[state.arm].toLowerCase()} retrieval arm, not the default graph engine.`) : null));

  const head = h("header", { class: "res-head" },
    h("div", { class: "res-top" }, h("p", { class: "res-trials" }, `${chk.primary}${chk.secondary ? " compared with " + chk.secondary : ""}, ${chk.section}`), recordedBadge(chk)),
    h("blockquote", { class: "claim" }, claimSpans(chk, arm)),
    h("p", { class: "claim-legend" }, "Checked spans: ", h("span", { class: "span sp-supported" }, "supported"), " ", h("span", { class: "span sp-contradicted" }, "contradicted"), " ", h("span", { class: "span sp-unknown" }, "unknown"), " ", h("span", { class: "span sp-mixed" }, "differs by cohort")));

  const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": "Result views" },
    [["evidence", "Evidence"], ["compare", "Compare retrieval"]].map(([k, t]) => h("button", { role: "tab", type: "button", id: `tab-${k}`, "aria-selected": state.tab === k ? "true" : "false", "aria-controls": "tabpanel", tabindex: state.tab === k ? "0" : "-1",
      onclick: () => { state.tab = k; renderResult(box, chk); document.getElementById(`tab-${k}`).focus(); },
      onkeydown: (e) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { state.tab = state.tab === "evidence" ? "compare" : "evidence"; renderResult(box, chk); document.getElementById(`tab-${state.tab}`).focus(); } } }, t)));
  const panel = h("div", { id: "tabpanel", role: "tabpanel", "aria-labelledby": `tab-${state.tab}` },
    state.tab === "evidence" ? evidenceView(chk, arm) : compareView(box, chk));
  box.replaceChildren(head, card, actionsBar(chk), tabs, panel);
  if (state.tab === "evidence") requestAnimationFrame(() => drawGraph(chk, arm));
}

function actionsBar(chk) {
  const links = [chk.primary, chk.secondary].filter(Boolean).map((t) => h("a", { class: "btn btn-ghost", href: `https://clinicaltrials.gov/study/${encodeURIComponent(t)}`, target: "_blank", rel: "noopener noreferrer", title: "Current registry record; it may have changed since the 2023 snapshot" }, `Open source record ${t}`));
  return h("div", { class: "actions" },
    h("button", { type: "button", class: "btn", onclick: () => copyNote(chk) }, "Copy evidence note"),
    h("button", { type: "button", class: "btn btn-ghost", onclick: () => downloadNote(chk) }, "Download .md"),
    links);
}

function evidenceView(chk, arm) {
  const calcs = arm.clauses.filter((c) => c.calculation);
  const issues = arm.review.issues || [];
  const side = h("div", { class: "ev-side" },
    h("section", null, h("h3", null, "Citations by clause"),
      arm.clauses.length ? arm.clauses.map((cl) => h("div", { class: "clause" },
        h("p", { class: "cl-head" }, h("span", { class: "cl-st sp-" + cl.status }, cl.status), " ", h("q", null, cl.text)),
        h("p", { class: "chips" }, cl.rows.length ? cl.rows.map((r) => chip(chk, r)) : h("span", { class: "muted" }, "no rows cited")),
        cl.missing_fields.length ? h("p", { class: "miss" }, "Missing: " + cl.missing_fields.join("; ")) : null))
        : h("p", { class: "muted" }, "No clause was grounded.")),
    h("section", null, h("h3", null, "Calculations"),
      calcs.length ? calcs.map((cl) => h("div", { class: "calc" },
        h("p", null, h("span", { class: "calc-op" }, cl.calculation.operation), " = ", h("strong", null, `${cl.calculation.result} ${cl.calculation.unit || ""}`)),
        h("p", { class: "chips" }, "from ", cl.calculation.inputs.map((r) => chip(chk, r)))))
        : h("p", { class: "muted" }, "No calculation was needed or recorded."),
      h("p", { class: "hint" }, "Computed by the shared deterministic checks, separate from stored graph facts.")),
    h("section", null, h("h3", null, "Unresolved issues"),
      issues.length ? h("ul", { class: "issues" }, issues.map((i) => h("li", null, i))) : h("p", { class: "muted" }, "None recorded by the review layer."),
      arm.missing_roles && arm.missing_roles.length ? h("p", { class: "miss" }, `Missing coverage: ${arm.missing_roles.join(", ")} record has no resolved citation.`) : null,
      h("p", { class: "hint" }, "Missing evidence is unknown, not proof of absence.")));
  return [h("div", { class: "ev-grid" }, h("div", { class: "doc" }, docViewer(chk, arm)), side),
    h("section", { class: "graphbox" }, h("h3", null, "Graph path"),
      h("p", { class: "hint" }, arm.arm === "G" ? "Stored HydraDB edges the graph arm traversed from the shared seeds. Labels come from the stored fact; hover a node for its type and ID." : "Only the graph arm traverses stored edges. Switch to the graph arm in Compare retrieval to see its path."),
      h("div", { id: "graph", class: "graph" }))];
}

function docViewer(chk, arm) {
  const out = [];
  for (const src of chk.sources) {
    const sec = chk.source_sections[`${src.trial}|${src.section}`];
    const cited = new Set(arm.cited.filter((r) => r.role === src.role).map((r) => r.i));
    out.push(h("div", { class: "doc-head" },
      h("p", { class: "doc-title" }, `${src.trial}`, h("span", { class: "doc-sec" }, ` ${src.section}`)),
      h("p", { class: "doc-meta" }, `${src.role} record, ${plural(sec.rows.length, "row")}, ${cited.size} cited. Frozen 2023 snapshot, original row numbers.`)));
    out.push(h("ol", { class: "doc-rows", start: 0, "aria-label": `${src.trial} ${src.section} source rows` }, sec.rows.map((r) =>
      h("li", { id: `row-${src.role}-${r.i}`, tabindex: "-1", class: (r.h ? "is-h " : "") + (cited.has(r.i) ? "is-cited" : "") },
        h("span", { class: "rn", "aria-hidden": "true" }, String(r.i)),
        h("span", { class: "rq" }, r.q.replace(/^\s+/, "")),
        cited.has(r.i) ? h("span", { class: "sr" }, " (cited)") : null))));
  }
  return out;
}

// SVG path view: one lane per traversed path, shared nodes merged, columns by hop.
function drawGraph(chk, arm) {
  const box = document.getElementById("graph");
  if (!box) return;
  const all = [];
  for (const [role, p] of Object.entries(arm.paths || {})) for (const path of p.paths) all.push({ role, path });
  if (!all.length) { box.replaceChildren(h("p", { class: "muted" }, arm.arm === "G" ? "No graph path was recorded for this check." : "")); return; }
  const used = new Set(arm.clauses.flatMap((c) => c.binding_ids || []));
  all.sort((a, b) => (used.has(b.path.binding) ? 1 : 0) - (used.has(a.path.binding) ? 1 : 0));
  const lanes = all.slice(0, 5);
  const vertical = box.clientWidth < 640;
  const cols = Math.max(...lanes.map((l) => l.path.nodes.length));
  const GX = vertical ? 0 : 60, GY = vertical ? 40 : 14, NH = 58;
  const NW = vertical ? Math.min(box.clientWidth - 24, 320) : Math.max(140, Math.min(210, Math.floor((box.clientWidth - 16 - (cols - 1) * GX) / cols)));
  const nodes = new Map(), edges = new Map();
  lanes.forEach((l, li) => {
    l.path.nodes.forEach((n, ci) => {
      const id = `${l.role}:${n.kind}:${n.hash}`;
      if (!nodes.has(id)) nodes.set(id, { ...n, ci, lanes: [] });
      nodes.get(id).lanes.push(li);
      if (ci > 0) {
        const p = l.path.nodes[ci - 1];
        edges.set(`${l.role}:${p.kind}:${p.hash}>${id}`, { from: `${l.role}:${p.kind}:${p.hash}`, to: id, rel: n.rel });
      }
    });
  });
  const pos = (n) => {
    const lane = n.lanes.reduce((a, b) => a + b, 0) / n.lanes.length;
    return { x: 8 + n.ci * (NW + GX), y: 8 + lane * (NH + GY) };
  };
  if (vertical) {
    // Stack lanes one after another in narrow layouts.
    let y = 8;
    lanes.forEach((l, li) => {
      l.path.nodes.forEach((n, ci) => {
        const node = nodes.get(`${l.role}:${n.kind}:${n.hash}`);
        if (node.vy === undefined) { node.vy = y; y += NH + GY; }
      });
      y += 12;
    });
    nodes.forEach((n) => { n.p = { x: 12, y: n.vy }; });
  } else nodes.forEach((n) => { n.p = pos(n); });
  const W = vertical ? NW + 24 : 16 + cols * NW + (cols - 1) * GX;
  const H = Math.max(...[...nodes.values()].map((n) => n.p.y)) + NH + 8;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": `Graph path: ${lanes.length} of ${all.length} traversed paths` });
  svg.append(s("defs", {}, s("marker", { id: "arr", viewBox: "0 0 8 8", refX: 7, refY: 4, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, s("path", { d: "M0,0 L8,4 L0,8 z", class: "g-arrow" }))));
  for (const e of edges.values()) {
    const a = nodes.get(e.from).p, b = nodes.get(e.to).p;
    let d, lx, ly;
    if (vertical) {
      const x1 = a.x + 18, y1 = a.y + NH, y2 = b.y;
      d = `M${x1},${y1} C${x1 - 14},${(y1 + y2) / 2} ${x1 - 14},${(y1 + y2) / 2} ${x1},${y2 - 1}`;
      lx = x1 + 10; ly = (y1 + y2) / 2 + 4;
    } else {
      const x1 = a.x + NW, y1 = a.y + NH / 2, x2 = b.x, y2 = b.y + NH / 2;
      d = `M${x1},${y1} C${x1 + GX / 2},${y1} ${x2 - GX / 2},${y2} ${x2 - 1},${y2}`;
      lx = (x1 + x2) / 2; ly = Math.min(y1, y2) - 6;
    }
    svg.append(s("path", { d, class: "g-edge", "marker-end": "url(#arr)" }));
    svg.append(s("text", { x: lx, y: ly, class: "g-rel", "text-anchor": vertical ? "start" : "middle" }, e.rel || ""));
  }
  const KIND = { section: "Trial section", group: "Arm / group", observation: "Value", endpoint: "Outcome", timepoint: "Time", event: "Event", regimen: "Regimen", phase: "Phase", criterion: "Criterion", concept: "Concept" };
  // Two-line word wrap; the full label stays in the node's title.
  const wrap2 = (t, n) => {
    const out = [""];
    let cut = false;
    for (const w of t.split(/\s+/)) {
      const cur = out[out.length - 1];
      if ((cur + " " + w).trim().length <= n) out[out.length - 1] = (cur + " " + w).trim();
      else if (out.length < 2) out.push(w);
      else { cut = true; break; }
    }
    return out.filter(Boolean).map((l, i, a) => (l.length > n || (cut && i === a.length - 1) ? l.slice(0, n - 1).trimEnd() + "…" : l));
  };
  for (const n of nodes.values()) {
    const label = n.label || `${n.kind} ${n.hash}`;
    const lines = wrap2(label, Math.floor((NW - 16) / 6.6));
    svg.append(s("g", { class: "g-node g-" + n.kind, transform: `translate(${n.p.x},${n.p.y})` },
      s("title", {}, `${KIND[n.kind] || n.kind}: ${label} (${n.kind}:${n.hash}…)`),
      s("rect", { width: NW, height: NH, rx: 4 }),
      s("text", { x: 8, y: 15, class: "g-kind" }, KIND[n.kind] || n.kind),
      lines.map((t, i) => s("text", { x: 8, y: 32 + i * 15, class: "g-label" }, t))));
  }
  box.replaceChildren(h("div", { class: "graph-scroll" }, svg));
  if (all.length > lanes.length) box.append(h("p", { class: "hint" }, `Showing ${lanes.length} of ${all.length} traversed paths, cited facts first.`));
}

function compareView(box, chk) {
  const present = ARMS.filter((a) => chk.arms[a]);
  return h("div", { class: "compare" },
    h("p", { class: "hint" }, "The same claim, recorded with four retrieval strategies feeding one shared verifier. The graph arm is the default engine. The forced label is what the benchmark scores; the review verdict is what a reviewer sees."),
    h("div", { class: "tablewrap" }, h("table", { class: "cmp" },
      h("thead", null, h("tr", null, ["Retrieval", "Review verdict", "Forced label", "Coverage", "Cited rows", "Recorded time", ""].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", null, present.map((a) => {
        const x = chk.arms[a], vv = reviewerVerdict(x);
        return h("tr", { class: a === state.arm ? "cur" : "" },
          h("th", { scope: "row" }, h("span", { class: "armtag arm-" + a }, a), ` ${chk.arm_names[a]}`),
          h("td", { "data-label": "Review verdict" }, h("span", { class: "vtag " + VERDICT[vv].cls }, h("span", { "aria-hidden": "true" }, VERDICT[vv].glyph + " "), vv)),
          h("td", { "data-label": "Forced label" }, x.label || "invalid"),
          h("td", { "data-label": "Coverage" }, x.coverage),
          h("td", { "data-label": "Cited rows", class: "num" }, String(x.cited.length)),
          h("td", { "data-label": "Recorded time", class: "num" }, secs(x.latency_s)),
          h("td", null, h("button", { type: "button", class: "linkbtn", "aria-pressed": a === state.arm ? "true" : "false", onclick: () => { state.arm = a; state.tab = "evidence"; renderResult(box, chk); } }, a === state.arm ? "Showing" : "Show evidence")));
      })))),
    ARMS.filter((a) => !chk.arms[a]).length ? h("p", { class: "hint" }, `Not yet recorded for this claim: ${ARMS.filter((a) => !chk.arms[a]).map((a) => ARM_SHORT[a]).join(", ")}.`) : null,
    h("p", { class: "hint" }, "Arms disagreeing is a reason to look closer, not a vote. See Evaluation for measured accuracy and its sample size."));
}

// ---------- evidence note ----------

function noteFor(chk) {
  const g = chk.arms[state.arm] || chk.arms.G;
  const verdict = state.arm === "G" ? chk.verdict : reviewerVerdict(g);
  const L = [`# TrialProof evidence note`, ``, `**Claim:** "${chk.statement}"`, ``, `**Verdict:** ${verdict} (forced benchmark label: ${g.label || "invalid"}; coverage: ${g.coverage})`];
  if (g.review.explanation) L.push(``, g.review.explanation);
  L.push(``, `- Trials: ${chk.primary} (primary)${chk.secondary ? `, ${chk.secondary} (secondary)` : ""}`, `- Section: ${chk.section}`,
    `- Snapshot: NLI4CT 2023 archive sha256 ${chk.snapshot.archive_sha256}; dev SQLite sha256 ${chk.snapshot.dev_sqlite_sha256}; index ${chk.snapshot.index}`,
    `- Recorded run: ${chk.run.id} (${chk.run.split}, ${chk.run.status_text}); verifier ${chk.model.model}; retrieval ${chk.arm_names[g.arm]}`, ``, `## Citations`, ``);
  if (!g.cited.length) L.push(`None resolved.`);
  for (const r of g.cited) {
    const row = rowRef(chk, r.role, r.i);
    L.push(`- ${trialOf(chk, r.role)} ${chk.section}, row ${r.i}: "${row ? row.q.trim() : "unresolved"}"`);
  }
  const calcs = g.clauses.filter((c) => c.calculation);
  if (calcs.length) {
    L.push(``, `## Calculations`, ``);
    for (const c of calcs) L.push(`- ${c.calculation.operation} = ${c.calculation.result} ${c.calculation.unit || ""} from ${c.calculation.inputs.map((r) => `${trialOf(chk, r.role)} row ${r.i}`).join(", ")} (clause "${c.text}", ${c.status})`);
  }
  L.push(``, `## Unresolved issues`, ``);
  const issues = g.review.issues || [];
  L.push(...(issues.length ? issues.map((i) => `- ${i}`) : [`- None recorded by the review layer.`]));
  if (g.missing_roles && g.missing_roles.length) L.push(`- Missing coverage: ${g.missing_roles.join(", ")}`);
  L.push(``, `Research review aid requiring human signoff. Missing evidence is unknown, not proof of absence. Not for treatment decisions.`);
  return L.join("\n");
}
async function copyNote(chk) {
  const text = noteFor(chk);
  try { await navigator.clipboard.writeText(text); toast("Evidence note copied as Markdown."); }
  catch {
    const ta = h("textarea", { class: "offscreen", readonly: true, "aria-hidden": "true" });
    ta.value = text; document.body.append(ta); ta.select();
    const ok = document.execCommand && document.execCommand("copy");
    ta.remove();
    toast(ok ? "Evidence note copied as Markdown." : "Copy was blocked by the browser. Use Download .md instead.");
  }
}
function downloadNote(chk) {
  const url = URL.createObjectURL(new Blob([noteFor(chk)], { type: "text/markdown" }));
  const a = h("a", { href: url, download: `trialproof-${chk.primary}-${chk.uid.slice(0, 8)}.md` });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast("Evidence note downloaded.");
}

// ---------- pages ----------

function workspace() {
  const result = h("section", { class: "result", id: "result", tabindex: "-1", "aria-live": "polite", "aria-label": "Check result" });
  document.getElementById("main").replaceChildren(h("div", { class: "ws" },
    h("aside", { class: "side", "aria-label": "Check input" }, h("div", { id: "formbox" }, renderForm()), renderExamples(), h("div", { id: "history", class: "historybox" })),
    result));
  renderHistory();
  return result;
}

function intro(box) {
  const n = state.index.checks.length;
  const verdicts = state.index.checks.reduce((m, c) => ((m[c.verdict] = (m[c.verdict] || 0) + 1), m), {});
  box.replaceChildren(h("div", { class: "intro" },
    h("h2", null, "Does the number belong to the cited arm, outcome and time?"),
    h("p", null, "Enter a claim about a breast cancer trial and the record section it cites. TrialProof finds the source rows, follows the trial's stored structure from arm to outcome to value, and has a local model check each part. You get a verdict, the exact rows behind it, and anything a reviewer still has to resolve."),
    h("p", null, `This hosted demo replays ${n} checks recorded on the NLI4CT 2023 dev snapshot: ${Object.entries(verdicts).map(([k, v]) => `${v} ${k.toLowerCase()}`).join(", ")}. Choose an example to start.`),
    h("ol", { class: "how" },
      h("li", null, h("strong", null, "Retrieve. "), "Dense search picks seed rows in the named section."),
      h("li", null, h("strong", null, "Traverse. "), "From those seeds, HydraDB edges lead to the arm, outcome, time and value each row belongs to."),
      h("li", null, h("strong", null, "Verify. "), "Qwen3-1.7B checks each clause and cites row IDs; the backend rejects unseen rows and bad arithmetic."),
      h("li", null, h("strong", null, "Review. "), "Anything ungrounded becomes Needs review instead of a confident verdict."))));
}

async function renderCheckPage(uid) {
  const box = workspace();
  if (!uid) { intro(box); return; }
  const meta = state.index.checks.find((c) => c.uid === uid);
  if (!meta) { box.replaceChildren(h("div", { class: "nomatch" }, h("h2", null, "No recorded check with that ID"), h("p", null, "Pick an example or enter a claim."))); return; }
  const chk = await loadCheck(uid);
  fillForm(chk);
  renderResult(box, chk);
}

function metricTable(m, arms) {
  const rows = [
    ["Correct / N", (x) => `${x.all.correct} / ${x.all.n}`],
    ["Custom accuracy", (x) => ratio(x.all.accuracy)],
    ["Evidence micro-F1", (x) => ratio(x.all.evidence_micro_f1)],
    ["Cited TP / FP / FN", (x) => `${x.all.tp} / ${x.all.fp} / ${x.all.fn}`],
    ["Retrieval recall", (x) => ratio(x.all.retrieval_recall)],
    ["Official NLI F1", (x) => ratio(x.official.nli.F1)],
    ["Official evidence F1", (x) => ratio(x.official.evidence.F1)],
    ["Invalid / timeouts", (x) => `${x.all.failures} / ${x.all.timeouts}`],
    ["p50 / p95 latency", (x) => `${secs(x.all.p50_seconds)} / ${secs(x.all.p95_seconds)}`],
    ["Online / build USD", (x) => `${x.all.online_usd} / ${x.all.build_usd}`],
  ];
  return h("div", { class: "tablewrap" }, h("table", { class: "metrics" },
    h("thead", null, h("tr", null, h("th", { scope: "col" }, "Metric"), arms.map((a) => h("th", { scope: "col", class: "num" }, `${a} ${ARM_SHORT[a]}`)))),
    h("tbody", null, rows.map(([name, f]) => h("tr", null, h("th", { scope: "row" }, name), arms.map((a) => h("td", { class: "num" }, m.arms[a] ? f(m.arms[a]) : "n/a")))))));
}

// Plain comparisons of G against V, read from metrics.json; losses are stated as losses.
function compareLines(m) {
  const g = m.arms.G, v = m.arms.V;
  if (!g || !v) return null;
  const line = (name, a, b) => `${name}: graph ${Number(a).toFixed(3)}, dense ${Number(b).toFixed(3)}${a > b ? " (graph higher)" : a < b ? " (graph lower)" : " (equal)"}.`;
  return h("ul", { class: "cmplist" },
    h("li", null, `Correct: graph ${g.all.correct} of ${g.all.n}, dense ${v.all.correct} of ${v.all.n}.`),
    h("li", null, line("Evidence micro-F1", g.all.evidence_micro_f1, v.all.evidence_micro_f1)),
    h("li", null, line("Official NLI F1", g.official.nli.F1, v.official.nli.F1)),
    h("li", null, line("Retrieval recall", g.all.retrieval_recall, v.all.retrieval_recall)));
}

function runCard(doc) {
  const run = doc.run, man = doc.manifest, rep = doc.report;
  const known = new Set(state.index.checks.map((c) => c.uid));
  const set = run.setting ? `width ${run.setting.width}, top-k ${run.setting.k}, ${run.setting.limit}-token evidence ceiling, graph depth ${run.setting.depth}, node cap ${run.setting.cap}` : "setting not recorded";
  const parts = [h("h2", null, `${run.purpose === "smoke" ? "Fixture rehearsal" : run.purpose === "stratified" ? "Stratified dev comparison" : run.purpose || "Run"}, ${plural(run.claims_planned, "claim")}`),
    h("p", { class: "runline" }, h("span", { class: "tag " + (run.complete ? "tag-ok" : "tag-partial") }, run.status_text), ` ${run.id}, ${run.split} split, ${run.model}`),
    h("p", { class: "hint" }, `Setting: ${set}. Arms: ${run.arms.join(", ")}. Started ${run.started || "n/a"}${run.finished ? ", finished " + run.finished : ""}. Manifest status: ${run.manifest_status}.`)];
  if (run.resumed_from) parts.push(h("p", { class: "hint" }, `Resumed from ${run.resumed_from}, reusing ${run.reused_terminals} recorded predictions; it supersedes that batch here.`));
  if (man.graph_build) { const g = man.graph_build; parts.push(h("p", { class: "hint" }, `Graph index ${man.index}: ${g.sections} sections, ${g.facts} facts, ${g.bound} of ${g.rows} rows bound, ${g.failures.length} failed sections, ${Number(g.seconds).toFixed(1)} s build, ${g.tokens} chat tokens.`)); }
  if (rep && run.complete) {
    const p = rep.metrics.paired;
    parts.push(metricTable(rep.metrics, run.arms),
      h("p", null, `Paired V/G on ${p.n} claims: both correct ${p.both_correct}, both wrong ${p.both_wrong}, G only ${p.G_only}, V only ${p.V_only}. G minus V ${Number(p.delta_pp).toFixed(2)} percentage points, 95% interval [${p.ci95_pp.map((x) => Number(x).toFixed(2)).join(", ")}] from ${p.components} trial components${p.unstable ? "; too few clusters for a stable interval" : ""}.`),
      h("p", { class: "strong" }, p.ci95_pp[0] <= 0 && p.ci95_pp[1] >= 0
        ? `The paired interval includes zero, so this ${p.n}-claim dev sample does not show a significant difference between graph and dense retrieval.`
        : `The paired interval excludes zero on this ${p.n}-claim dev sample; a dev sample still does not stand in for a test result.`),
      compareLines(rep.metrics),
      (run.identical_arms || []).map((x) => h("p", { class: "hint" }, `${x.arms.join(" and ")} returned the same label and the same cited rows on all ${x.claims} claims in this run, so they are not independent comparisons here.${x.arms.join("") === "VF" ? " Short sections are expanded to the full scope before retrieval, which can make dense retrieval equal to the full section." : ""}`)),
      (run.operator_notes || []).map((n) => h("p", { class: "hint" }, h("strong", null, "Operator note (not recorded in the run manifest): "), n)),
      h("p", { class: "hint" }, rep.identical_replays.length ? `Replay ${rep.identical_replays.join(", ")} recomputed a byte-identical metrics.json (sha256 ${rep.metrics_sha256.slice(0, 16)}).` : "No byte-identical replay found."));
  } else {
    parts.push(h("p", { class: "strong" }, "No headline accuracy: this run is incomplete. A partial sample is not a benchmark result."),
      h("div", { class: "tablewrap" }, h("table", { class: "metrics" },
        h("thead", null, h("tr", null, h("th", { scope: "col" }, "Arm"), h("th", { scope: "col", class: "num" }, "Recorded predictions"), h("th", { scope: "col", class: "num" }, "Planned"))),
        h("tbody", null, run.arms.map((a) => h("tr", null, h("th", { scope: "row" }, `${a} ${doc.arm_names[a]}`), h("td", { class: "num" }, String(run.per_arm[a] || 0)), h("td", { class: "num" }, String(run.claims_planned))))))));
  }
  parts.push(h("details", { class: "claimsdet" }, h("summary", null, `Per-claim results (${doc.claims.length} claims with predictions)`),
    h("div", { class: "tablewrap" }, h("table", { class: "metrics" },
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Claim"), h("th", { scope: "col" }, "Section"), h("th", { scope: "col" }, "Dev key"), run.arms.map((a) => h("th", { scope: "col" }, a)))),
      h("tbody", null, doc.claims.map((c) => h("tr", null,
        h("td", { class: "wrap" }, known.has(c.uid) ? h("a", { href: `#/check/${encodeURIComponent(c.uid)}` }, c.statement) : c.statement),
        h("td", null, c.section), h("td", null, c.gold || "n/a"),
        run.arms.map((a) => { const x = c.arms[a]; return h("td", null, !x ? h("span", { class: "muted" }, "pending") : h("span", { class: x.correct ? "ok" : "bad" }, `${x.correct ? "✓" : "✗"} ${x.label || "invalid"}`)); }))))))));
  return h("article", { class: "runcard" }, parts);
}

async function renderEvaluation() {
  const docs = (await Promise.all(state.index.runs.map((r) => loadRun(r.slug)))).sort((a, b) => b.run.claims_planned - a.run.claims_planned);
  document.getElementById("main").replaceChildren(h("div", { class: "page" },
    h("h1", { class: "page-title" }, "Evaluation"),
    h("div", { class: "status-box" },
      h("p", null, h("strong", null, "No test result yet. "), "Everything here comes from the public dev split. The frozen test evaluation has not been published, so nothing on this page shows how retrieval strategies compare on test."),
      state.index.runs.map((r) => h("p", null, `${r.id}: ${r.status_text}${r.resumed_from ? `, resumed from ${r.resumed_from}` : ""}.`)),
      h("p", null, "Headline metrics appear only for complete, scored runs. Partial runs show their real denominators.")),
    docs.map(runCard),
    h("p", { class: "hint" }, `Exported ${state.index.generated}. Custom accuracy counts every invalid or absent prediction as wrong. Evidence micro-F1 counts unique (question, role, row) triples. The official NLI script treats any non-Entailment output as negative.`)));
}

function renderLocal() {
  const code = (t) => h("pre", { class: "code" }, t);
  document.getElementById("main").replaceChildren(h("div", { class: "page prose" },
    h("h1", { class: "page-title" }, "Run locally"),
    h("p", null, "New claims run on the local engine: a HydraDB node in Docker holding the SelfGraph index, MiniLM embeddings and the Qwen3-1.7B verifier on llama.cpp, all on the CPU. A static host cannot run that stack, so this site replays checks the engine recorded."),
    h("h2", null, "Requirements"),
    h("p", null, "Linux x86-64, Python 3.11 to 3.13, uv, Git, Make, curl, Bubblewrap with user namespaces and a local Docker daemon. No paid service or GPU is needed."),
    code("make setup\nmake data\nmake test\nmake doctor\nmake smoke"),
    h("p", null, "Run the dev comparison and recompute scores from stored traces without model calls:"),
    code("make dev\nmake replay RUN=<completed-child-run-id>"),
    h("p", null, "Rebuild this site from your own recorded runs:"),
    code(".venv/bin/python -m trialproof.web.export --out site <run-id> [<run-id> ...]"),
    h("h2", null, "How it is built"),
    h("dl", { class: "armlist" },
      h("dt", null, "Graph"), h("dd", null, "SelfGraph 0.3.0 runs a deterministic row extractor and persists facts to HydraDB 0.5.0: trial section, arm or group, observation, outcome, time and the source rows that evidence each fact. The graph arm walks those stored edges from dense seeds."),
      h("dt", null, "Dense"), h("dd", null, "all-MiniLM-L6-v2 windows with headings and neighbours; the same seeds feed the graph arm."),
      h("dt", null, "Full section"), h("dd", null, "The whole named section, as a reference point."),
      h("dt", null, "Ablation"), h("dd", null, "Flat facts with no adjacency, to measure what traversal adds."),
      h("dt", null, "Verifier"), h("dd", null, "Qwen3-1.7B Q4_K_M on llama.cpp b13171, temperature 0. It returns a label, coverage, clauses and cited row IDs; the backend resolves every quote and rejects unseen rows.")),
    h("h2", null, "Limits"),
    h("ul", null,
      h("li", null, "A research review aid that needs human signoff. Not for treatment decisions."),
      h("li", null, "Public NLI4CT 2023 breast cancer trial records only. Do not enter patient information."),
      h("li", null, "Missing evidence is unknown, not proof of absence. A valid row ID alone does not prove an explanation correct."),
      h("li", null, "Rows come from a frozen 2023 snapshot; the registry link opens the current record, which may have changed."),
      h("li", null, "Measured results are from small dev samples and do not establish a graph advantage.")),
    h("h2", null, "Sources"),
    h("ul", null,
      h("li", null, h("a", { href: "https://github.com/ai-systems/nli4ct", rel: "noopener noreferrer" }, "NLI4CT"), " and ", h("a", { href: "https://aclanthology.org/2023.semeval-1.307/", rel: "noopener noreferrer" }, "SemEval 2023 Task 7")),
      h("li", null, h("a", { href: "https://pypi.org/project/selfgraph/0.3.0/", rel: "noopener noreferrer" }, "SelfGraph 0.3.0"), " and ", h("a", { href: "https://github.com/hydra-db/hydradb", rel: "noopener noreferrer" }, "HydraDB")),
      h("li", null, h("a", { href: "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2", rel: "noopener noreferrer" }, "all-MiniLM-L6-v2"), " and ", h("a", { href: "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF", rel: "noopener noreferrer" }, "Qwen3-1.7B GGUF")))));
}

// ---------- router ----------

async function route() {
  if (state.silent) { state.silent = false; return; }
  const parts = (location.hash || "#/").slice(2).split("/").map(decodeURIComponent);
  const page = parts[0] || "check";
  document.querySelectorAll("[data-nav]").forEach((a) => a.setAttribute("aria-current", a.dataset.nav === (page === "check" || page === "" ? "check" : page) ? "page" : "false"));
  try {
    if (page === "evaluation") await renderEvaluation();
    else if (page === "local") renderLocal();
    else if (page === "check" && parts[1]) { state.arm = "G"; state.tab = "evidence"; await renderCheckPage(parts[1]); }
    else await renderCheckPage();
  } catch (err) {
    document.getElementById("main").replaceChildren(h("div", { class: "page" }, h("p", { class: "miss" }, `Could not load recorded data: ${err.message}. Reload the page.`)));
  }
  window.scrollTo(0, 0);
}

let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    const id = decodeURIComponent((location.hash.split("/")[2] || ""));
    const chk = state.checks[id];
    if (chk && document.getElementById("graph")) drawGraph(chk, chk.arms[state.arm] || chk.arms.G);
  }, 150);
});

async function init() {
  state.index = await getJSON("data/index.json");
  window.addEventListener("hashchange", route);
  await route();
}
init().catch((err) => {
  document.getElementById("main").replaceChildren(h("div", { class: "page" }, h("p", { class: "miss" }, `Could not load data/index.json: ${err.message}`)));
});
