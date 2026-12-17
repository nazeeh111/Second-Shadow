// Exercise the deployed interface against counts read directly from the studies.
"use strict";
const {chromium} = require("playwright");
const {readFileSync,mkdirSync} = require("node:fs");
const {resolve} = require("node:path");
const {pathToFileURL} = require("node:url");
const assert = require("node:assert/strict");
const base = "https://nazeeh111.github.io/Second-Shadow/";
const live = process.argv.includes("--live");
const folder = resolve(".work/guide");
const ground = require("../nights/results.json");
const blocks = require("../nights/blocks.json");
const pairs = require("../gaps/results.json");
const fmt = n=>n.toLocaleString("en-US");
const pct = n=>(n/10000).toFixed(4)+"%";

async function capture(page,tag) {
  const path = resolve(folder,"recovery-"+tag+".png");
  await page.screenshot({path});
  // Small previews for remote visual inspection. Only the public static page.
  if (!live || process.env.GUIDE_PREVIEWS!=="true") return;
  const data=(await page.screenshot({type:"jpeg",quality:75})).toString("base64");
  for(let i=0;i<data.length;i+=2000)
    console.log("DIP-PREVIEW",tag,i,data.slice(i,i+2000));
}

async function groundCases(page) {
  const field = id=>page.locator("#"+id);
  assert.equal(await field("station").inputValue(),"U23");
  assert.equal(await field("fraction").inputValue(),"1");
  let selected=0;
  const archive=Object.keys(ground.tables);
  const keys=Object.keys(blocks.by_table);
  assert.equal(archive.length,11);
  assert.deepEqual(archive.filter(k=>ground.tables[k].blocks>0).sort(),[...keys].sort());
  assert.equal(keys.length,6);
  for (const key of archive.filter(k=>!keys.includes(k)))
    assert.deepEqual(ground.tables[key],{state:"no eligible block"});
  assert.deepEqual((await field("station").locator("option").evaluateAll(items=>items.map(el=>el.value))).sort(),
    keys.map(k=>k.split("_")[0].toUpperCase()).sort());
  for(const key of keys) {
    const site=key.split("_")[0].toUpperCase();
    await field("station").selectOption(site);
    for(const [i,light] of ["full","half"].entries()) {
      await field("fraction").selectOption(String(i));
      const row=ground.tables[key][light];
      const cells=await page.evaluate(()=>{
        const values=(...ids)=>ids.map(id=>document.getElementById(id).textContent);
        const detail=Array.from(document.querySelectorAll("#blocks button"),button=>{
          button.click();
          return [button.getAttribute("aria-pressed"),button.tabIndex,button.classList.contains("marked"),
                  ...values("blockLabel","blockStat","blockText")];
        });
        return {header:values("first","second","wrong","quiet","count","credit"),detail};
      });
      assert.deepEqual(cells.header,[fmt(row.first),fmt(row.second_only),fmt(row.off_time_only),
        fmt(row.quiet),fmt(row.credited_either)+" of 4,096 credited","Lower limit "+pct(row.lower_either_ppm)]);
      assert.equal(row.n,4096);
      assert.equal(cells.detail.length,blocks.by_table[key].length);
      for(const [j,record] of blocks.by_table[key].entries()) {
        const b=record[light];
        const earned=(b.first||0)+(b.second_only||0)-(b.veto_first||0)-(b.veto_second||0);
        const [pressed,index,marked,name,label,details]=cells.detail[j];
        assert.deepEqual([pressed,index,marked],["true",0,record.control_candidates>0]);
        assert.ok(name.startsWith(site+" · Block "+record.block+" · "));
        assert.equal(label,fmt(earned)+" of "+fmt(b.n)+" credited");
        assert.ok(details.startsWith(fmt(b.first||0)+" first, "+fmt(b.second_only||0)+" second only, "+
          fmt(b.off_time_only||0)+" at the wrong time and "+fmt(b.quiet||0)+" silent."));
        selected++;
      }
    }
  }
  assert.equal(selected,174);
  await field("station").selectOption("U16");
  const chosen=page.locator('#blocks button[aria-pressed="true"]');
  assert.equal(await chosen.textContent(),"58");
  assert.equal(await field("blockStat").textContent(),"0 of 87 credited");
  await chosen.focus();
  for (const key of ["Home","ArrowRight","ArrowDown","ArrowUp","ArrowLeft","End"]) {
    await page.keyboard.press(key);
    assert.equal(await chosen.count(),1);
    assert.ok(await chosen.evaluate(element=>element===document.activeElement && element.tabIndex===0));
  }
  assert.equal(await chosen.textContent(),await page.locator("#blocks button").last().textContent());
}

async function risks(page) {
  const labels=await page.evaluate(()=>{
    const m=document.getElementById("mass");
    return Array.from({length:501},(_,n)=>{
      m.value=n;
      m.dispatchEvent(new Event("input"));
      return ["massValue","riskRange","riskText"].map(k=>document.getElementById(k).textContent);
    });
  });
  for(const [i,[value,interval,decision]] of labels.entries()) {
    const lo=Math.floor((10000+48*i)*902607/48000000)/100;
    const hi=(307+i)/100;
    assert.equal(value,(i/100).toFixed(2)+"%");
    assert.equal(interval,lo.toFixed(2)+"% – "+hi.toFixed(2)+"%");
    assert.ok(decision.startsWith(i<=193?"The whole":i<=345?"Some compatible":"Every compatible"));
  }
  await page.locator("#mass").press("Home");
  assert.equal(await page.locator("#riskRange").textContent(),labels[0][1]);
}

async function gaps(page) {
  const phases=pairs.phase.map(p=>p.gap_us);
  assert.equal(pairs.cells.length,88);
  assert.equal(phases.length,11);
  for (const c of pairs.cells) {
    await page.selectOption("#profile",c.model);
    await page.selectOption("#light",String(c.denominator-1));
    await page.selectOption("#order",c.order==="before"?"0":"1");
    const i=phases.indexOf(c.gap_us);
    assert.ok(i>=0);
    await page.locator("#gap").fill(String(i));
    const gap=c.gap_us;
    const label=gap>=1000000?gap/1000000+" s":(gap/1000+" ms").replace("-","−");
    assert.equal(await page.textContent("#gapValue"),label);
    assert.deepEqual(await page.locator("#detectorBars strong").allTextContents(),
      [c.eligible,c.joint,c.review,c.scored].map(n=>fmt(n)+" / 1,024"));
    assert.equal(await page.textContent("#gapScore"),pct(c.lower_ppm));
    if (gap===25000) assert.match(await page.textContent("#gapText"),/One of 25,000/);
    const alternate=gap===25000 && c.order==="before" && c.model==="optical" && c.denominator===2;
    assert.equal(await page.isVisible("#portNotice"),alternate);
    assert.ok((await page.textContent("#compare")).includes(fmt(c.joint-c.scored)+" matched"));
    assert.equal(c.vetoed,0);
  }
}

async function main() {
  const browser=await chromium.launch({executablePath:process.env.GUIDE_CHROME,headless:true,timeout:180000});
  try {
    mkdirSync(folder,{recursive:true});
    const context=await browser.newContext({offline:!live,viewport:{width:1180,height:960}});
    const page=await context.newPage();
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    if (live) {
      for(const file of ["recovery.html","moving.css","recovery.css","recovery.js","recovery-data.js"]) {
        const response=await context.request.get(base+file+"?revision="+process.env.GITHUB_SHA);
        assert.equal(response.status(),200,file);
        assert.ok(readFileSync(resolve("docs",file)).equals(await response.body()),file+" content drift");
      }
    }
    await page.goto(live?base+"recovery.html":pathToFileURL(resolve("docs/recovery.html")).href);
    assert.match(await page.innerText("aside"),/ABSTAIN/);
    await capture(page,"desktop");
    for (const width of [320,390,420,421,515,625,685,686,768,821,1240]) {
      await page.setViewportSize({width,height:850});
      if(width===390) await capture(page,"phone");
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
        [...document.querySelectorAll("select,button,input,.answer,.legend dd")].every(node=>
          node.scrollWidth<=node.clientWidth+1 && node.getBoundingClientRect().right<=innerWidth+1)
      ),"content overflow at "+width);
    }
    await page.locator("#risk").evaluate(el=>el.scrollIntoView());
    await capture(page,"sensitivity");
    await page.setViewportSize({width:390,height:895});
    await page.locator("#shutter").evaluate(el=>el.scrollIntoView());
    await capture(page,"timing");
    await page.setViewportSize({width:1180,height:960});
    await groundCases(page);
    await risks(page);
    await gaps(page);
    assert.deepEqual(errors,[]);
    console.log("Ground totals and 174 blocks, 501 risk settings, 88 shutter cells and 11 widths passed",
      live?"on the live site.":"offline.");
  } finally {await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
