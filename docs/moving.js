"use strict";

function riskFor(pairs, singles, loss, total, linked, scale) {
  const missing = 11 - pairs - singles;
  if (![pairs,singles,missing,loss,total,linked,scale].every(x=>Number.isSafeInteger(x)&&x>=0)
      || !scale || !total || loss>total || linked>scale) {
    throw new Error("Outside the two-meridian experiment");
  }
  // Compare integer numerators against 1/96 before formatting a percentage.
  const pairNum = loss*loss*scale + linked*loss*(total-loss);
  const pairDen = total*total*scale;
  if (!Number.isSafeInteger(96*pairDen)) throw new Error("Unsupported precision");
  const one = loss/total, two = pairNum/pairDen;
  const worst = missing ? 1 : singles ? one : two;
  return {
    minimum: 96*loss<=total ? 11 : 96*pairNum<=pairDen ? 22 : null,
    miss: .04+.96*worst,
    upper: Math.min(1, missing+singles*one+pairs*two),
    lower: worst,
    independent: missing ? 1 : 1-(1-one)**singles*(1-two)**pairs,
    after: missing ? 1 : .04
  };
}

function inventory(roster, selected) {
  const present = new Set(selected);
  const allowed = new Set(roster.pairs.flatMap(p=>p.members.map(m=>m.key)));
  if (roster.field!=="ABSTAIN" || roster.status!=="SIMULATED" || allowed.size!==22
      || present.size!==selected.length || selected.some(x=>!allowed.has(x))) {
    throw new Error("Only unique simulated lookup keys are allowed");
  }
  const gaps=roster.pairs.filter(p=>p.members.every(m=>!present.has(m.key))).map(p=>p.witness);
  return {gaps, seen:11-gaps.length, coverage:gaps.length ? 1 : .04};
}

if (typeof module !== "undefined") module.exports = {riskFor, inventory};

if (typeof document !== "undefined") {
  const $ = id => document.getElementById(id);
  const pct = x => (100*x).toFixed(3).replace(/\.?0+$/,"")+"%";
  const mark = n => n>0 ? "+"+n : "−"+Math.abs(n);
  function refreshRisk() {
    const p=Number($("loss").value), r=Number($("rho").value);
    $("lossvalue").textContent=p+"%";
    $("rhovalue").textContent=r===20?"1/6": (r/120).toFixed(3).replace(/\.?0+$/,"");
    const single=riskFor(0,11,p,100,r,120);
    const full=riskFor(11,0,p,100,r,120);
    for(const [id,outcome,n] of [["one",single,11],["two",full,22]]) {
      $(id+"Value").textContent=pct(outcome.miss);
      $(id).style.width=(400*outcome.miss)+"%";
      $(id).classList.toggle("bad",!full.minimum||full.minimum>n);
    }
    $("minimum").textContent=full.minimum ? full.minimum+" cameras" : "No layout";
    $("minimum").parentNode.classList.toggle("bad",!full.minimum);
    $("verdict").textContent=full.minimum===11
      ? "One per position meets the per-orbit limit."
      : full.minimum===22
        ? "Both members of every pair are needed to meet the limit."
        : "Even both cameras at every position leave too much joint risk.";
    $("whole").textContent="With all 22 deployed, the chance that some orbit loses coverage is between "+
      pct(full.lower)+" and "+pct(full.upper)+". If different pairs fail independently, it is "+pct(full.independent)+".";
  }
  for (const id of ["loss","rho"]) $(id).addEventListener("input",refreshRisk);
  for (const [key,value] of [["boundary",20],["independent",0],["linked",120]]) {
    $(key).addEventListener("click",()=>{
      $("loss").value=5;
      $("rho").value=value;
      refreshRisk();
    });
  }
  const boxes=[];
  const columns=[];
  function refreshReturn() {
    const keys=boxes.filter(b=>b.checked).map(b=>b.value);
    const s=inventory(crossingRoster,keys);
    $("received").textContent=keys.length+" recorded · "+s.seen+" of 11 positions";
    $("status").textContent=s.gaps.length?"Coverage lost":"All positions";
    $("status").parentNode.parentNode.classList.toggle("bad",s.gaps.length>0);
    for(const [el,h] of columns) el.classList.toggle("missing",s.gaps.includes(h));
    $("message").textContent=s.gaps.length ?
      "Uncovered "+(s.gaps.length===1?"orbit":"orbits")+" at "+s.gaps.map(mark).join(", ")+
      " km. The only certified upper bound on missing the signal is 100%." :
      "Each orbit has a surviving telescope. With the assumed error budget, the miss bound returns to 4%. The actual forecast still requires abstention.";
  }
  const add = (parent,tag,text) => {
    const child=document.createElement(tag);
    if(text) child.textContent=text;
    parent.append(child);
    return child;
  };
  $("pairs").className="bands";
  for (const band of ["south","north"]) {
    const section=add($("pairs"),"div");
    add(section,"h3",band==="north"?"Northern band · km":"Southern band · km");
    const group=add(section,"div");
    group.className="band";
    for (const pair of crossingRoster.pairs.filter(z=>z.band===band)) {
      const point=add(group,"div");
      point.className="point";
      columns.push([point,pair.witness]);
      add(point,"b",mark(pair.witness));
      for (const m of pair.members) {
        const label=add(point,"label");
        label.title=m.key+" · nominal "+m.time+" UTC · "+m.normal+" km · simulated";
        const b=add(label,"input");
        b.type="checkbox";
        b.value=m.key;
        b.checked=m.key[0]==="A";
        b.setAttribute("aria-label",m.key+" at witness "+pair.witness+" km");
        add(label,"span",m.key);
        b.addEventListener("change",refreshReturn);
        boxes.push(b);
      }
    }
  }
  for(const [id,mode] of [["primary","A"],["both","AB"],["alternate","B"],["empty",""]]) {
    $(id).addEventListener("click",()=>{
      boxes.forEach(b=>{ b.checked=mode.includes(b.value[0]); });
      refreshReturn();
    });
  }
  refreshRisk();
  refreshReturn();
}
