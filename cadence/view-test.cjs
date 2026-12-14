"use strict";
const assert=require("node:assert/strict");
const inputs=require("../docs/calendar-data.js");
const {finding,arc}=require("../docs/calendar.js");
const record=require("./results.json");
const joint=require("./precision.json");
assert.equal(inputs.threshold,744);
assert.equal(joint.table_limit_s,745);
assert.equal(joint.chart_shift_tenths_s,8);
assert.deepEqual(inputs.models,joint.calendar);
let trials=0;
for(let mask=0;mask<8;mask++){
  const code="0"+[1,2,3].filter(i=>mask&(1<<(i-1))).join("");
  const entries=Object.values(record.models).map(x=>x.schedules[code]);
  const nominal=entries.every(r=>r.protrusion);
  const observed=Math.floor(Math.min(...entries.map(r=>r.positive_excess_mm))/10000);
  assert.ok(observed>=inputs.models[code].floor);
  for(let s=0;s<=180;s++){
    for(const stress of [false,true]){
      const r=finding(inputs,code,stress,s);
      assert.equal(r.certain,stress ? mask===7 && s<145 : nominal);
      assert.ok(r.header.includes("±"+(s+600)));
      assert.ok(r.reason.length>50 && r.detail.length>50);
      if(stress && inputs.models[code].hidden){
        const w=record.models["GM1.1"].schedules[code].hidden_interval;
        const [a,b]=w.period_hours.split("/").map(Number);
        assert.equal(inputs.models[code].hidden[0],Math.round(1e6*a/(b||1)));
        const erosion=code.includes("1")?Math.ceil(1.6e12/(3600*a/(b||1))):0;
        assert.equal(inputs.models[code].hidden[1],Math.floor((w.width-erosion)/1e8));
      }
      ++trials;
    }
    for(const p of inputs.periods)for(let i=0;i<4;i++){
      const r=arc(inputs,i,p,s);
      const deg=(360*(record.time_tenths_s[i]/10)/(p*3.6))%180;
      assert.ok(Math.abs(180*r.point-deg)<1e-9);
      let width=0;
      for(const [a,b] of r.segments){
        assert.ok(a>=0&&b<=1&&a<b);
        width+=b-a;
      }
      assert.ok(Math.abs(width*180-200*(600+s)/p)<1e-10);
    }
  }
}
for(const args of [["0132",true,0],["0",false,181],["01",1,55],["01",false,145.1]]){
  assert.throws(()=>finding(inputs,...args));
}
assert.throws(()=>arc(inputs,0,0,0));
assert.throws(()=>arc(inputs,4,7088,1));
assert.match(finding(inputs,"0123",true,145).detail,/0.8 s later/);
assert.equal(trials,2896);
console.log("PASS",trials,"schedule settings, folded angular windows and malformed states.");
