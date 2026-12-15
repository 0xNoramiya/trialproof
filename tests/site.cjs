// Optional browser checks for the default make site export. Requires Playwright + Chromium.
// Serve only site/ files to this browser context and enforce the Vercel security headers.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "../site");
const index = require("../site/data/index.json");
const headers = Object.fromEntries(require("../site/vercel.json").headers[0].headers.map((h) => [h.key, h.value]));
const host = "https://trialproof.test/";
const errors = [];

async function open(browser) {
  const page = await browser.newPage({
    viewport: { width: 1366, height: 850 },
    permissions: ["clipboard-write", "clipboard-read"],
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(5000);
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    const file = path.join(root, url.pathname === "/" ? "/index.html" : url.pathname);
    if (!url.href.startsWith(host) || !file.startsWith(root + path.sep) || !fs.existsSync(file)) {
      errors.push("Unexpected request " + url.href);
      return route.abort();
    }
    return route.fulfill({ path: file, headers });
  });
  await page.goto(host);
  await page.waitForSelector(".slide");
  return page;
}

async function walkthrough(page) {
  await page.locator(".note .cycle-row").last().click();
  assert.match(await page.innerText("dialog .selected"), /Cycles 8-10/);
  await page.keyboard.press("Escape");
  await page.locator(".probe.path").focus();
  await page.keyboard.press("Enter");
  await page.locator("#example .estimate").last().click();
  assert.match(await page.innerText("dialog .selected"), /89\s+\(88 to 90\)/);
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("#example .estimate:last-child:focus").count(), 1);
  await page.click("#example .button");
  assert.match(await page.innerText("#example"), /1 percentage point/);
  await page.click("#example .button");
  await page.waitForSelector(".assessment");
  assert.equal(await page.innerText(".assessment .status"), "Contradicted");
  assert.equal(await page.innerText(".original mark"), "13.2% difference");
  await page.locator(".review .estimate").last().click();
  const row = page.locator(".selected");
  const box = await row.boundingBox();
  assert(box.y >= 68 && box.y + box.height <= page.viewportSize().height);
  if (await page.locator("dialog").count()) await page.keyboard.press("Escape");
  await page.click(".review-buttons button");
  await page.waitForSelector(".toast.show");
  const note = await page.evaluate(() => navigator.clipboard.readText());
  assert.match(note, /NCT00066573 Results, row 17/);
  assert.match(note, /difference = 1/);
  const download = page.waitForEvent("download");
  await page.locator(".review-buttons button").last().click();
  assert.equal(fs.readFileSync(await (await download).path(), "utf8"), note);
  await page.click("text=Graph paths");
  assert.equal(await page.locator(".path-node").count(), 5);
  await page.click('[aria-label="Next path"]');
  assert.match(await page.innerText(".path-frame"), /88%/);
  await page.click(".path-rows .chip");
  await page.keyboard.press("Escape");
  await page.click("text=Compare methods");
  await page.getByRole("button", { name: "Inspect", exact: true }).click();
  assert.match(await page.innerText(".assessment"), /Dense retrieval/);
  await page.click("text=Run details");
  assert.match(await page.innerText(".trace"), /Dense retrieval/);
  await page.click('[aria-label="Next check"]');
  await page.waitForSelector(".issues");
  assert.match(await page.innerText(".issues"), /later cycles/);
  await page.click("#open-demo");
  await page.fill("input[type=search]", "");
  await page.click(".filters .plain");
  assert.equal(await page.locator(".entries .entry").count(), 2);
  await page.click("text=Clear history");
  assert.equal(await page.locator(".entries .entry").count(), 0);
  await page.click("text=Reset filters");
  await page.fill("input[type=search]", "13.2%");
  assert.equal(await page.locator(".entries .entry").count(), 1);
  await page.click(".lookup-box>summary");
  await page.click("text=Fill example");
  const original = await page.inputValue("textarea");
  await page.fill("textarea", original.replace("13.2%", "-13.2%"));
  await page.click("text=Find recording");
  assert.match(await page.innerText(".lookup-result"), /No exact recording/);
  assert.equal(await page.locator(".assessment:visible").count(), 0);
  await page.fill("textarea", original);
  await page.click("text=Find recording");
  await page.waitForSelector(".assessment");
}

async function reports(page) {
  await page.goto(host + "#/evaluation");
  await page.waitForSelector(".report");
  for (const [i, n] of [9, 5, 8, 10].entries()) {
    await page.locator(".outcomes button").nth(i).click();
    assert.equal(await page.locator(".explorer tbody tr").count(), n);
  }
  await page.selectOption('[aria-label="Paired outcome"]', "");
  await page.selectOption('[aria-label="Trial section"]', "Intervention");
  assert.equal(await page.locator(".explorer tbody tr").count(), 8);
  await page.locator(".case a").first().click();
  await page.waitForSelector(".assessment");
  await page.goBack();
  await page.waitForSelector(".explorer");
  assert.equal(await page.locator(".explorer tbody tr").count(), 8);
  await page.locator(".run-picker button").last().click();
  assert.equal(await page.locator(".explorer tbody tr").count(), 2);
  await page.goto(host + "#/");
  await page.click(".dot-row.V_only");
  await page.waitForSelector(".explorer");
  assert.equal(await page.locator(".explorer tbody tr").count(), 5);
}

async function inspectAll(page) {
  let paths = 0;
  for (const [i, c] of index.checks.entries()) {
    const data = require("../site/data/checks/" + c.uid + ".json");
    await page.setViewportSize({ width: [320, 768, 1024, 1440][i % 4], height: 820 });
    await page.goto(host + "#/check/" + c.uid);
    await page.waitForFunction(
      (phrase) => document.querySelector(".original q")?.textContent === phrase,
      c.statement,
    );
    assert.equal(await page.innerText(".assessment .status"), c.verdict);
    assert.equal(
      await page.locator(".rows li").count(),
      data.source_sections[c.primary + "|" + c.section].rows.length,
    );
    if (c.secondary) {
      await page.locator(".reader-tabs button").last().click();
      assert.equal(
        await page.locator(".rows li").count(),
        data.source_sections[c.secondary + "|" + c.section].rows.length,
      );
    }
    await page.click("text=Graph paths");
    const total = Object.values(data.arms.G.paths).reduce((n, r) => n + r.paths.length, 0);
    assert.equal(await page.locator(".path-picker option").count(), total);
    paths += total;
    const bad = await page.evaluate(() => {
      const picker = document.querySelector(".path-picker select");
      for (let i = 0; i < picker.options.length; i++) {
        picker.selectedIndex = i;
        picker.dispatchEvent(new Event("change"));
        if (
          document.body.scrollWidth > innerWidth ||
          /\b(null|undefined|false|NaN)\b/.test(document.querySelector(".path-frame").innerText)
        )
          return i;
      }
      return -1;
    });
    assert.equal(bad, -1, c.uid);
    await page.click("text=Compare methods");
    assert.equal(await page.locator(".compare>div tbody tr").count(), Object.keys(data.arms).length);
  }
  console.log(index.checks.length + " recorded checks, " + paths + " graph paths");
}

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await open(browser);
    for (const width of [1366, 390]) {
      await page.evaluate(() => localStorage.clear());
      await page.setViewportSize({ width, height: 844 });
      if (width < 760) {
        await page.click(".menu");
        await page.keyboard.press("Escape");
        assert.equal(await page.getAttribute(".menu", "aria-expanded"), "false");
      }
      await walkthrough(page);
      await reports(page);
      await page.goto(host + "#/");
    }
    await inspectAll(page);
    assert.deepEqual(errors, []);
    console.log("Browser checks passed.");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e, errors);
  process.exitCode = 1;
});
