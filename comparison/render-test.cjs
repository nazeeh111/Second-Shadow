// Release test for the static public guide. No cookies or login required.
const {chromium} = require("playwright");
const {mkdirSync,readFileSync} = require("node:fs");
const {resolve} = require("node:path");
const {pathToFileURL} = require("node:url");
const assert = require("node:assert/strict");
const base = "https://nazeeh111.github.io/Second-Shadow/";
const dir = resolve(".work/guide");
const live = process.argv.includes("--live");
async function main() {
  mkdirSync(dir,{recursive:true});
  const browser = await chromium.launch({executablePath:process.env.GUIDE_CHROME,headless:true,timeout:180000});
  try {
    const context = await browser.newContext({offline:!live,viewport:{width:1260,height:1000}});
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", e=>errors.push(e.message));
    if (live) {
      for (const file of ["index.html","field-sheet.pdf","chords.html","chords.js","chord-data.js","calendar.html","calendar-data.js","calendar.js","coverage.csv","sites.csv","map.kml"]) {
        const r = await context.request.get(base+file+"?revision="+process.env.GITHUB_SHA);
        assert.equal(r.status(),200,file);
        assert.ok(readFileSync(resolve("docs",file)).equals(await r.body()),"stale public file "+file);
      }
    }
    await page.goto(live ? base : pathToFileURL(resolve("docs/index.html")).href);
    assert.equal(await page.locator("svg circle").count(),9);
    assert.equal(await page.getByRole("link",{name:"Print map and run log"}).getAttribute("href"),"field-sheet.pdf");
    assert.match(await page.locator("article").innerText(),/0\.42″.+2\.59″/);
    await page.getByRole("link",{name:"Try a station loss"}).click();
    await page.getByRole("button",{name:"A−89"}).waitFor();
    const check = async (id,expected) => assert.equal((await page.locator("#"+id).innerText()).trim(),expected,id);
    async function capture(name) {
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name);
      assert.equal(await page.locator(".segment").count(),18);
      assert.ok((await page.locator("aside").textContent()).includes("ABSTAIN"));
      const overlaps = await page.locator(".track").evaluateAll(tracks=>tracks.some(track=>{
        const ticks=[...track.querySelectorAll(".tick")].map(t=>t.getBoundingClientRect());
        return ticks.some((t,i)=>t.left<0 || t.right>innerWidth || (i>0 && ticks[i-1].right>t.left));
      }));
      assert.equal(overlaps,false,"overlapping marks "+name);
      const file = (live?"live-":"offline-")+name+".png";
      await page.screenshot({path:resolve(dir,file),fullPage:true});
      console.log(file, await page.locator("#active").innerText(),await page.locator("#gap").innerText());
    }
    await check("first","100%");
    await check("second","0%");
    await check("limit","4%");
    await capture("nominal");
    const station = page.getByRole("button",{name:"A−89"});
    await station.focus();
    await page.keyboard.press("Space");
    await check("limit","100%");
    assert.equal(await station.getAttribute("aria-pressed"),"false");
    assert.match(await page.locator("#gap").innerText(),/2 km.+−90 to −88/);
    await page.setViewportSize({width:390,height:844});
    await capture("loss");
    await page.getByRole("button",{name:"Restore all"}).click();
    await check("limit","4%");
    await page.getByText("≥2 chords",{exact:true}).click();
    await check("first","77.08%");
    await check("second","52.08%");
    await check("limit","100%");
    await page.setViewportSize({width:320,height:620});
    await capture("confirmation");
    await page.getByText("Equal",{exact:true}).click();
    await check("first","50%");
    await check("second","50%");
    await page.getByText("6",{exact:true}).click();
    await check("first","47.92%");
    await check("second","39.58%");
    await capture("regular");
    await page.getByText("Staggered",{exact:true}).click();
    await page.getByText("≥1 chord",{exact:true}).click();
    await check("first","83.33%");
    await page.locator("summary").click();
    assert.ok(await page.locator("details[open]").isVisible());
    await page.getByRole("link",{name:/Observing packet/}).click();
    assert.equal(await page.locator("svg circle").count(),9);
    await page.getByRole("link",{name:"Compare dates",exact:true}).click();
    await page.getByRole("button",{name:"Select all four"}).waitFor();
    async function calendarShot(name,width,height) {
      await page.setViewportSize({width,height});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name);
      assert.equal(await page.locator(".position").count(),4);
      assert.ok((await page.locator("aside").innerText()).includes("ABSTAIN"));
      assert.equal(await page.locator("time").count(),4);
      assert.equal(await page.locator(".position").evaluateAll(rows=>rows.some(r=>{
        const v=r.querySelector(".value").getBoundingClientRect();
        const t=r.querySelector("div").getBoundingClientRect();
        return t.right>v.left+.5 || v.right>innerWidth;
      })),false,"chart overflow");
      await page.screenshot({path:resolve(dir,(live?"live-":"offline-")+name+".png"),fullPage:true});
    }
    await check("finding","Protrusion guaranteed");
    assert.ok((await page.locator("#reason").innerText()).includes("12.47 km"));
    await calendarShot("calendar",1200,960);
    await page.getByText("Include quoted errors",{exact:true}).click();
    await check("finding","Protrusion uncertain");
    assert.ok((await page.locator("#reason").innerText()).includes("13.58%"));
    await page.getByRole("button",{name:"Select all four"}).click();
    await check("finding","Protrusion guaranteed");
    await page.locator("#padding").focus();
    await page.keyboard.press("End");
    await check("slip","±180 s");
    for(let n=0;n<34;n++)await page.keyboard.press("ArrowLeft");
    await check("slip","±146 s");
    await check("finding","Protrusion uncertain");
    await calendarShot("calendar-stress",320,660);
    await page.keyboard.press("ArrowLeft");
    await check("slip","±145 s");
    await check("finding","Protrusion guaranteed");
    await page.locator("#period").selectOption("7088");
    await page.getByRole("button",{name:"Keep first only"}).click();
    await check("finding","Protrusion uncertain");
    await calendarShot("calendar-single",390,800);
    await page.getByRole("link",{name:/Observing packet/}).click();
    assert.equal(await page.locator("svg circle").count(),9);
    assert.deepEqual(errors,[]);
    console.log("PASS",live?"live":"offline","desktop, mobile, keyboard, navigation, loss, restoration and both policies");
  } finally {
    await browser.close();
  }
}
main().catch(e=>{console.error(e);process.exitCode=1});
