import { h, div, info, icon, button, iconButton, sectionOf, trialOf, plural, details, facts } from "./common.js";

// Both the landing walkthrough and the workspace read the original, zero-based rows.
export function sourceReader(chk, arm, initial = "Primary", expanded = false) {
  const el = h("section", { class: "reader", "aria-label": "Snapshot source" });
  let role;
  const heading = div("reader-title");
  const rows = h("ol", { class: "rows", start: 0, tabindex: "0" });
  const metadata = div("reader-meta");
  const sourceTabs = div(
    "reader-tabs",
    chk.sources.map((s) => button("", () => show(s.role), s.role, h("span", null, s.trial))),
  );
  if (chk.secondary) el.append(sourceTabs);
  el.append(heading, rows, metadata);

  function show(next) {
    role = next;
    const sec = sectionOf(chk, role);
    const cited = new Set(arm.cited.filter((x) => x.role === role).map((x) => x.i));
    const trial = trialOf(chk, role);
    const title = trial + " · " + chk.section;
    [...sourceTabs.children].forEach((btn, i) => btn.setAttribute("aria-pressed", chk.sources[i].role === role));
    heading.replaceChildren(
      div(
        "",
        h("h3", null, title),
        info(plural(sec.rows.length, "row"), " · ", cited.size, " cited · 2023 snapshot"),
      ),
      expanded
        ? iconButton("Close source", "close", () => el.closest("dialog").close())
        : iconButton("Expand source", "expand", () =>
            openSource(chk, arm, role, rows.querySelector(".selected")?.value),
          ),
    );
    rows.setAttribute("aria-label", title + " rows");
    rows.replaceChildren(
      ...sec.rows.map((row) =>
        h(
          "li",
          {
            value: row.i,
            tabindex: -1,
            class: [row.h && "heading", cited.has(row.i) && "cited"].filter(Boolean).join(" "),
          },
          h("span", { class: "rownum" }, row.i, cited.has(row.i) && h("span", { class: "sr" }, " cited")),
          h("span", { class: "quote" }, row.q),
        ),
      ),
    );
    rows.scrollTop = 0;
    metadata.replaceChildren(
      div(
        "reader-bottom",
        h("span", null, "Cited row"),
        h(
          "a",
          {
            href: "https://clinicaltrials.gov/study/" + encodeURIComponent(trial),
            target: "_blank",
            rel: "noopener noreferrer",
          },
          "Current registry",
          icon("out"),
        ),
      ),
      info("The registry may have changed since this snapshot."),
      ...(expanded
        ? [
            details(
              "Source identifiers",
              facts([["SHA-256", sec.source_sha256], ...sec.rows.map((r) => ["Row " + r.i, r.id])]),
            ),
          ]
        : []),
    );
  }
  function jump(next, i) {
    if (role !== next) show(next);
    const row = rows.querySelector('[value="' + Number(i) + '"]');
    if (!row) return;
    rows.querySelector(".selected")?.classList.remove("selected");
    row.classList.add("selected");
    row.focus({ preventScroll: true });
    rows.scrollTop = row.offsetTop - (rows.clientHeight - row.offsetHeight) / 2;
    if (!expanded) el.scrollIntoView({ block: "nearest" });
  }
  show(initial);
  return { el, jump };
}

export function openSource(chk, arm, role, i) {
  const { el, jump } = sourceReader(chk, arm, role, true);
  const dialog = h(
    "dialog",
    {
      "aria-label": "Original source rows",
      onclose: () => dialog.remove(),
      onclick: (event) => {
        if (event.target === dialog) dialog.close();
      },
    },
    el,
  );
  document.body.append(dialog);
  dialog.showModal();
  if (i != null) jump(role, i);
}

export function estimatePair(chk, arm, jump) {
  const inputs = arm.clauses.find((cl) => cl.calculation?.operation === "difference").calculation.inputs;
  return div(
    "estimates",
    inputs
      .slice()
      .sort((a, b) => a.i - b.i)
      .map(({ role, i }) => {
        const match = chk.arms.G.bindings.find((b) => b.role === role && b.positions.at(-1) === i);
        if (!match) return button("estimate", () => jump(role, i), "Row " + i, icon("out"));
        const f = match.fields;
        const estimate = f.estimate + (/percentage/i.test(f.unit) ? "%" : " " + f.unit);
        return button(
          "estimate",
          () => jump(role, i),
          h("span", null, f.arm || f.heading),
          h("strong", null, estimate),
          h(
            "span",
            { class: "hint" },
            f.lower != null && f.upper != null && "Interval " + f.lower + "–" + f.upper,
            f.sample_size &&
              h("span", { class: "sample-size" }, "n = " + Number(f.sample_size).toLocaleString("en-US")),
          ),
          h("span", { class: "rowlink" }, icon("source"), "Row " + i, icon("out")),
        );
      }),
  );
}

// This fixture records contiguous phases starting at cycle 1 in both cohorts.
// The unfilled positions show what the section doesn't document.
export function cyclePlot(calculations, jump) {
  const ceiling = Math.max(...calculations.map((c) => Number(c.result)));
  return div(
    "cycle-plot",
    calculations.map(({ inputs, result }, index) => {
      const last = inputs.at(-1);
      return button(
        "cycle-row",
        () => jump(last.role, last.i),
        div(
          "cycle-heading",
          h("strong", null, "Cohort " + (index + 1) + " · Cycles 1–" + result),
          h("span", { class: "rowlink" }, "Row " + last.i, icon("out")),
        ),
        h(
          "span",
          { class: "cycle-scale", "aria-hidden": "true" },
          Array.from({ length: ceiling }, (_, i) => h("i", { class: i >= Number(result) ? "unknown" : "" })),
        ),
      );
    }),
  );
}
