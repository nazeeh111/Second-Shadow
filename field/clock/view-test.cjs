"use strict";
// Browser test called by the public guide CI. Generated files only.
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const api = require("./log.js");

async function check(context, live, base, dir) {
  const page = await context.newPage();
  const unexpected = [],
    errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (!r.isNavigationRequest() || !r.url().endsWith("/frame-check.html"))
      unexpected.push(r.resourceType());
  });
  const url = live
    ? base + "frame-check.html"
    : pathToFileURL(resolve("docs/frame-check.html")).href;
  const text = (id) => page.locator("#" + id).innerText();
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  async function ready() {
    await page.waitForFunction(
      () =>
        ["pass", "fail"].includes(
          document.querySelector("#results").dataset.state,
        ),
      undefined,
      { timeout: 20000 },
    );
  }
  async function supply(buf) {
    await page.locator("#file").setInputFiles({
      name: "private-canary-do-not-display.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(buf),
    });
    await ready();
    assert.ok(
      !(await page.locator("body").innerText()).includes("private-canary"),
    );
    assert.equal(await page.locator("#file").inputValue(), "");
  }
  await page.goto(url);
  await ready();
  assert.match(await text("title"), /Withhold/);
  assert.equal(await text("high"), "25.002 ms");
  assert.match(await text("step-note"), /2 µs above/);
  assert.equal(await page.locator("#receipt").isVisible(), false);
  await click("Lost frame");
  await ready();
  assert.equal(await text("high"), "50.000 ms");
  await click("Cloud");
  await ready();
  assert.match(await text("problems"), /flagged/);
  await click("Clean");
  await ready();
  assert.match(await text("title"), /passed/);
  await supply(api.example("de", "quiet"));
  const d = await text("digest");
  assert.match(d, /^5c613629bb4a[0-9a-f]{52}$/);
  await page.locator("#expect").fill("1".repeat(64));
  assert.match(await text("title"), /mismatch/);
  await page.locator("#expect").fill(d);
  assert.match(await text("compare"), /Matches/);
  assert.match(await text("title"), /passed/);
  for (const width of [320, 375, 560, 781, 1190]) {
    await page.setViewportSize({ width, height: 930 });
    await page.locator("#columns").evaluate((e) => {
      e.open = true;
    });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "unexpected page width at " + width,
    );
    if (width === 375 || width === 1190)
      await page.screenshot({
        path: resolve(dir, "frame-check-" + width + ".png"),
        fullPage: true,
      });
  }
  await click("21 Dec · Eastern US");
  assert.equal(await page.locator("#digest").textContent(), "");
  assert.equal(await page.locator("#expect").inputValue(), "");
  await supply(api.example("de", "quiet"));
  assert.match(await text("title"), /Withhold/);
  assert.equal(await page.locator("#receipt").isVisible(), false);
  await supply(api.example("us", "quiet"));
  assert.match(await text("digest"), /^6999e820d8aa/);
  assert.match(await text("exposed"), /96\.0000%/);
  const settings = [
    [
      "north",
      "23 Dec · Northern US",
      "111927",
      "07:12:45–07:18:15",
      "3379109745411574528",
      "ffec83576c7784f52919d2f438f55a365cbd762d2c1f379c2b03fa709c88fde8",
    ],
    [
      "east",
      "30 Dec · East Asia",
      "111934",
      "15:54:45–16:00:15",
      "3376075917951396096",
      "89bd2908375c5e26d5cd3c61e5430a6e84d0dd59c68a6cc23f2b2772019290fb",
    ],
  ];
  for (const [mode, label, number, window, star, digest] of settings) {
    await click(label);
    assert.equal(await text("digest"), "");
    assert.equal(await page.locator("#expect").inputValue(), "");
    assert((await text("time")).includes(window));
    assert((await text("constraint")).includes(number));
    assert((await text("constraint")).includes(star));
    assert.equal(await page.locator("#rollover").isVisible(), mode === "east");
    const wrong = mode === "east" ? "north" : "east";
    await supply(api.example(wrong, "quiet"));
    assert.match(await text("title"), /Withhold/);
    await supply(api.example(mode, "cloud"));
    assert.match(await text("problems"), /flagged/);
    await supply(api.example(mode, "quiet"));
    assert.equal(await text("digest"), digest);
    assert.match(await text("title"), /passed/);
    assert.match(await text("exposed"), /96\.0000%/);
    for (const width of [320, 375, 560, 781, 1190]) {
      await page.setViewportSize({ width, height: 930 });
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        mode + " overflow " + width,
      );
    }
    await page.locator("#expect").fill("0".repeat(64));
    assert.match(await text("title"), /mismatch/);
    console.log(
      "Offline timing protocol",
      number,
      digest,
      live ? "live fixture" : "local fixture",
    );
  }
  for (const [mode, , number] of settings) {
    await page.goto(url + "#" + number);
    await page.waitForFunction(
      (id) =>
        document.getElementById(id).getAttribute("aria-pressed") === "true",
      mode,
    );
    assert.equal(await text("digest"), "");
    assert.equal(await page.locator("#expect").inputValue(), "");
    assert.equal(await page.locator("#receipt").isVisible(), false);
  }
  await supply(Buffer.from(api.header + "\nprivate-canary,xx,y,,,,,unknown\n"));
  assert.match(await text("title"), /Withhold/);
  assert.equal(await page.locator("#digest").textContent(), "");
  await click("Clear");
  assert.equal(await page.locator("#readouts").isVisible(), false);
  assert.deepEqual(unexpected, []);
  assert.deepEqual(errors, []);
  await page.close();
}
module.exports = check;
