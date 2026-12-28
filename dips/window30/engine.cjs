// Arithmetic for quiet rehearsals. All time values are integer microseconds.
// Keep this module free of browser, file, network and storage operations.
"use strict";
function rehearsal(levels) {
  const START=3000000, END=327000000, SPAN=330000000, CAP=125000;
  const fmt="mid_us,exposure_us,clock_bound_us,flux,sigma,quality";
  const fractions=[1,2,4];
  function requireTrue(ok,message="Inconsistent arithmetic. Withhold the result.") {
    if (!ok) throw new Error(message);
  }
  requireTrue(levels.length===1156 && levels.every((x,i)=>
    Number.isSafeInteger(x) && (!i || x<=levels[i-1])));

  // An exact decimal is n times ten to the power -places. Each exponent
  // and significand is bounded before constructing a power of ten.
  const reason="Check positive flux and uncertainty on every row.";
  function decimal(field) {
    requireTrue(field.length>0 && field.length<=128,reason);
    const m=/^\+?(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d+))?$/.exec(field);
    requireTrue(m && m[0]===field,reason);
    const tail=m[2]||m[3]||"", digits=((m[1]||"")+tail).replace(/^0+/,"");
    const places=tail.length-Number(m[4]||0);
    requireTrue(digits.length && Number.isSafeInteger(places) &&
      Math.abs(digits.length-1-places)<=300,reason);
    return [BigInt(digits),places];
  }
  const power=k=>10n**BigInt(k);
  function photometry(flux,sigma) {
    const [f,p]=decimal(flux), [s,q]=decimal(sigma);
    const u=f*power(Math.max(0,q-p)), v=s*power(Math.max(0,p-q));
    requireTrue(u>=10n*v,"Signal-to-noise falls below 10 in at least one frame.");
    return [f,p,Math.min(1000000000,Number(1000n*u/v))];
  }
  const valid=(k,max)=>Number.isSafeInteger(k)&&k>=0&&k<=max;
  function parse(text,common) {
    requireTrue(valid(common,5000),"Use a shared clock bound of 0 to 5,000 µs.");
    requireTrue(typeof text==="string" && text.length>0 && text.length<=16777216,
      "Use a nonempty CSV of at most 16 MiB.");
    // Deliberately smaller CSV language than the Python reader. No quoted
    // cells, bare CR, comments, blank lines, thousands separators or extra headers.
    const lines=text.replace(/^\uFEFF/,"").replace(/\r\n/g,"\n").split("\n");
    if(lines.at(-1)==="") lines.pop();
    requireTrue(lines[0]===fmt,"Use the six-column header below.");
    requireTrue(lines.length>13200 && lines.length<=25001,
      "Use 13,200 to 25,000 frames here. For longer padding, use the Python reader.");
    let first=null, prior=null, scale=0, maxClock=0, maxStep=0, pairDuty=1e6, minSNR=1e9;
    const t=[], values=[], ramps=[], cut=new Set([-2*common,2*common]);
    let fixed=0;
    for(let i=1;i<lines.length;i++) {
      const line=lines[i];
      requireTrue(line.length<=304 && !/[\r\n\u2028\u2029]/.test(line),
        "Use unquoted six-column rows with a single line per frame.");
      const row=line.split(",");
      requireTrue(row.length===6 && row[5]==="ok" && row.slice(0,3).every(x=>/^-?\d{1,12}$/.test(x)),
        "Check every quality flag and the first three integer fields.");
      const [m,d,e]=row.slice(0,3).map(Number);
      requireTrue(d>=20000 && d<=25000 && e>=common && e<=5000,
        "Check exposure, clock and shared offset bounds.");
      const [n,p,snr]=photometry(row[3],row[4]);
      minSNR=Math.min(minSNR,snr);
      maxClock=Math.max(maxClock,e);
      if(prior) {
        const step=m-prior.m, jitter=e+prior.e-2*common, high=step+jitter;
        requireTrue(2*(step-jitter)>=d+prior.d && high<=25000,
          "A shutter overlap or spacing above 25 ms is possible.");
        maxStep=Math.max(maxStep,high);
        pairDuty=Math.min(pairDuty,Math.floor(1e6*Math.min(prior.d,d)/high));
        requireTrue(pairDuty>=900000,"Adjacent duty can fall below 90%.");
      }
      prior={m,d,e};
      first=first||prior;
      if(2*(m+e)+d<0 || 2*(m-e)-d>2*SPAN) continue;
      t.push(m);
      values.push([n,p]);
      scale=Math.max(scale,p);
      if(2*(m-e)>=d && 2*(m+e)<=2*SPAN-d) {
        fixed+=2*d;
      } else {
        // Evaluate at all transitions between zero, partial and complete
        // shutter overlap. The independent offset is chosen adversely.
        const sign=m*2<=SPAN ? 1 : -1;
        const start=2*((sign===1 ? m : SPAN-m)-e+common)+d;
        ramps.push([sign,start,2*d]);
        for(const y of [0,2*d]) {
          const x=(y-start)*sign;
          if(Math.abs(x)<=2*common) cut.add(x);
        }
      }
    }
    requireTrue(t.length>=13200 && 2*(first.m+first.e)<=first.d &&
      2*(prior.m-prior.e)+prior.d>=2*SPAN,"Pad both ends to cover 330 s under the clock bounds.");
    const opened=fixed+Math.min(...[...cut].map(x=>ramps.reduce((s,[sign,b,cap])=>
      s+Math.max(0,Math.min(cap,b+sign*x)),0)));
    requireTrue(10*opened>=18*SPAN,"Total duty can fall below 90%.");
    // Use precisely the same unit as an LCM of the reduced denominators.
    // A finer grid could otherwise change ceil/floor at a threshold.
    let commonFactor=power(scale);
    const nums=values.map(([n,p])=>{
      const a=n*power(scale-p);
      let b=a;
      while(b!==0n) [commonFactor,b]=[b,commonFactor%b];
      return a;
    });
    const x=nums.map(n=>n/commonFactor*100000000n);
    const sorted=x.slice().sort((a,b)=>a<b ? -1 : a>b ? 1 : 0);
    const median=sorted[Math.floor((x.length-1)/2)];
    requireTrue(sorted.at(-1)<1000000n*median,"Check the photometric scale.");
    return {t,x,median,screen:{frames:t.length,recorded:lines.length-1,shared_us:common,
      worst_clock_us:maxClock,max_interval_us:maxStep,
      window_min_duty_ppm:Math.floor(1000000*opened/(2*SPAN)),
      pair_min_duty_ppm:pairDuty,min_snr_milli:minSNR}};
  }
  // Negative optical slopes require mathematical floor, not truncation.
  const floor=(a,b)=>a/b-(a%b<0n ? 1n : 0n);
  const ceil=(a,b)=>-floor(-a,b);
  function radius(levels,q) {
    let low=-1,high=levels.length;
    while(high-low>1) {
      const k=(low+high)>>1;
      if(levels[k]>=q) low=k; else high=k;
    }
    if(low<0) return -1;
    return Math.min(225000,Math.floor(((low+1)*25000-1)/108)-42500);
  }
  function bounds({t,x,median}) {
    const drops=fractions.map(d=>levels.map(v=>floor(BigInt(v)*median,BigInt(d)*1000000000000000n)));
    const sets=[[],[],[]],blank=[];
    // Running sums have no padding and include both endpoints.
    function band(left,right) {
      let i=0,j=0,sum=0n;
      return z=>{
        while(j<t.length && t[j]<=z+right) sum+=x[j++];
        while(i<j && t[i]<z+left) sum-=x[i++];
        return [sum,BigInt(j-i)];
      };
    }
    const center=band(-25000,25000),before=band(-2750000,-2300000),after=band(2300000,2750000);
    for(const z of t) {
      if(z-t[0]<2750000 || t.at(-1)-z<2750000) continue;
      const [c,k]=center(z), [a,u]=before(z), [b,v]=after(z);
      if(k<3n||u===0n||v===0n||a<=0n||b<=0n) continue;
      const [base,count]=a*v<=b*u ? [a,u] : [b,v];
      const q=ceil(100n*c*count-82n*base*k,100n*count*k);
      if(q<=0n) blank.push(z);
      if(z<START-100000 || z>END+100000) continue;
      drops.forEach((table,index)=>{
        const r=radius(table,q);
        if(r<0) return;
        const lo=Math.max(START,z-100000,z-r), hi=Math.min(END,z+100000);
        if(lo<=hi) sets[index].push([lo,hi,z+r]);
      });
    }
    for(const intervals of sets) intervals.sort((a,b)=>a[0]-b[0]);
    return {blank,sets};
  }
  function gaps(events,h) {
    let edge=START,first=true,lost=0;
    const out=[];
    for(const [lo,hi,right] of events) {
      const y=Math.min(hi,right-h);
      if(lo>y) continue;
      if(lo>edge) {
        out.push([edge,lo,first,false]);
        lost+=lo-edge;
      }
      first=false;
      edge=Math.max(y,edge);
    }
    if(edge<END) {
      out.push([edge,END,first,true]);
      lost+=END-edge;
    }
    return {certified_us:END-START-lost,gaps:out};
  }
  function summary(events,h) {
    const samples={};
    for(const k of new Set([0,30000,CAP,h])) samples[k]=gaps(events,k);
    // Search the monotone decision on integer limits independently of the
    // heap sweep used in Python. Gap centers can be half-integer microseconds.
    let lo=-1, hi=CAP+1;
    while(hi-lo>1) {
      const mid=(hi+lo)>>1;
      if(gaps(events,mid).gaps.length) hi=mid; else lo=mid;
    }
    let first_failure=null;
    if(hi<=CAP) {
      const [a,b]=gaps(events,hi).gaps[0];
      first_failure={lag_us:hi,arrival_twice_us:a+b};
    }
    for(const k of Object.keys(samples)) requireTrue((!samples[k].gaps.length)===(+k<=lo));
    return {limit_us:lo<0 ? null : lo,censored:lo===CAP,first_failure,samples};
  }
  function assess(data,h) {
    const {blank,sets}=bounds(data);
    const rows=Object.fromEntries(sets.map((events,i)=>[fractions[i],summary(events,h)]));
    const pass=[1,2].every(d=>!rows[d].samples[h].gaps.length);
    return {arrival_us:[START,END],blank_tags_us:blank,screen:data.screen,lag_us:h,
      fractions_by_denominator:rows,field:"ABSTAIN",field_credit:false,
      measurement_authenticated:false,response_calibrated:false,physical_false_exclusion_rate:null,
      status:blank.length ? "REVIEW BLANK" : pass ? "CONDITIONAL REHEARSAL PASS" : "INCOMPLETE COVERAGE"};
  }
  function run(text,shared,h) {
    requireTrue(valid(h,CAP),"Enter a delay bound from 0 to 125,000 µs.");
    return assess(parse(text,shared),h);
  }
  // This branch is available only in the node test process. Archival counts
  // can be signed and do not constitute an admitted camera recording.
  if(typeof module==="object" && module.exports) {
    function archivalFixture(step,values) {
      requireTrue([10000,25000].includes(step) && values.length*step===SPAN);
      const t=values.map((_,i)=>step/2+i*step);
      const x=values.map(v=>BigInt(v));
      return assess({t,x,median:100000000n},0);
    }
    return {run,archivalFixture};
  }
  return {run};
}
if(typeof module==="object" && module.exports) module.exports=rehearsal;
