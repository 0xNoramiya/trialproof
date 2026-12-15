import {
  h,
  p,
  div,
  info,
  label,
  button,
  icon,
  link,
  select,
  linkTo,
  plural,
  secs,
  ratio,
  facts,
  table,
  copy,
  toast,
  details,
  methods,
  methodKeys,
  verdict,
  status,
  disclaimer,
  replay,
  rowRef,
  trialOf,
  sectionOf,
  example,
  cycles,
} from "./common.js";
import { ordered, titles } from "./library.js";
import { sourceReader, openSource, estimatePair, cyclePlot } from "./source.js";
function claimSpans(chk, arm) {
  const st = chk.statement;
  // Keep the exact model span below the evidence when it would cut a word in two.
  if (arm.clauses.some((c) => /[a-z0-9]/i.test(st[c.end - 1]) && /[a-z0-9]/i.test(st[c.end] || ""))) return st;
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
    parts.push(
      h(
        "mark",
        { class: "span sp-" + status, title: `Checked span: ${sp.statuses.join(" / ")}` },
        st.slice(sp.start, sp.end),
      ),
    );
    pos = sp.end;
  }
  parts.push(st.slice(pos));
  return parts;
}
export function noteFor(chk, g) {
  const decision = verdict(g);
  const L = [
    `# TrialProof evidence note`,
    ``,
    `**Claim:** "${chk.statement}"`,
    ``,
    `**Verdict:** ${decision} (forced benchmark label: ${g.label || "invalid"}; coverage: ${g.coverage})`,
  ];
  if (g.review.explanation) L.push(``, g.review.explanation);
  L.push(
    ``,
    `- Claim ID: ${chk.uid}`,
    `- Trials: ${chk.primary} (primary)${chk.secondary ? `, ${chk.secondary} (secondary)` : ""}`,
    `- Section: ${chk.section}`,
    `- Snapshot: NLI4CT 2023 archive sha256 ${chk.snapshot.archive_sha256}; dev SQLite sha256 ${chk.snapshot.dev_sqlite_sha256}; index ${chk.snapshot.index}`,
    `- Recorded run: ${chk.run.id} (${chk.run.split}, ${chk.run.status_text}); verifier ${chk.model.model}; retrieval ${chk.arm_names[g.arm]}`,
    ``,
    `## Citations`,
    ``,
  );
  if (!g.cited.length) L.push(`None resolved.`);
  for (const r of g.cited) {
    const row = rowRef(chk, r.role, r.i);
    L.push(`- ${trialOf(chk, r.role)} ${chk.section}, row ${r.i}: "${row ? row.q.trim() : "unresolved"}"`);
  }
  const calcs = g.clauses.filter((c) => c.calculation);
  if (calcs.length) {
    L.push(``, `## Calculations`, ``);
    for (const c of calcs)
      L.push(
        `- ${c.calculation.operation} = ${c.calculation.result} ${c.calculation.unit || ""} from ${c.calculation.inputs.map((r) => `${trialOf(chk, r.role)} row ${r.i}`).join(", ")} (clause "${c.text}", ${c.status})`,
      );
  }
  L.push(``, `## Unresolved issues`, ``);
  const issues = g.review.issues || [];
  L.push(...(issues.length ? issues.map((i) => `- ${i}`) : [`- None recorded by the review layer.`]));
  if (g.missing_roles && g.missing_roles.length) L.push(`- Missing coverage: ${g.missing_roles.join(", ")}`);
  if (chk.uid === example)
    L.push(``, `This difference alone cannot establish significance or clinical superiority.`);
  L.push(
    ``,
    `Recorded review requiring human sign-off. Missing evidence remains unknown. Not for treatment decisions.`,
  );
  return L.join("\n");
}
function downloadNote(chk, g) {
  const url = URL.createObjectURL(new Blob([noteFor(chk, g)], { type: "text/markdown" }));
  const a = h("a", { href: url, download: `trialproof-${chk.primary}-${chk.uid.slice(0, 8)}.md` });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast("Evidence note downloaded.");
}

const views = { evidence: "Evidence", paths: "Graph paths", compare: "Compare methods", trace: "Run details" };
export function review(chk, index) {
  let key = "G";
  const checks = ordered(index.checks);
  const i = checks.findIndex((c) => c.uid === chk.uid);
  function adjacent(offset, title, arrow) {
    const target = checks[(i + offset + checks.length) % checks.length];
    return h("a", { href: linkTo(target.uid), "aria-label": title, title, class: "icon-button" }, icon(arrow));
  }
  const top = div(
    "review-top",
    link("#/check", "textlink", icon("left"), "Recorded checks"),
    replay(),
    checks.length > 1 &&
      div(
        "pager",
        adjacent(-1, "Previous check", "prev"),
        i + 1 + " / " + checks.length,
        adjacent(1, "Next check", "next"),
      ),
  );
  const head = div("review-head");
  const panel = h("section", { class: "panel", "aria-label": "Review details" });
  const navigation = h(
    "div",
    { class: "view-nav", role: "group", "aria-label": "Review views" },
    Object.entries(views).map(([id, title]) => button("", () => show(id), title)),
  );
  function renderClaim() {
    const arm = chk.arms[key];
    const name = verdict(arm);
    head.replaceChildren(
      div(
        "review-line",
        div("row", label(chk.section), h("span", { class: "trial" }, chk.sources.map((s) => s.trial).join(" + "))),
        div(
          "review-buttons",
          button(
            "button small",
            () => copy(noteFor(chk, arm), "Evidence note copied as Markdown."),
            icon("copy"),
            "Copy evidence note",
          ),
          button("button small outline", () => downloadNote(chk, arm), icon("save"), "Download .md"),
        ),
      ),
      h("h1", null, titles[chk.uid] || "Review the trial claim"),
      div("original", label("Original claim"), h("q", null, claimSpans(chk, arm))),
      div(
        "assessment " + (name === "Needs review" ? "pending" : ""),
        div("assessment-main", status(name), p(arm.review.explanation || "No grounded explanation available.")),
        arm.review.issues.length > 0 &&
          div(
            "issues",
            h("strong", null, "Open issues"),
            h(
              "ul",
              null,
              arm.review.issues.map((issue) => h("li", null, issue)),
            ),
          ),
        div(
          "assessment-bottom",
          info(
            methods[key] + " retrieval · " + arm.coverage + " coverage · " + plural(arm.cited.length, "cited row"),
          ),
          disclaimer(),
        ),
      ),
    );
  }
  function show(id) {
    const arm = chk.arms[key];
    [...navigation.children].forEach((btn, i) =>
      btn.setAttribute("aria-pressed", String(Object.keys(views)[i] === id)),
    );
    const content = {
      evidence: () => evidence(chk, arm),
      paths: () => pathsView(chk, chk.arms.G),
      compare: () =>
        compare(chk, key, (method) => {
          key = method;
          renderClaim();
          show("evidence");
          const title = head.querySelector("h1");
          title.tabIndex = -1;
          title.focus({ preventScroll: true });
          head.scrollIntoView({ block: "start" });
        }),
      trace: () => traceView(chk, arm),
    };
    panel.replaceChildren(content[id]());
    if (id === "paths" && key !== "G") {
      panel.prepend(
        info(
          "Only the graph method traverses HydraDB. Your review above still shows " + methods[key] + " retrieval.",
        ),
      );
    }
  }
  renderClaim();
  show("evidence");
  return div("page review", top, head, navigation, panel);
}
function rowChips(rows, jump, compare) {
  return div(
    "chips",
    rows.length
      ? rows.map((r) =>
          r.i == null
            ? "Unresolved"
            : button("chip", () => jump(r.role, r.i), (compare ? r.role[0] + " " : "") + "Row " + r.i),
        )
      : info("No source rows recorded."),
  );
}

function evidence(chk, arm) {
  const reader = sourceReader(chk, arm);
  function jump(role, i) {
    if (matchMedia("(max-width:900px)").matches) openSource(chk, arm, role, i);
    else reader.jump(role, i);
  }
  const chips = (rows) => rowChips(rows, jump, chk.secondary);
  const calcs = arm.clauses.filter((c) => c.calculation);
  const summary = div("evidence-summary");
  if (chk.uid === example && calcs[0]?.calculation.operation === "difference") {
    summary.append(
      h("h2", null, "Event-free survival at 5 years"),
      info("Select an estimate to locate it in the trial record."),
      estimatePair(chk, arm, jump),
      div(
        "calc",
        label("Absolute difference"),
        h("strong", null, "89% − 88% = 1 percentage point"),
        info(
          "The intervals are reported separately. The difference alone cannot establish significance or clinical superiority.",
        ),
      ),
    );
  } else if (calcs.length) {
    summary.append(
      h("h2", null, "Recorded calculation"),
      chk.uid === cycles && calcs.length === 2
        ? cyclePlot(
            calcs.map((c) => c.calculation),
            jump,
          )
        : "",
      ...calcs.map(({ calculation: c }, i) =>
        div(
          "calc",
          label(c.operation === "cycles" ? "Cohort " + (i + 1) + " · Listed phases" : c.operation),
          h("strong", null, c.result + " " + c.unit),
          chips(c.inputs),
        ),
      ),
      info("These calculations use the cited inputs. Missing documentation does not establish absence."),
    );
  } else {
    summary.append(
      h("h2", null, "Source coverage"),
      info("Citations show which rows the verifier used. Check each one before sign-off."),
    );
    for (const src of chk.sources) {
      const cited = arm.cited.filter((r) => r.role === src.role);
      const retrieved = arm.retrieved.filter((r) => r.role === src.role);
      summary.append(
        div(
          "coverage",
          label(src.role + " · " + src.trial),
          h("strong", null, plural(cited.length, "row") + " cited of " + retrieved.length + " retrieved"),
          cited.length ? chips(cited) : info("No resolved citation for this record."),
        ),
      );
    }
  }
  const clauses = div(
    "clauses",
    h("h3", null, "Checked text"),
    info("Exact recorded spans and clause labels. The overall review may still be unresolved."),
    arm.clauses.length
      ? arm.clauses.map((c) =>
          div(
            "clause",
            h("strong", null, "“" + c.text + "”"),
            info("Clause status · " + c.status + " · Characters " + (c.start + 1) + "–" + c.end),
            c.missing_fields.length > 0 && info(c.missing_fields.join(" · ")),
            (calcs.length || arm.clauses.length > 1) && chips(c.rows),
          ),
        )
      : info("No grounded clauses."),
  );
  return div("evidence-grid", div("evidence-body", summary, clauses), reader.el);
}

const nodeNames = {
  section: "Trial section",
  group: "Group",
  observation: "Observation",
  endpoint: "Outcome",
  timepoint: "Time",
  event: "Event",
  regimen: "Regimen",
  phase: "Phase",
  criterion: "Criterion",
  concept: "Concept",
};
function pathNode(chk, node, role, path, fields) {
  let text = node.label || node.kind + " · " + node.hash;
  let extra;
  if (node.kind === "endpoint" && fields?.endpoint) {
    const heading = path.rows
      .map((r) => rowRef(chk, role, r.i)?.q.trim())
      .find((q) => q && fields.endpoint.startsWith(q));
    text = heading || fields.endpoint;
  }
  if (node.kind === "observation" && fields?.estimate && /percentage/i.test(fields.unit)) {
    text = fields.estimate + "%";
    if (fields.lower != null && fields.upper != null) extra = info("Interval " + fields.lower + "–" + fields.upper);
  }
  if (node.kind === "concept" && fields?.rule) text = fields.rule;
  if (node.kind === "phase" && fields?.phase) text = fields.phase;
  return div("path-node", label(nodeNames[node.kind] || node.kind), h("strong", null, text), extra);
}
function pathsView(chk, g) {
  const cited = new Set(g.clauses.flatMap((c) => c.binding_ids));
  const bindings = new Map(g.bindings.map((b) => [b.id, b]));
  const paths = Object.entries(g.paths).flatMap(([role, record]) => record.paths.map((path) => ({ role, path })));
  paths.sort((a, b) => Number(cited.has(b.path.binding)) - Number(cited.has(a.path.binding)));
  if (!paths.length) return info("No graph paths were recorded for this claim.");
  const frame = div("path-frame");
  const titles = paths.map(({ role, path }, i) => {
    const f = bindings.get(path.binding)?.fields;
    const name = f?.arm || f?.event || f?.phase || f?.rule || path.binding;
    return [
      String(i),
      i + 1 + ". " + role + " · " + (cited.has(path.binding) ? "Cited · " : "") + name.slice(0, 76),
    ];
  });
  const picker = select("Select a graph path", titles, "0", (i) => display(+i));
  const prev = button("icon-button", () => display(+picker.value - 1), icon("prev"));
  const next = button("icon-button", () => display(+picker.value + 1), icon("next"));
  prev.setAttribute("aria-label", "Previous path");
  next.setAttribute("aria-label", "Next path");
  function display(i) {
    picker.value = String(i);
    prev.disabled = i === 0;
    next.disabled = i === paths.length - 1;
    const { role, path } = paths[i];
    const fields = bindings.get(path.binding)?.fields;
    const record = g.paths[role];
    const ordered = path.rows.slice().sort((a, b) => a.i - b.i);
    frame.replaceChildren(
      div(
        "path-meta",
        label(role + " · " + trialOf(chk, role)),
        info(
          "Path " +
            (i + 1) +
            " of " +
            paths.length +
            " · " +
            (cited.has(path.binding) ? "Cited binding" : fields ? "Retrieved binding" : "Traversed only"),
        ),
      ),
      h(
        "ol",
        { class: "path-nodes" },
        path.nodes.map((node, index) =>
          h("li", null, index > 0 && div("edge", icon("right"), node.rel), pathNode(chk, node, role, path, fields)),
        ),
      ),
      div(
        "path-rows",
        label("Source rows · EVIDENCED_BY"),
        rowChips(ordered, (role, i) => openSource(chk, g, role, i), chk.secondary),
      ),
      fields
        ? details(
            "Stored fields",
            facts(
              Object.entries(fields)
                .filter(([, v]) => v != null && String(v))
                .map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : v]),
            ),
          )
        : info(
            "This traversed path was outside the packed evidence. Only identifiers are available for some nodes.",
          ),
      details(
        "Node and relation identifiers",
        facts([
          ["Binding", path.binding],
          ...path.nodes.map((n) => [n.kind + " prefix", n.hash]),
          ...path.chain.map((edge) => [edge.rel || "Missing", edge.edge || edge.missing_edge]),
        ]),
      ),
      info(
        "Traversal for this record visited " +
          plural(record.nodes, "node") +
          " and read " +
          plural(record.edge_count, "edge") +
          ". " +
          (record.truncated ? "Traversal was truncated. " : "") +
          plural(record.rejected.length, "rejected binding") +
          ".",
      ),
    );
  }
  display(0);
  return div(
    "paths",
    h("h2", null, "SelfGraph paths in HydraDB"),
    p(
      "The graph method follows stored relationships from the same seed rows as dense retrieval. Paths cited by the verifier appear first. Arithmetic is checked separately.",
    ),
    div("path-picker", prev, picker, next),
    frame,
  );
}

function compare(chk, key, inspect) {
  const arms = methodKeys.filter((k) => chk.arms[k]);
  return div(
    "compare",
    h("h2", null, "Retrieval comparison"),
    p(
      "One claim, one verifier. The benchmark scores a forced binary label. The review layer can still withhold a verdict.",
    ),
    info("Development key · " + (chk.gold?.label || "Unavailable") + ". Only recorded methods are shown."),
    table(
      "Methods and forced labels",
      ["Method", "Review", "Forced label", "Coverage", "Cited", "Time", "Evidence"],
      arms.map((k) => {
        const x = chk.arms[k];
        return [
          methods[k],
          status(verdict(x)),
          h(
            "span",
            { class: x.correct == null ? "" : x.correct ? "check" : "wrong" },
            x.correct == null ? "" : x.correct ? "✓ " : "✕ ",
            x.label || "Invalid",
          ),
          x.coverage,
          x.cited.length,
          secs(x.latency_s),
          button("textlink", () => inspect(k), k === key ? "Return" : "Inspect", icon("right")),
        ];
      }),
    ),
    h("h3", null, "Retrieved rows"),
    info(
      "Each column shows the rows supplied to that method. Cited rows are a subset of retrieved rows. A dash indicates a row outside the method’s input.",
    ),
    chk.sources.map(({ role, trial }) => {
      const rows = sectionOf(chk, role).rows;
      return details(
        role + " · " + trial + " · " + plural(rows.length, "row"),
        table(
          "Retrieved rows for " + trial,
          ["Row", "Snapshot text", ...arms.map((k) => methods[k])],
          rows.map((r) => [
            r.i,
            button("row-quote", () => openSource(chk, chk.arms[key], role, r.i), r.q.trim() || "(blank)"),
            ...arms.map((k) => {
              const x = chk.arms[k];
              const matches = (ref) => ref.role === role && ref.i === r.i;
              return x.cited.some(matches)
                ? h("strong", { class: "check" }, "Cited")
                : x.retrieved.some(matches)
                  ? "Retrieved"
                  : "—";
            }),
          ]),
        ),
      );
    }),
  );
}
function traceView(chk, arm) {
  const { run, model, snapshot, hardware } = chk;
  const usage = (total) =>
    arm.attempts.every((a) => a.usage?.[total] != null) && arm.attempts.length
      ? arm.attempts.reduce((sum, a) => sum + a.usage[total], 0)
      : "n/a";
  return div(
    "trace",
    h("h2", null, methods[arm.arm] + " retrieval · recorded run"),
    p(
      "Original latency " +
        secs(arm.latency_s) +
        ". This page replays the stored trace without contacting a model.",
    ),
    h(
      "ol",
      { class: "timeline" },
      h(
        "li",
        null,
        h("strong", null, "Select evidence"),
        info(plural(arm.seeds.length, "seed") + " · " + plural(arm.retrieved.length, "retrieved row")),
        arm.seeds.length > 0 &&
          details(
            "Inspect seed rows",
            table(
              "Seed scores",
              ["Record", "Row", "Similarity"],
              arm.seeds.map((r) => [r.role, r.i, ratio(r.score)]),
            ),
          ),
      ),
      arm.arm === "G" &&
        h(
          "li",
          null,
          h("strong", null, "Traverse HydraDB"),
          info(
            plural(
              Object.values(arm.paths).reduce((sum, r) => sum + r.paths.length, 0),
              "path",
            ) +
              " · " +
              plural(arm.bindings.length, "binding") +
              " in the verifier input",
          ),
        ),
      h(
        "li",
        null,
        h("strong", null, "Verify with Qwen3-1.7B"),
        info(
          plural(arm.attempts.length, "attempt") +
            " · " +
            usage("inputs") +
            " input and " +
            usage("outputs") +
            " output tokens",
        ),
      ),
      h(
        "li",
        null,
        h("strong", null, "Check grounding and coverage"),
        info(plural(arm.cited.length, "cited row") + " · " + plural(arm.review.issues.length, "open issue")),
      ),
    ),
    facts([
      ["Run", run.id],
      ["Status", run.status_text],
      ["Started", run.started],
      ["Completed", run.finished],
      ["Method", chk.arm_names[arm.arm]],
      ["Revision", run.revision],
      ["Question", chk.uid],
      ["Forced label", arm.label || "Invalid"],
      ["Dev key", chk.gold?.label],
      ["Trace matches log", arm.trace_matches_log ? "Yes" : "No"],
      ["Verifier", model.model + " on " + model.server + ", temperature " + model.temperature],
      ["Manifest provider", model.provider],
      ...run.operator_notes.map((n) => ["Operator note", n]),
      ["Host", hardware.hardware + " · " + hardware.threads + " threads"],
      ["Archive SHA-256", snapshot.archive_sha256],
      ["Dev SQLite SHA-256", snapshot.dev_sqlite_sha256],
      ["Index", snapshot.index],
    ]),
  );
}
