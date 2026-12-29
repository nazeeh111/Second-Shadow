"use strict";
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { mkdirSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

async function test() {
  const base = resolve(process.argv[2]);
  assert.ok(base.endsWith("/Aeolia-111934"));
  const url = pathToFileURL(base + "/").href;
  const images = resolve(".work/guide");
  mkdirSync(images, { recursive: true });
  const browser = await chromium.launch({
    executablePath: process.env.GUIDE_CHROME,
    headless: true,
  });
  try {
    const ctx = await browser.newContext({
      offline: true,
      viewport: { width: 1280, height: 900 },
    });
    const page = await ctx.newPage();
    const outside = [],
      errors = [];
    page.on("request", (r) => {
      if (!r.url().startsWith(url)) outside.push(r.url());
    });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(url + "index.html");
    const copy = await page.locator("main").innerText();
    assert.match(copy, /15:54:45–16:00:15 UTC/);
    assert.match(copy, /3376075917951396096/);
    assert.match(copy, /Abstain from exclusion/);
    for (const width of [1220, 680, 530, 390, 360, 320]) {
      await page.setViewportSize({ width, height: 850 });
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth),
        width,
      );
      if (width === 390 || width === 1220)
        await page.screenshot({
          path: resolve(images, "packet-" + width + ".png"),
          fullPage: true,
        });
    }
    await page
      .getByText("Run the evidence checks offline", { exact: true })
      .click();
    assert.match(await page.locator("pre").last().innerText(), /reconcile/);
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      320,
    );
    await page
      .getByRole("link", { name: "Check the 30 December frame times" })
      .click();
    await page.locator('#east[aria-pressed="true"]').waitFor();
    assert.match(await page.locator("body").innerText(), /111934/);
    await page.goto(url + "index.html");
    await page.getByRole("link", { name: "Rehearse camera response" }).click();
    assert.equal(
      await page.locator("#headline").innerText(),
      "Incomplete coverage",
    );
    await page.goto(url + "index.html");
    await page
      .getByRole("link", { name: "Map and finder", exact: true })
      .click();
    assert.match(await page.locator("body").innerText(), /3376075917951396096/);
    assert.equal(await page.locator("tr[data-alt]").count(), 14);
    assert.deepEqual(errors, []);
    assert.deepEqual(outside, []);
    const disabled = await browser.newContext({
      offline: true,
      javaScriptEnabled: false,
      viewport: { width: 330, height: 840 },
    });
    const plain = await disabled.newPage();
    await plain.goto(url + "index.html");
    await plain
      .getByRole("link", { name: "Map and finder", exact: true })
      .click();
    assert.match(await plain.locator("body").innerText(), /15:54:45/);
    assert.equal(await plain.locator("tr[data-alt]").count(), 14);
    console.log(
      "Unpacked offline guide passed at six widths. No outside requests. Fallback map retained all 14 rows.",
    );
  } finally {
    await browser.close();
  }
}
test().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
