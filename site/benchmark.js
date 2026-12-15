import {
  h,
  p,
  info,
  div,
  label,
  icon,
  link,
  linkTo,
  go,
  button,
  select,
  eyebrow,
  table,
  facts,
  details,
  copy,
  secs,
  ratio,
  catalogue,
  loadRun,
  methods,
  sections,
  outcomes,
  outcome,
  repository,
} from "./common.js";

const percent = (n) => (n == null ? "n/a" : (100 * n).toFixed(1) + "%");
const signed = (n) => (n > 0 ? "+" : "") + Number(n).toFixed(1);
const usd = (n) => (n == null ? "n/a" : "$" + n);

function metricTable(matrix, keys) {
  const rows = [
    ["Correct", (x) => x.all.correct + " / " + x.all.n],
    ["Custom accuracy", (x) => percent(x.all.accuracy)],
    ["Evidence micro-F1", (x) => ratio(x.all.evidence_micro_f1)],
    ["Official NLI F1", (x) => ratio(x.official?.nli?.F1)],
    ["Official evidence F1", (x) => ratio(x.official?.evidence?.F1)],
    ["Retrieval recall", (x) => ratio(x.all.retrieval_recall)],
    ["Latency · p50 / p95", (x) => secs(x.all.p50_seconds) + " / " + secs(x.all.p95_seconds)],
    ["API cost per claim", (x) => usd(x.all.mean_usd)],
  ];
  const more = [
    ["Cited TP / FP / FN", (x) => [x.all.tp, x.all.fp, x.all.fn].join(" / ")],
    ["Exact evidence", (x) => percent(x.all.exact)],
    ["Correct + exact", (x) => percent(x.all.correct_and_exact)],
    ["Citation resolution", (x) => percent(x.all.citation_resolution)],
    ["Invalid / timeouts", (x) => x.all.failures + " / " + x.all.timeouts],
    ["Mean input tokens", (x) => x.all.mean_input_tokens?.toFixed(1) ?? "n/a"],
    ["Mean output tokens", (x) => x.all.mean_output_tokens?.toFixed(1) ?? "n/a"],
    ["API total · online / build", (x) => usd(x.all.online_usd) + " / " + usd(x.all.build_usd)],
    ["API per claim incl. build", (x) => usd(x.all.loaded_usd)],
  ];
  const slices = ["Single", "Comparison", ...sections].map((name) => [
    name,
    (x) => {
      const s = x.slices[name];
      return s?.n ? s.correct + " / " + s.n + " · " + ratio(s.evidence_micro_f1) : "n/a";
    },
  ]);
  const metrics = (title, values) =>
    table(
      title,
      ["Metric", ...keys.map((k) => methods[k])],
      values.map(([name, fn]) => [name, ...keys.map((k) => (matrix[k] ? fn(matrix[k]) : "n/a"))]),
    );
  return div(
    "metrics",
    metrics("Retrieval results", rows),
    info("API charges exclude compute and energy. Latency includes retries and graph reads."),
    details("Evidence, failures and cost", metrics("Additional metrics", more)),
    details(
      "By trial type and section",
      info("Correct / claims · evidence micro-F1"),
      metrics("Scores by slice", slices),
    ),
  );
}

function runData(doc) {
  const { run: r, manifest: m, report } = doc;
  const g = m.graph_build,
    s = r.setting;
  return details(
    "Run, indexing and replay details",
    facts([
      ["Run ID", r.id],
      ["Predictions", r.status_text],
      ["Split", r.split],
      ["Revision", r.revision],
      ["Manifest", r.manifest_status],
      ["Started", r.started],
      ["Finished", r.finished],
      ["Model", r.model],
      ["Manifest provider", m.model.provider],
      ...r.operator_notes.map((n) => ["Operator note", n]),
      [
        "Settings",
        s &&
          "Width " +
            s.width +
            ", top-k " +
            s.k +
            ", " +
            s.limit +
            " evidence tokens, depth " +
            s.depth +
            ", cap " +
            s.cap,
      ],
      ["Graph index", m.index],
      [
        "Index build",
        g &&
          g.facts +
            " facts across " +
            g.sections +
            " sections, " +
            g.bound +
            " of " +
            g.rows +
            " rows bound, " +
            g.failures.length +
            " failed sections, " +
            secs(g.seconds) +
            ", " +
            g.tokens +
            " chat tokens",
      ],
      ["Archive SHA-256", doc.snapshot.archive_sha256],
      ...(r.resumed_from
        ? [["Resumed from", r.resumed_from + " · " + r.reused_terminals + " reused predictions"]]
        : []),
      ...(report && r.complete
        ? [
            ["Metrics SHA-256", report.metrics_sha256],
            ["Identical replay", report.identical_replays.join(", ") || "None recorded"],
          ]
        : []),
    ]),
    link("data/runs/" + encodeURIComponent(r.slug) + ".json", "textlink", "View exported run JSON", icon("out")),
  );
}

function caseExplorer(doc, index, initial, savedSection) {
  const { claims, run: r } = doc;
  const ids = new Set(index.checks.filter((c) => c.run === r.id).map((c) => c.uid));
  const filters = ["", ...Object.keys(outcomes)];
  let result = filters.includes(initial) ? initial : "";
  let section = sections.includes(savedSection) ? savedSection : "";
  const rows = div("case-results");
  const count = h("p", { class: "hint", role: "status" });
  const options = filters.map((k) => [k, outcomes[k] || "All outcomes"]);
  const resultSelector = select("Paired outcome", options, result, (x) => {
    result = x;
    render();
  });
  const sectionSelector = select("Trial section", [["", "All sections"], ...sections], section, (x) => {
    section = x;
    render();
  });
  function render() {
    const filtered = claims.filter(
      (c) => (!result || outcome(c) === result) && (!section || c.section === section),
    );
    count.textContent = filtered.length + " of " + claims.length + " claims with predictions";
    rows.replaceChildren(
      filtered.length
        ? table(
            "Forced labels for each claim",
            ["Claim", "Dev key", ...r.arms.map((k) => methods[k])],
            filtered.map((c) => [
              div(
                "case",
                label(c.section + " · " + c.primary + (c.secondary ? " + " + c.secondary : "")),
                ids.has(c.uid) ? link(linkTo(c.uid), "", c.statement, icon("out")) : c.statement,
              ),
              c.gold || "n/a",
              ...r.arms.map((k) => {
                const x = c.arms[k];
                return !x
                  ? "Pending"
                  : h(
                      "span",
                      { class: x.correct == null ? "" : x.correct ? "check" : "wrong" },
                      x.correct == null ? "" : x.correct ? "✓ " : "✕ ",
                      x.label || "Invalid",
                    );
              }),
            ]),
          )
        : div(
            "empty",
            p("No claims match these filters."),
            button(
              "plain",
              () => {
                resultSelector.value = result = sectionSelector.value = section = "";
                render();
                resultSelector.focus();
              },
              "Reset filters",
            ),
          ),
    );
  }
  render();
  return h(
    "section",
    { class: "explorer", id: "cases", tabindex: -1 },
    h("h2", null, "Claim explorer"),
    p(
      "Compare forced answers with the development key. Open a linked claim to review its sources and compare retrieved rows.",
    ),
    div("filters", resultSelector, sectionSelector, count),
    rows,
  );
}

function runTitle(run) {
  const name =
    { stratified: "Paired comparison", smoke: "Fixture diagnostic" }[run.purpose] || run.purpose || "Dev run";
  return name + " · " + run.claims_planned + "\u00a0claims";
}
// Percentage points, shared symmetric domain. The zero reference is always visible.
function intervalPlot(pair) {
  const [lo, hi] = pair.ci95_pp;
  const domain = Math.ceil(Math.max(Math.abs(lo), Math.abs(hi), Math.abs(pair.delta_pp), 1) / 10) * 10;
  const x = (value) => 150 + (value * 125) / domain;
  const ns = "http://www.w3.org/2000/svg";
  function shape(tag, attrs) {
    const el = document.createElementNS(ns, tag);
    for (const [name, val] of Object.entries(attrs)) el.setAttribute(name, val);
    return el;
  }
  const svg = shape("svg", { viewBox: "0 0 300 90", "aria-hidden": true });
  for (const step of [-1, -0.5, 0, 0.5, 1]) {
    const px = x(step * domain);
    svg.append(
      shape("path", {
        d: "M" + px + " 12v45",
        stroke: step ? "#367163" : "#b6dbcb",
        "stroke-dasharray": step ? "2 3" : "3 2",
      }),
    );
    const tick = shape("text", { x: px, y: 74, fill: "#c7e6dc", "text-anchor": "middle" });
    tick.textContent = (step > 0 ? "+" : "") + step * domain;
    svg.append(tick);
  }
  svg.append(
    shape("path", { d: "M25 35H275", stroke: "#59867a" }),
    shape("path", { d: "M" + x(lo) + " 27v16m0-8H" + x(hi) + "m0-8v16", stroke: "#9ff2cb", "stroke-width": 2.2 }),
    shape("circle", {
      cx: x(pair.delta_pp),
      cy: 35,
      r: 5,
      stroke: "#0b3e34",
      "stroke-width": 1.5,
      fill: "#b2ffd5",
    }),
  );
  return svg;
}

function runReport(doc, index, filter, section) {
  const { run: r, report } = doc;
  const body = div("report", div("report-title", h("h2", null, "Graph vs. dense retrieval"), label(r.status_text)));
  const explorer = caseExplorer(doc, index, filter, section);
  function inspect(key) {
    const select = explorer.querySelector("select");
    explorer.querySelectorAll("select")[1].value = "";
    explorer.querySelectorAll("select")[1].dispatchEvent(new Event("change"));
    select.value = key;
    select.dispatchEvent(new Event("change"));
    explorer.scrollIntoView();
    select.focus({ preventScroll: true });
  }
  if (!r.complete || !report) {
    body.append(
      p("Incomplete or unscored run. Summary scores are withheld."),
      table(
        "Completion",
        ["Method", "Recorded", "Planned"],
        r.arms.map((k) => [methods[k], r.per_arm[k] || 0, r.claims_planned]),
      ),
    );
  } else {
    const pair = report.metrics.paired;
    const { G, V } = report.metrics.arms;
    const overlaps = pair.ci95_pp[0] <= 0 && pair.ci95_pp[1] >= 0;
    body.append(
      div(
        "finding",
        div("", label("Paired accuracy difference"), h("strong", null, signed(pair.delta_pp), " pp")),
        div(
          "",
          h(
            "h3",
            null,
            r.purpose === "smoke"
              ? "Two worked examples only"
              : overlaps
                ? "No significant difference"
                : "The interval excludes zero on this sample",
          ),
          p(
            "95% interval from " +
              pair.components +
              " trial clusters, " +
              pair.ci95_pp.map(signed).join(" to ") +
              " percentage points." +
              (pair.unstable ? " Too few clusters for a stable estimate." : ""),
          ),
        ),
        !pair.unstable && intervalPlot(pair),
      ),
      div(
        "outcomes",
        Object.entries(outcomes).map(([k, name]) =>
          button("", () => inspect(k), h("strong", null, pair[k]), h("span", null, name), icon("down")),
        ),
      ),
    );
    if (r.purpose === "stratified" && G && V) {
      const compare = (x, y) => (x > y ? "higher" : x < y ? "lower" : "the same");
      body.append(
        p(
          "Graph retrieval answered " +
            G.all.correct +
            " of " +
            pair.n +
            " claims correctly, compared with " +
            V.all.correct +
            " for dense retrieval. Its evidence micro-F1 was " +
            compare(G.all.evidence_micro_f1, V.all.evidence_micro_f1) +
            " and its official NLI F1 was " +
            compare(G.official.nli.F1, V.official.nli.F1) +
            ".",
        ),
      );
    }
    body.append(
      metricTable(report.metrics.arms, r.arms),
      details(
        "How to read the scores",
        p(
          "Custom accuracy counts invalid or missing predictions as wrong. Evidence micro-F1 compares the unique question, trial role and cited row triples against the key. Retrieval recall counts rows available to the model, including those it never cited.",
        ),
        p(
          "The official NLI scorer maps every non-Entailment output to the negative class. The paired interval uses 10,000 bootstrap resamples grouped by shared trials, with seed 42.",
        ),
        r.identical_arms.map((x) =>
          p(
            x.arms.map((a) => methods[a]).join(" and ") +
              " returned identical labels and citations on all " +
              x.claims +
              " claims. Short sections can fit entirely within the retrieval budget.",
          ),
        ),
      ),
    );
  }
  body.append(runData(doc), explorer);
  return body;
}
export async function benchmark(filter, saved) {
  const index = await catalogue();
  const docs = await Promise.all([...index.runs].sort((a, b) => b.claims_planned - a.claims_planned).map(loadRun));
  const body = div("reports");
  if (docs.length === 0) body.append(p("This export contains no development runs."));
  const picker = div(
    "run-picker",
    docs.map((d, i) => button("", () => show(i), runTitle(d.run))),
  );
  function show(i, initial, section) {
    [...picker.children].forEach((btn, n) => btn.setAttribute("aria-pressed", n === i));
    body.replaceChildren(runReport(docs[i], index, initial, section));
  }
  if (docs.length) show(docs[saved?.report] ? saved.report : 0, saved?.outcome ?? filter, saved?.section);
  return div(
    "page benchmark",
    eyebrow("chart", "NLI4CT 2023  /  Dev split"),
    h("h1", null, "Retrieval benchmark"),
    div(
      "lede",
      p(
        "Same claims, verifier and grounding checks. Only the evidence selection changes. These development runs do not establish clinical validity. No test-split results are reported here.",
      ),
    ),
    docs.length > 1 && picker,
    body,
    info(
      "Exported " + index.generated + " · ",
      link("#/local", "textlink", "Methods and reproduction", icon("right")),
    ),
  );
}

function code(text) {
  return div(
    "code",
    h("pre", null, h("code", null, text)),
    button("plain", () => copy(text, "Commands copied."), icon("copy"), "Copy"),
  );
}
export function local() {
  return div(
    "page local",
    eyebrow("terminal", "Methods & limits"),
    h("h1", null, "Run locally"),
    div(
      "lede",
      p(
        "Reproduce a review on Linux with a local HydraDB node, embeddings and verifier. The hosted workspace only displays saved checks. The commands below run the supplied benchmark claims.",
      ),
    ),
    link(repository, "textlink", icon("github"), "TrialProof on GitHub", icon("out")),
    h(
      "section",
      null,
      h("h2", null, "Preview the demo"),
      p(
        "Use Git, Make and Python 3.11 or newer. The first preview downloads and verifies the public recordings unless site/data already exists. Open http://127.0.0.1:4173 and stop the preview with Ctrl+C.",
      ),
      code("git clone " + repository + ".git\ncd trialproof\nmake demo"),
    ),
    h(
      "section",
      null,
      h("h2", null, "Set up the engine"),
      p(
        "Use Linux x86-64, Python 3.11–3.13, uv, Git, Make, curl, Bubblewrap with user namespaces and a local Docker daemon. The first run downloads the public data, models and a container image. The default setup runs on CPU with no metered API calls.",
      ),
      code("make setup\nmake data\nmake test\nmake doctor\nmake smoke"),
      p(
        "The smoke run checks two development examples. The full development comparison can take hours. Keep one verifier running at a time.",
      ),
      code("make dev"),
      p(
        "To recompute a completed run without model calls, enter the scored child run ID when prompted. Only local runs with complete traces can be replayed.",
      ),
      code('read -rp "Scored child run ID? " id && make replay RUN="$id"'),
      details(
        "Export local recordings to this site",
        p(
          "From the repository root, pass your development run ID. Exporting replaces the generated site/data directory.",
        ),
        code('read -rp "Development run ID? " id && make site SITE_RUNS="$id" SITE_NOTE= && make demo'),
        p("Open http://127.0.0.1:4173 in your browser."),
      ),
      link(repository + "/tree/main/benchmark", "textlink", "Full benchmark protocol", icon("out")),
    ),
    h(
      "section",
      null,
      h("h2", null, "What changes between methods"),
      p(
        "Each method sees only the named trial sections. The verifier uses Qwen3-1.7B Q4_K_M on llama.cpp b13171 at temperature zero. The same citation and arithmetic checks apply to every method.",
      ),
      facts([
        [
          "Dense",
          "MiniLM ranks windows of trial text by cosine similarity, with headings and neighboring rows for context.",
        ],
        [
          "Graph",
          "SelfGraph 0.3.0 extracts facts during ingestion and stores relationships in HydraDB 0.5.0. Starting from the same dense seeds, the engine follows edges to retrieve linked observations, groups and source rows.",
        ],
        ["Full section", "The verifier receives all rows in the named sections, in their original order."],
        [
          "Flat facts",
          "Raw windows and extracted facts compete by text similarity without any traversal. This tests what the stored connections add.",
        ],
      ]),
      link("#/evaluation", "textlink", "See development results", icon("right")),
    ),
    h(
      "section",
      null,
      h("h2", null, "Scope and sign-off"),
      p(
        "The 2023 NLI4CT archive contains 999 breast cancer trial records and 2,400 claims across train, development and test. It is a fixed snapshot. Registry records can change. TrialProof does not search for new trials, match patients or recommend treatments.",
      ),
      p(
        "A citation can resolve even when an interpretation is wrong. Unconfirmed details require review. Human sign-off is essential. Do not enter patient information or use this demo for treatment decisions.",
      ),
      p(
        "Production use would require rights review, independent validation, versioned records and access controls.",
      ),
      div(
        "resources",
        [
          ["NLI4CT dataset", "https://github.com/ai-systems/nli4ct"],
          ["SemEval 2023 Task 7", "https://aclanthology.org/2023.semeval-1.307/"],
          ["SelfGraph", "https://pypi.org/project/selfgraph/0.3.0/"],
          ["HydraDB", "https://github.com/hydra-db/hydradb"],
          ["MiniLM", "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2"],
          ["Qwen3", "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF"],
        ].map(([name, url]) => link(url, "textlink", name, icon("out"))),
      ),
    ),
  );
}
