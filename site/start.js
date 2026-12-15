// Set the initial route before first paint, including on direct links to recordings.
if (location.hash.startsWith("#/") && location.hash.length > 2) {
  document.documentElement.setAttribute("data-workspace", "");
} else {
  const hero = document.createElement("link");
  hero.rel = "preload";
  hero.as = "image";
  hero.href = matchMedia("(max-width: 760px)").matches ? "cell-small.webp" : "cell.webp";
  document.head.append(hero);
}
