"use strict";
(function (study) {
  const el = id => document.getElementById(id);
  const fmt = n => n.toLocaleString("en-US");
  const percent = ppm => (ppm/1e4).toFixed(4)+"%";
  const count = (n, label) => fmt(n)+" "+label+(n===1 ? "" : "s");
  const total = rows => rows.reduce((a,b)=>a.map((n,i)=>n+b[i]),[0,0,0,0,0,0]);
  function draw(bar, stats) {
    const [n,...values] = stats;
    bar.replaceChildren(...values.slice(0,4).map(x=>{
      const segment = document.createElement("i");
      segment.style.width=(100*x/n)+"%";
      return segment;
    }));
  }
  let selected;
  function series(reset) {
    const id = el("station").value;
    const {items,limits} = study.sites[id];
    const level = Number(el("fraction").value);
    const col = 2+level;
    const stats = total(items.map(v=>v[col]));
    const [n,first,second,wrong,quiet,veto]=stats;
    const values=[first,second,wrong,quiet];
    ["first","second","wrong","quiet"].forEach((key,i)=>{el(key).textContent=fmt(values[i])});
    el("count").textContent=fmt(first+second-veto)+" of "+fmt(n)+" credited";
    el("credit").textContent="Lower limit "+percent(limits[level]);
    el("groundNote").textContent= veto ?
      fmt(veto)+" matches"+" also occurred without the injection. Those matches earned no credit." :
      "No match coincided with a peak in the unmodified block. Each outcome is counted once.";
    draw(el("mix"),stats);
    if (reset) {
      selected=items.reduce((a,b)=>(b[col][3]+b[col][5])>(a[col][3]+a[col][5])?b:a)[0];
    }
    el("blockTitle").textContent=id+" · "+count(items.length,"eligible block");
    const parent=el("blocks");
    function pick(index,focus) {
      const row=items[index];
      selected=row[0];
      const [trials,a,b,c,d,coinc]=row[col];
      Array.from(parent.children).forEach((button,j)=>{
        button.tabIndex=index===j?0:-1;
        button.setAttribute("aria-pressed",String(index===j));
      });
      if (focus) parent.children[index].focus();
      el("blockLabel").textContent=id+" · Block "+selected+" · "+count(trials,"injection");
      el("blockStat").textContent=fmt(a+b-coinc)+" of "+fmt(trials)+" credited";
      el("blockText").textContent=fmt(a)+" first, "+fmt(b)+" second only, "+fmt(c)+" at the wrong time and "+fmt(d)+" silent."+
        (coinc?" "+fmt(coinc)+" coincided with a control peak.":"");
      el("blockBlank").textContent="Unmodified block returned "+(row[1]?count(row[1],"candidate"):"no candidate")+".";
    }
    const nodes=items.map((v,i)=>{
      const button=document.createElement("button");
      button.type="button";
      button.textContent=v[0];
      button.setAttribute("aria-label","Block "+v[0]+", "+(v[1]?"control alarm":"no control alarm"));
      if (v[1]) button.classList.add("marked");
      const stripe=document.createElement("span");
      stripe.className="bar";
      stripe.setAttribute("aria-hidden","true");
      draw(stripe,v[col]);
      button.append(stripe);
      button.addEventListener("click",()=>pick(i,true));
      button.addEventListener("keydown",event=>{
        const cols=getComputedStyle(parent).gridTemplateColumns.split(" ").length;
        const step={ArrowRight:i+1,ArrowLeft:i-1,ArrowUp:i-cols,ArrowDown:i+cols,Home:0,End:items.length-1};
        if(!Object.hasOwn(step,event.key)) return;
        event.preventDefault();
        pick(Math.min(items.length-1,Math.max(0,step[event.key])),true);
      });
      return button;
    });
    parent.replaceChildren(...nodes);
    pick(items.findIndex(v=>v[0]===selected),false);
  }

  function sensitivity() {
    const [n,bad,base]=study.weights;
    const amount=Number(el("mass").value);
    const lowerNumerator=bad*(10000+n*amount);
    const lowerDenominator=10000*n;
    const lower=lowerNumerator/lowerDenominator,upper=base+100*amount;
    const lowDisplay=(Math.floor(lowerNumerator/(lowerDenominator*100))/100).toFixed(2);
    const highDisplay=(Math.ceil(upper/100)/100).toFixed(2);
    el("massValue").textContent=(amount/100).toFixed(2)+"%";
    el("mass").setAttribute("aria-valuetext",el("massValue").textContent);
    el("riskRange").textContent=lowDisplay+"% – "+highDisplay+"%";
    el("riskBand").style.left=(lower/1000)+"%";
    el("riskBand").style.width=((upper-lower)/1000)+"%";
    const exceeds=lowerNumerator>50000*lowerDenominator;
    el("riskBand").classList.toggle("warn",exceeds);
    el("riskText").textContent=upper<=50000 ?
      "The whole interval is within the 5% guide." :
      exceeds?"Every compatible worst case exceeds the 5% guide.":
      "Some compatible worst cases exceed 5%. Others stay within the guide.";
  }

  function shutter() {
    const i=Number(el("gap").value);
    const gap=study.gaps[i];
    const k=2*Number(el("light").value)+Number(el("order").value);
    const cell=study.settings[el("profile").value][study.gaps.length*k+i];
    const label=gap>=1000000?gap/1000000+" s":(gap/1000+" ms").replace("-","−");
    el("gapValue").textContent=label;
    el("gap").setAttribute("aria-valuetext",label);
    const labels=["Draws with a whole exposure","Both centers matched","Quiet between fits · review","Credited"];
    const chart=el("detectorBars");
    chart.replaceChildren();
    for (let j=0;j<4;j++) {
      const row=document.createElement("div");
      row.className="split";
      const number=document.createElement("strong");
      number.textContent=fmt(cell[j])+" / 1,024";
      row.append(labels[j],number);
      const track=document.createElement("div");
      const amount=document.createElement("i");
      amount.style.width=cell[j]*100/1024+"%";
      if(j<3)amount.className="sub";
      track.append(amount);
      chart.append(row,track);
    }
    el("gapScore").textContent=percent(cell[4]);
    const ceiling=Math.min(1,Math.max(0,(gap-25000)/25000));
    el("gapText").textContent=gap<0?"The projected geometric contacts overlap.":
      gap===0?"The two nearest contacts touch. There is no clear interval.":
      gap===25000?"One of 25,000 integer phases allows a whole shutter. No draw sampled it.":
      "With uniform continuous shutter phase, "+(ceiling*100).toFixed(0)+"% of placements allow a whole exposure in the gap.";
    el("portNotice").hidden=!(gap===25000 && k===2 && el("profile").value==="optical");
    el("compare").textContent="The bars share 1,024 draws. "+fmt(cell[1]-cell[3])+
      " matched both centers without a qualifying quiet exposure. No paired control veto removed credit.";
  }
  el("station").addEventListener("change",()=>series(true));
  el("fraction").addEventListener("change",()=>series(false));
  el("mass").addEventListener("input",sensitivity);
  ["profile","light","order"].forEach(id=>el(id).addEventListener("change",shutter));
  el("gap").addEventListener("input",shutter);
  series(true);
  sensitivity();
  shutter();
})(recordingStudy);
