const fs=require('node:fs');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {riskFor,inventory}=require('../docs/moving.js');
const data=fs.readFileSync('docs/moving-data.js','utf8');
const roster=JSON.parse(data.split(' = ')[1].trim().slice(0,-1));
const cases=JSON.parse(execFileSync('python3',['-m','transit.risk','--cases'],{encoding:'utf8'}));
for (const [k,s,p,x,r,y,minimum,m,w1,w2,wi,after] of cases){
  const got=riskFor(k,s,p,x,r,y);
  assert.equal(got.minimum,minimum);
  for (const [actual,want] of [[got.miss,m],[got.lower,w1],[got.upper,w2],[got.independent,wi],[got.after,after]]) {
    assert.ok(Math.abs(actual-want)<1e-14);
  }
}
assert.equal(cases.length,546);
for (let m=0;m<2048;m++) {
  const keys=roster.pairs.map((row,j)=>row.members[(m>>j)&1].key);
  assert.equal(inventory(roster,keys).coverage,.04);
  for (let j=0;j<11;j++){
    const lost=inventory(roster,keys.filter((k,n)=>n!==j));
    assert.equal(lost.coverage,1);
    assert.deepEqual(lost.gaps,[roster.pairs[j].witness]);
  }
}
assert.throws(()=>inventory(roster,["AN1","AN1"]));
assert.throws(()=>inventory(roster,["A1"]));
assert.throws(()=>inventory({...roster,field:"REJECT"},[]));
assert.throws(()=>riskFor(6,6,1,100,0,1));
for(let p=0;p<=20;p++)for(let r=0;r<=120;r++){
  const full=riskFor(11,0,p,100,r,120);
  const one=riskFor(0,11,p,100,r,120);
  assert.equal(full.minimum!==null,Number((full.miss*100).toFixed(3))<=5);
  assert.equal(one.minimum===11,Number((one.miss*100).toFixed(3))<=5);
}
console.log("546 exact comparisons, 2048 assignments, 22528 losses, 2541 slider settings verified");
