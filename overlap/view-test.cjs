"use strict";
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { models } = require("./bounds.json");
module.exports = async function run(context, live, base, dir) {
  const page = await context.newPage();
  const errors = [],
    extra = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (req) => {
    if (!req.isNavigationRequest() || !req.url().endsWith("/contact.html"))
      extra.push(req.resourceType());
  });
  try {
    await page.goto(
      live
        ? base + "contact.html"
        : pathToFileURL(resolve("docs/contact.html")).href,
    );
    const byId = (id) => page.locator("#" + id);
    const text = (id) => byId(id).innerText();
    const choose = (key) =>
      page.getByRole("button", { name: key, exact: true }).click();
    assert.ok(await byId("app").isVisible());
    assert.equal(await page.locator("#case option").count(), 41);
    assert.match(await text("measure"), /95\.669 ms overlap/);
    assert.match(await text("rows"), /12\.7752%/);
    assert.equal(await text("moonStart"), "+1.255932 s");
    assert.match(await page.locator("aside").innerText(), /Abstain/);
    await choose("Separate");
    assert.match(await text("measure"), /76\.745 ms of light/);
    assert.match(await text("events"), /two disappearances/i);
    assert.equal(await page.locator("#points circle").count(), 3);
    await choose("Miss");
    assert.match(await text("measure"), /missed/);
    assert.equal(await page.locator("#points circle").count(), 1);
    await choose("Hidden");
    assert.match(await text("measure"), /inside/);
    await choose("Joined");
    await byId("separation").focus();
    await page.keyboard.press("ArrowRight");
    assert.equal(await text("dLabel"), "19.01 km");
    assert.equal(await page.locator("[aria-pressed=true]").count(), 0);
    await byId("impact").focus();
    await page.keyboard.press("End");
    assert.equal(await text("bLabel"), "2.50 km");
    await byId("near").check();
    const phase = byId("window");
    await phase.selectOption("german");
    const scenarios = byId("case");
    for (const [key, record] of Object.entries(models)) {
      await scenarios.selectOption(key);
      const pair = record.coverage_ppm.german.near;
      const bar = await text("rows");
      for (const n of [pair.nested, pair.joined])
        assert.ok(bar.includes((n / 10000).toFixed(4) + "%"));
      assert.equal(
        (await text("threshold")).includes("exceeds"),
        pair.joined > 50000,
      );
    }
    await scenarios.selectOption("D2-large-stress-primary");
    assert.match(await text("rows"), /5\.4295%/);
    await phase.selectOption("both");
    assert.match(await text("rows"), /3\.8592%/);
    assert.match(await text("detail"), /00:46:45/);
    await page.locator("summary").click();
    assert.match(await text("critical"), /km/);
    for (const width of [320, 375, 525, 526, 760, 761, 996, 1240]) {
      await page.setViewportSize({ width, height: 920 });
      await choose(width % 2 ? "Joined" : "Separate");
      await page.evaluate(() => window.scrollTo(0, 0));
      const failures = await page.evaluate(() =>
        [
          ...document.querySelectorAll(
            "body,main,nav,section,label,.result,.slider,.barLabel,fieldset,dd,button",
          ),
        ]
          .filter((e) => e.scrollWidth > e.clientWidth + 1)
          .map((e) => e.id || e.nodeName),
      );
      assert.deepEqual(
        failures,
        [],
        "width " + width + " overflow " + failures.join(","),
      );
      if ([375, 1240].includes(width))
        await page.screenshot({
          fullPage: true,
          path: resolve(
            dir,
            "contact-" + width + (live ? "-public" : "") + ".png",
          ),
        });
    }
    assert.deepEqual(extra, []);
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
};
