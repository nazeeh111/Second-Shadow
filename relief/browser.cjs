"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { spawnSync } = require("node:child_process");
const { chromium } = require("playwright");

async function run() {
  const live = process.argv.includes("--live");
  const file = resolve("docs/relief.html");
  const url = live
    ? "https://nazeeh111.github.io/Second-Shadow/relief.html?rev=" +
      process.env.GITHUB_SHA
    : pathToFileURL(file).href;
  const browser = await chromium.launch({
    executablePath: process.env.GUIDE_CHROME,
    headless: true,
  });
  try {
    const ctx = await browser.newContext({
      offline: !live,
      acceptDownloads: true,
    });
    const page = await ctx.newPage();
    const traffic = [],
      errors = [];
    page.on("request", (req) => {
      if (/^https?:/.test(req.url())) traffic.push(req.url());
    });
    page.on("pageerror", (err) => errors.push(err.message));
    const response = await page.goto(url);
    if (live) {
      assert.equal(response.status(), 200);
      assert.deepEqual(await response.body(), fs.readFileSync(file));
    }
    const at = (k) => page.locator("#" + k);
    const txt = (k) => at(k).innerText();
    const ready = async () => {
      await at("valid").waitFor({ state: "visible" });
      await at("result").locator("p").waitFor({ state: "visible" });
      assert.equal(await txt("pending"), "");
      assert.match(await page.locator(".notice").innerText(), /ABSTAIN/);
    };
    const hit = async (k) => {
      await at(k).click();
      await ready();
    };
    const select = async (k, value) => {
      await at(k).selectOption(value);
      await ready();
    };
    async function width(w) {
      await page.setViewportSize({ width: w, height: w < 600 ? 844 : 900 });
      const failures = await page.evaluate(() =>
        [
          document.documentElement,
          ...document.querySelectorAll(
            "header,main,.board,#subplan,#map,aside,.heading,.chart,.choice,#assignments,.quick,.scale,dialog[open],.stat,nav,.views,.check",
          ),
        ]
          .filter(
            (v) =>
              v.getClientRects().length && v.scrollWidth > v.clientWidth + 1,
          )
          .map((v) => [
            v.tagName,
            v.id,
            v.className,
            v.clientWidth,
            v.scrollWidth,
          ]),
      );
      assert.deepEqual(failures, [], w + "px " + JSON.stringify(failures));
    }
    async function shot(tag) {
      fs.mkdirSync(".work/guide", { recursive: true });
      const buffer = await page.screenshot({
        path: ".work/guide/relief-" + tag + ".png",
        fullPage: true,
      });
      console.log("Planner screenshot", tag, buffer.length);
      if (live && process.env.GUIDE_PREVIEWS === "true") {
        const clip = await page.screenshot({ type: "jpeg", quality: 67 });
        const encoded = clip.toString("base64");
        for (let i = 0; i < encoded.length; i += 6000)
          console.log("RELIEF_IMAGE", tag, i, encoded.slice(i, i + 6000));
      }
    }
    async function kit() {
      const [dl] = await Promise.all([
        page.waitForEvent("download"),
        at("kit").click(),
      ]);
      assert.equal(dl.suggestedFilename(), "reserve-kit.zip");
      const data = fs.readFileSync(await dl.path());
      const receipt = spawnSync(
        "python3",
        ["-IB", resolve(__dirname, "kit.py")],
        { input: data, encoding: "utf8", timeout: 120000 },
      );
      assert.equal(receipt.status, 0, receipt.stderr + receipt.stdout);
      return receipt.stdout.trim();
    }
    await ready();
    assert.match(await txt("result"), /450 s/);
    assert.match(await txt("active"), /W90, W88, W86/);
    assert.match(await txt("instruction"), /W91, W89/);
    assert.equal((await txt("score")).trim(), "4% miss upper bound");
    for (const w of [
      1440, 1280, 1024, 960, 901, 900, 830, 780, 751, 750, 720, 600, 510, 471,
      428, 390, 375, 370, 360, 320,
    ]) {
      await width(w);
      if (w <= 750) assert.equal(await at("settings").isVisible(), false);
      if (w === 390) {
        const bounds = await at("result").boundingBox();
        assert(bounds.y + bounds.height < 520, "first screen");
      }
      if ([1280, 390].includes(w)) await shot(String(w));
    }
    await hit("after");
    assert.match(await txt("score"), /100%/);
    await hit("after");
    await hit("conditions");
    await width(320);
    assert.equal(await at("settings").isVisible(), true);
    await hit("less");
    assert.match(await txt("result"), /360 s/);
    assert.match(await txt("result"), /300 s/);
    assert.equal(await at("switch").isVisible(), true);
    await hit("flex");
    assert.match(await txt("result"), /split needs 300 s/);
    await hit("preferred");
    assert.match(await txt("result"), /split needs 360 s/);
    assert.match(await kit(), /Minimum 9 telescopes/);
    await hit("more");
    await width(1280);
    await select("loss", "group");
    assert.match(await txt("result"), /No qualifying/);
    assert.match(await txt("subplan"), /E67, E68/);
    assert.match(await txt("gap"), /0.988216 km/);
    assert.match(await kit(), /No layout/);
    await shot("group");
    await select("roster", "grid");
    await hit("record");
    assert.match(await txt("score"), /100%/);
    assert.equal(await at("checks").locator("input:checked").count(), 0);
    await hit("sample");
    assert.match(await txt("score"), /^4%/);
    await page.getByLabel("E68", { exact: true }).uncheck();
    assert.match(await txt("gap"), /67.011784 to 68 km/);
    assert.match(await kit(), /1000000 ppm/);
    await width(390);
    await hit("done");
    await at("map").scrollIntoViewIfNeeded();
    await shot("returns");
    await page.getByLabel("E67", { exact: true }).check();
    assert.match(await txt("score"), /^4%/);
    assert.match(await kit(), /40000 ppm/);
    await hit("none");
    assert.match(await txt("score"), /100%/);
    await hit("conditions");
    await select("roster", "precision");
    await hit("less");
    assert.match(await txt("result"), /No qualifying/);
    assert.match(await txt("gap"), /missing point/);
    await hit("more");
    assert.match(await txt("active"), /First, Second/);
    await hit("record");
    assert.equal(
      await page.getByLabel("Ineligible (lost)", { exact: true }).isDisabled(),
      true,
    );
    await at("edit").click();
    await width(320);
    await at("source").fill("invalid");
    await at("apply").click();
    assert.match(await txt("error"), /Start with/);
    const roster = fs.readFileSync(resolve(__dirname, "notice.csv"));
    await at("file").setInputFiles({
      name: "example.csv",
      mimeType: "text/csv",
      buffer: roster,
    });
    await page.waitForFunction(() =>
      document.querySelector("#source").value.includes("Valley"),
    );
    await hit("apply");
    await hit("zero");
    assert.match(await txt("result"), /13/);
    assert.equal(await at("roster").inputValue(), "local");
    await at("warning").fill("450");
    await ready();
    await at("range").focus();
    await page.keyboard.press("ArrowLeft");
    await ready();
    assert.equal(await at("warning").inputValue(), "449");
    await width(840);
    await at("edit").click();
    const long = "A" + "9".repeat(31);
    await at("source").fill(
      roster.toString().replaceAll("W90", long).replaceAll("West", long),
    );
    await hit("apply");
    for (const w of [1000, 751, 390, 320]) await width(w);
    await hit("zero");
    await at("warning").fill("-5");
    assert.equal(await at("kit").isDisabled(), true);
    assert.equal(await at("valid").isVisible(), false);
    await at("warning").fill("450");
    await ready();
    await page.emulateMedia({ media: "print" });
    assert.equal(await at("plans").isVisible(), true);
    assert.equal(await at("kit").isVisible(), false);
    assert.deepEqual(traffic, live ? [url] : []);
    assert.deepEqual(errors, []);
    console.log(
      "PASS",
      live ? "HTTPS bytes equal checkout." : "File works offline.",
      "Warning boundaries, group loss, singleton, deletion, alternative returns, custom CSV, print, 20 widths and four independent downloads.",
    );
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
