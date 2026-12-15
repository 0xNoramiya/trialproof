import { $, h, p, div, icon, go, button, catalogue, loadCheck, reduced } from "./common.js";
import { initHome } from "./home.js";
import { library, remember } from "./library.js";
import { review } from "./review.js";
import { benchmark, local } from "./benchmark.js";

const main = $("#main"), workspace = $("#workspace"), landing = $("#landing");
const menu = $(".menu"), nav = $("#nav");
function toggle(open) {
  menu.setAttribute("aria-expanded", open);
  nav.classList.toggle("open",open);
}
menu.onclick = () => {
  toggle(!nav.classList.contains("open"));
  if (nav.classList.contains("open")) nav.querySelector("a").focus();
};
document.addEventListener("click", e=>{
  if (!menu.contains(e.target)) toggle(false);
});
document.addEventListener("keydown", e=>{
  if (e.key==="Escape" && nav.classList.contains("open")) { toggle(false); menu.focus(); }
});
document.addEventListener("focusin", e=>{
  if (e.target!==menu && !nav.contains(e.target)) toggle(false);
});
$(".skip").onclick = e=>{ e.preventDefault(); main.focus(); main.scrollIntoView(); };
const homeTitle = document.title;
let version=0;

async function route(event) {
  const myVersion=++version;
  const [page,id] = location.hash.startsWith("#/") ? location.hash.slice(2).split("/") : [""];
  const how = location.hash==="#how";
  const home = !page;
  const oldHome = !landing.hidden;
  document.querySelector("dialog[open]")?.close();
  toggle(false);
  landing.hidden = !home;
  workspace.hidden = home;
  document.querySelectorAll("[data-nav]").forEach(a=>a.setAttribute("aria-current",a.dataset.nav===page ? "page":"false"));
  $("#open-demo").replaceChildren(page==="check" ? "All checks" : "Open demo", icon(page==="check" ? "stack" : "out"));
  if (home) {
    document.title = homeTitle;
    if (how) {
      $("#how").focus({preventScroll:true});
      $("#how").scrollIntoView({behavior:event && oldHome && !reduced()?"smooth":"instant"});
    } else if (event) { main.focus({preventScroll:true}); window.scrollTo(0,0); }
    return;
  }

  const missing = () => div("page",h("h1",null,"Recording not found"),p("This link does not match an available recording."),go("#/check","Browse checks"));
  window.scrollTo(0,0);
  if (event) main.focus({preventScroll:true});
  workspace.setAttribute("aria-busy","true");
  workspace.replaceChildren(div("page",p("Opening workspace…")));
  try {
    let content;
    if (page==="local") content = local();
    else if (page==="evaluation") content = await benchmark(id);
    else if (page==="check") {
      const index = await catalogue();
      if (!id) content = library(index);
      else {
        const chk = await loadCheck(id);
        if (version !== myVersion) return;
        if (chk) {
          content = review(chk,index);
          remember(chk);
        }
      }
    }
    if (version !== myVersion) return;
    workspace.replaceChildren(content || missing());
    if (page==="evaluation" && id) { $("#cases")?.focus({preventScroll:true}); $("#cases")?.scrollIntoView(); }
  } catch (error) {
    if (version !== myVersion) return;
    console.error(error);
    workspace.replaceChildren(div("page",h("h1",null,"Recording unavailable"),
      p("We couldn’t load the saved data. If you’re running locally, check the site export."),
      button("button",()=>route(),"Try again"),go("#/local","Local setup")));
  }
  workspace.removeAttribute("aria-busy");
  document.title = (workspace.querySelector("h1")?.textContent || "Workspace") + " · TrialProof";
}

initHome();
window.addEventListener("hashchange", route);
route();
