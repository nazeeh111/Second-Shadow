"use strict";
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const assert = require("node:assert/strict");

module.exports = async (context, live, base, dir) => {
  const page = await context.newPage();
  const url = live ? base+"aeolia23.html" : pathToFileURL(resolve("docs/aeolia23.html")).href;
  const outgoing = [], errors = [];
  page.on("pageerror", err => errors.push(err.message));
  page.on("request", req => {
    if (req.url() !== url || req.resourceType() !== "document") outgoing.push(req.resourceType());
  });
  await page.goto(url);
  const main = await page.innerText("main");
  assert.match(main, /3379109745411574528/);
  assert.match(main, /window has closed/);
  assert.match(main, /outcome remains unknown/);
  assert.doesNotMatch(main, /3378935816413954176/);
  assert.match(main, /5\.078% of uniform phases/);
  assert.match(await page.innerText("aside"), /ABSTAIN/);
  assert.equal(await page.locator("form,iframe,script[src]").count(), 0);
  for (const name of ["aeolia23.pdf","aeolia23.kml","aeolia23.csv","contacts23.csv","timing23.csv"]) {
    assert.ok(await page.locator('a[href="'+name+'"]').count()>0);
  }
  await page.locator("summary").click();
  for (let i=13;i>=0;i--) {
    await page.selectOption("#point", String(i));
    const active = page.locator("tbody tr[aria-current=true]");
    assert.equal(await active.count(),1);
    assert.equal(await page.innerText("#middle"), await active.locator("td").nth(2).innerText()+" UTC");
    assert.equal(await page.innerText("#north"), await active.locator("td").nth(1).innerText()+" N");
    assert.equal(await page.locator("#activePoint").getAttribute("transform"),await page.locator("#tick"+i).getAttribute("transform"));
    assert.match(await page.innerText(".time"), /07:12:45 . 07:18:15 UTC/);
  }
  await page.selectOption("#point","1");
  assert.equal(await page.innerText("#north"),"43.82792° N");
  for (const width of [320,350,390,500,680,740,741,825,1100]) {
    await page.setViewportSize({width,height:920});
    const fits=await page.evaluate(()=>{
      let stamp=document.querySelector(".time b");
      return document.documentElement.scrollWidth<=innerWidth && stamp.scrollWidth<=stamp.clientWidth+1;
    });
    assert.ok(fits,"northern interval overflow "+width);
    if (width===390||width===1100) {
      await page.screenshot({path:resolve(dir,(live?"live":"offline")+"-field23-"+width+".png"),fullPage:true});
    }
  }
  assert.deepEqual(outgoing,[]);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log("PASS both formats, 14 map choices and nine widths on the December 23 page");
};
