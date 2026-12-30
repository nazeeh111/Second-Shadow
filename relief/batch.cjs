"use strict";
const fs = require("node:fs");
const app = require("./engine.cjs");
for (const request of fs.readFileSync(0, "utf8").trim().split("\n")) {
  try {
    const { text, loss, spares, warning, usable } = JSON.parse(request);
    const p = app.parse(text, { loss, spares, warning });
    process.stdout.write(JSON.stringify(app.solve(p, usable)) + "\n");
  } catch (e) {
    process.stdout.write(JSON.stringify({ error: e.message }) + "\n");
  }
}
