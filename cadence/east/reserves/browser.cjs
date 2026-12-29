"use strict";
// Run as part of the existing guide job. The page must work in airplane mode.
// For a live run, compare the HTTPS response against this exact checkout.
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFileSync, mkdirSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
const report = require("./reserves.json");
const array = require("../two_images/array.json");
const live = process.argv.includes("--live");
const file = resolve("docs/coverage30.html");
const base = "https://nazeeh111.github.io/Second-Shadow/coverage30.html";
const url = live ? base : pathToFileURL(file).href;
const folder = resolve(".work/guide");
const sha = (body) => createHash("sha256").update(body).digest("hex");

async function inspect(page, width) {
  await page.setViewportSize({ width, height: width < 600 ? 844 : 900 });
  const { span, clipped, small } = await page.evaluate(() => {
    const visible = [
      ...document.querySelectorAll("button,select,td,th,h1,h2,h3,p,a,dd"),
    ].filter(
      (el) =>
        el.getClientRects().length &&
        !el.classList.contains("skip") &&
        !el.classList.contains("sr"),
    );
    return {
      span: document.documentElement.scrollWidth,
      clipped: visible
        .filter(
          (el) =>
            el.scrollWidth > el.clientWidth + 2 &&
            el.clientWidth > 0 &&
            el.nodeName !== "SELECT",
        )
        .map((el) => el.id || el.textContent.trim().slice(0, 36)),
      small: [...document.querySelectorAll(".site")].filter(
        (el) =>
          el.getBoundingClientRect().width < 36 ||
          el.getBoundingClientRect().height < 44,
      ).length,
    };
  });
  assert.equal(span, width, "horizontal overflow at " + width);
  assert.deepEqual(
    clipped,
    [],
    "clipping at " + width + " " + JSON.stringify(clipped),
  );
  assert.equal(small, 0);
  assert.ok(await page.locator("#field").isVisible());
  assert.match(
    await page.locator("#field").innerText(),
    /Abstain from exclusion/,
  );
  assert.ok(await page.locator("#tool").isVisible());
  assert.ok(await page.locator("#failure").isHidden());
}

async function capture(page, tag) {
  await page.screenshot({
    path: resolve(folder, "coverage30-" + tag + ".png"),
    fullPage: true,
  });
  if (!live || process.env.GUIDE_PREVIEWS !== "true") return;
  const blob = await page.screenshot({
    type: "jpeg",
    quality: 83,
    fullPage: true,
  });
  const data = blob.toString("base64");
  for (let i = 0; i < data.length; i += 1800)
    console.log("COVERAGE-PREVIEW", tag, i, data.slice(i, i + 1800));
  console.log("COVERAGE-END", tag, data.length, sha(blob));
}

async function exercise(page) {
  const sel = (id) => page.locator("#" + id);
  const value = (id) => sel(id).innerText();
  const button = (p) => sel("site" + report.grid_km.indexOf(p));
  const preset = async (key) => {
    await sel("choose").selectOption(key);
    await sel("reset").click();
  };
  const active = async () =>
    page.locator("button.site.active strong").allTextContents();
  const signed = (p) => (p < 0 ? "−" + Math.abs(p) : "+" + p);
  const bound = async (n) => assert.equal(await value("upper"), n + "%");
  const check = async (sites) =>
    assert.deepEqual(await active(), sites.map(signed));

  await check(array.budgets["6"].minimax.positions_km);
  assert.equal(await sel("choose").inputValue(), "six");
  assert.equal(await value("hit"), "100%");
  assert.equal(await value("two"), "16.9961%");
  await bound(4);
  assert.equal(await page.locator("button.site").count(), 13);
  assert.equal(await page.locator("svg.plot").count(), 2);
  assert.ok(await sel("undo").isDisabled());
  const widths = [
    1440, 1120, 981, 980, 900, 796, 795, 768, 640, 596, 595, 512, 430, 390, 381,
    380, 360, 320,
  ];
  for (const width of widths) {
    await inspect(page, width);
    if ([1440, 390].includes(width)) await capture(page, "start-" + width);
  }
  await inspect(page, 1180);
  await button(68).press("Space");
  await bound(100);
  assert.equal(await value("length"), "988.216 m");
  assert.match(await value("action"), /Add \+67 km/);
  assert.match(await button(68).getAttribute("aria-label"), /lost/);
  await sel("numbers").locator("summary").click();
  assert.match(await value("intervals"), /\[\+67\.011784, \+68\.000000\)/);
  await capture(page, "gap");
  await sel("action").press("Enter");
  await bound(4);
  assert.match(await button(68).getAttribute("aria-label"), /lost/);
  await check([-90, -88, -86, 67, 69, 71]);
  await sel("undo").click();
  await bound(100);
  await button(67).click(); // occupy
  await bound(4);
  await button(67).click(); // lose
  await bound(100);
  assert.equal(await value("result"), "No repair on this grid");
  assert.match(await value("advice"), /\+67, \+68 km/);
  for (const width of widths) await inspect(page, width);
  await button(67).press("Enter"); // lost -> empty
  assert.match(await button(67).getAttribute("aria-label"), /empty/);
  await bound(100);
  await sel("action").click();
  await bound(4);
  await sel("numbers").locator("summary").click();
  await inspect(page, 1100);

  for (const [presetName, row] of [
    ["all", report.frontier[0]],
    ["eight", report.frontier[1]],
    ["six", report.frontier[2]],
    ["stagger", report.budget_six.Arrokoth_adaptation],
  ]) {
    await preset(presetName);
    for (const { lost_km: p, activate_km: insert } of row.response) {
      await check(row.initial.positions_km);
      await button(p).click();
      await bound(insert.length ? 100 : 4);
      if (insert.length) await sel("action").click();
      await bound(4);
      await check(
        row.initial.positions_km
          .filter((s) => s !== p)
          .concat(insert)
          .sort((a, b) => a - b),
      );
      assert.match(await button(p).getAttribute("aria-label"), /lost/);
      await sel("reset").click();
    }
  }
  await preset("six");
  await button(67).click();
  await button(70).click();
  assert.equal((await active()).length, 8);
  await bound(4);
  await button(-88).click();
  await bound(100);
  assert.equal(await value("action"), "Add 2 telescopes");
  assert.match(await value("advice"), /−89, −87 km/);
  await preset("all");
  await button(-90).click();
  await bound(4);
  assert.equal(await value("action"), "Try losing −91 km");
  await sel("action").click();
  await bound(100);
  assert.equal(await value("result"), "No repair on this grid");
  await preset("uniform");
  await bound(100);
  assert.equal(await value("hit"), "50%");
  await preset("empty");
  await bound(100);
  assert.equal(await value("hit"), "0%");
  await sel("action").click();
  await bound(4);
  assert.equal((await active()).length, 6);
  await preset("five");
  await bound(100);
  assert.equal(await value("hit"), "99.7697%");
  assert.equal(await value("length"), "200.843 m");
  await inspect(page, 768);
  await capture(page, "five");
  await sel("assumptions").locator("summary").click();
  await inspect(page, 320);
  await page.emulateMedia({ media: "print" });
  assert.ok(await sel("field").isVisible());
  assert.ok(await sel("upper").isVisible());
  assert.ok(await sel("action").isHidden());
  await page.emulateMedia({ media: "screen" });
}

async function run() {
  mkdirSync(folder, { recursive: true });
  const browser = await chromium.launch({
    executablePath: process.env.GUIDE_CHROME,
    headless: true,
  });
  try {
    const ctx = await browser.newContext({
      offline: !live,
      viewport: { width: 1440, height: 900 },
    });
    const page = await ctx.newPage();
    const requests = [],
      errors = [];
    page.on("request", (q) => requests.push(q.url()));
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    const response = await page.goto(url);
    if (live) {
      assert.equal(response.status(), 200);
      assert.equal(sha(await response.body()), sha(readFileSync(file)));
    }
    await exercise(page);
    assert.deepEqual(requests, [url]);
    assert.deepEqual(errors, []);
    console.log(
      "Rehearsal checked at 18 widths, 7 starts, 33 planned losses and both counterexamples.",
      live ? "HTTPS bytes equal checkout." : "File works offline.",
    );
  } finally {
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
