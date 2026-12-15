import {
  $,
  h,
  p,
  div,
  info,
  label,
  button,
  icon,
  link,
  go,
  linkTo,
  example,
  loadCheck,
  catalogue,
  loadRun,
  outcomes,
  status,
  reduced,
  cycles,
  copy,
} from "./common.js";
import { estimatePair, openSource, cyclePlot } from "./source.js";

import { noteFor } from "./review.js";

const chapters = [...document.querySelectorAll(".chapters button")];
const examplePane = $("#example");
let current = 0;
let recording;

function stage(n, focus = false) {
  current = n;
  for (const [i, btn] of chapters.entries()) btn.setAttribute("aria-pressed", i === n);
  if (focus) chapters[n].focus({ preventScroll: true });
  if (!recording) return;
  const g = recording.arms.G;
  const jump = (role, i) => openSource(recording, g, role, i);
  const slides = [
    () => [
      label("Claim · paraphrased"),
      h(
        "blockquote",
        null,
        "“The two cohorts differ by ",
        h("mark", null, "13.2%"),
        " in event-free survival at five years.”",
      ),
      p("The citation points to the right trial. Does the difference match what the two arms reported?"),
      button("button", () => stage(1, true), "Check the figures", icon("right")),
    ],
    () => [
      div("branch", label("Event-free survival · 5 years"), estimatePair(recording, g, jump)),
      p(
        "Select either estimate to see its source. SelfGraph links each value to an arm, outcome and time point in HydraDB.",
      ),
      button("button", () => stage(2, true), "Compare estimates", icon("right")),
    ],
    () => [
      status(recording.verdict),
      h("blockquote", null, "89% − 88% = ", h("em", null, "1 percentage point.")),
      p(
        "The figures contradict the 13.2% claim. This absolute difference alone cannot establish statistical significance or clinical superiority.",
      ),
      go(linkTo(recording.uid), "Inspect the full review"),
    ],
  ];
  examplePane.replaceChildren(div("slide", slides[n]()));
}

function pairedFigure(doc) {
  const { paired } = doc.report.metrics;
  const filters = Object.keys(outcomes);
  $("#paired").replaceChildren(
    h("h3", null, "Graph vs. dense retrieval"),
    p(paired.n + " paired claims · NLI4CT dev split"),
    div(
      "dot-chart",
      filters.map((key) =>
        link(
          "#/evaluation/" + key,
          "dot-row " + key,
          h("span", null, outcomes[key]),
          div(
            "dots",
            Array.from({ length: paired[key] }, () => h("i", { "aria-hidden": true })),
          ),
          h("strong", null, paired[key]),
          icon("out"),
        ),
      ),
    ),
    info(
      paired.ci95_pp[0] <= 0 && paired.ci95_pp[1] >= 0
        ? "The 95% interval for the accuracy difference includes zero. This sample does not establish an advantage for either method."
        : "The paired interval excludes zero on this development sample. See the full report for limitations.",
    ),
  );
}
function handoff(chk) {
  const arm = chk?.arms.G;
  const calcs = arm?.clauses.map((c) => c.calculation);
  if (chk?.verdict !== "Needs review" || calcs[0]?.result !== "17" || calcs[1]?.result !== "10") return;
  $("#handoff").replaceChildren(
    div(
      "note",
      div("note-top", label(chk.primary + " · Replay"), status(chk.verdict)),
      h("h3", null, "Do both cohorts have 17 documented cycles?"),
      cyclePlot(calcs, (role, i) => openSource(chk, arm, role, i)),
      info(
        "The second cohort’s record stops at cycle 10. Cycles 11–17 remain unconfirmed. The record cannot tell us whether they occurred.",
      ),
      div(
        "note-actions",
        button(
          "plain",
          () => copy(noteFor(chk, arm), "Evidence note copied as Markdown."),
          icon("copy"),
          "Copy note",
        ),
        link(linkTo(chk.uid), "textlink", "Open review", icon("right")),
      ),
    ),
  );
}
async function loadHome() {
  const index = await catalogue();
  $("#check-total").textContent = index.checks.length;
  const count = new Set(index.runs.flatMap((run) => run.arms)).size;
  $("#method-total").textContent = count;
  const run = index.runs.find(
    (r) => r.complete && r.purpose === "stratified" && r.arms.includes("G") && r.arms.includes("V"),
  );
  loadCheck(cycles)
    .then(handoff)
    .catch(() =>
      $("#handoff").replaceChildren(link("#/check", "textlink", "Open the recording library", icon("right"))),
    );
  if (run)
    loadRun(run)
      .then(pairedFigure)
      .catch(() => $("#paired").replaceChildren(p("This report could not be loaded.")));
  else $(".study").hidden = true;
  recording = await loadCheck(example);
  // A local re-export can omit fixtures. Do not present unrelated evidence as this walkthrough.
  const calc = recording?.arms.G.clauses.find((c) => c.calculation)?.calculation;
  if (
    recording?.primary !== "NCT00066573" ||
    recording.verdict !== "Contradicted" ||
    calc?.operation !== "difference" ||
    calc.result !== "1"
  ) {
    $("#how").replaceChildren(
      h("h2", null, "Inspect a recorded claim"),
      p("This export does not include the worked example."),
      go("#/check", "Browse recorded checks"),
    );
    document.querySelector("[data-example]").href = "#/check";
    return;
  }
  stage(current);
}
export function initHome() {
  chapters.forEach((el, i) => el.addEventListener("click", () => stage(i)));
  // Extend each labeled link's pointer target to its pin without adding a duplicate tab stop.
  document.querySelectorAll(".targets circle").forEach((pin, i) => {
    const control = document.querySelector('[data-step="' + i + '"]');
    pin.addEventListener("click", () => control.click());
  });
  for (const btn of document.querySelectorAll("[data-step]")) {
    btn.addEventListener("click", () => stage(Number(btn.dataset.step)));
  }
  for (const a of document.querySelectorAll('a[href="#how"]')) {
    a.addEventListener("click", (event) => {
      if (location.hash === "#how" && !event.ctrlKey && !event.metaKey) {
        event.preventDefault();
        $("#how").focus({ preventScroll: true });
        $("#how").scrollIntoView({ behavior: reduced() ? "auto" : "smooth" });
      }
    });
  }
  loadHome().catch(() => {
    $("#check-total").textContent = "—";
    $(".study").hidden = true;
    $("#how").replaceChildren(
      h("h2", null, "Recordings unavailable"),
      p("The saved reviews could not be loaded. For local previews, run make demo from the project directory."),
      button("button", () => location.reload(), "Reload"),
    );
  });
}
