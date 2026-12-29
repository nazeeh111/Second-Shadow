"use strict";

// Test the exact browser engine against digests from isolated Python.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { createHash } = require("node:crypto");
const { createCoverage } = require("./engine.cjs");
const raw = (name) => readFileSync(resolve(__dirname, name));
const read = (name) => JSON.parse(raw(name));
const sha = (blob) => createHash("sha256").update(blob).digest("hex");
const doc = read("../two_images/array.json");
const report = read("reserves.json");
const oracle = read("audit.json");
assert.equal(sha(raw("reserves.json")), oracle.reserves_sha256);
assert.equal(
  sha(raw("../two_images/array.json")),
  report.inputs["../two_images/array.json"],
);
const calc = createCoverage({
  field: doc.field,
  grid: report.grid_km,
  bands: doc.design_outer_mm,
});
const { mask, positions, all, assess, repair, percent, blocked } = calc;
const text = ([n, d]) => (d === 1n ? String(n) : n + "/" + d);
const scores = createHash("sha256");
const complete = [],
  count = [];
for (let active = 0; active <= all; active++) {
  const { hit, two, results, upper } = assess(active);
  const values = [
    active,
    ...results.map((b) => text(b.hit)),
    text(hit),
    text(two),
    ...results.map((b) => b.missed),
    upper,
  ];
  scores.update(values.join(",") + "\n", "ascii");
  complete[active] = upper === 4;
  count[active] = positions(active).length;
  assert.equal(mask(positions(active)), active);
  assert.equal(percent(hit) === "100%", complete[active]);
  assert.equal(percent(two) === "100%", active === all);
  for (const { gaps, missed } of results) {
    assert.equal(
      gaps.reduce((s, [a, b]) => s + b - a, 0),
      missed,
    );
    assert.ok(gaps.every(([a, b], i) => a < b && (!i || a > gaps[i - 1][1])));
  }
}
assert.equal(scores.digest("hex"), oracle.scores_sha256);
assert.equal(complete.length, oracle.layouts);

// For arbitrary combinations of failed and still-usable sites, both check
// feasibility and compare minimum counts with all legal next additions.
const stream = Buffer.alloc(oracle.states);
let k = 0;
const tally = {};
for (let lost = 0; lost <= all; lost++) {
  const allowed = all ^ lost;
  const stuck = blocked(lost);
  assert.equal(!complete[allowed], stuck.length > 0);
  if (stuck.length) {
    assert.equal(stuck[0] + 1, stuck[1]);
    assert.equal(mask(stuck) & lost, mask(stuck));
    assert.ok(!complete[all ^ mask(stuck)]);
  }
  for (let active = allowed; ; active = (active - 1) & allowed) {
    const extra = repair(active, lost);
    assert.equal(extra === -1, !!stuck.length);
    if (extra >= 0) {
      assert.ok(extra <= all && (extra & (active | lost)) === 0);
      assert.ok(complete[active | extra]);
    }
    const needed = extra < 0 ? "impossible" : count[extra];
    tally[needed] = (tally[needed] || 0) + 1;
    stream[k++] = extra < 0 ? 255 : needed;
    if (active === 0) break;
  }
}
assert.equal(k, oracle.states);
assert.deepEqual(tally, oracle.minimum_insertions);
assert.equal(sha(stream), oracle.repair_bytes_sha256);

for (const row of [...report.frontier, ...Object.values(report.budget_six)]) {
  const initial = mask(row.initial.positions_km);
  for (const { lost_km, activate_km } of row.response) {
    const lost = mask([lost_km]);
    assert.deepEqual(positions(repair(initial ^ lost, lost)), activate_km);
  }
}
const six = mask(doc.budgets["6"].minimax.positions_km);
const five = mask(doc.budgets["5"].minimax.positions_km);
assert.equal(percent(assess(five).hit), "99.7697%");
assert.equal(assess(five).upper, 100);
assert.equal(assess(0).upper, 100);
assert.equal(assess(six).upper, 4);
assert.equal(assess(six ^ mask([68])).missing, 988216);
assert.equal(repair(six ^ mask([68]), mask([68])), mask([67]));
assert.equal(repair(six ^ mask([68]), mask([67, 68])), -1);
for (const args of [
  [0, all + 1],
  [all, 1],
  [-1, 0],
  [1.5, 2],
  ["1", 0],
  [NaN, 0],
])
  assert.throws(() => repair(...args));
for (const invalid of [[68, 68], [67, 90], ["71"], [null]])
  assert.throws(() => mask(invalid));
assert.throws(() =>
  createCoverage({
    field: "EXCLUDE",
    grid: report.grid_km,
    bands: doc.design_outer_mm,
  }),
);
console.log(
  "Verified the browser engine on",
  complete.length,
  "layouts and",
  k,
  "loss states. Field ABSTAIN.",
);
