#!/usr/bin/env node
"use strict";
const fs = require("node:fs");
const app = require("./engine.cjs");
const usage =
  "node relief/plan.cjs [--loss none|one|group] [--spares N] [--warning SECONDS] [--usable FILE] [--proof NEW.json] ROSTER.csv";
function main(args) {
  let file;
  const options = {};
  for (let i = 0; i < args.length; i++) {
    const s = args[i];
    if (s === "--help") {
      console.log(usage);
      return;
    }
    if (s.startsWith("--")) {
      const key = s.slice(2);
      if (
        !["loss", "spares", "warning", "usable", "proof"].includes(key) ||
        Object.hasOwn(options, key) ||
        !args[i + 1] ||
        args[i + 1].startsWith("--")
      )
        throw Error(usage);
      options[key] = args[++i];
    } else if (!file) file = s;
    else throw Error(usage);
  }
  if (!file) throw Error(usage);
  const p = app.parse(fs.readFileSync(file, "utf8"), options);
  const names =
    options.usable === undefined
      ? null
      : fs
          .readFileSync(options.usable, "utf8")
          .split(/\r\n?|\n/)
          .map((x) => x.trim())
          .filter(Boolean);
  const doc = app.solve(p, names);
  if (options.proof)
    fs.writeFileSync(options.proof, JSON.stringify(doc, null, 2) + "\n", {
      flag: "wx",
      mode: 0o600,
    });
  console.log("Conditional design. Field ABSTAIN. No exclusions.");
  console.log(
    "Use response bounds valid for each outage and selection rule. Withhold unsupported sites.",
  );
  function gaps(a) {
    for (const g of a.gaps)
      console.log(
        g.band,
        app.km(g.a),
        "to",
        app.km(g.b),
        "km. Width",
        g.b - g.a,
        "mm.",
      );
  }
  if (doc.status === "planned") {
    for (const [i, f] of doc.frontier.entries())
      console.log(
        i,
        "reserve(s).",
        f
          ? [f.active, "active,", f.count, "minimum layouts."].join(" ")
          : "No solution.",
      );
    const b = doc.best;
    console.log(
      "Minimum total",
      b.total,
      "including",
      b.reserves,
      "in reserve. Minimum warning for these counts",
      b.notice,
      "s.",
    );
    const alt = doc.flexible;
    console.log(
      "With the same total and reassignment before deployment,",
      alt.active,
      "active and",
      alt.reserves,
      "in reserve need",
      alt.notice,
      "s.",
    );
    console.log("Preferred assignment. Activate", b.initial.sites.join(", "));
    for (const a of b.action)
      if (a.add.length)
        console.log("Lose", a.out.join(", "), "→ activate", a.add.join(", "));
  } else {
    console.log("No layout under these constraints.", doc.reason.kind);
    if (doc.reason.out) console.log("Failure set", doc.reason.out.join(", "));
    gaps(doc.reason.timely ?? doc.reason.all);
    process.exitCode = 2;
  }
  if (doc.received) {
    console.log(
      "Usable subset alone. Worst upper bound",
      doc.received.upper_ppm,
      "ppm.",
    );
    gaps(doc.received);
    if (doc.received.gaps.length) process.exitCode = 2;
  }
}
try {
  main(process.argv.slice(2));
} catch (e) {
  console.error(
    e.code ? "Check the input paths and use a new output name." : e.message,
  );
  process.exitCode = 1;
}
