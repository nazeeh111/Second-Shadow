"use strict";
// Evaluate the worker embedded in the distributed HTML, then replay the stored ZIP independently.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { resolve } = require("node:path");
const vm = require("node:vm");
const { spawnSync } = require("node:child_process");
const pack = require("./export.cjs");
const app = require("./engine.cjs");
const page = fs.readFileSync(resolve(__dirname, "../docs/relief.html"), "utf8");
const js = page.split("<script>")[1].split("</script>")[0];
const roster = JSON.parse(js.match(/const EXAMPLES=(\{.*\});/)[1]);
const reader = Buffer.from(js.match(/const READER="([^"]+)"/)[1], "base64");
const license = Buffer.from(
  js.match(/const PERMISSION="([^"]+)"/)[1],
  "base64",
);
const here = (f) => fs.readFileSync(resolve(__dirname, f));
assert.deepEqual(reader, here("check.py"));
assert.deepEqual(license, here("../LICENSE"));
assert(
  !/\b(?:fetch|XMLHttpRequest|localStorage|sessionStorage|sendBeacon|indexedDB|WebSocket)\b/.test(
    js,
  ),
);
assert(page.includes(here("zip-license.txt").toString().trim()));
let doc;
const self = {
  postMessage(x) {
    doc = JSON.parse(JSON.stringify(x.doc));
  },
};
vm.runInNewContext(js, { self, TextEncoder }, { timeout: 10000 });
function proof(name, warning, loss, returned = null) {
  assert.equal(roster[name], here(name + ".csv").toString());
  const p = app.parse(roster[name], { warning, loss });
  doc = null;
  self.onmessage({ data: p });
  assert.deepEqual(doc, app.solve(p));
  if (returned) doc.received = app.prepare(p).returned(returned);
  const zip = Buffer.concat(
    pack.archive(doc, reader, license).map((v) => Buffer.from(v)),
  );
  const audit = spawnSync(
    process.env.CUTPY || "python3",
    ["-IB", resolve(__dirname, "kit.py")],
    { input: zip, timeout: 120000, encoding: "utf8" },
  );
  assert.equal(audit.status, 0, audit.stderr + audit.stdout);
  console.log(audit.stdout.trim());
  return doc;
}
assert.equal(proof("notice", 450, "one").best.total, 8);
assert.equal(proof("notice", 449, "one").flexible.notice, 300);
assert.equal(proof("notice", 450, "group").reason.kind, "geometry");
assert.equal(proof("precision", 44, "one").reason.kind, "notice");
assert.equal(proof("grid", 0, "one", []).received.upper_ppm, 1000000);
assert.equal(proof("grid", 0, "one", roster.active).received.upper_ppm, 40000);
const cut = roster.active.filter((x) => x !== "E68");
assert.deepEqual(proof("grid", 0, "one", cut).received.gaps, [
  { band: "East", a: 67011784, b: 68000000 },
]);
assert.equal(
  proof("grid", 0, "one", [...cut, "E67"]).received.upper_ppm,
  40000,
);
console.log(
  "Eight portable ZIPs verified, including blocked cases, a deletion and the alternative return.",
);
