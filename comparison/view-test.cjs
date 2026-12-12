const assert = require("node:assert/strict");
require("../docs/chord-data.js");
const {measure,validate} = require("../docs/chords.js");
const plans = globalThis.chordPlans;
validate(plans);
let replays = 0;
for (const [id,[layout]] of Object.entries(plans)) {
  const required = id.endsWith("two_first")?2:1;
  for (let bitset=0;bitset<(1<<layout.length);bitset++) {
    const on = new Set(layout.filter((x,j)=>bitset&(1<<j)));
    const result = measure(on,required);
    const counts = result.counts.flat();
    assert.equal(counts.length,18);
    assert.equal(result.bound, Math.min(...counts)<required ? 100 : 3+required);
    assert.equal(counts.filter(k=>k<required).length,result.deficits.reduce((s,[a,b])=>s+b-a,0));
    for (let i=0;i<counts.length;i++){
      const x = (i<8 ? -92+i : 64+i-8) + 0.5;
      assert.equal(counts[i],[...on].filter(y=>Math.abs(y-x)<=1).length);
    }
    replays++;
  }
}
const original = new Set(plans["9/unrestricted/one_first"][0]);
assert.equal(measure(original,1).bound,4);
original.delete(-89);
assert.deepEqual(measure(original,1).deficits,[[-90,-88]]);
assert.equal(measure(original,1).bound,100);
assert.throws(()=>validate({...plans,"9/unrestricted/one_first":[[],192,0]}));
console.log("PASS",replays,"station subsets across all 12 interactive configurations");
