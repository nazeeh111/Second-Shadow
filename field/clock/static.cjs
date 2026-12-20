"use strict";
const fs = require("node:fs");
const { createHash } = require("node:crypto");
const assert = require("node:assert/strict");
const html = fs.readFileSync("docs/frame-check.html", "utf8");
for (const tag of ["style", "script"]) {
  const sections = [
    ...html.matchAll(
      new RegExp("<" + tag + ">([\\s\\S]*?)</" + tag + ">", "g"),
    ),
  ];
  assert.equal(sections.length, 1);
  const body = sections[0][1];
  const pin = createHash("sha256").update(body).digest("base64");
  assert.ok(html.includes(tag + "-src 'sha256-" + pin + "'"));
  if (tag === "script")
    assert.ok(body.includes(fs.readFileSync("field/clock/log.js", "utf8")));
}
for (const directive of [
  "default-src",
  "base-uri",
  "form-action",
  "object-src",
  "connect-src",
])
  assert.ok(html.includes(directive + " 'none'"));
for (const word of [
  "fetch(",
  "XMLHttpRequest",
  "WebSocket",
  "sendBeacon",
  "localStorage",
  "sessionStorage",
  "indexedDB",
  "document.cookie",
  "console.",
  "<form",
  "<iframe",
  "http://",
  "https://",
])
  assert.ok(!html.includes(word), word);
const api = require("./log.js");
assert.equal(api.header, fs.readFileSync("field/frames.csv", "utf8").trim());
assert.equal(api.utc("2026-12-21T00:36:00.123456Z", 2160), 123456n);
assert.equal(api.utc("2026-12-20T23:59:59.999999Z", 0), -1n);
assert.throws(() => api.utc("2026-02-29T00:00:00Z", 0));
assert.throws(() => api.utc("0000-01-01T00:00:00Z", 0));
console.log(
  "Checked both inline hashes, the offline policy, timing header and UTC arithmetic.",
);
