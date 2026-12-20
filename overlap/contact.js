"use strict";
const example = {
  hidden: [16, 2],
  joined: [19, 2],
  split: [21.5, 2],
  miss: [21.5, 2.3],
};
const radius = 19.7,
  moon = 2.15,
  speed = 14.5;
const mapX = (x) => (x - 13) * 50;
function passage(d, b) {
  if (
    !Number.isFinite(d) ||
    !Number.isFinite(b) ||
    d < 16 ||
    d > 24 ||
    b < 0 ||
    b > 2.5
  )
    throw new RangeError("Outside diagram");
  const end = Math.sqrt((radius - b) * (radius + b)) / speed;
  const hidden = d + moon <= radius + 1e-12;
  if (b >= moon)
    return { end, count: 1, mode: b === moon ? "tangent" : "miss", hidden };
  const w = Math.sqrt((moon - b) * (moon + b));
  const m0 = (d - w) / speed,
    m1 = (d + w) / speed;
  const split = m0 > end + 1e-12;
  const overlap = Math.min(m1, end) - m0;
  return {
    end,
    m0,
    m1,
    count: split ? 2 : 1,
    hidden,
    mode: split ? "split" : hidden ? "hidden" : "joined",
    extra: m1 > end + 1e-12 ? m1 - end : 0,
    gap: split ? m0 - end : 0,
    overlap: Math.max(0, overlap),
  };
}
function axisScale(v) {
  return Math.max(60000, 10000 * Math.ceil((1.12 * v) / 10000));
}
function wording(p) {
  const ms = (t) => (1000 * t).toFixed(3) + " ms";
  if (p.mode === "tangent")
    return [
      "Tangent",
      "The path touches the moon at one point. There is no second interval of positive duration.",
    ];
  if (p.mode === "miss")
    return [
      "Moon missed",
      "The star passes above the moon. Only the primary hides it.",
    ];
  if (p.mode === "hidden")
    return [
      "Moon inside",
      "The entire moon fits inside the primary. Its passage adds no dark time.",
    ];
  if (p.mode === "split")
    return [
      ms(p.gap) + " of light",
      "The primary clears the star before the moon arrives. A camera may still miss the gap.",
    ];
  if (p.overlap < 1e-12)
    return [
      "Contacts meet",
      "One silhouette leaves the star as the other arrives. No light breaks through.",
    ];
  return [
    ms(p.overlap) + " overlap",
    p.extra > 1e-12
      ? "The moon sticks out. It delays the return of light by " +
        ms(p.extra) +
        " but leaves no gap."
      : "The moon sticks out, but this line crosses it while the primary still blocks the star.",
  ];
}
function caseName(key) {
  const [kind, size, pick, scale] = key.split("-");
  if (kind[0] === "G")
    return (
      "GaiaMoons " +
      kind[1] +
      " · " +
      size +
      " · " +
      { min: "low", max: "high", central: "listed", 72: "72 km" }[pick]
    );
  return (
    "DR4 " +
    (kind === "D1" ? "7.088" : "14.293") +
    " h · " +
    size +
    " · " +
    pick +
    " · " +
    scale
  );
}
function view() {
  const el = (id) => document.getElementById(id);
  const text = (id, s) => {
    el(id).textContent = s;
  };
  const attr = (id, atts) => {
    for (const [k, v] of Object.entries(atts)) el(id).setAttribute(k, v);
  };
  function plot(parent, tag, attrs, content) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (content) node.textContent = content;
    el(parent).append(node);
  }
  function update() {
    const d = el("separation").valueAsNumber / 100,
      b = el("impact").valueAsNumber / 100;
    const p = passage(d, b);
    const x = mapX(d),
      y = 198 - b * 50;
    const px = mapX(p.end * speed);
    const ends = [px];
    const has = p.m0 !== undefined;
    const lo = has ? mapX(p.m0 * speed) : 0,
      hi = has ? mapX(p.m1 * speed) : 0;
    const [measure, description] = wording(p);
    text("events", p.count === 2 ? "Two disappearances" : "One disappearance");
    document.querySelector(".result").dataset.mode = p.mode;
    text("measure", measure);
    text("interpretation", description);
    for (const [label, slider, val] of [
      ["dLabel", "separation", d],
      ["bLabel", "impact", b],
    ]) {
      text(label, val.toFixed(2) + " km");
      attr(slider, { "aria-valuetext": el(label).textContent });
    }
    text(
      "chart-desc",
      "At " +
        d.toFixed(2) +
        " km separation and " +
        b.toFixed(2) +
        " km offset. " +
        description,
    );
    for (const [id, t] of [
      ["primaryEnd", p.end],
      ["moonStart", p.m0],
      ["moonEnd", p.m1],
    ])
      text(id, t === undefined ? "—" : "+" + t.toFixed(6) + " s");
    for (const btn of document.querySelectorAll("[data-preset]")) {
      const [v, w] = example[btn.dataset.preset];
      btn.setAttribute("aria-pressed", d === v && b === w ? "true" : "false");
    }
    attr("trajectory", { transform: "translate(0 " + y + ")" });
    attr("disk", { cx: x });
    attr("satLabel", { x });
    attr("center", { d: "M" + (x - 10) + " 198h20M" + x + " 188v20" });
    attr("inPrimary", { d: "M0 0H" + px });
    attr("inMoon", { d: "M" + lo + " 0H" + hi });
    let path = "M0 467";
    if (p.count === 2) path += "H" + px + "V388H" + lo + "V467H" + hi;
    else path += "H" + Math.max(hi, px);
    path += "V388H700";
    attr("flux", { d: path });
    attr("shade", { d: path + "V467H0Z" });
    if (has) ends.push(lo, hi);
    el("points").replaceChildren();
    el("tieLines").replaceChildren();
    for (const v of ends) {
      plot("points", "circle", { cx: v, cy: 0, r: 5.6 });
      plot("tieLines", "path", { d: "M" + v + " 342V" + (v < 96 ? 355 : 456) });
    }
  }
  for (const key of ["separation", "impact"])
    el(key).addEventListener("input", update);
  for (const btn of document.querySelectorAll("[data-preset]"))
    btn.addEventListener("click", () => {
      const [d, b] = example[btn.dataset.preset];
      el("separation").value = Math.round(100 * d);
      el("impact").value = Math.round(100 * b);
      update();
    });
  for (let j = 10; j <= 18; j += 2) {
    const x = mapX((j / 10) * speed);
    plot("ticks", "path", {
      d: "M" + x + " 479v9",
      stroke: "#335764",
      "stroke-width": "2",
    });
    plot("ticks", "text", { x, y: 513 }, (j / 10).toFixed(1));
  }
  text("critical", Math.sqrt(radius ** 2 - moon ** 2).toFixed(5) + " km");
  update();
  const data = JSON.parse(el("proof").textContent);
  for (const name of Object.keys(data.models).sort((a, b) =>
    a.localeCompare(b, "en"),
  )) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = caseName(name);
    el("case").append(opt);
  }
  el("case").value = "G2-small-72";
  const spans = {
    whole: "00:28:16.2–00:48:16.2 UTC",
    german: "00:36:00–00:40:01 UTC",
    both: "00:36:00–00:46:45 UTC, including the time between regions",
  };
  function verdict() {
    const id = el("case").value,
      site = el("window").value,
      near = el("near").checked;
    const model = data.models[id],
      pair = model.coverage_ppm[site][near ? "near" : "edge"];
    const km = (n) => (n / 1e6).toFixed(3).replace(/\.?0+$/, "") + " km";
    const pct = (n) => (n / 10000).toFixed(4) + "%";
    const high = axisScale(Math.max(pair.joined, pair.nested));
    const density = model.density_floor_kg_m3;
    text(
      "model",
      caseName(id) +
        ". Moon diameter " +
        km(2 * model.moon_mm) +
        ", orbital radius " +
        km(model.orbit_mm) +
        ", period " +
        model.period_milliseconds / 3600000 +
        " h.",
    );
    el("rows").replaceChildren();
    for (const [name, count] of [
      ["Entire moon inside", pair.nested],
      ["No separate dip", pair.joined],
    ]) {
      const h = document.createElement("div"),
        a = document.createElement("span"),
        n = document.createElement("span");
      a.textContent = name;
      n.textContent = pct(count);
      h.append(a, n);
      h.className = "barLabel";
      const bar = document.createElement("div");
      bar.className = "meter";
      bar.setAttribute("aria-hidden", "true");
      const fill = document.createElement("i"),
        gate = document.createElement("b");
      fill.style.width = (100 * count) / high + "%";
      gate.style.left = (100 * 50000) / high + "%";
      bar.append(fill, gate);
      el("rows").append(h, bar);
    }
    text(
      "threshold",
      "The marker is 5%. " +
        (pair.joined > 50000
          ? "This orbit alone exceeds that limit for this span."
          : "This lower bound cannot decide the 5% test. The family still fails."),
    );
    const extra = [
      spans[site] + ".",
      near
        ? "Up to 0.010 rad from the track and |cos i| ≤ 0.001."
        : "Edge-on motion parallel to the track.",
      id.includes("stress")
        ? "Both ratios are set to the lower ends of an assumed uncertainty range."
        : "",
      id.endsWith("area")
        ? "The catalog scale is treated as an area-equivalent radius."
        : "",
      id.endsWith("primary")
        ? "The catalog scale is treated as the primary radius."
        : "",
      id[0] === "G" && ["3", "4"].includes(id[1])
        ? "This duplicates the corresponding earlier GaiaMoons entry."
        : "",
      density < 800 || density >= 5500
        ? "The implied density lies outside the 0.8–5.5 g/cm³ sensitivity range. This is a kinematic example."
        : "",
    ];
    text("detail", extra.filter(Boolean).join(" "));
  }
  for (const key of ["case", "window", "near"])
    el(key).addEventListener("change", verdict);
  verdict();
  el("app").hidden = false;
}
if (typeof module !== "undefined" && module.exports)
  module.exports = { passage, wording, caseName, axisScale, example };
else view();
