"use strict";
// Archive writer adapted from Silicon Verdict. New wrapper and payload.
// Copyright 2026 Silicon Verdict contributors. Apache 2.0. See zip-license.txt,
// revision 23c686882d1bfe0dc3b51c112be55af92971e9a3.
const FleetKit = (() => {
  const enc = new TextEncoder();
  function zip(files) {
    // STORE-only ZIP32, fixed DOS timestamp. No shell files, paths or user-controlled filenames.
    const locals = [],
      central = [];
    let offset = 0,
      size = 0;
    function little(fields) {
      const data = new Uint8Array(fields.reduce((n, r) => n + r[0], 0));
      const view = new DataView(data.buffer);
      let i = 0;
      for (const [n, value] of fields) {
        if (n === 2) view.setUint16(i, value, true);
        else view.setUint32(i, value, true);
        i += n;
      }
      return data;
    }
    const table = Array.from({ length: 256 }, (_, v) => {
      for (let k = 0; k < 8; k++) v = v & 1 ? (v >>> 1) ^ 0xedb88320 : v >>> 1;
      return v;
    });
    for (const [key, content] of Object.entries(files)) {
      if (!/^[a-z0-9-]+\.[a-z]+$/.test(key))
        throw Error("Invalid export filename.");
      const data =
        content instanceof Uint8Array ? content : enc.encode(content);
      const name = enc.encode(key);
      let c = 0xffffffff;
      for (const b of data) c = table[(c ^ b) & 255] ^ (c >>> 8);
      const common = [
        [2, 20],
        [2, 0],
        [2, 0],
        [2, 0],
        [2, 33],
        [4, c ^ 0xffffffff],
        [4, data.length],
        [4, data.length],
        [2, name.length],
        [2, 0],
      ];
      const entry = little([[4, 0x04034b50], ...common]);
      locals.push(entry, name, data);
      const record = little([
        [4, 0x02014b50],
        [2, 20],
        ...common,
        [2, 0],
        [2, 0],
        [2, 0],
        [4, 0],
        [4, offset],
      ]);
      central.push(record, name);
      offset += entry.length + name.length + data.length;
      size += record.length + name.length;
    }
    const n = Object.keys(files).length;
    return [
      ...locals,
      ...central,
      little([
        [4, 0x06054b50],
        [2, 0],
        [2, 0],
        [2, n],
        [2, n],
        [4, size],
        [4, offset],
        [2, 0],
      ]),
    ];
  }

  function command(doc) {
    return (
      "python3 -IB check.py roster.csv proof.json --loss " +
      doc.loss +
      " --spares " +
      doc.spares +
      " --warning " +
      doc.warning +
      (doc.received ? " --usable usable.txt" : "")
    );
  }
  function archive(doc, reader, license) {
    const lines = [
      "Second Shadow reserve planning exercise",
      "",
      "Field ABSTAIN. No exclusions.",
      "",
      "Keep this file and roster private. Compare the roster, settings and usable set with your own originals.",
      "Use a trusted copy of the Python 3.11+ checker if the files came from another party.",
      "",
      command(doc),
      "",
      "The calculation assumes credible bounds for each outage, activation rule and usable selection.",
      "The preferred and flexible assignments can require different starting locations. Never combine their replies.",
      "Use the appropriate list from the start. Recompute when conditions change. No late activation can repair missing frames.",
      "",
    ];
    if (doc.status === "planned") {
      for (const name of ["best", "flexible"]) {
        const o = doc[name];
        lines.push(
          name === "best"
            ? "Fewest reserves at minimum total"
            : "Least warning at minimum total",
          o.active +
            " active, " +
            o.reserves +
            " in reserve. At least " +
            o.notice +
            " seconds warning.",
          "Activate " + o.initial.sites.join(", "),
        );
        for (const item of o.action)
          if (item.add.length)
            lines.push(
              "Lose " +
                item.out.join(", ") +
                " -> activate " +
                item.add.join(", "),
            );
        lines.push("");
      }
    } else
      lines.push(
        "No deployment qualifies under this roster. Check the blocking case in proof.json.",
      );
    if (doc.received)
      lines.push(
        "Returned subset only. Upper bound " +
          doc.received.upper_ppm +
          " ppm. No replacements assumed.",
      );
    const files = {
      "roster.csv": doc.roster,
      "check.py": reader,
      "license.txt": license,
      "proof.json": JSON.stringify(doc, null, 2) + "\n",
      "instructions.txt": lines.join("\n") + "\n",
    };
    if (doc.received)
      files["usable.txt"] = doc.received.sites.join("\n") + "\n";
    return zip(files);
  }
  return { command, archive };
})();
if (typeof module !== "undefined" && module.exports) module.exports = FleetKit;
