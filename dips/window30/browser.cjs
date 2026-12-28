// Exercise the generated HTML against both deposits and synthetic file inputs.
// There is no option to read an observer file. Screenshots are public cases.
"use strict";
const assert=require("node:assert/strict");
const {readFileSync,mkdirSync}=require("node:fs");
const {createHash}=require("node:crypto");
const {resolve}=require("node:path");
const {pathToFileURL}=require("node:url");
const {inflateSync}=require("node:zlib");
const {chromium}=require("playwright");
const live=process.argv.includes("--live");
const disk=resolve("docs/response30.html");
const base="https://nazeeh111.github.io/Second-Shadow/response30.html";
const folder=resolve(".work/guide");
const hash=b=>createHash("sha256").update(b).digest("hex");
function truth() {
  const records={};
  for(const source of ["ctio","fgs"]) {
    const raw=inflateSync(readFileSync(resolve(__dirname,source+".json.z")));
    assert.equal(hash(raw),source==="ctio"?
      "60290ee682414f8beaeebb2f30abf79fd6deeeb3b7a9dbd150c73bd660b8ead7":
      "496182f251cde1ec0b33a6c289a5a5d62bc5446bfb3c9bf07d2b6187351217bf");
    for(const [block,{screen}] of Object.entries(JSON.parse(raw).windows))
      records[source+"-"+block]=screen;
  }
  return records;
}

async function capture(page,tag) {
  await page.screenshot({path:resolve(folder,"response30-"+tag+".png"),fullPage:true});
  if(!live||process.env.GUIDE_PREVIEWS!=="true") return;
  const data=(await page.screenshot({type:"jpeg",quality:82,fullPage:true})).toString("base64");
  for(let i=0;i<data.length;i+=1800) console.log("RESPONSE-PREVIEW",tag,i,data.slice(i,i+1800));
  console.log("RESPONSE-END",tag,data.length,hash(Buffer.from(data,"base64")));
}

function quiet(late=false) {
  const rows=["mid_us,exposure_us,clock_bound_us,flux,sigma,quality"];
  for(let t=12500;t<330000000;t+=25000) {
    const n=late&&t>310000000&&t<310200000?160:1000;
    rows.push([t,25000,0,n,10,"ok"].join(","));
  }
  return rows.join("\n")+"\n";
}

async function privateCheck(page) {
  const id=name=>page.locator("#"+name);
  const analysis=id("analysis");
  await id("private").click();
  assert.ok(!await analysis.isVisible());
  await id("private-controls").locator("summary").click();
  if(live) {
    assert.ok(await id("hosted").isVisible());
    assert.ok(!await id("read").isVisible());
    assert.equal(await page.locator('input[type="file"]').count(),0);
    assert.equal(await page.locator("a[download]").getAttribute("href"),"response30.html");
    await capture(page,"offline-instructions");
    return;
  }
  async function choose(s) {
    const picker=page.waitForEvent("filechooser");
    await id("read").click();
    await (await picker).setFiles({name:"private-name-canary.csv",mimeType:"text/csv",buffer:Buffer.from(s)});
    await page.waitForFunction(()=>!document.querySelector("#read").disabled);
    const html=await page.content();
    assert.ok(!html.includes("private-name-canary"));
    assert.ok(!html.includes("12500,25000,0,1000,10,ok"));
  }
  assert.ok(await id("local").isVisible());
  await id("read").click();
  assert.match(await id("file-state").innerText(),/Withhold/);
  for(const val of ["-1","125001","0.1","1e3","00x"]) {
    await id("lag").fill(val);
    await id("read").click();
    assert.match(await id("file-state").innerText(),/Withhold/);
  }
  await id("lag").fill("125000");
  await choose(quiet());
  await analysis.waitFor();
  assert.equal(await id("headline").innerText(),"Conditional rehearsal pass");
  assert.match(await id("record").innerText(),/13,200 frames/);
  await id("lag").fill("30000");
  assert.ok(!await analysis.isVisible());
  assert.equal(await id("record").textContent(),"");
  await choose(quiet(true));
  await analysis.waitFor();
  assert.equal(await id("headline").innerText(),"Review the blank recording");
  assert.ok(Number(await id("blank").textContent())>0);
  for(const broken of [quiet().replace(",ok",",cloud"),quiet().replace("12500,","12501,"),
    quiet().replace("1000,10","99.999999999999999,10"),"",quiet().slice(0,100000)]) {
    await choose(broken);
    await page.waitForFunction(()=>document.querySelector("#file-state").textContent.includes("Withhold"));
    assert.ok(!await analysis.isVisible());
    assert.equal(await id("blank").textContent(),"");
  }
  await choose(quiet());
  await analysis.waitFor();
  await id("clear").click();
  assert.ok(!await analysis.isVisible());
  assert.equal(await id("lag").inputValue(),"");
  assert.equal(await id("interval").textContent(),"");
  assert.equal(await page.locator("#tracks path").count(),0);
  await id("examples").click();
  assert.ok(await analysis.isVisible());
}

async function inspect(page,width,tag) {
  await page.setViewportSize({width,height:900});
  const bad=await page.evaluate(()=>{
    const invalid=[];
    if(document.documentElement.scrollWidth>innerWidth) invalid.push("root");
    for(const el of document.querySelectorAll("select,button,input,a,.note,h1,h2,h3,.limit,.name,p,summary,.caption")) {
      if(el.closest("[hidden]")||!el.offsetWidth||el.classList.contains("skip")) continue;
      const r=el.getBoundingClientRect();
      if(el.scrollWidth>el.clientWidth+2 && getComputedStyle(el).display!=="inline" ||
        r.right>innerWidth+1||r.left<0) invalid.push(el.id||el.className||el.tagName);
    }
    return invalid;
  });
  assert.deepEqual(bad,[],"overflow at "+width+" px "+bad);
  if(tag) await capture(page,tag);
}

async function cases(page) {
  const id=name=>page.locator("#"+name);
  const fmt=n=>n.toLocaleString("en-US");
  const seconds=t=>(t*1e-6).toFixed(6);
  for(const [key,v] of Object.entries(truth())) {
    await id("source").selectOption(key);
    for(const h of [0,30000,125000]) {
      await page.locator('[data-lag="'+h+'"]').click();
      assert.equal(await id("blank").innerText(),fmt(v.blank_tags_us.length));
      const rows=v.fractions_by_denominator;
      const pass=["1","2"].every(d=>rows[d].samples[h].gaps.length===0);
      assert.equal(await id("headline").innerText(),v.blank_tags_us.length?
        "Review the blank recording":pass?"Both required fractions covered":"Incomplete coverage");
      for(const [d,r] of Object.entries(rows)) {
        await id("row-"+d).click();
        const {gaps,certified_us}=r.samples[h];
        const cap=r.limit_us;
        assert.equal(await id("limit-"+d).innerText(),
          cap===null?"Gaps at 0":cap===125000?"≥125 ms":String(cap/1000)+" ms");
        assert.equal(await id("gaps-"+d).innerText(),fmt(gaps.length)+(gaps.length===1?" gap":" gaps"));
        if(r.first_failure) assert.ok((await id("witness").innerText()).includes(
          (r.first_failure.arrival_twice_us/2000000).toFixed(7)));
        if(gaps.length) {
          assert.ok((await id("total").innerText()).includes(seconds(certified_us)));
          function expected(i) {
            const [a,b,l,r]=gaps[i];
            return (l?"[":"(")+seconds(a)+", "+seconds(b)+(r?"]":")")+" s · "+fmt(b-a)+" µs uncovered";
          }
          assert.equal(await id("interval").innerText(),expected(0));
          assert.ok(await id("prev").isDisabled());
          const rects=await id("row-"+d).locator(".miss").getAttribute("d");
          const lost=[...rects.matchAll(/v([.0-9e+\-]+)H/g)].reduce((s,x)=>s+Number(x[1])*2000000/24,0);
          assert.ok(Math.abs(lost-324000000+certified_us)<0.001,"chart areas differ from receipt");
          if(gaps.length>1) {
            await id("next").click();
            assert.equal(await id("interval").innerText(),expected(1));
            await id("prev").click();
            assert.equal(await id("interval").innerText(),expected(0));
            await id("widest").click();
            const widths=gaps.map(([a,b])=>b-a);
            assert.equal(await id("interval").innerText(),expected(widths.indexOf(Math.max(...widths))));
            await id("jump").press("End");
            assert.equal(await id("interval").innerText(),expected(gaps.length-1));
            assert.ok(await id("next").isDisabled());
            await id("jump").press("Home");
            assert.equal(await id("interval").innerText(),expected(0));
          }
        } else {
          assert.ok(!await id("pager").isVisible());
          assert.match(await id("interval").innerText(),/Every arrival/);
        }
      }
    }
  }
}

async function run() {
  mkdirSync(folder,{recursive:true});
  const browser=await chromium.launch({executablePath:process.env.GUIDE_CHROME,headless:true});
  try {
    const cx=await browser.newContext({offline:!live,viewport:{width:1440,height:900}});
    if(live) {
      const reply=await cx.request.get(base+"?revision="+process.env.GITHUB_SHA);
      assert.equal(reply.status(),200);
      assert.equal(hash(await reply.body()),hash(readFileSync(disk)));
    }
    const url=live?base:pathToFileURL(disk).href;
    const page=await cx.newPage();
    const errors=[],requests=[];
    page.on("pageerror",e=>errors.push(e.message));
    page.on("console",m=>{if(m.type()==="error") errors.push(m.text())});
    page.on("request",r=>requests.push(r.url()));
    await page.goto(url);
    assert.equal(await page.locator("#source").inputValue(),"ctio-626626");
    assert.equal(await page.locator("#headline").innerText(),"Incomplete coverage");
    for(const w of [1440,1180,941,940,768,651,650,512,410,396,395,390,360,320])
      await inspect(page,w,[1440,768,390].includes(w)?"width-"+w:null);
    await inspect(page,1180);
    await cases(page);
    await page.locator("#source").selectOption("ctio-0");
    await page.locator("#row-4").click();
    await capture(page,"blank");
    await inspect(page,390);
    await privateCheck(page);
    for(const w of [1440,768,390,320]) await inspect(page,w);
    assert.deepEqual(requests,[url],"unexpected network or file requests");
    assert.deepEqual(errors,[]);
    console.log("Verified all 36 archive views, fourteen widths and",
      live?"the public download gate.":"private checks, invalid records, clearing and no network requests.");
  } finally {await browser.close()}
}

run().catch(e=>{console.error(e);process.exitCode=1});
