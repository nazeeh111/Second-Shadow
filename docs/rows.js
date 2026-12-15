"use strict";

// Bits 1 and 2 mark usable cameras on the two simulated meridians.
function rowsPlan(states) {
  if (!Array.isArray(states) || !states.length || states.length>114 ||
      [...states].some(v=>!Number.isInteger(v)||v<0||v>3)) throw Error("Invalid simulated mask");
  const label=(k,b)=>(b===1?"A":"B")+(k+1);
  const lost=[], gaps=[];
  let options=new Map([[3,[]]]);
  for (let k=0;k<states.length;k++){
    const original=states[k], next=new Map();
    for (const bit of [1,2]) if (!(bit&original)) lost.push(label(k,bit));
    if (!original) gaps.push([label(k,1),label(k,2),k]);
    if (k) for (const bit of [1,2]) {
      if (!(states[k-1]&bit) && !(original&(3-bit))) gaps.push([label(k-1,bit),label(k,3-bit),k-1]);
    }
    for(const after of [1,2,3]) {
      if ((after&original)!==original) continue;
      const add=[1,2].filter(b=>(after&b)&&!(original&b)).map(b=>label(k,b));
      for (const [before,prior] of options) {
        if (!(before&after)) continue;
        if (!next.has(after)||prior.length+add.length < next.get(after).length) next.set(after,prior.concat(add));
      }
    }
    options=next;
  }
  const repairs=[...options.values()].sort((a,b)=>a.length-b.length)[0];
  return {gaps,lost,repairs,complete:gaps.length===0};
}
// Independent loss is only an illustration. p is a number in [0,1].
// single is the probability of a good prefix with a specific one of the
// two cameras lost in the last slot. both is the probability both remain.
function rowRisks(p) {
  if (typeof p!=="number" || !Number.isFinite(p) || p<0 || p>1) throw RangeError("Invalid loss rate");
  let single=0,both=1;
  const q=1-p;
  for(let j=0;j<114;j++){
    [single,both]=[(single+both)*p*q,(2*single+both)*q*q];
  }
  const revised=n=>p===1?1:Math.max(0,-Math.expm1(n*Math.log1p(-p*p)));
  return {fixed:0.04+0.96*p*p,original:Math.min(1,Math.max(0,1-both-2*single)),
    full:revised(116),density:revised(112)};
}
if (typeof module!=="undefined") module.exports={rowsPlan,rowRisks};
if (typeof document!=="undefined") {
  const get=id=>document.getElementById(id);
  const inputs=Array(114).fill(3);
  const phone=window.matchMedia("(max-width:660px)");
  const buttons=[...document.querySelectorAll("[data-example]")];
  let preset="near",last;
  function update(focusId) {
    const width=phone.matches?5:9;
    const first=Math.max(0,Math.min(inputs.length-width,Number(get("focus").value)-Math.ceil(width/2)));
    get("number").value=get("focus").value;
    get("prev").disabled=first===0;
    get("next").disabled=first+width===inputs.length;
    const panel=get("window");
    panel.style.gridTemplateColumns="repeat("+width+",minmax(0,1fr))";
    panel.replaceChildren();
    last=rowsPlan(inputs);
    const holes=new Set(last.gaps.flatMap(g=>g.slice(0,2)));
    for (let k=first;k<first+width;k++){
      const col=document.createElement("div"),head=document.createElement("b");
      head.textContent=String(k+1);
      col.append(head);
      for (const bit of [1,2]) {
        const btn=document.createElement("button"),tag=(bit===1?"A":"B")+(k+1);
        btn.type="button";
        btn.id="camera"+tag;
        const ok=!!(inputs[k]&bit);
        btn.setAttribute("aria-pressed",String(ok));
        btn.setAttribute("aria-label","Camera "+tag);
        btn.textContent=(ok?"":"× ")+tag;
        if (holes.has(tag)) btn.className="hole";
        btn.addEventListener("click",()=>{inputs[k]^=bit;preset="";update(btn.id);});
        col.append(btn);
      }
      panel.append(col);
    }
    if(focusId&&get(focusId)) get(focusId).focus({preventScroll:true});
    const n=last.gaps.length;
    get("quantity").textContent=(228-last.lost.length)+" of 228 usable";
    get("verdict").textContent=last.complete?"Full coverage":n+" unprotected "+(n===1?"pair":"pairs");
    get("verdict").closest(".report").classList.toggle("bad",!last.complete);
    get("summary").textContent=last.complete
      ?"The simulated miss bound is 4% if the camera, geometry and common-loss assumptions hold. Field decision remains ABSTAIN."
      :last.gaps[0][0]+" and "+last.gaps[0][1]+" are missing. An allowed orbit can escape every surviving camera’s 1 km core. Only the 100% upper bound remains.";
    get("repair").hidden=last.complete;
    const r=last.repairs;
    get("cost").textContent="Restore at least "+r.length+" "+(r.length===1?"camera. One option is ":"cameras. One minimum set is ")+r.slice(0,6).join(", ")+(r.length>6?" and "+(r.length-6)+" more.":".");
    for(const b of buttons) b.setAttribute("aria-pressed",String(b.dataset.example===preset));
  }
  function change(n){get("focus").value=String(Math.max(1,Math.min(114,n)));update();}
  function setExample(key){
    preset=key;
    inputs.fill(key==="row"?1:3);
    if (["near","apart","same"].includes(key)) {
      inputs[56]&=2;
      inputs[{near:57,apart:58,same:56}[key]]&=1;
    }
    change(57);
  }
  for(const b of buttons)b.addEventListener("click",()=>setExample(b.dataset.example));
  get("next").onclick=()=>change(+get("focus").value+(phone.matches?4:8));
  get("prev").onclick=()=>change(+get("focus").value-(phone.matches?4:8));
  get("focus").oninput=()=>update();
  get("reveal").onclick=()=>{if(!last.complete)change(last.gaps[0][2]+1);};
  get("restore").onclick=()=>{
    for(const key of last.repairs) inputs[Number(key.slice(1))-1]|=key[0]==="A"?1:2;
    preset="";update();get("focus").focus({preventScroll:true});
  };
  phone.addEventListener("change",()=>update());
function riskChart(){
    const p=Number(get("dropout").value)/1000, values=rowRisks(p);
    const format=n=>(100*n).toFixed(2)+"%";
    get("rate").textContent=(100*p).toFixed(1)+"%";
    get("dropout").setAttribute("aria-valuetext",(100*p).toFixed(1)+" percent");
    get("oneState").textContent=format(values.fixed);
    get("passRate").textContent=values.fixed<=0.05?"Within 5% under the assumptions":"Above the 5% threshold";
    get("oneState").closest(".answer").classList.toggle("bad",values.fixed>0.05);
    for(const key of ["original","full","density"]){
      get(key+"Chance").textContent=format(values[key]);
      get(key+"Bar").style.width=(100*values[key])+"%";
    }
  }
  get("dropout").addEventListener("input",riskChart);
  get("resetLoss").addEventListener("click",()=>{get("dropout").value=50;riskChart();});
  riskChart();
  setExample("near");
}
