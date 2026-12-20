"use strict";
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const src = (name) => readFileSync(resolve(__dirname, name), "utf8");
const {
  passage,
  wording,
  axisScale,
  caseName,
  example,
} = require("./contact.js");
const html = src("../docs/contact.html");
assert.ok(html.includes(src("contact.js")));
assert.ok(html.includes(src("style.css")));
const dark = html.match(/id="dark-level" x="20" y="(\d+)"/);
assert.ok(dark && Number(dark[1]) <= 452, "dark level label touches trace");
assert.ok(
  !/<(iframe|form|img|link)\b|\bsrc=|fetch\(|sendBeacon\(|localStorage|sessionStorage/i.test(
    html,
  ),
);
const script = html.match(
  /<script id="proof" type="application\/json">([^<]+)<\/script>/,
);
assert.ok(script);
const stored = JSON.parse(script[1]);
assert.deepEqual(stored, JSON.parse(src("bounds.json")));
assert.equal(stored.stations_credited, 0);
assert.equal(new Set(Object.keys(stored.models).map(caseName)).size, 41);
let trials = 0,
  twos = 0;
for (let b = 0; b <= 250; b++) {
  for (let d = 1600; d <= 2400; d++) {
    const p = passage(d / 100, b / 100);
    const m = 215 ** 2 - b ** 2,
      a = 1970 ** 2 - b ** 2;
    const discriminant = d * d - m - a;
    const separate = m > 0 && discriminant > 0 && discriminant ** 2 > 4 * a * m;
    assert.equal(p.count === 2, separate);
    assert.equal(p.hidden, d + 215 <= 1970);
    assert.equal(p.m0 === undefined, b >= 215);
    if (p.count === 2) {
      twos++;
      assert.ok(p.gap > 0 && p.overlap === 0 && p.end < p.m0);
    } else if (m > 0) {
      assert.ok(p.gap === 0 && p.overlap >= -1e-11);
      assert.ok(Math.abs(p.extra + p.overlap - (p.m1 - p.m0)) < 1e-11);
    }
    trials++;
  }
}
assert.equal(trials, 201051);
for (const pair of [
  [NaN, 0],
  [10, 1],
  [25, 0],
  [17, -1],
  [18, Infinity],
  [20, 3],
  ["20", 2],
])
  assert.throws(() => passage(...pair));
for (const key of Object.keys(example)) {
  const p = passage(...example[key]);
  assert.equal(p.mode, key);
  assert.ok(wording(p).every((t) => typeof t === "string" && t.length));
}
assert.match(wording(passage(19, 2))[0], /95\.669 ms overlap/);
assert.match(wording(passage(21.5, 2))[0], /76\.745 ms of light/);
assert.equal(passage(17.55, 0).hidden, true);
assert.equal(passage(24, 2.15).mode, "tangent");
assert.equal(passage(21.85, 0).count, 1);
assert.equal(passage(21.86, 0).count, 2);
let entries = 0;
for (const item of Object.values(stored.models)) {
  for (const span of Object.values(item.coverage_ppm)) {
    for (const pair of Object.values(span)) {
      const ceiling = axisScale(Math.max(pair.nested, pair.joined));
      assert.ok(
        pair.nested <= pair.joined && pair.joined <= ceiling && 50000 < ceiling,
      );
      entries += 2;
    }
  }
}
assert.equal(entries, 492);
console.log(
  trials,
  "slider states,",
  twos,
  "split passes and",
  entries,
  "phase values checked. ABSTAIN",
);
