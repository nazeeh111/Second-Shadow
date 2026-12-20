"use strict";
const a = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const api = require("./view/view.js");
const read = (name) => readFileSync(join(__dirname, name), "utf8");
const page = read("../../docs/arrivals.html");
const doc = JSON.parse(
  page.match(/<script id="archive"[^>]*>([^<]+)<\/script>/)[1],
);
const saved = JSON.parse(read("decisions.json")),
  direct = JSON.parse(read("direct.json"));
const codes = {};
for (const g of "abcd") {
  const data = JSON.parse(read("answer-" + g + ".json"));
  a.equal(data.field_credit, false);
  Object.assign(codes, data.recordings);
}
a(!page.includes("@@"));
a(page.includes(read("view/view.js").trim()));
a(page.includes(read("view/style.css").trim()));
a(!/<script [^>]+src=|<link [^>]+rel="stylesheet"/.test(page));
a.equal(doc.field_credit, false);
a.equal(doc.files.length, 15);
a.deepEqual(
  doc.files.map((f) => f.key).sort(),
  Object.keys(saved.records).sort(),
);
const csv = read("blocks.csv").trim().split("\n");
a.equal(csv.length, 217);
const byKey = new Map(
  csv.slice(1).map((line) => {
    const z = line.split(",");
    a.equal(z.pop(), "False");
    return [z.slice(0, 3).join(), z.slice(3).map(Number)];
  }),
);
a.equal(byKey.size, 216);
const s = api.start(doc);
const fixed = api.block(doc, s);
a.deepEqual(api.read(doc, "?file=unknown&us=0002&light=8&width=500&lag=9"), s);
a.deepEqual(api.read(doc, "?us=3000000&us=238000000&block=-1"), s);
a.equal(fixed.b.id, 0);
a.equal(fixed.file.key, "u14_ctio_150cm_2200nm_counts-v-time_occult");
a.deepEqual(api.point(fixed, s.u).gap, [79110000, 79670000, false, false]);
for (const t of [79110000, 79670000]) {
  a.equal(api.point(fixed, t).level, 1);
  a.equal(api.point(fixed, t).gap, undefined);
}
for (const [i, t, j] of [
  [0, 79312231, 932],
  [1, 79355335, 285],
]) {
  a.equal(api.start(doc, i).u, t);
  const p = api.point(fixed, t);
  a.equal(p.level, 0);
  a.equal(p.draw.id, j);
  a.equal(p.draw.alarms[0], 0);
  a.equal(p.draw.shift, -5000);
  a.equal(p.draw.port, 1);
  a.equal(p.near, false);
}
for (const v of ["3.0", "3", "3.000000"]) a.equal(api.readTime(v), 3000000);
a.equal(api.readTime("79.312231"), 79312231);
a.equal(api.readTime("238"), 238000000);
for (const v of [
  "2.999999",
  "238.000001",
  "3.00000001",
  "NaN",
  "33e0",
  "",
  null,
])
  a.equal(api.readTime(v), null);
for (const v of [2999999, 238000001, NaN, 79312231.5])
  a.throws(() => api.point(fixed, v));
for (const v of [162, NaN, -1, "42", 24.2]) a.throws(() => api.decode(v));
a.deepEqual(api.complement([]), [[3000000, 238000000, true, true]]);
a.deepEqual(
  api.complement([
    [3000000, 3000000],
    [238000000, 238000000],
  ]),
  [[3000000, 238000000, false, false]],
);
a.deepEqual(api.complement([[3500000, 3500000]]), [
  [3000000, 3500000, true, false],
  [3500000, 238000000, false, true],
]);
const lo = 3000000,
  hi = 238000000;
let count = 0,
  edges = 0,
  membership = 0,
  tags = 0;
let silences = [0, 0, 0],
  misplaced = [0, 0, 0];
const inside = (parts, t) => parts.some(([u, v]) => u <= t && t <= v);
for (const [f, file] of doc.files.entries()) {
  const record = saved.records[file.key],
    raw = codes[file.key];
  const expected = Buffer.from(raw.trial_bytes, "base64");
  a.equal(file.blocks.length, record.n_blocks);
  a.equal(file.draws.length, 1024);
  a.equal(file.passes, record.passes);
  a.equal(
    file.blocks.filter((v) => v.alarms > 0).length,
    record.blank_alarms.local,
  );
  a.equal(new Set(file.draws.map((row) => row[0] + ":" + row[1])).size, 1024);
  for (const [j, d] of [1, 2, 4].entries()) {
    const totals = Array.from({ length: 3 }, () => [0, 0, 0]);
    for (const b of file.blocks) {
      const panel = api.block(doc, { ...s, f, b: b.id, d });
      const control = raw.controls[b.id];
      a.deepEqual(b.sets, control.sets_us);
      a.equal(panel.safe + panel.open + panel.out, hi - lo);
      a.equal(panel.safe, control.coverage[j][0][1]);
      a.equal(panel.out, hi - lo - control.coverage[j][1][1]);
      const [silent, bad, hit] = panel.counts[0];
      const id = [file.key, b.id, d].join();
      a.deepEqual(byKey.get(id), [
        b.alarms,
        hi - lo,
        panel.safe,
        panel.out,
        panel.open,
        hit,
        bad,
        silent,
      ]);
      byKey.delete(id);
      silences[j] += silent;
      misplaced[j] += bad;
      for (const trial of panel.samples) {
        const key = trial.id;
        const z = expected[key * 3 + j];
        a.deepEqual(trial.alarms, [
          z % 3,
          Math.floor(z / 3) % 3,
          Math.floor(z / 9) % 3,
        ]);
        const checked = api.point(panel, trial.t);
        a.equal(checked.level, Math.floor(z / 27) % 3);
        a.equal(checked.near, z >= 81);
        a.equal(checked.draw.id, key);
        count++;
      }
      const cuts = new Set([lo, hi]);
      for (const set of [panel.low, panel.high, b.sets[0]]) {
        for (const [l, h] of set) {
          cuts.add(l);
          cuts.add(h);
        }
      }
      for (const t of cuts) {
        edges++;
        for (const us of [t - 1, t, t + 1]) {
          if (us < lo || us > hi) continue;
          const inHigh = inside(panel.high, us);
          a.equal(!!api.findGap(panel.gaps, us), !inHigh);
          a.equal(api.contains(panel.high, us), inHigh);
          a.equal(api.contains(panel.low, us), inside(panel.low, us));
          a.equal(api.contains(b.sets[0], us), inside(b.sets[0], us));
          membership++;
        }
      }
      for (const [width, z, u] of [
        [245, 235, lo],
        [392, 2, hi],
        [884, 12, s.u],
      ]) {
        const condition = { ...s, f, b: b.id, d, z, u };
        a.deepEqual(api.read(doc, api.link(doc, condition)), condition);
        const graph = api.band(width, condition, panel);
        for (const bar of graph.bars) {
          a(bar.x >= 0 && bar.width >= 0 && bar.width + bar.x <= width);
        }
        a(graph.at >= 0 && graph.at <= width);
        for (const [x] of graph.dots) a(x >= 0 && x <= width);
        tags += graph.dots.length;
      }
      panel.counts.forEach((row, u) =>
        row.forEach((v, i) => {
          totals[u][i] += v;
        }),
      );
    }
    for (const [i, method] of ["local", "one", "two"].entries()) {
      const comp = record.cells[d].tests[method];
      a.deepEqual(totals[i], [comp.silent, comp.misplaced, comp.matched]);
    }
  }
}
a.equal(byKey.size, 0);
a.deepEqual(silences, [0, 2, 3834]);
a.deepEqual(misplaced, [19, 330, 2089]);
a.equal(count, 46080);
for (const [q, entry] of Object.entries(direct.results["25"].records)) {
  const terms = api.partition(doc, q);
  for (const [j, vector] of entry.entries()) {
    a.deepEqual(terms[j], [
      vector[0][0],
      235000000 - vector[0][3],
      vector[3],
      vector[4],
    ]);
    a.equal(
      terms[j].reduce((u, v) => u + v),
      235000000,
    );
  }
}
a.throws(() => api.partition(doc, "21"));
a.deepEqual(api.partition(doc, "all"), [
  [183149325, 228130900, 292570950, 1148825],
  [627628200, 42697975, 34503750, 170075],
]);
console.log(
  count,
  "trials,",
  count * 3,
  "decisions,",
  edges,
  "boundary times,",
  membership,
  "endpoint or adjacent checks,",
  tags,
  "plotted samples. ABSTAIN.",
);
