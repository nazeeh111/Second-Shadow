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
      for (const file of ["index.html","aeolia30.zip","aeolia30.html","aeolia30.csv","aeolia30.kml","aeolia30.pdf","contacts30.csv","timing30.csv","aeolia23.html","aeolia23.pdf","aeolia23.csv","aeolia23.kml","timing23.csv","contacts23.csv","contact.html","frame-check.html","field-sheet.pdf","aeolia.pdf","sitemap.xml","us-east.html","us-east.pdf","chords.html","chords.js","chord-data.js","calendar.html","calendar-data.js","calendar.js","moving.html","moving.css","moving.js","moving-data.js","rows.html","rows.js","rows.css","coverage.csv","sites.csv","map.kml"]) {
        const r = await context.request.get(base+file+"?revision="+process.env.GITHUB_SHA);
        assert.equal(r.status(),200,file);
        assert.ok(readFileSync(resolve("docs",file)).equals(await r.body()),"stale public file "+file);
      }
    }
    await page.goto(live ? base : pathToFileURL(resolve("docs/index.html")).href);
    assert.equal(await page.locator("svg circle").count(),9);
    assert.equal(await page.getByRole("link",{name:"Print map and run log"}).getAttribute("href"),"field-sheet.pdf");
    assert.match(await page.locator("article").innerText(),/0\.42″.+2\.59″/);
    assert.match(await page.getByRole("link",{name:"Verify frame timing"}).getAttribute("href"),/\/blob\/main\/field\/frames\.md$/);
    const dates = page.locator("#observations");
    assert.equal(await dates.getByRole("link",{name:"Download the 30 December packet"}).getAttribute("href"),"aeolia30.zip");
    assert.equal(await dates.getByRole("link",{name:"Print the East Asia map"}).getAttribute("href"),"aeolia30.pdf");
    assert.match(await dates.innerText(), /3376075917951396096/);
    assert.match(await dates.innerText(), /Window closed[\s\S]*16:56:12 UTC check[\s\S]*outcome is unknown/);
    assert.match(await dates.getByRole("link",{name:/16:56:12 UTC/}).getAttribute("href"),/\/cadence\/east\/after\.md$/);
    assert.match(await page.locator("h1").innerText(), /21 December archive/);
    assert.equal(await dates.getByRole("link",{name:/30 December map/}).getAttribute("href"),"aeolia30.html");
    assert.equal(await dates.getByRole("link",{name:/Check the 30 December frame/}).getAttribute("href"),"frame-check.html#111934");
    assert.equal(await dates.getByRole("link",{name:/Check the 23 December frame/}).getAttribute("href"),"frame-check.html#111927");
    assert.match(await dates.innerText(),/^30 December map[\s\S]*East Asia[\s\S]*15:54:45–16:00:15 UTC[\s\S]*crosses midnight/);
    assert.match(await dates.innerText(),/21 December archive[\s\S]*No moon model is excluded[\s\S]*23 December map[\s\S]*07:12:45–07:18:15 UTC/);
    assert.equal(await dates.getByRole("link",{name:/23 December map/}).getAttribute("href"),"aeolia23.html");
    assert.match(await dates.innerText(), /23 December archive[\s\S]*outcome remains unknown/);
    assert.match(await dates.getByRole("link",{name:/first check/}).getAttribute("href"),/\/field\/after\.md$/);
    for (const width of [320,390,581,1024]) {
      await page.setViewportSize({width,height:880});
      for (const stamp of ["07:12:45–07:18:15 UTC","15:54:45–16:00:15 UTC"]) {
        const time = dates.getByText(stamp,{exact:true});
        assert.ok(await time.evaluate(t=>{
          const r = t.getBoundingClientRect();
          return r.left>0 && r.right<=innerWidth && r.height<30 && t.scrollWidth<=t.clientWidth;
        }),stamp+" clipped at "+width);
      }
    }
    await page.setViewportSize({width:1260,height:1000});
    const track = page.locator("#track-check");
    assert.match(await track.innerText(),/JPL79.+1\.44 km.+3\.85 km.+Do not move a station/);
    const pin = "main";
    const repo = "https://github.com/nazeeh111/Second-Shadow";
    assert.equal(await page.getByRole("link",{name:"Research note"}).getAttribute("href"),repo+"/blob/"+pin+"/paper/aeolia.pdf");
    assert.equal(await track.locator("a").getAttribute("href"),repo+"/tree/main/track");
    assert.equal(await page.getByRole("link",{name:"Download offline packet"}).getAttribute("href"),repo+"/archive/refs/heads/main.zip");
    assert.equal(await page.locator('#citation a[href="aeolia.pdf"]').count(),1);
    assert.equal(await page.locator('meta[name="citation_doi"]').getAttribute("content"),"10.5281/zenodo.25340979");
    assert.equal(await page.locator('meta[name="citation_pdf_url"]').getAttribute("content"),base+"aeolia.pdf");
    assert.match(await page.innerText("#regional-clock"),/German interval ends/);
    assert.equal(await page.getByRole("link",{name:"Eastern US times"}).getAttribute("href"),"us-east.html");
    assert.equal(await page.getByRole("link",{name:"Check a timing CSV"}).getAttribute("href"),"frame-check.html");
    await require("../field/clock/view-test.cjs")(context,live,base,dir);
    assert.equal(await page.getByRole("link",{name:"One dip or two?"}).getAttribute("href"),"contact.html");
    await require("../overlap/view-test.cjs")(context,live,base,dir);
    await require("../cadence/field23/browser.cjs")(context,live,base,dir);
    await require("../cadence/east/browser.cjs")(context,live,base,dir);
    const supplement=await context.newPage();
    const outbound=[];
    supplement.on("request",r=>{if (!["us-east.html","moving.css"].some(file=>r.url().endsWith("/"+file)))outbound.push(r.resourceType())});
    await supplement.goto(live?base+"us-east.html":pathToFileURL(resolve("docs/us-east.html")).href);
    assert.equal(await supplement.locator("circle").count(),11);
    assert.equal(await supplement.locator("tbody tr").count(),11);
    assert.equal(await supplement.locator("script,form,iframe").count(),0);
    assert.match(await supplement.innerText(".clock"),/00:41:30[^]*00:46:45[^]*7:41:30[^]*7:46:45/);
    assert.match(await supplement.innerText("aside"),/ABSTAIN/);
    await supplement.locator("summary").click();
    assert.match(await supplement.innerText("details"),/LOCAL/);
    for(const width of [320,390,540,740,741,864,1220]){
      await supplement.setViewportSize({width,height:930});
      assert.ok(await supplement.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"regional overflow at "+width);
      if(width===390 || width===1220) await supplement.screenshot({path:resolve(dir,"us-"+width+".png"),fullPage:true});
    }
    assert.deepEqual(outbound,[]);
    await supplement.close();
    const table = page.getByRole("table",{name:"Simulated latitudes and nominal UTC crossings"});
    assert.equal(await table.getByRole("row").count(),10);
    assert.equal(await table.getByRole("link").count(),18);
    const stationText = await table.locator("tbody tr").allTextContents();
    for (const width of [320,360,390,520,521,800,1260]) {
      await page.setViewportSize({width,height:900});
      assert.deepEqual(await table.locator("tbody tr").allTextContents(),stationText);
      const ok = await table.evaluate(t=>{
        const wrap=t.parentElement;
        if (wrap.scrollWidth>wrap.clientWidth || document.documentElement.scrollWidth>innerWidth) return false;
        return [...t.querySelectorAll("tr")].every(row=>{
          const cells=[...row.cells];
          if (cells.length!==5 || cells.some(x=>x.scrollWidth>x.clientWidth+1)) return false;
          const boxes=cells.map(x=>x.getBoundingClientRect());
          if (!boxes.every(b=>b.left>=0 && b.right<=innerWidth+.5 && b.width>0 && b.height>0)) return false;
          if (innerWidth>520) return true;
          const [offset,primary,utc,reserve,backup]=boxes;
          const pair=(a,b)=>Math.abs(a.left-b.left)<.5 && a.bottom<=b.top+.5;
          return pair(primary,utc) && pair(reserve,backup) && offset.right<=primary.left+.5 && primary.right<=reserve.left+.5;
        });
      });
      assert.ok(ok,"all latitudes and the associated times visible at "+width);
      if(width===320 || width===390) await table.screenshot({path:resolve(dir,"sites-"+width+".png")});
    }
    await page.setViewportSize({width:1260,height:1000});
    await page.getByRole("link",{name:"Try a station loss"}).click();
    await page.getByRole("button",{name:"A−89"}).waitFor();
    const check = async (id,expected) => {
      // A visible static heading can precede execution of deferred page scripts.
      await page.waitForLoadState("load");
      const value=(await page.locator("#"+id).innerText()).trim();
      assert.equal(value,expected,id+": expected "+expected+" / displayed "+value);
    };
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
    await page.waitForLoadState("load");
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
    await check("finding","Protrusion uncertain");
    assert.ok((await page.locator("#detail").innerText()).includes("0.8 s later"));
    await page.keyboard.press("ArrowLeft");
    await check("slip","±144 s");
    await check("finding","Protrusion guaranteed");
    await page.locator("#period").selectOption("7088");
    await page.getByRole("button",{name:"Keep first only"}).click();
    await check("finding","Protrusion uncertain");
    await calendarShot("calendar-single",390,800);
    await page.getByRole("link",{name:/Observing packet/}).click();
    assert.equal(await page.locator("svg circle").count(),9);
    await page.getByRole("link",{name:"Test paired backups",exact:true}).click();
    await page.getByText("What does a backup protect?",{exact:true}).waitFor();
    await page.locator("#minimum").waitFor({state:"visible"});
    await check("minimum","22 cameras");
    await check("oneValue","8.8%");
    await check("twoValue","4.24%");
    await check("status","All positions");
    assert.match(await page.locator("aside").innerText(),/ABSTAIN/);
    const take=async (name,width)=>{
      await page.setViewportSize({width,height:800});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name);
      assert.equal(await page.locator(".point input").count(),22);
      assert.ok(await page.locator(".point span").evaluateAll(nodes=>nodes.every(n=>
        n.scrollWidth<=n.clientWidth && n.getBoundingClientRect().right<=innerWidth
      )));
      await page.screenshot({path:resolve(dir,(live?"live-":"offline-")+name+".png"),fullPage:true});
    };
    await take("moving",1200);
    await page.locator("#boundary").click();
    await check("rhovalue","1/6");
    await check("twoValue","5%");
    await check("minimum","22 cameras");
    await page.locator("#rho").press("ArrowRight");
    await check("minimum","No layout");
    await page.locator("#linked").click();
    await check("twoValue","8.8%");
    await page.locator("#loss").press("Home");
    await check("minimum","11 cameras");
    await page.locator("#independent").click();
    await page.locator("summary").click();
    assert.match(await page.locator("#whole").innerText(),/2\.75%/);
    await page.getByRole("checkbox",{name:"AS1 at witness -92 km"}).uncheck();
    await check("status","Coverage lost");
    assert.match(await page.locator("#message").innerText(),/−92 km/);
    await take("gap",320);
    await page.getByRole("checkbox",{name:"BS1 at witness -92 km"}).check();
    await check("status","All positions");
    await page.locator("#both").click();
    await check("received","22 recorded · 11 of 11 positions");
    await page.locator("#alternate").click();
    await check("received","11 recorded · 11 of 11 positions");
    await page.locator("#empty").click();
    await check("received","0 recorded · 0 of 11 positions");
    await take("empty",390);
    await page.locator("#primary").click();
    await check("status","All positions");
    await page.getByRole("link",{name:"Try all-phase backups",exact:true}).click();
    await page.locator("#window button").first().waitFor();
    await check("quantity","226 of 228 usable");
    await check("verdict","1 unprotected pair");
    assert.match(await page.locator("#summary").innerText(),/A57 and B58/);
    const imageRows=async width=>{
      await page.setViewportSize({width,height:800});
      await page.locator("#window button").first().waitFor();
      await page.waitForFunction(()=>document.querySelectorAll("#window button").length===(innerWidth<=660?10:18));
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
        [...document.querySelectorAll("#window button")].every(b=>b.scrollWidth<=b.clientWidth&&b.getBoundingClientRect().right<=innerWidth)));
      await page.screenshot({path:resolve(dir,(live?"live-":"offline-")+"rows-"+width+".png"),fullPage:true});
    };
    await imageRows(320);
await check("originalChance","54.06%");
    await check("fullChance","25.20%");
    await check("densityChance","24.45%");
    await check("oneState","4.24%");
    await page.locator("#dropout").press("Home");
    await check("oneState","4.00%");
    await check("fullChance","0.00%");
    await page.locator("#dropout").press("End");
    await check("oneState","7.84%");
    await check("passRate","Above the 5% threshold");
    await imageRows(352);
    await page.locator("#resetLoss").click();
    await check("rate","5.0%");
    await check("oneState","4.24%");
    await imageRows(1100);
    await page.locator("#restore").click();
    await check("verdict","Full coverage");
    await page.getByRole("button",{name:"Spaced losses",exact:true}).click();
    await check("verdict","Full coverage");
    await page.getByRole("button",{name:"Same offset",exact:true}).click();
    await check("verdict","1 unprotected pair");
    await page.locator("#cameraA57").press("Space");
    await check("verdict","Full coverage");
    await page.getByRole("button",{name:"A only",exact:true}).click();
    await check("quantity","114 of 228 usable");
    await page.locator("#focus").press("End");
    await page.locator("#cameraA114").click();
    await check("verdict","2 unprotected pairs");
    await imageRows(320);
    await page.getByRole("button",{name:"All 228",exact:true}).click();
    await check("verdict","Full coverage");
    await page.getByRole("link",{name:/Observing packet/}).click();
    assert.equal(await page.locator("svg circle").count(),9);
    assert.deepEqual(errors,[]);
    console.log("PASS",live?"live":"offline","desktop, mobile, keyboard, navigation, loss, restoration and both policies");
  } finally {
    await browser.close();
  }
}
main().catch(e=>{
  // Preserve a short failure in the commit check even after log expiration.
  const detail=String(e.message).split("\n")[0].slice(0,240).replaceAll("%","%25");
  const source=String(e.stack).match(/render-test\.cjs:(\d+):/);
  if(process.env.GITHUB_ACTIONS==="true") {
    console.error("::error file=comparison/render-test.cjs,line="+(source?.[1]||1)+"::"+detail);
  }
  console.error(e);
  process.exitCode=1;
});
