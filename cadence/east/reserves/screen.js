"use strict";

(() => {
  const get = (id) => document.getElementById(id);
  function run() {
    const data = SS_REHEARSAL;
    const calc = createCoverage(data);
    const { grid, bands, positions, mask, assess, repair, blocked, percent } =
      calc;
    const km = 1000000;
    const choose = get("choose");
    const panels = get("panels");
    function signed(p) {
      return p < 0 ? "−" + Math.abs(p) : "+" + p;
    }
    const list = (offsets) =>
      offsets.length ? offsets.map(signed).join(", ") + " km" : "none";
    function metres(mm) {
      return (
        (mm / 1000).toLocaleString("en-US", { maximumFractionDigits: 3 }) + " m"
      );
    }
    function kmText(mm) {
      return (mm < 0 ? "−" : "+") + (Math.abs(mm) / km).toFixed(6);
    }
    function stationLabel(bits) {
      const n = positions(bits).length;
      return n === 1 ? "1 active station" : n + " active stations";
    }
    function element(type, className, text) {
      const node = document.createElement(type);
      if (className) node.className = className;
      if (text) node.textContent = text;
      return node;
    }
    function svg(type, attrs) {
      const node = document.createElementNS("http://www.w3.org/2000/svg", type);
      for (const [k, v] of Object.entries(attrs))
        node.setAttribute(k, String(v));
      return node;
    }
    function draw(plot, index, levels) {
      const { first, end, parts, left, right } = bands[index];
      const size = (end - first) * 100;
      const x = (mm) => 50 + 100 * (mm / km - grid[first]);
      const line = (x1, y1, x2, y2, name) =>
        svg("line", { x1, y1, x2, y2, class: name });
      const rect = (a, b, y, height, props) =>
        svg("rect", { x: a, y, height, width: b - a, ...props });
      plot.replaceChildren();
      const defs = svg("defs", {});
      const pattern = svg("pattern", {
        id: "gaps" + index,
        patternUnits: "userSpaceOnUse",
        width: 9,
        height: 9,
      });
      pattern.append(
        svg("path", { d: "M-1 1 1 -1M-1 10 10 -1M8 10 10 8", class: "hatch" }),
      );
      defs.append(pattern);
      plot.append(defs);
      plot.append(line(50, 29, size - 50, 29, "axisline"));
      for (let i = first; i < end; i++) {
        const px = x(grid[i] * km);
        const on = !!(active & (1 << i));
        plot.append(line(px, on ? 2 : 24, px, 34, on ? "pin" : "axisline"));
      }
      for (const [k, { low, high }] of parts.entries()) {
        const a = x(low),
          b = x(high);
        if (!levels[k]) {
          plot.append(rect(a, b, 19, 20, { class: "break" }));
          plot.append(rect(a, b, 19, 20, { fill: "url(#gaps" + index + ")" }));
        } else {
          plot.append(
            rect(a, b, 19, 20, { class: levels[k] === 2 ? "two" : "hit" }),
          );
          if (levels[k] === 2)
            plot.append(rect(a, b, 27, 4, { class: "double-line" }));
        }
      }
      for (const edge of [x(left), x(right)])
        plot.append(line(edge, 14, edge, 44, "edge"));
    }
    const history = [];
    let active = 0,
      lost = 0;
    const sites = [];
    const rows = bands.map(({ first, end }, index) => {
      const section = element("section", "band");
      const head = element("div", "band-head");
      const label = element(
        "h3",
        "",
        index ? "Positive band" : "Negative band",
      );
      label.id = "band" + index;
      section.setAttribute("aria-labelledby", label.id);
      const caption = element("p");
      caption.id = "gap" + index;
      head.append(label, caption);
      const strip = element("div", index ? "pos" : "neg");
      const controls = element("div", "stations");
      for (let i = first; i < end; i++) {
        const bit = 1 << i;
        const btn = element("button", "site");
        btn.setAttribute("type", "button");
        btn.id = "site" + i;
        const status = element("small");
        const icon = element("i");
        icon.setAttribute("aria-hidden", "true");
        const offset = element("strong", "", signed(grid[i]));
        btn.append(offset, status, icon);
        btn.addEventListener("click", () => {
          if (active & bit) change(active ^ bit, lost | bit);
          else if (lost & bit) change(active, lost ^ bit);
          else change(active | bit, lost);
        });
        controls.append(btn);
        sites.push({ btn, status });
      }
      const plot = svg("svg", {
        class: "plot",
        viewBox: "0 0 " + (end - first) * 100 + " 52",
        preserveAspectRatio: "none",
        "aria-hidden": "true",
      });
      strip.append(controls, plot);
      section.append(head, strip);
      panels.append(section);
      return { caption, plot };
    });

    function refresh() {
      const state = assess(active);
      const extra = repair(active, lost);
      const before = positions(active),
        failed = positions(lost);
      const targets = extra < 0 ? [] : positions(extra);
      const limits = before.map((p) => {
        const bit = mask([p]);
        const other = repair(active ^ bit, lost | bit);
        return [p, other === -1 ? Infinity : positions(other).length];
      });
      const need = Math.max(0, ...limits.map((pair) => pair[1]));
      const gaps = [];
      for (const [i, { btn, status }] of sites.entries()) {
        const bit = 1 << i;
        const [name, action] =
          active & bit
            ? ["Active", "Mark lost"]
            : lost & bit
              ? ["Lost", "Make empty"]
              : ["Empty", "Activate"];
        btn.className = "site " + name.toLowerCase();
        btn.setAttribute(
          "aria-label",
          signed(grid[i]) + " km, " + name.toLowerCase() + ". " + action + ".",
        );
        btn.title = action;
        status.textContent = name;
      }
      const touches = (t) => before.some((p) => Math.abs(t - km * p) <= km);
      for (const [j, { caption, plot }] of rows.entries()) {
        const { missed, levels, gaps: spans } = state.results[j];
        caption.classList.toggle("gap", missed > 0);
        caption.textContent = missed
          ? metres(missed) + " uncovered"
          : "Covered";
        draw(plot, j, levels);
        for (const [lo, hi] of spans) {
          gaps.push(
            (touches(lo) ? "(" : "[") +
              kmText(lo) +
              ", " +
              kmText(hi) +
              (touches(hi) ? ")" : "]"),
          );
        }
      }
      get("count").textContent = stationLabel(active);
      get("outcome").classList.toggle("warn", state.upper > 5);
      get("upper").textContent = state.upper + "%";
      get("length").textContent = metres(state.missing);
      get("hit").textContent = percent(state.hit);
      get("two").textContent = percent(state.two);
      const result = get("result"),
        advice = get("advice"),
        action = get("action");
      if (extra === -1) {
        result.textContent = "No repair on this grid";
        advice.textContent =
          "The two ends of a missing segment are both lost at " +
          list(blocked(lost)) +
          ". Every other position falls short.";
        action.textContent = "Reset this layout";
        action.onclick = reset;
      } else if (extra > 0) {
        const n = targets.length;
        result.textContent =
          n === 1 ? "One addition closes the gap" : n + " additions needed";
        advice.textContent =
          "The current array misses possible positions. With enough warning, add " +
          list(targets) +
          ".";
        action.textContent =
          n === 1 ? "Add " + list(targets) : "Add " + n + " telescopes";
        action.onclick = () => change(active | extra, lost);
      } else {
        result.textContent = "Both bands covered";
        if (need === 0)
          advice.textContent =
            "Every position has two hits. One more loss leaves full coverage without moving a telescope.";
        else if (need === Infinity)
          advice.textContent =
            "At least one further loss would leave a gap no other position on this grid can fill.";
        else
          advice.textContent =
            (failed.length ? "Another loss may need " : "A loss may need ") +
            (need === 1
              ? "one replacement"
              : "up to " + need + " replacements") +
            ". Each spare must reach an empty position before recording starts.";
        const example = limits.find(([, n]) => n === need)[0];
        const bit = mask([example]);
        action.textContent = "Try losing " + signed(example) + " km";
        action.onclick = () => change(active ^ bit, lost | bit);
      }
      get("inventory").textContent =
        "Active offsets are " +
        list(before) +
        ". Lost offsets are " +
        list(failed) +
        ". Empty offsets are " +
        list(positions(calc.all ^ (active | lost))) +
        ".";
      get("intervals").textContent = gaps.length
        ? "Uncovered intervals in km are " +
          gaps.join(" and ") +
          ". A square bracket includes that endpoint. A parenthesis leaves it out."
        : "No gaps. The ranges in km are " +
          bands
            .map((b) => "[" + kmText(b.left) + ", " + kmText(b.right) + "]")
            .join(" and ") +
          ".";
      get("undo").disabled = !history.length;
      get("feedback").textContent =
        stationLabel(active) +
        ". " +
        state.upper +
        "% simulated miss bound. " +
        metres(state.missing) +
        " uncovered. " +
        result.textContent +
        ". " +
        advice.textContent +
        " Field decision remains abstain.";
    }
    function change(next, blocked) {
      history.push([active, lost]);
      active = next;
      lost = blocked;
      refresh();
    }
    function reset() {
      if (!Object.hasOwn(data.presets, choose.value))
        throw Error("Unknown layout");
      active = mask(data.presets[choose.value]);
      lost = 0;
      history.length = 0;
      refresh();
    }
    choose.addEventListener("change", reset);
    get("reset").addEventListener("click", reset);
    get("undo").addEventListener("click", () => {
      if (!history.length) return;
      [active, lost] = history.pop();
      refresh();
      if (!history.length) get("reset").focus({ preventScroll: true });
    });
    choose.value = "six";
    if (
      assess(mask(data.presets.six)).upper !== 4 ||
      repair(mask(data.presets.six) ^ mask([68]), mask([68])) !== mask([67]) ||
      assess(mask(data.presets.five)).upper !== 100
    )
      throw Error("Invalid starting layout");
    reset();
    get("tool").hidden = false;
  }
  function fail() {
    get("tool").hidden = true;
    get("failure").hidden = false;
  }
  window.addEventListener("error", fail);
  try {
    run();
  } catch (error) {
    fail();
    throw error;
  }
})();
