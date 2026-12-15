import {
  $,
  h,
  p,
  info,
  icon,
  div,
  linkTo,
  link,
  button,
  select,
  eyebrow,
  status,
  sections,
  example,
  cycles,
  plural,
} from "./common.js";

// Editorial search titles only. Results, notes and scoring always use the exact NLI4CT statement.
export const titles = {
  "015dd869-db90-45a9-a951-9dc7dc2b2e01": "Does a brain or colon cancer diagnosis meet the eligibility criteria?",
  "0a079cca-abde-42cf-9cec-a76e7a380e14": "Can both cohorts complete the intervention without surgery?",
  "0ddb07ae-6e70-436d-8723-f609e59c57da": "Is pralatrexate dosing based on body weight?",
  "1adc970c-d433-44d0-aa09-d3834986f7a2": "Did five-year event-free survival differ by 13.2% between cohorts?",
  "1c4e3fe3-b5fe-4ea3-8d9e-0ce1502080e7": "Did cohort 1 report more total adverse events than cohort 2?",
  "31105b43-832b-48bc-a78d-ee90c155ca44":
    "Does only the primary trial require 30 days of hot flashes before registration?",
  "32ed503c-1cfd-44f6-b8bb-23d9d175d73d": "Is the ability to undergo a PET scan required?",
  "43ce26e5-03fa-4e9d-b0eb-6ea356295753": "Are 17 three-week cycles documented for both cohorts?",
  "4519d1cf-7f78-4aa8-85d6-ac94f7eb75a3":
    "Does the secondary trial report one case of diarrhea and the primary more than 14 event types?",
  "51be7c95-8da4-419c-950c-91ebdd2c3fe5":
    "Does every patient in the primary trial receive a higher dose of BKM120?",
  "5de9caeb-9dd5-4535-8fe3-289450d9c626":
    "Was the percentage of patients with CNS metastases higher with trastuzumab plus capecitabine than with lapatinib plus capecitabine?",
  "62e449ad-16b3-479d-94a5-ffc435b5e99c": "Does the trial exclude patients with malignant brain tumors?",
  "6402e13a-7cfb-4774-b7f9-80ecb79fda2a":
    "Does only the secondary trial use oral medication, and is it the only route there?",
  "68379456-775b-463b-bfdb-d8aa42c9124b":
    "Do both trials require female participants with confirmed advanced breast cancer?",
  "6b9162d0-0816-46d4-81af-c60028dcc63b":
    "Do the trials differ on elevated ejection fraction for patients aged 55 or older?",
  "70677d5f-7022-404c-8410-d1f89366d92f": "Do both trials measure pCR and tumor diameter?",
  "7271e0db-bb82-423f-ad95-5ffa84fab97e": "Did the primary trial report more cases of urosepsis?",
  "734423d5-4b47-4448-ab98-811015d626f0": "Did multiple patients experience neutropenia in each cohort?",
  "8460a212-8054-4bd2-b4e6-af1d137a2f79": "Do the trials use different units of measure?",
  "8b91cab9-d858-45f3-bf8d-3d6fc55b4818": "Does the results section report two different measurements?",
  "8d9f94e3-871b-4fb4-a522-0a73d9d0ec3c":
    "Do the trials define complete response differently for the same objective response outcome?",
  "961a956e-fece-4baa-a2ad-d3a5320bd9d2":
    "Was the shortest progression-free survival in cohort 1 under three weeks?",
  "a5baab2c-9c32-4301-a574-4ba5a0c2eb00":
    "Do both trials require at least four months of hot flashes before registration?",
  "b0b61978-57db-4a1c-812c-509e8b05f2dc":
    "Do the two cohorts receive identical interventions for different cancers?",
  "bebfc78e-b35f-4677-8342-9567a7e795a1":
    "Did the secondary trial report one case of diarrhea and the primary none?",
  "c2217d42-e90c-4ffe-b084-e653b9ace4d5":
    "Do both records show multiple cases of epilepsy and no cardiac or infection events?",
  "c40fdf91-9f81-454a-bba9-ec5c950cef6e": "Did one cohort receive a placebo?",
  "c7dc582a-4a58-4cb5-b980-b2d2b6a128c3": "Were cardiac and neural adverse events absent from the record?",
  "e6a4e9a6-56b8-4a30-9743-eb02688c090f":
    "Are both the node-positive and node-negative cases eligible under the stated criteria?",
  "e9fd065c-342c-4dfb-9c1c-a4c0c44d0acd":
    "Is oral anastrozole given to all primary trial patients and no secondary trial patients?",
  "f0e845f9-8991-45b5-a520-51e934756f7a": "Is the primary intervention an oral drug and the secondary a procedure?",
  "f42e1874-343a-43ed-bb0c-884509c4793c":
    "Does one study report objective response as a percentage and the other progression or death as a count?",
  "fe876bb0-7ce3-4197-81ad-920f1f77938e": "Is the difference between the two cohort results minimal?",
  "fef5aedb-21c0-4130-b8a3-cb1df5017c7a": "Is the adverse events section empty?",
};
const historyKey = "trialproof.history.v1";
const filters = { query: "", section: "", type: "", recent: false };
function historyList() {
  try {
    const list = JSON.parse(localStorage.getItem(historyKey));
    if (Array.isArray(list)) return list;
  } catch {
    /* optional browser storage */
  }
  return [];
}
export function remember(check) {
  const list = historyList().filter((item) => item.uid !== check.uid);
  list.unshift({ uid: check.uid, at: new Date().toISOString() });
  try {
    localStorage.setItem(historyKey, JSON.stringify(list.slice(0, 20)));
  } catch {
    /* storage disabled */
  }
}
export function ordered(checks) {
  const featured = [example, cycles, "7271e0db-bb82-423f-ad95-5ffa84fab97e"];
  const order = (x) => (featured.includes(x.uid) ? featured.indexOf(x.uid) : featured.length);
  return [...checks].sort((a, b) => order(a) - order(b));
}
function matches(check, query) {
  const text = [check.primary, check.secondary, check.statement, titles[check.uid], check.section, check.verdict]
    .join(" ")
    .toLowerCase();
  return query
    .toLowerCase()
    .trim()
    .split(/\s+/)
    .every((term) => text.includes(term));
}

function entry(c) {
  const trial = c.primary + (c.secondary ? " + " + c.secondary : "");
  return link(
    linkTo(c.uid),
    "entry",
    div(
      "entry-text",
      h("span", { class: "trial" }, trial, " · ", c.section),
      h("span", null, titles[c.uid] || c.statement),
    ),
    status(c.verdict),
    icon("right"),
  );
}

// A lookup can never run inference. Compare exact strings, including signs and punctuation.
function lookup(checks) {
  const trials = [...new Set(checks.flatMap((c) => [c.primary, c.secondary]).filter(Boolean))].sort();
  const field = (title) =>
    h("input", {
      list: "trials",
      placeholder: "NCT00000000",
      maxlength: 11,
      autocomplete: "off",
      spellcheck: "false",
      "aria-label": title,
    });
  const primary = field("Primary trial");
  primary.required = true;
  const secondary = field("Secondary trial");
  const section = select("Section", [["", "Choose section"], ...sections], "", () => {});
  section.required = true;
  const claim = h("textarea", {
    placeholder: "Paste the original public claim",
    maxlength: 1000,
    required: true,
    rows: 3,
    spellcheck: "false",
  });
  const message = h("div", { class: "lookup-result", "aria-live": "polite" });
  const form = h(
    "form",
    { class: "lookup", onsubmit: submit, oninput: () => message.replaceChildren() },
    p(
      "Find a recording by its exact wording and trial IDs. Edits receive no verdict. Do not enter patient information.",
    ),
    h(
      "datalist",
      { id: "trials" },
      trials.map((value) => h("option", { value })),
    ),
    div(
      "scope",
      h("label", null, "Primary trial", primary),
      h("label", null, "Secondary (optional)", secondary),
      h("label", null, "Section", section),
    ),
    h("label", null, "Claim", claim),
    div(
      "row",
      h("button", { type: "submit", class: "button" }, "Find recording", icon("right")),
      button("plain", () => fill(checks[0]), "Fill example"),
    ),
    message,
  );
  function fill(c) {
    primary.value = c.primary;
    secondary.value = c.secondary || "";
    section.value = c.section;
    claim.value = c.statement;
    message.replaceChildren();
  }
  function submit(event) {
    event.preventDefault();
    const a = primary.value.trim().toUpperCase(),
      b = secondary.value.trim().toUpperCase();
    if (![a, b].filter(Boolean).every((id) => /^NCT\d{8}$/.test(id))) {
      message.replaceChildren(p("Use NCT followed by eight digits for each trial."));
      return;
    }
    if (a === b) {
      message.replaceChildren(p("Choose two different trials."));
      return;
    }
    const related = checks.filter((c) => c.primary === a || c.secondary === a);
    const exact = related.find(
      (c) =>
        c.primary === a &&
        (c.secondary || "") === b &&
        c.section === section.value &&
        c.statement.trim() === claim.value.trim(),
    );
    if (exact) {
      location.hash = linkTo(exact.uid);
      return;
    }
    message.replaceChildren(
      p("No exact recording. This demo cannot evaluate new or edited claims."),
      link("#/local", "textlink", "How local inference works", icon("right")),
      ...(related.length
        ? [
            h("h3", null, "Other recordings for " + a),
            ...related.map((c) => link(linkTo(c.uid), "entry", titles[c.uid] || c.statement, icon("right"))),
          ]
        : []),
    );
  }
  return h("details", { class: "lookup-box" }, h("summary", null, icon("search"), "Match an exact claim"), form);
}
export function library(index) {
  const checks = ordered(index.checks);
  const list = div("entries");
  const summary = h("span", { role: "status" });
  const search = h("input", {
    type: "search",
    value: filters.query,
    placeholder: "Search claims or trial IDs",
    maxlength: 1000,
    "aria-label": "Search claims or trial IDs",
    oninput: () => {
      filters.query = search.value;
      update();
    },
  });
  const section = select("Filter by section", [["", "All sections"], ...sections], filters.section, (x) => {
    filters.section = x;
    update();
  });
  const type = select(
    "Filter by number of trials",
    [
      ["", "All trial types"],
      ["Single", "Single trial"],
      ["Comparison", "Two trials"],
    ],
    filters.type,
    (x) => {
      filters.type = x;
      update();
    },
  );
  const recent = button(
    "plain",
    () => {
      filters.recent = !filters.recent;
      update();
    },
    icon("replay"),
    "Recently viewed",
  );
  const clear = button(
    "plain",
    () => {
      try {
        localStorage.removeItem(historyKey);
      } catch {
        /* storage disabled */
      }
      recent.focus();
      update();
    },
    "Clear history",
  );
  const reset = button(
    "plain",
    () => {
      search.value = filters.query = section.value = filters.section = type.value = filters.type = "";
      filters.recent = false;
      update();
      search.focus();
    },
    "Reset filters",
  );
  function update() {
    const base = filters.recent
      ? historyList()
          .map((x) => checks.find((c) => c.uid === x.uid))
          .filter(Boolean)
      : checks;
    const found = base.filter(
      (c) =>
        (!filters.section || c.section === filters.section) &&
        (!filters.type || c.type === filters.type) &&
        matches(c, filters.query),
    );
    summary.textContent =
      found.length + " of " + plural(base.length, "check") + (filters.recent ? " viewed in this browser" : "");
    recent.setAttribute("aria-pressed", filters.recent);
    clear.hidden = !filters.recent || !base.length;
    reset.hidden = !(filters.query || filters.type || filters.section || filters.recent);
    list.replaceChildren(
      ...(found.length
        ? found.map(entry)
        : [
            div(
              "empty",
              h("h3", null, !base.length && filters.recent ? "No recently viewed checks" : "No matching checks"),
              info("Try another search or reset the filters."),
            ),
          ]),
    );
  }
  update();
  return div(
    "page library",
    eyebrow("replay", "Demo workspace  /  NLI4CT 2023"),
    h("h1", null, "Recorded checks"),
    div(
      "lede",
      p(
        "Choose a question to see the original claim, its verdict and the cited rows. This demo replays saved development runs without live inference.",
      ),
    ),
    checks.length > 0 && lookup(checks),
    div("filters", div("search", icon("search"), search), section, type, recent),
    div("list-head", summary, clear, reset),
    list,
  );
}
