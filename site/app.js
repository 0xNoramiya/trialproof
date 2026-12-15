import { $, h, p, div, icon, go, button, catalogue, loadCheck, reduced, linkTo, example } from "./common.js";
import { initHome } from "./home.js";
import { library, remember } from "./library.js";
import { review } from "./review.js";
import { benchmark, local } from "./benchmark.js";

const main = $("#main"),
  workspace = $("#workspace"),
  landing = $("#landing");
const menu = $(".menu"),
  nav = $("#nav");
function toggle(open) {
  menu.setAttribute("aria-expanded", open);
  nav.classList.toggle("open", open);
}
menu.onclick = () => {
  toggle(!nav.classList.contains("open"));
  if (nav.classList.contains("open")) nav.querySelector("a").focus();
};
document.addEventListener("click", (e) => {
  if (!menu.contains(e.target)) toggle(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && nav.classList.contains("open")) {
    toggle(false);
    menu.focus();
  }
});
document.addEventListener("focusin", (e) => {
  if (e.target !== menu && !nav.contains(e.target)) toggle(false);
});
$(".skip").onclick = (e) => {
  e.preventDefault();
  main.focus();
  main.scrollIntoView();
};
const homeTitle = document.title;
let version = 0;
let homeReady = false;

async function route(event) {
  const myVersion = ++version;
  const saved = window.history.state?.returnTo;
  const [page, id] = location.hash.startsWith("#/") ? location.hash.slice(2).split("/") : [""];
  const how = location.hash === "#how";
  const home = !page;
  const oldHome = !landing.hidden;
  document.querySelector("dialog[open]")?.close();
  toggle(false);
  landing.hidden = !home;
  workspace.hidden = home;
  document.documentElement.removeAttribute("data-workspace");
  document
    .querySelectorAll("[data-nav]")
    .forEach((a) => a.setAttribute("aria-current", a.dataset.nav === page ? "page" : "false"));
  const action = $("#open-demo");
  action.href = "#/check";
  action.replaceChildren(page === "check" ? "All checks" : "Open demo", icon(page === "check" ? "stack" : "out"));
  if (home) {
    if (!homeReady) {
      initHome();
      homeReady = true;
    }
    document.title = homeTitle;
    if (saved) {
      restorePosition(saved);
    } else if (how) {
      $("#how").focus({ preventScroll: true });
      $("#how").scrollIntoView({ behavior: event && oldHome && !reduced() ? "smooth" : "instant" });
    } else if (event) {
      main.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
    return;
  }

  const missing = () =>
    div(
      "page",
      h("h1", null, "Recording not found"),
      p("This link does not match an available recording."),
      go("#/check", "Browse checks"),
    );
  window.scrollTo(0, 0);
  if (event) main.focus({ preventScroll: true });
  workspace.setAttribute("aria-busy", "true");
  workspace.replaceChildren(div("page", p("Opening workspace…")));
  try {
    let content;
    if (page === "local") content = local();
    else if (page === "evaluation") content = await benchmark(id, saved);
    else if (page === "check") {
      const index = await catalogue();
      if (!id) {
        if (myVersion !== version) return;
        content = library(index);
        const sample = index.checks.find((c) => c.uid === example) || index.checks[0];
        action.href = sample ? linkTo(sample.uid) : "#/local";
        action.replaceChildren(sample ? "View sample" : "Run locally", icon("right"));
      } else {
        const chk = await loadCheck(id);
        if (version !== myVersion) return;
        if (chk) {
          content = review(chk, index);
          remember(chk);
        }
      }
    }
    if (version !== myVersion) return;
    workspace.replaceChildren(content || missing());
    if (saved) restorePosition(saved);
    else if (page === "evaluation" && id) {
      $("#cases")?.focus({ preventScroll: true });
      $("#cases")?.scrollIntoView();
    }
  } catch (error) {
    if (version !== myVersion) return;
    console.error(error);
    workspace.replaceChildren(
      div(
        "page",
        h("h1", null, "Recording unavailable"),
        p("We couldn’t load the saved data. If you’re running locally, check the site export."),
        button("button", () => route(), "Try again"),
        go("#/local", "Local setup"),
      ),
    );
  }
  workspace.removeAttribute("aria-busy");
  document.title = (workspace.querySelector("h1")?.textContent || "Workspace") + " · TrialProof";
}

// Back from a case should return to the same filtered row, even deep in the report.
function restorePosition(saved) {
  if (saved.link) {
    const target = [...document.querySelectorAll(".entry, .case a")].find((a) => a.hash === saved.link);
    target?.focus({ preventScroll: true });
  }
  window.scrollTo(0, saved.y);
}
document.addEventListener("click", (event) => {
  const a = event.target.closest(".entries .entry, .case a");
  if (!a || event.metaKey || event.ctrlKey || event.shiftKey) return;
  const returnTo = {
    link: a.hash,
    y: scrollY,
    report: [...document.querySelectorAll(".run-picker button")].findIndex((b) =>
      b.matches('[aria-pressed="true"]'),
    ),
    outcome: $("#cases select")?.value,
    section: $("#cases select:nth-of-type(2)")?.value,
  };
  window.history.replaceState({ returnTo }, "");
});

// A repeated hash link does not fire hashchange.
document.addEventListener("click", (event) => {
  const anchor = event.target.closest('a[href^="#/"]');
  if (!anchor || anchor.hash !== location.hash || event.metaKey || event.ctrlKey || event.shiftKey) return;
  event.preventDefault();
  main.focus({ preventScroll: true });
  window.scrollTo(0, 0);
});
window.addEventListener("hashchange", route);
route();
