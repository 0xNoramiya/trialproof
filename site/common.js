// All recorded strings are text. Only the manifest can select a JSON file.
export const example = "1adc970c-d433-44d0-aa09-d3834986f7a2";
export const cycles = "43ce26e5-03fa-4e9d-b0eb-6ea356295753";
export const methods = { G: "Graph", V: "Dense", F: "Full section", A: "Flat facts" };
export const methodKeys = Object.keys(methods);
export const sections = ["Results", "Intervention", "Eligibility", "Adverse Events"];
export const repository = "https://github.com/0xNoramiya/trialproof";
export const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export const secs = (n) => (n == null ? "n/a" : Number(n).toFixed(1) + " s");
export const ratio = (n) => (n == null ? "n/a" : Number(n).toFixed(3));
export const plural = (n, w) => n + " " + w + (n === 1 ? "" : "s");
export const $ = (selector) => document.querySelector(selector);
export const linkTo = (id) => "#/check/" + encodeURIComponent(id);

export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid != null && kid !== false) el.append(kid instanceof Node ? kid : String(kid));
  }
  return el;
}
export const div = (cls, ...kids) => h("div", { class: cls }, kids);
export const p = (...kids) => h("p", null, kids);
export const info = (...kids) => h("p", { class: "hint" }, kids);
export const label = (...kids) => h("span", { class: "label" }, kids);
export const button = (cls, onclick, ...kids) => h("button", { type: "button", class: cls, onclick }, kids);
export const link = (href, cls, ...kids) => h("a", { href, class: cls }, kids);
export const go = (href, name) => link(href, "button", name, icon("right"));
export const details = (title, ...kids) => h("details", null, h("summary", null, title), kids);
export const facts = (entries) =>
  h(
    "dl",
    { class: "facts" },
    entries.map(([name, value]) => [h("dt", null, name), h("dd", null, value ?? "Unavailable")]),
  );
export function select(name, options, current, change) {
  return h(
    "select",
    { "aria-label": name, onchange: (e) => change(e.target.value) },
    options.map((x) => {
      const [value, title] = Array.isArray(x) ? x : [x, x];
      return h("option", { value, selected: value === current }, title);
    }),
  );
}
export function table(title, headings, rows) {
  return h(
    "div",
    { class: "tablewrap", tabindex: "0", role: "region", "aria-label": title },
    h(
      "table",
      null,
      h(
        "thead",
        null,
        h(
          "tr",
          null,
          headings.map((x) => h("th", { scope: "col" }, x)),
        ),
      ),
      h(
        "tbody",
        null,
        rows.map((cols) =>
          h(
            "tr",
            null,
            cols.map((x, i) => (i ? h("td", { "data-title": headings[i] }, x) : h("th", { scope: "row" }, x))),
          ),
        ),
      ),
    ),
  );
}
const icons = {
  close: "M5 5l14 14M5 19 19 5",
  wrong: "M12 2a10 10 0 1 0 .01 0M8 8l8 8m0-8-8 8",
  alert: "M12 2a10 10 0 1 0 .01 0M12 7v6m0 3v.1",
  search: "M10.5 3a7.5 7.5 0 1 0 .01 0M16 16l5 5",
  copy: "M8 8h13v13H8zM15 5V3H3v12h2",
  save: "M3 15v6h18v-6M12 3v13m-5-5 5 5 5-5",
  left: "M20 12H4m7-7-7 7 7 7",
  next: "m9 6 6 6-6 6",
  prev: "m15 6-6 6 6 6",
  replay: "M3 10a9 9 0 1 1 1.6 8M3 4v6h6M12 8v5l3 2",
  chart: "M3 3v18h18M8 16v-5m5 5V6m5 10V9",
  expand: "M3 10V3h7m4 0h7v7m0 4v7h-7m-4 0H3v-7",
  book: "M12 6Q8 3 2 5v15q6-2 10 1 4-3 10-1V5q-6-2-10 1v15",
  terminal: "m4 5 7 7-7 7m8 0h8",
  stack: "m12 2 10 5-10 5L2 7Zm-10 10 10 5 10-5M2 17l10 5 10-5",
};
export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, icons[name] ? "path" : "use");
  if (icons[name]) path.setAttribute("d", icons[name]);
  else path.setAttribute("href", "#" + name);
  svg.append(path);
  return svg;
}
export function iconButton(title, name, onclick) {
  return h("button", { type: "button", class: "icon-button", "aria-label": title, title, onclick }, icon(name));
}
export const eyebrow = (name, title) => h("p", { class: "eyebrow" }, icon(name), title);

const cache = new Map();
async function json(path) {
  if (!cache.has(path))
    cache.set(
      path,
      fetch(path, { cache: "no-cache" })
        .then((r) => {
          if (!r.ok) throw new Error("The recording could not be loaded.");
          return r.json();
        })
        .catch((error) => {
          cache.delete(path);
          throw error;
        }),
    );
  return cache.get(path);
}
export const catalogue = () => json("data/index.json");
export async function loadCheck(id) {
  const meta = (await catalogue()).checks.find((x) => x.uid === id);
  if (!meta) return null;
  const check = await json("data/checks/" + encodeURIComponent(meta.uid) + ".json");
  if (check.uid !== id || meta.run !== check.run.id || meta.statement !== check.statement)
    throw new Error("Mismatched recording");
  return check;
}
export const loadRun = (entry) => json("data/runs/" + encodeURIComponent(entry.slug) + ".json");

export function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 3000);
}
export async function copy(text, msg) {
  try {
    await navigator.clipboard.writeText(text);
    toast(msg);
  } catch {
    const field = h("textarea", { class: "offscreen", readonly: true });
    const previous = document.activeElement;
    field.value = text;
    document.body.append(field);
    field.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      /* blocked */
    }
    field.remove();
    previous?.focus({ preventScroll: true });
    toast(ok ? msg : "Clipboard access blocked. Use the download or select the text.");
  }
}
export function verdict(arm) {
  return (
    (arm?.valid && { Entailment: "Supported", Contradiction: "Contradicted" }[arm.review.verdict]) || "Needs review"
  );
}
export function status(name) {
  const code = { Contradicted: "wrong", Supported: "check" }[name] || "alert";
  return h("span", { class: "status " + code }, icon(code), name);
}
export const replay = () => div("replay", icon("replay"), "Recorded replay", h("span", null, "NLI4CT 2023 · Dev"));
export const disclaimer = () =>
  info("Human sign-off required. Research use only. Never use these results for treatment decisions.");
export const trialOf = (chk, role) => (role === "Secondary" ? chk.secondary : chk.primary);
export const sectionOf = (chk, role) => chk.source_sections[trialOf(chk, role) + "|" + chk.section];
export const rowRef = (chk, role, i) => sectionOf(chk, role)?.rows[i];

export const outcomes = {
  G_only: "Graph only correct",
  V_only: "Dense only correct",
  both_correct: "Both correct",
  both_wrong: "Both wrong",
};
export function outcome(claim) {
  const { G, V } = claim.arms;
  if (G?.correct == null || V?.correct == null) return null;
  return G.correct === V.correct ? (G.correct ? "both_correct" : "both_wrong") : G.correct ? "G_only" : "V_only";
}
