"use strict";
// Run the same reader used in the self-contained public page on development data.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const api = require("./log.js");
const meta = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
async function main() {
  const cases = JSON.parse(fs.readFileSync(0, "utf8"));
  const results = [];
  for (const [mode, name, variant] of cases) {
    const file = fs.readFileSync(
      path.resolve(path.dirname(process.argv[2]), name),
    );
    if (variant !== null)
      assert.deepEqual(api.example(mode, variant), new Uint8Array(file));
    try {
      results.push((await api.inspect(file, mode, meta)).report);
    } catch (e) {
      if (
        e.message !== "Invalid timing log" &&
        e.code !== "ERR_ENCODING_INVALID_ENCODED_DATA"
      )
        throw e;
      results.push(null);
    }
  }
  process.stdout.write(JSON.stringify(results));
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
