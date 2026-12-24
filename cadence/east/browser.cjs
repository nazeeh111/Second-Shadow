"use strict";
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

module.exports = async (context, live, base, dir) => {
  const url = live
    ? base + "aeolia30.html"
    : pathToFileURL(resolve("docs/aeolia30.html")).href;
  const page = await context.newPage(),
    requests = [],
    errors = [];
  page.on("request", (r) => {
    if (r.url() !== url || r.resourceType() !== "document")
      requests.push(r.url());
  });
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(url);
  const lookup = (sel) => page.locator(sel).innerText();
  const text = await lookup("main");
  assert.match(text, /3376075917951396096/);
  assert.doesNotMatch(text, /3378935816413954176|3379109745411574528/);
  assert.match(
    await lookup(".clock"),
    /15:54:45 . 16:00:15 UTC[\s\S]+23:54:45 on 30 Dec through 00:00:15 on 31 Dec/,
  );
  assert.equal(
    await page.locator("form,script[src],iframe,link[rel=stylesheet]").count(),
    0,
  );
  assert.equal(await page.locator("#track .pick").count(), 14);
  assert.equal(await page.locator("tbody tr.water").count(), 4);
  assert.equal(await page.locator("tbody tr[data-alt=true]").count(), 3);
  assert.equal(await page.locator("a[download]").count(), 5);
  const input = readFileSync("docs/aeolia30.csv", "utf8")
    .trim()
    .split("\n")
    .slice(1);
  assert.equal(input.length, 14);
  const check = async (i) => {
    const [id, ts, lon, lat, kind, mask, utc, star, sun] = input[i].split(",");
    assert.equal(id, "111934");
    const row = page.locator('tbody tr[aria-current="true"]');
    assert.equal(await row.count(), 1);
    assert.equal(await row.locator("time").getAttribute("datetime"), ts);
    assert.equal(await page.inputValue("#point"), String(i));
    assert.equal(
      await page.locator('.pick[aria-pressed="true"]').getAttribute("data-i"),
      String(i),
    );
    assert.equal(await lookup("#east"), lon + "° E");
    assert.equal(await lookup("#north"), Number(lat).toFixed(5) + "° N");
    assert.equal(await lookup("#height"), Number(star).toFixed(2) + "° min");
    assert.equal(await lookup("#depth"), (-Number(sun)).toFixed(2) + "° min");
    assert.equal(await lookup("#middle"), utc + " UTC");
    assert.equal(
      await lookup("#local"),
      "23" + utc.slice(2) + " on 30 Dec · UTC+8",
    );
    assert.equal(
      (await lookup("#mask")).startsWith("Over water"),
      mask === "water",
    );
    assert.equal(
      (await lookup("#mask")).includes("Alternate only"),
      kind === "alternate",
    );
    assert.equal(
      (await lookup("#mask")).includes("backup."),
      [112, 117, 121].includes(+lon),
    );
    assert.match(await lookup("aside"), /ABSTAIN/);
  };
  await check(4);
  await page.locator("summary").first().click();
  for (let j = 0; j < 14; j++) {
    await page.selectOption("#point", String(j));
    await check(j);
  }
  await page.setViewportSize({ width: 1240, height: 940 });
  await page.locator('[data-i="7"]').press("Enter");
  await check(7);
  await page.locator('[data-i="7"]').press("ArrowRight");
  await check(8);
  await page.locator('[data-i="8"]').press("ArrowLeft");
  await check(7);
  await page.locator('[data-i="13"]').press("Space");
  await check(13);
  await page.locator('[data-i="2"]').click();
  await check(2);
  await page.locator("summary").last().click();
  assert.match(await lookup("[lang=zh-Hant]"), /12 月 31 日 00:00:15/);
  assert.match(await lookup("[lang=zh-Hans]"), /12 月 31 日 00:00:15/);
  for (const width of [
    320, 340, 360, 390, 501, 540, 541, 650, 750, 751, 820, 860, 861, 1024, 1280,
  ]) {
    await page.setViewportSize({ width, height: 990 });
    const r = await page.evaluate(() => ({
      width: document.documentElement.scrollWidth,
      clipped: [
        ...document.querySelectorAll(
          "button,.reference,.chips,.clock,.clock b,aside,table,td,th,dd,figcaption,.files a,.steps li,summary,footer",
        ),
      ]
        .filter((x) => x.clientWidth > 0 && x.scrollWidth > x.clientWidth + 2)
        .map((x) => [x.textContent.slice(0, 45), x.scrollWidth, x.clientWidth]),
      map: document.querySelector("#track").getBoundingClientRect().width,
    }));
    assert.ok(
      r.width === width && r.map > 272 && r.clipped.length === 0,
      "layout at " + width + " " + JSON.stringify(r),
    );
    if (width === 390 || width === 1280)
      await page.screenshot({
        path: resolve(
          dir,
          (live ? "live" : "offline") + "-east-" + width + ".png",
        ),
        fullPage: true,
      });
  }
  assert.deepEqual(requests, []);
  assert.deepEqual(errors, []);
  await page.close();
  console.log(
    "PASS December 30 UTC rollover, 14 points, three alternates, four samples over water, 15 viewport widths, no hidden requests",
  );
};
