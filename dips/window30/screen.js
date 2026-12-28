// The static page contains only the four audited public summaries and the
// optical envelope. Private previews never enter the example collection.
(function main(archive,levels) {
  "use strict";
  const $=id=>document.getElementById(id);
  const text=(id,s)=>{$(id).textContent=s};
  const local=location.protocol==="file:";
  const engine=rehearsal(levels);
  const safeErrors=new Set(SS_INPUT_ERRORS);
  const names={1:"Full",2:"Half",4:"Quarter"};
  const all=[1,2,4];
  const fmt=n=>n.toLocaleString("en-US");
  const seconds=t=>(t/1e6).toFixed(6);
  const ms=t=>(t/1000).toFixed(3).replace(/\.?0+$/,"")+" ms";
  const count=n=>fmt(n)+(n===1?" gap":" gaps");
  const start=3000000,end=327000000;
  const svgNS="http://www.w3.org/2000/svg";
  const buttons=[...document.querySelectorAll("[data-lag]")];
  let state=null, d=2, index=0, mode="public", delay=125000, ticket=0;
  function ensure(ok) {
    if(!ok) throw new Error("Inconsistent rehearsal result.");
  }
  function svg(parent,tag,cls,attrs) {
    const el=document.createElementNS(svgNS,tag);
    el.setAttribute("class",cls);
    for(const [a,v] of Object.entries(attrs)) el.setAttribute(a,v);
    parent.appendChild(el);
    return el;
  }
  // Two-second bins preserve the total duration. A tick above the plot
  // signals a gap too brief to change the bar appreciably at phone scale.
  function strip(node,holes,focus) {
    node.replaceChildren();
    const width=2000000;
    const lost=Array((end-start)/width).fill(0);
    let missing=0;
    for(const [lo,hi] of holes) {
      missing+=hi-lo;
      for(let i=Math.floor((lo-start)/width);start+i*width<hi;i++) {
        const left=start+i*width;
        lost[i]+=Math.min(hi,left+width)-Math.max(left,lo);
      }
    }
    ensure(lost.every(v=>v>=0 && v<=width) && lost.reduce((s,n)=>s+n,0)===missing);
    svg(node,"rect","cover",{x:0,y:11,width:800,height:24});
    let rects="",ticks="";
    lost.forEach((x,i)=>{
      if(!x) return;
      const a=i*800/lost.length,b=(i+1)*800/lost.length;
      rects+="M"+a+" 11H"+b+"v"+(24*x/width)+"H"+a+"Z";
      ticks+="M"+((a+b)/2)+" 6v5";
    });
    if(rects) {
      svg(node,"path","miss",{d:rects});
      svg(node,"path","marker",{d:ticks});
    }
    if(focus) {
      const k=800*((focus[0]+focus[1])/2-start)/(end-start);
      svg(node,"path","focus",{d:"M"+(k-9)+" 0h18l-9 10Z"});
    }
  }
  function zoom(node,holes,lo,hi) {
    node.replaceChildren();
    const x=t=>800*(t-lo)/(hi-lo);
    svg(node,"rect","cover",{x:0,y:6,width:800,height:26});
    let rects="";
    for(const [a,b] of holes) {
      if(b<=lo||a>=hi) continue;
      const left=Math.max(0,x(a)),right=Math.min(800,x(b));
      rects+="M"+left+" 6H"+right+"v26H"+left+"Z";
    }
    svg(node,"path","miss",{d:rects});
  }
  function part(d) {return state.fractions_by_denominator[d]}
  function current(d) {return part(d).samples[state.lag_us]}
  function addRow(k) {
    const button=document.createElement("button");
    button.type="button";
    button.id="row-"+k;
    button.className="track";
    const left=document.createElement("span");
    left.className="name";
    left.append(names[k]+" ");
    const amount=document.createElement("small");
    amount.id="gaps-"+k;
    left.append(amount);
    button.append(left);
    svg(button,"svg","strip",{viewBox:"0 0 800 38",preserveAspectRatio:"none","aria-hidden":"true"});
    const right=document.createElement("span");
    right.className="limit";
    right.id="limit-"+k;
    button.append(right);
    button.addEventListener("click",()=>{if(state) {d=k;index=0;details()}});
    $("tracks").append(button);
  }
  function details() {
    const resolution=part(d), {certified_us,gaps}=current(d);
    const gap=gaps[index];
    for(const k of all) {
      const el=$("row-"+k);
      el.setAttribute("aria-pressed",String(d===k));
      strip(el.querySelector("svg"),current(k).gaps,d===k && gap);
    }
    text("selected",names[d]+" light at "+ms(state.lag_us));
    $("pager").hidden=$("zoom").hidden=!gap;
    if(gap) {
      const [a,b,left,right]=gap;
      text("location",fmt(index+1)+" of "+fmt(gaps.length));
      $("prev").disabled=index===0;
      $("next").disabled=index===gaps.length-1;
      $("jump").max=String(gaps.length);
      $("jump").value=String(index+1);
      $("jump").setAttribute("aria-valuetext","Gap "+(index+1)+" of "+gaps.length);
      $("seek").hidden=gaps.length<=1;
      const mid=(a+b)/2, half=Math.max(1,1.5*(b-a));
      const lo=Math.max(start,Math.floor(mid-half)),hi=Math.min(end,Math.ceil(mid+half));
      zoom($("lens"),gaps,lo,hi);
      text("zoom-label","Detail from "+seconds(lo)+" to "+seconds(hi)+" s");
      text("interval",(left?"[":"(")+seconds(a)+", "+seconds(b)+(right?"]":")")+
        " s · "+fmt(b-a)+" µs uncovered");
      text("total",seconds(certified_us)+" of 324 s covered. "+
        count(gaps.length)+" total "+seconds(end-start-certified_us)+" s. "+
        "Parentheses exclude endpoints. Brackets include them.");
    } else {
      $("seek").hidden=true;
      text("interval","Every arrival in the 324 s interval is covered in this model.");
      text("total","");
      text("location","");
      text("zoom-label","");
      $("lens").replaceChildren();
    }
    const witness=resolution.first_failure;
    text("witness",witness ?
      "First failing delay "+ms(witness.lag_us)+". Its first gap contains the arrival at "+
        (witness.arrival_twice_us/2e6).toFixed(7)+" s." :
      "Coverage holds through 125 ms. Larger delays were outside the search.");
  }
  function show(screen) {
    state=screen;
    d=2;index=0;
    ensure(!screen.field_credit && screen.field==="ABSTAIN");
    for(const k of all) {
      const row=part(k), test=current(k);
      const lost=test.gaps.reduce((s,[a,b])=>s+b-a,0);
      ensure(lost+test.certified_us===end-start && (!test.gaps.length)===
        (row.limit_us!==null && screen.lag_us<=row.limit_us));
      text("gaps-"+k,count(test.gaps.length));
      text("limit-"+k,row.censored?"≥125 ms":row.limit_us===null?"Gaps at 0":ms(row.limit_us));
    }
    const n=state.blank_tags_us.length, missing=[1,2].filter(k=>current(k).gaps.length);
    const headline=n?"Review the blank recording":missing.length?"Incomplete coverage":
      mode==="public"?"Both required fractions covered":"Conditional rehearsal pass";
    const why=n?"Alerts appeared before any dip was added. Inspect the baseline first.":
      missing.length?missing.map(k=>names[k]).join(" and ")+" light has "+
        count(missing.reduce((s,k)=>s+current(k).gaps.length,0))+" at "+ms(screen.lag_us)+".":
        "Full and half light cover every tested arrival. Quarter light is a separate diagnostic.";
    document.querySelector(".decision").dataset.state=n?"review":"ordinary";
    text("headline",headline);
    text("reason",why);
    text("blank",fmt(n));
    const m=state.screen;
    text("record",mode==="public"?
      ($("source").value==="fgs-4"?"Hubble FGS · 25 ms samples. One of six chunks met the archive criteria.":
        "CTIO U14 · 10 ms samples. This archival cadence falls outside the private check.") :
      "Private preview · "+fmt(m.frames)+" frames · minimum duty "+(m.window_min_duty_ppm/1e4).toFixed(4)+
      "% · clock bound "+fmt(m.worst_clock_us)+" µs. Confirm with the Python readers.");
    details();
    $("analysis").hidden=false;
  }
  function display() {
    if(mode!=="public") return;
    for(const b of buttons) b.setAttribute("aria-pressed",String(+b.dataset.lag===delay));
    show({...archive[$("source").value],lag_us:delay});
  }
  function forget() {
    ticket++;
    state=null;
    $("analysis").hidden=true;
    for(const name of ["headline","reason","record","blank","location","zoom-label",
      "selected","interval","total","witness","file-state"]) text(name,"");
    for(const k of all) {
      text("gaps-"+k,"");text("limit-"+k,"");
      $("row-"+k).querySelector("svg").replaceChildren();
    }
    $("lens").replaceChildren();
    $("jump").value=$("jump").max="1";
    $("jump").removeAttribute("aria-valuetext");
    $("read").disabled=false;
  }
  function clear() {
    forget();
    $("lag").value="";
    $("shared").value="0";
  }
  function choose(next) {
    clear();
    mode=next;
    const pub=mode==="public";
    $("public-controls").hidden=!pub;
    $("private-controls").hidden=pub;
    $("hosted").hidden=local || pub;
    $("local").hidden=!local || pub;
    $("examples").setAttribute("aria-pressed",String(pub));
    $("private").setAttribute("aria-pressed",String(!pub));
    if(pub) display();
  }
  function read() {
    if(!local || mode!=="private") return;
    forget();
    const bound=(id,max)=>{
      const x=$(id).value;
      return /^\d{1,6}$/.test(x) && +x<=max ? +x : null;
    };
    const lag=bound("lag",125000),shared=bound("shared",5000), serial=ticket;
    if(lag===null||shared===null) {
      text("file-state","Withhold judgement. Enter an integer delay of 0–125,000 µs and a shared bound of 0–5,000 µs.");
      return;
    }
    const file=document.createElement("input");
    file.type="file";file.accept=".csv,text/csv";
    file.onchange=async()=>{
      if(serial!==ticket || mode!=="private") return;
      const f=file.files[0];
      file.value="";
      if(!f) return;
      if(f.size<1 || f.size>16777216) {
        text("file-state","Withhold judgement. Use a nonempty CSV of at most 16 MiB.");
        return;
      }
      $("read").disabled=true;
      text("file-state","Checking the recording locally…");
      let result;
      try {
        const bytes=await f.arrayBuffer();
        if(serial!==ticket) return;
        const rows=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(bytes);
        result=engine.run(rows,shared,lag);
        show(result);
        text("file-state","");
      } catch(e) {
        if(serial!==ticket) return;
        forget();
        // Never echo an exception that could contain input data or a name.
        const known=e instanceof Error && safeErrors.has(e.message);
        text("file-state","Withhold judgement. "+(known ? e.message : "Check the file format, clock and quality flags."));
      } finally {
        if(serial===ticket) $("read").disabled=false;
      }
    };
    file.click();
  }
  all.forEach(addRow);
  $("prev").onclick=()=>{if(state && index>0) {index--;details()}};
  $("next").onclick=()=>{if(state && index+1<current(d).gaps.length) {index++;details()}};
  $("jump").oninput=()=>{
    if(!state) return;
    const next=Number($("jump").value)-1;
    if(current(d).gaps[next]) {index=next;details()}
  };
  $("widest").onclick=()=>{
    if(!state || !current(d).gaps.length) return;
    const gaps=current(d).gaps;
    index=gaps.reduce((best,[a,b],i)=>b-a>gaps[best][1]-gaps[best][0]?i:best,0);
    details();
  };
  $("source").onchange=display;
  for(const b of buttons) b.onclick=()=>{delay=+b.dataset.lag;display()};
  $("private").onclick=()=>choose("private");
  $("examples").onclick=()=>choose("public");
  $("links").hidden=local;
  $("mobile-links").hidden=local;
  if(local) {
    $("lag").oninput=$("shared").oninput=forget;
    $("read").onclick=read;
    $("clear").onclick=clear;
    addEventListener("pagehide",clear);
    addEventListener("pageshow",e=>{if(e.persisted) choose("public")});
  }
  choose("public");
  $("startup").hidden=true;
  $("controls").hidden=false;
})(SS_PUBLIC_DATA,SS_OPTICAL_LEVELS);
