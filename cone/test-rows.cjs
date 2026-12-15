const assert=require("node:assert/strict");
const {rowsPlan}=require("../docs/rows.js");
const truth=require("./masks.json");
const total=truth.two_losses_tested;
let failed=0;
for(let i=0;i<228;i++)for(let j=i+1;j<228;j++) {
  const s=Array(114).fill(3);
  s[i%114]^=i<114?1:2;
  s[j%114]^=j<114?1:2;
  const expected=j>=114&&i<114&&Math.abs(j-114-i)<=1;
  const result=rowsPlan(s);
  assert.equal(result.complete,!expected);
  assert.equal(result.repairs.length,Number(expected));
  if(expected)failed++;
}
assert.equal(failed,truth.two_losses_insufficient);
const n=6, valid=new Set();
for (let j=0;j<4**n;j++) {
  const x=Array.from({length:n},(_,k)=>(j>>(2*k))&3);
  if(x.every((z,k)=>z&&(k===0||(z&x[k-1]))))valid.add(j);
}
for(let i=0;i<4**n;i++){
  const a=Array.from({length:n},(_,k)=>(i>>(2*k))&3);
  const r=rowsPlan(a);
  assert.equal(r.complete,valid.has(i));
  let min=2*n;
  for(const v of valid)if((v&i)===i)min=Math.min(min,(v^i).toString(2).replaceAll("0","").length);
  assert.equal(r.repairs.length,min);
  let got=i;
  for(const k of r.repairs)got|=(k[0]==="A"?1:2)<<(2*(Number(k.slice(1))-1));
  assert.ok(valid.has(got));
}
assert.throws(()=>rowsPlan([1,-1,2]));
assert.throws(()=>rowsPlan([null,3]));
assert.throws(()=>rowsPlan([]));
assert.throws(()=>rowsPlan(Array(115).fill(1)));
console.log(total,"two-camera losses",failed,"gaps",valid.size,"sufficient small sets and 4096 repair minima");
const {rowRisks}=require("../docs/rows.js");
const coefficients=truth.sufficient_by_losses;
const networks=require("./slots/returns.json");
for(let d=0;d<=200;d++){
  const p=d/1000,r=rowRisks(p);
  let complete=0;
  for(let j=0;j<coefficients.length;j++)complete+=Number(coefficients[j])*p**j*(1-p)**(228-j);
  assert.ok(Math.abs(r.original-(1-complete))<8e-14);
  for(const [key,n] of [["full",116],["density",112]]){
    assert.ok(Math.abs(r[key]-(1-(1-p*p)**n))<1e-13);
    if(d===50){
      const [x,y]=networks[key].any_hole_probability.split("/").map(BigInt);
      const trunc=Number((x*100000000000000n)/y)/1e14;
      assert.ok(Math.abs(trunc-r[key])<2e-14);
    }
  }
  assert.equal(r.fixed<=.05,d<=102);
}
assert.equal(rowRisks(0).full,0);
assert.equal(rowRisks(1).original,1);
for(const p of [-1,1.01,null,undefined,NaN])assert.throws(()=>rowRisks(p));
console.log("201 marginal rates checked across three grids, joint threshold and field limits");
