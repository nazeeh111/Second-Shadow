"use strict";
(() => {
  const L = 3000000,
    R = 238000000,
    SECS = 1000000;
  const yes = "#087365",
    rust = "#a04320",
    ink = "#122f3d",
    grey = "#465f65";
  const light = ["Full", "Half", "Quarter"],
    names = ["Silent", "Misplaced", "Matched"];
  const title = [
    "No timed match possible",
    "Timing unresolved",
    "Timed match guaranteed",
  ];
  const labels = ["Local contrast", "One peak", "Two peaks"];
  const scale = (t) => (t / SECS).toFixed(6);
  const textSpan = (t) => scale(t).replace(/\.?0+$/, "") + " s";
  function contains(spans, t) {
    let a = 0,
      b = spans.length;
    while (a < b) {
      const j = (a + b) >> 1;
      if (spans[j][0] <= t) a = j + 1;
      else b = j;
    }
    return a > 0 && spans[a - 1][1] >= t;
  }
  function complement(spans) {
    const out = [];
    let x = L;
    for (const [a, b] of spans) {
      if (x < a)
        out.push([
          x,
          a,
          x === L && out.length === 0 && spans[0][0] !== L,
          false,
        ]);
      x = b;
    }
    if (x < R) out.push([x, R, spans.length === 0, true]);
    return out;
  }
  const amount = (parts) => parts.reduce((v, [a, b]) => v + b - a, 0);
  function findGap(list, t) {
    return list.find(
      ([a, b, l, h]) => (t > a || (l && a === t)) && (t < b || (h && t === b)),
    );
  }
  const formatGap = ([a, b, l, h]) =>
    (l ? "[" : "(") + scale(a) + ", " + scale(b) + (h ? "]" : ")");
  function decode(code) {
    if (!Number.isInteger(code) || code < 0 || code >= 162)
      throw new RangeError("Invalid trial byte");
    const state = [];
    for (let i = 0; i < 4; i++) {
      state.push(code % 3);
      code = Math.floor(code / 3);
    }
    return { alarms: state.slice(0, 3), level: state[3], near: !!code };
  }
  function readTime(raw) {
    if (!/^(0|[1-9][0-9]{0,2})(\.[0-9]{0,6})?$/.test(raw)) return null;
    const [a, b = ""] = raw.split(".");
    const n = Number(a) * SECS + Number(b.padEnd(6, "0"));
    return n >= L && n <= R ? n : null;
  }
  function start(doc, which = 0) {
    const f = doc.files.findIndex((f) => f.key === doc.start);
    return { f, b: 0, d: 2, u: doc.centers[which], z: 2, q: "all" };
  }
  function read(doc, query) {
    const url = new URLSearchParams(query);
    const x = start(doc);
    const get = (k) => (url.getAll(k).length === 1 ? url.get(k) : null);
    const integer = (k, v) =>
      /^(0|[1-9][0-9]{0,8})$/.test(get(k)) ? Number(get(k)) : v;
    const f = doc.files.findIndex((v) => v.key === get("file"));
    if (f >= 0) {
      x.f = f;
      const a = doc.files[f].blocks;
      const b = integer("block", null);
      x.b = a.some((v) => v.id === b) ? b : a[0].id;
    }
    const t = integer("us", x.u);
    if (t >= L && t <= R) x.u = t;
    const d = integer("light", 2),
      z = integer("width", 2);
    if ([1, 2, 4].includes(d)) x.d = d;
    if ([2, 12, 235].includes(z)) x.z = z;
    if (["22", "23", "24"].includes(get("lag"))) x.q = get("lag");
    return x;
  }
  function link(doc, s) {
    return (
      "?" +
      new URLSearchParams({
        file: doc.files[s.f].key,
        block: s.b,
        light: s.d,
        us: s.u,
        width: s.z,
        lag: s.q,
      })
    );
  }
  function block(doc, s) {
    const file = doc.files[s.f],
      b = file.blocks.find((b) => b.id === s.b);
    const j = [1, 2, 4].indexOf(s.d);
    if (!b || j < 0) throw new RangeError("Unavailable series");
    const [low, high] = b.sets[1][j];
    const gaps = complement(high);
    const counts = labels.map(() => [0, 0, 0]);
    const samples = [];
    file.draws.forEach((row, n) => {
      if (row[0] !== s.b) return;
      const result = decode(row[4 + j]);
      result.alarms.forEach((val, i) => counts[i][val]++);
      samples.push({
        id: n,
        t: row[1],
        port: row[2],
        shift: row[3],
        ...result,
      });
    });
    samples.sort((v, w) => v.t - w.t || v.id - w.id);
    const safe = amount(low),
      out = amount(gaps);
    return {
      file,
      b,
      j,
      low,
      high,
      gaps,
      samples,
      counts,
      safe,
      out,
      open: R - L - safe - out,
    };
  }
  function point(v, t) {
    if (!Number.isSafeInteger(t) || t < L || t > R)
      throw new RangeError("Time outside the study");
    return {
      level: Number(contains(v.low, t)) + Number(contains(v.high, t)),
      near: contains(v.b.sets[0], t),
      gap: findGap(v.gaps, t),
      draw: v.samples.find((x) => x.t === t),
    };
  }
  function extent(t, seconds) {
    const first = Math.max(
      L,
      Math.min(t - seconds * 500000, R - seconds * SECS),
    );
    return [first, first + seconds * SECS];
  }
  function partition(doc, q) {
    const rows = doc.response.filter(
      (v) => q === "all" || String(v.block) === q,
    );
    if (!rows.length) throw new RangeError("Unknown lag block");
    return [0, 1].map((j) =>
      [0, 1, 2, 3].map((i) => rows.reduce((sum, v) => sum + v.paths[j][i], 0)),
    );
  }
  function band(width, s, v) {
    const [a, b] = extent(s.u, s.z),
      pad = 34,
      span = width - 2 * pad;
    const x = (t) => pad + ((t - a) * span) / (b - a);
    const bars = [];
    for (const [parts, color] of [
      [[[a, b]], "url(#no-match)"],
      [v.high, "url(#uncertain)"],
      [v.low, yes],
    ]) {
      for (const [u, w] of parts) {
        if (u > b || w < a) continue;
        const left = x(Math.max(u, a)),
          right = x(Math.min(w, b));
        bars.push({ x: left, width: right - left, fill: color });
      }
    }
    const ticks = [];
    const n = width < 380 ? 2 : width < 650 ? 4 : 5;
    for (let j = 0; j <= n; j++) {
      const t = a + ((b - a) * j) / n;
      ticks.push([x(t), (t / SECS).toFixed(s.z === 235 ? 2 : 3)]);
    }
    const dots = v.samples
      .filter((v) => v.t >= a && v.t <= b)
      .map((v) => [x(v.t), v.alarms[0], v.t === s.u]);
    return { bars, ticks, dots, pad, span, at: x(s.u) };
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      amount,
      readTime,
      contains,
      complement,
      start,
      read,
      link,
      block,
      point,
      decode,
      partition,
      extent,
      band,
      findGap,
    };
    return;
  }

  const $ = (id) => document.getElementById(id),
    put = (id, x) => {
      $(id).textContent = x;
    };
  const archive = JSON.parse($("archive").textContent);
  const s = read(archive, location.search);
  let active;
  const select = (elem, options) => {
    const nodes = options.map(
      ([value, label]) => new Option(label, String(value)),
    );
    $(elem).replaceChildren(...nodes);
  };
  function rows(name, items) {
    $(name).replaceChildren(
      ...items.map((row) => {
        const tr = document.createElement("tr");
        row.forEach((word, i) => {
          const c = document.createElement(i ? "td" : "th");
          c.textContent = word;
          if (!i) c.scope = "row";
          tr.append(c);
        });
        return tr;
      }),
    );
  }
  const render = (area, id, height) => {
    const svg = $(area),
      group = $(id),
      width = Math.max(228, Math.round(svg.getBoundingClientRect().width));
    const add = (kind, attrs, txt) => {
      const e = document.createElementNS(svg.namespaceURI, kind);
      for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
      if (txt !== undefined) e.textContent = txt;
      group.append(e);
    };
    const text = (
      x,
      y,
      txt,
      anchor = "start",
      size = 13,
      fill = grey,
      weight = 560,
    ) =>
      add(
        "text",
        {
          x,
          y,
          "text-anchor": anchor,
          "font-size": size,
          fill,
          "font-weight": weight,
        },
        txt,
      );
    const line = (x1, x2, y1, y2, stroke, sw = 1, dash = "none") =>
      add("line", {
        x1,
        x2,
        y1,
        y2,
        stroke,
        "stroke-width": sw,
        "stroke-dasharray": dash,
      });
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    group.replaceChildren();
    return { width, text, add, line };
  };
  function chart() {
    const { width, text, add, line } = render("strip", "strip-marks", 232);
    const p = band(width, s, active);
    text(0, 20, "Timing coverage", "start", 14, ink, 680);
    text(width, 20, "Seconds", "end", 12, grey);
    for (const item of p.bars) add("rect", { ...item, y: 34, height: 32 });
    p.ticks.forEach(([x, label]) => {
      line(x, x, 66, 73, grey);
      text(x, 89, label, "middle", 12);
    });
    const levels = ["Matched", "Misplaced", "Silent"];
    const colors = [yes, "#95560c", rust];
    const top = 138;
    text(0, 115, "Injected trials in view", "start", 14, ink, 680);
    text(
      width,
      115,
      p.dots.length.toLocaleString("en-US"),
      "end",
      14,
      ink,
      680,
    );
    levels.forEach((label, i) => {
      text(0, top + i * 34, label, "start", 12, grey, 550);
      line(
        p.pad,
        p.pad + p.span,
        top + 8 + i * 34,
        top + 8 + i * 34,
        "#bacac7",
      );
    });
    const yAt = (status) => top + 8 + (2 - status) * 34;
    for (const [x, val, selected] of p.dots) {
      add("circle", {
        cx: x,
        cy: yAt(val),
        r: selected ? 4.8 : 3.25,
        fill: colors[2 - val],
        "fill-opacity": selected ? 1 : 0.78,
      });
    }
    for (const [stroke, w] of [
      ["white", 4.5],
      [ink, 2.5],
    ])
      line(p.at, p.at, 27, 72, stroke, w);
    add("path", { d: "M" + (p.at - 5) + " 25h10l-5 7z", fill: ink });
    for (const [, val, selected] of p.dots)
      if (selected)
        add("circle", {
          cx: p.at,
          cy: yAt(val),
          r: 7.8,
          stroke: ink,
          fill: "none",
          "stroke-width": 1.75,
        });
  }
  function lag() {
    const parts = partition(archive, s.q);
    const titles = ["Uncorrected", "Subtract 250 ms"],
      fills = [yes, "url(#no-match)", "url(#either-mark)", "#626478"];
    const { width, text, add } = render("delay-bars", "delay-marks", 151);
    const total = parts[0].reduce((u, v) => u + v);
    parts.forEach((row, j) => {
      const y = j * 73 + 21;
      let x = 0;
      text(0, y, titles[j], "start", width < 315 ? 12 : 14, ink, 650);
      text(
        width,
        y,
        ((row[0] / total) * 100).toFixed(2) + "% guaranteed",
        "end",
        width < 315 ? 11 : 13,
        yes,
        630,
      );
      row.forEach((v, i) => {
        const w = (width * v) / total;
        add("rect", { x, y: y + 12, width: w, height: 27, fill: fills[i] });
        x += w;
      });
    });
    put(
      "timing-caption",
      (s.q === "all" ? "All three blocks" : "Block " + s.q) +
        " · " +
        textSpan(total) +
        " per row",
    );
    put(
      "delay-desc",
      parts
        .map(
          (r, i) =>
            titles[i] +
            " guarantees " +
            scale(r[0]) +
            " seconds out of " +
            scale(total) +
            ".",
        )
        .join(" "),
    );
    rows(
      "durations",
      parts.map((r, i) => [titles[i], ...r.map(scale)]),
    );
    $("slow").value = s.q;
    $("permalink").href = link(archive, s);
  }
  function updateTime(editing = false) {
    const p = point(active, s.u),
      z = p.draw;
    if (!editing) $("time").value = scale(s.u);
    $("slider").value = s.u;
    $("slider").setAttribute("aria-valuetext", scale(s.u) + " seconds");
    $("first").setAttribute(
      "aria-pressed",
      String(
        archive.start === active.file.key &&
          s.b === 0 &&
          s.d === 2 &&
          s.u === archive.centers[0],
      ),
    );
    $("second").setAttribute(
      "aria-pressed",
      String(
        archive.start === active.file.key &&
          s.b === 0 &&
          s.d === 2 &&
          s.u === archive.centers[1],
      ),
    );
    $("draw").value = z ? z.id : "";
    $("gap").value = p.gap ? active.gaps.indexOf(p.gap) : "";
    put("status", title[p.level]);
    put(
      "reason",
      p.gap
        ? "Gap " + formatGap(p.gap) + " s. An alarm elsewhere remains possible."
        : p.level === 2
          ? "Every allowed exposure and timing choice gives a local match."
          : "The center lies inside the outer bound and outside the guaranteed set.",
    );
    put(
      "blank",
      p.near
        ? "An unmodified alarm is already within 100 ms."
        : "No unmodified alarm is within 100 ms.",
    );
    put("outcome-label", z ? "Injected trial · " + z.id : "Recorded trials");
    put("outcome", z ? names[z.alarms[0]] : "No trial at this time");
    put(
      "peaks",
      z
        ? "One peak — " +
            names[z.alarms[1]].toLowerCase() +
            ". Two peaks — " +
            names[z.alarms[2]].toLowerCase() +
            "."
        : "Choose a nearby injection to compare the three detectors.",
    );
    put(
      "conditions",
      z
        ? (z.port ? "macOS" : "Linux") +
            " profile · " +
            (z.shift > 0 ? "+5" : "−5") +
            " ms offset · " +
            textSpan(active.b.lo) +
            " exposure."
        : "The timing bound still applies between draws.",
    );
    put(
      "strip-desc",
      scale(s.u) +
        " seconds. " +
        title[p.level] +
        ". " +
        (z
          ? "Local trial result is " + names[z.alarms[0]].toLowerCase() + "."
          : "No trial here."),
    );
    $("permalink").href = link(archive, s);
    chart();
  }
  function refresh() {
    active = block(archive, s);
    const { file, b, j, gaps, samples, counts, safe, open, out } = active;
    $("file").value = s.f;
    select(
      "block",
      file.blocks.map((x) => [x.id, "Block " + x.id]),
    );
    $("block").value = s.b;
    $("fraction").value = s.d;
    $("span").value = s.z;
    put(
      "sampling",
      b.lo === b.hi
        ? b.lo / 1000 + " ms sampling"
        : b.lo / 1000 + "–" + b.hi / 1000 + " ms sampling",
    );
    put(
      "control",
      b.alarms > 0 ? "Unmodified block triggered" : "No alarm on this blank",
    );
    put("eligibility", file.passes ? "File passed" : "File failed");
    select("draw", [
      ["", samples.length ? "Select time · result · ID" : "No draws"],
      ...samples.map((x) => [
        x.id,
        scale(x.t) + " s · " + names[x.alarms[0]] + " · " + x.id,
      ]),
    ]);
    $("draw").disabled = !samples.length;
    select("gap", [
      [
        "",
        gaps.length
          ? "Select an impossible interval"
          : "No impossible intervals",
      ],
      ...gaps.map((x, i) => [i, formatGap(x) + " s"]),
    ]);
    $("gap").disabled = !gaps.length;
    put(
      "occupancy",
      "Over 235 seconds, " +
        textSpan(safe) +
        " guaranteed, " +
        textSpan(out) +
        " impossible and " +
        textSpan(open) +
        " unresolved.",
    );
    put(
      "stats-caption",
      light[j] +
        " light · Block " +
        b.id +
        " · Same " +
        samples.length +
        " trials for each detector",
    );
    rows(
      "stats",
      counts.map(([silent, misplaced, matched], i) => [
        labels[i],
        matched,
        misplaced,
        silent,
        silent + misplaced + matched,
      ]),
    );
    for (const row of document.querySelectorAll("#files tbody tr")) {
      const marked = Number(row.dataset.file) === s.f;
      row.classList.toggle("current", marked);
      if (marked) row.setAttribute("aria-current", "true");
      else row.removeAttribute("aria-current");
    }
    updateTime();
  }
  select(
    "file",
    archive.files.map((f, i) => [i, f.label]),
  );
  function change(id, callback) {
    $(id).addEventListener("change", (e) => callback(e.target.value));
  }
  change("file", (v) => {
    s.f = +v;
    s.b = archive.files[s.f].blocks[0].id;
    refresh();
  });
  change("block", (v) => {
    s.b = +v;
    refresh();
  });
  change("fraction", (v) => {
    s.d = +v;
    refresh();
  });
  change("span", (v) => {
    s.z = +v;
    updateTime();
  });
  change("slow", (v) => {
    s.q = v;
    lag();
  });
  change("draw", (v) => {
    if (v !== "") s.u = active.file.draws[+v][1];
    updateTime();
  });
  change("gap", (v) => {
    if (v !== "") {
      const [a, b] = active.gaps[+v];
      s.u = Math.floor((a + b) / 2);
    }
    updateTime();
  });
  $("slider").addEventListener("input", (e) => {
    s.u = +e.target.value;
    updateTime();
  });
  $("time").addEventListener("input", (e) => {
    const n = readTime(e.target.value);
    if (n !== null) {
      s.u = n;
      updateTime(true);
    }
  });
  $("time").addEventListener("blur", () => updateTime());
  $("time").addEventListener("keydown", (e) => {
    if (e.key === "Enter") updateTime();
  });
  ["first", "second"].forEach((id, i) =>
    $(id).addEventListener("click", () => {
      Object.assign(s, start(archive, i), { q: s.q });
      refresh();
    }),
  );
  for (const id of ["explore", "response", "block-pick"]) $(id).hidden = false;
  refresh();
  lag();
  if ("ResizeObserver" in window) {
    new ResizeObserver(chart).observe($("strip"));
    new ResizeObserver(lag).observe($("delay-bars"));
  } else
    window.addEventListener("resize", () => {
      chart();
      lag();
    });
})();
