"use strict";
(() => {
  const api = Relief;
  if (typeof document === "undefined") {
    self.onmessage = ({ data: p }) => {
      try {
        self.postMessage({ doc: api.solve(p) });
      } catch (e) {
        self.postMessage({ error: e.message });
      }
    };
    return;
  }
  const workerCode = document.currentScript.textContent;
  const el = (id) => document.getElementById(id);
  const put = (id, v) => {
    el(id).textContent = v;
  };
  function append(parent, name, text, css) {
    const x = document.createElement(name);
    if (text !== undefined) x.textContent = text;
    if (css) x.className = css;
    parent.append(x);
    return x;
  }
  const fmt = (seconds) =>
    Math.floor(seconds / 60) + " min " + (seconds % 60) + " s";
  const pct = (v) => String(v / 10000) + "%";
  const names = (arr) => (arr.length ? arr.join(", ") : "None");
  const checked = () =>
    [...el("checks").querySelectorAll("input:checked")].map((b) => b.value);
  function mask(keep) {
    return p.sites.reduce(
      (m, x, i) => (keep.includes(x.name) ? m | (1 << i) : m),
      0,
    );
  }
  function choose(m) {
    return p.sites.filter((s, i) => m & (1 << i)).map((s) => s.name);
  }
  function pressed(id, v) {
    el(id).setAttribute("aria-pressed", String(v));
  }
  let text = EXAMPLES.notice,
    run,
    doc,
    p,
    C,
    report = false,
    flex = false,
    seq = 0,
    reader = 0;
  function download(name, chunks, mime) {
    const url = URL.createObjectURL(new Blob(chunks, { type: mime }));
    const a = append(document.body, "a");
    a.download = name;
    a.href = url;
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  function table(out, labels, rows, marker = -1) {
    out.replaceChildren();
    const t = append(out, "table"),
      tr = append(append(t, "thead"), "tr");
    for (const s of labels) append(tr, "th", s).scope = "col";
    const body = append(t, "tbody");
    rows.forEach((row, j) => {
      const line = append(
        body,
        "tr",
        undefined,
        j === marker ? "highlight" : "",
      );
      for (const cell of row) append(line, "td", cell);
    });
  }
  function settings() {
    return {
      loss: el("loss").value,
      spares: el("spares").value,
      warning: el("warning").value,
    };
  }
  function warn(message) {
    put("pending", message);
    el("kit").disabled = !!message;
    el("valid").hidden = !!message;
    el("plans").hidden = !!message;
    el("verify").hidden = !!message;
  }
  function update(clear = false) {
    const id = ++seq;
    put(
      "compact",
      [
        el("roster").selectedOptions[0].textContent,
        el("warning").value + " s",
        el("loss").selectedOptions[0].textContent,
        "up to " + el("spares").value + " in reserve",
      ].join(" · "),
    );
    if (run) {
      run.terminate();
      run = null;
    }
    const recorded = clear ? [] : checked();
    if (clear) report = false;
    warn("Computing the smallest assignments…");
    let problem;
    try {
      problem = api.parse(text, settings());
    } catch (e) {
      put("lead", "Check the warning value.");
      warn(e.message);
      return;
    }
    const w = problem.warning;
    el("range").max = Math.max(60, w, ...problem.sites.map((x) => x.delay));
    el("range").value = w;
    el("less").disabled = !w;
    el("more").disabled = w === 86400;
    put("lead", fmt(w) + " before recording");
    const previous = el("outage").selectedOptions[0]?.textContent;
    function finish(msg) {
      if (id !== seq) return;
      if (run) run.terminate();
      run = null;
      if (msg.error) {
        warn(msg.error);
        return;
      }
      p = problem;
      doc = msg.doc;
      C = api.prepare(p);
      flex = false;
      el("checks").replaceChildren();
      for (const s of p.sites) {
        const label = append(el("checks"), "label", undefined, "check");
        const box = append(label, "input");
        box.type = "checkbox";
        box.value = s.name;
        box.disabled = s.state === "lost";
        if (box.disabled) label.classList.add("disabled");
        box.checked = !box.disabled && recorded.includes(s.name);
        append(label, "span", s.name + (box.disabled ? " (lost)" : ""));
      }
      warn("");
      render(clear ? null : previous);
    }
    function fallback() {
      if (id !== seq) return;
      if (run) run.terminate();
      run = null;
      setTimeout(() => {
        if (id !== seq) return;
        try {
          finish({ doc: api.solve(problem) });
        } catch (e) {
          finish({ error: e.message });
        }
      }, 0);
    }
    let url;
    try {
      url = URL.createObjectURL(
        new Blob([workerCode], { type: "text/javascript" }),
      );
      run = new Worker(url);
      run.onerror = (e) => {
        e.preventDefault();
        fallback();
      };
      run.onmessage = (e) => finish(e.data);
      run.postMessage(problem);
    } catch {
      fallback();
    } finally {
      if (url) URL.revokeObjectURL(url);
    }
  }
  function current() {
    return flex ? doc.flexible : doc.best;
  }
  function render(previous) {
    const out = el("result"),
      choices = el("outage");
    out.replaceChildren();
    choices.replaceChildren();
    const ok = doc.status === "planned";
    el("plans").hidden = !ok;
    out.classList.toggle("blocked", !ok);
    const different = ok && doc.flexible.notice < doc.best.notice;
    el("switch").hidden = !different;
    pressed("preferred", !flex);
    pressed("flex", flex);
    if (!ok) {
      const r = doc.reason;
      const explanation = {
        initial:
          "Even all permitted starting sites leave a gap before any outage.",
        geometry: "Even every remaining position together leaves a gap.",
        notice:
          "The required replacements cannot be ready by the first exposure.",
        count:
          "More reserve instruments are needed than the current allowance.",
      }[r.kind];
      append(out, "h2", "No qualifying layout");
      append(out, "p", explanation);
      put(
        "subplan",
        r.out
          ? "Blocking removal · " + names(r.out)
          : "Initial coverage is incomplete.",
      );
    } else {
      const selected = current();
      const stats = append(out, "div", undefined, "stat");
      for (const [v, name] of [
        [selected.total, "telescopes"],
        [selected.active, "active"],
        [selected.reserves, "in reserve"],
      ]) {
        const item = append(stats, "div");
        append(item, "strong", v);
        append(item, "span", name);
      }
      append(
        out,
        "p",
        "This split needs " +
          selected.notice +
          " s of warning. " +
          (different
            ? "The same total can work with " +
              doc.flexible.notice +
              " s if you assign sites differently before deployment."
            : "This is also the least warning for this total."),
      );
      const details = "Start at " + names(selected.initial.sites) + ".";
      put("subplan", details);
      put(
        "active",
        details +
          " At least " +
          selected.notice +
          " s of warning for this assignment. Survivors stay fixed.",
      );
      const actions = selected.action;
      let selectedEvent = actions.findIndex((a) => a.add.length);
      actions.forEach((v, i) => {
        const option = append(choices, "option", names(v.out));
        option.value = i;
        if (previous === option.textContent) selectedEvent = i;
      });
      if (actions.length) choices.selectedIndex = Math.max(0, selectedEvent);
      table(
        el("counts"),
        ["Reserves", "Min. active", "Total", "Layouts"],
        doc.frontier.map((f, i) =>
          f ? [i, f.active, i + f.active, f.count] : [i, "Blocked", "—", 0],
        ),
        selected.reserves,
      );
    }
    el("sample").hidden = !["notice", "grid"].includes(el("roster").value);
    paint();
  }
  function audit() {
    return report ? { ...doc, received: C.returned(checked()) } : doc;
  }
  function showRecord(flag) {
    report = flag;
    paint();
  }
  function paint() {
    const plan = current(),
      event = plan?.action[el("outage").selectedIndex],
      advice = el("instruction");
    pressed("plan", !report);
    pressed("record", report);
    el("whatif").hidden = report;
    el("returned").hidden = !report;
    el("losslabel").hidden = !event;
    el("toggle").hidden = !event?.add.length;
    advice.replaceChildren();
    if (plan) {
      if (plan.action.length) {
        table(
          el("assignments"),
          ["Unavailable", "Activate", "Ready in", "Upper bound"],
          plan.action.map((e) => [
            names(e.out),
            e.add.length ? names(e.add) : "No action",
            e.add.length
              ? Math.max(
                  ...p.sites
                    .filter((s) => e.add.includes(s.name))
                    .map((s) => s.delay),
                ) + " s"
              : "—",
            pct(e.upper_ppm),
          ]),
          report ? -1 : el("outage").selectedIndex,
        );
      } else put("assignments", "No additional outages were modeled.");
    }
    let present = 0,
      added = 0,
      title;
    if (report) {
      present = mask(checked());
      title = "Usable set only";
    } else if (plan) {
      present = mask(plan.initial.sites);
      title = "Initial coverage";
      if (event) {
        present &= ~mask(event.out);
        title = "After removal";
        if (event.add.length) {
          append(advice, "strong", "Activate " + names(event.add));
          const lead = Math.max(
            ...p.sites
              .filter((s) => event.add.includes(s.name))
              .map((s) => s.delay),
          );
          append(advice, "span", "Allow " + lead + " s for this removal.");
          if (el("after").checked) {
            added = mask(event.add);
            title = "After replacement";
          }
        } else append(advice, "strong", "Survivors suffice");
      } else append(advice, "span", "No additional loss selected.");
    } else {
      const why = doc.reason;
      if (why.kind === "initial") {
        present = C.free;
        title = "All starting sites";
      } else {
        present = C.free & ~mask(why.out);
        added = mask(why.timely.sites) & ~present;
        title = "All timely positions";
        if (why.kind === "count") {
          added = 0;
          title = "Survivors only";
          append(
            advice,
            "span",
            "Coverage below uses all permitted initial sites and no replacements. No allowed reserve set suffices.",
          );
        } else
          append(
            advice,
            "span",
            "Even without the reserve count limit, these timely positions leave a gap.",
          );
      }
    }
    const check = C.audit(present | added);
    put("coverage", title);
    put("score", pct(check.upper_ppm) + " miss upper bound");
    el("score").classList.toggle("fail", check.gaps.length > 0);
    el("gap").classList.toggle("fail", check.gaps.length > 0);
    if (check.gaps.length) {
      const summary = check.gaps.map((g) =>
        g.a === g.b
          ? g.band + " · missing point at " + api.km(g.a) + " km"
          : g.band +
            " · " +
            api.km(g.a) +
            " to " +
            api.km(g.b) +
            " km (" +
            api.km(g.b - g.a) +
            " km wide)",
      );
      put("gap", summary.join(" · ") + ". A gap prevents a guarantee.");
    } else
      put(
        "gap",
        "All bands meet the conditional 5% limit under these inputs. No field exclusion.",
      );
    chart(present, added, check.gaps);
    put("command", FleetKit.command(audit()));
  }
  function chart(active, spare, gaps) {
    const place = el("strips");
    place.replaceChildren();
    for (const b of p.bands) {
      const row = append(place, "div", undefined, "band");
      append(row, "h3", b.name);
      const scale = append(row, "div", undefined, "scale");
      append(scale, "span", api.km(b.a) + " km");
      append(scale, "span", b.a === b.b ? "One point" : api.km(b.b) + " km");
      const track = append(row, "div", undefined, "track");
      const spans = p.responses
        .filter((v) => (active | spare) & (1 << v.k))
        .filter(
          (v) =>
            v.band === b.name &&
            v.a <= b.b &&
            v.b >= b.a &&
            b.q * 1000000 + (1000000 - b.q) * v.q <= 50000000000,
        )
        .map((v) => ({ a: Math.max(b.a, v.a), b: Math.min(b.b, v.b), k: v.k }))
        .sort((a, b) => a.a - b.a || a.b - b.b);
      const ends = [];
      const hiddenNames = [];
      function slot(node, left, right) {
        const full = b.b === b.a;
        const start = full ? 0 : ((left - b.a) * 100) / (b.b - b.a);
        const width = full ? 100 : ((right - left) * 100) / (b.b - b.a);
        node.style.left = "min(" + start + "%,calc(100% - 2px))";
        node.style.width = width + "%";
        if (width < 1) node.classList.add("dot");
        return width;
      }
      for (const g of gaps.filter((v) => v.band === b.name)) {
        const hole = append(track, "div", undefined, "hole");
        slot(hole, g.a, g.b);
      }
      for (const s of spans) {
        let lane = ends.findIndex((v) => v <= s.a);
        if (lane === -1) lane = ends.length;
        ends[lane] = s.b;
        const name = p.sites[s.k].name;
        const piece = append(
          track,
          "div",
          name,
          "arc" + (spare & (1 << s.k) ? " spare" : ""),
        );
        const size = slot(piece, s.a, s.b);
        piece.style.top = lane * 28 + 4 + "px";
        piece.title = name + " · " + api.km(s.a) + " to " + api.km(s.b) + " km";
        piece.setAttribute("aria-label", piece.title);
        // Provide full codes under the lane when a strip is too narrow.
        if (size < 3 || piece.scrollWidth > piece.clientWidth) {
          piece.textContent = "";
          hiddenNames.push(name);
        }
      }
      track.style.height = Math.max(1, ends.length) * 28 + 4 + "px";
      if (hiddenNames.length)
        append(
          row,
          "p",
          "Short segments · " + names([...new Set(hiddenNames)]),
          "narrow-names",
        );
    }
  }
  function showSettings(flag) {
    el("conditions").setAttribute("aria-expanded", String(flag));
    el("conditions").querySelector("b").textContent = flag ? "Hide" : "Change";
    if (!flag) el("conditions").focus();
    el("conditions").scrollIntoView({ block: "nearest" });
  }
  el("conditions").onclick = () =>
    showSettings(el("conditions").getAttribute("aria-expanded") !== "true");
  el("done").onclick = () => showSettings(false);
  el("loss").onchange = el("spares").onchange = () => update();
  el("warning").oninput = () => update();
  el("range").oninput = () => {
    el("warning").value = el("range").value;
    update();
  };
  el("less").onclick = () => {
    el("warning").stepDown();
    update();
  };
  el("more").onclick = () => {
    el("warning").stepUp();
    update();
  };
  el("zero").onclick = () => {
    el("warning").value = 0;
    update();
  };
  function demo(key) {
    text = EXAMPLES[key];
    el("roster").value = key;
    el("warning").value = key === "grid" ? 0 : key === "precision" ? 45 : 450;
    el("loss").value = "one";
    el("spares").value = "2";
    el("after").checked = true;
    update(true);
  }
  el("roster").onchange = () => demo(el("roster").value);
  el("clear").onclick = () => demo("notice");
  el("plan").onclick = () => showRecord(false);
  el("record").onclick = () => showRecord(true);
  el("preferred").onclick = () => {
    flex = false;
    render();
  };
  el("flex").onclick = () => {
    flex = true;
    render();
  };
  el("checks").onchange = el("outage").onchange = el("after").onchange = paint;
  function load(names) {
    for (const box of el("checks").querySelectorAll("input"))
      box.checked = !box.disabled && names.includes(box.value);
    paint();
  }
  el("sample").onclick = () => load(EXAMPLES.active);
  el("none").onclick = () => load([]);
  el("print").onclick = () => window.print();
  el("copy").onclick = () => download("roster.csv", [text], "text/csv");
  el("kit").onclick = () =>
    download(
      "reserve-kit.zip",
      FleetKit.archive(
        audit(),
        Uint8Array.from(atob(READER), (b) => b.charCodeAt(0)),
        Uint8Array.from(atob(PERMISSION), (b) => b.charCodeAt(0)),
      ),
      "application/zip",
    );
  el("edit").onclick = () => {
    reader++;
    el("source").value = text;
    el("file").value = "";
    put("error", "");
    put(
      "about",
      "Use the current time and outage settings. Loading clears the selection of usable sites.",
    );
    el("entry").showModal();
  };
  el("close").onclick = () => el("entry").close();
  el("file").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const id = ++reader;
    try {
      if (file.size > 50000) throw Error("Choose a roster under 50 kB.");
      const raw = await file.text();
      if (id !== reader) return;
      el("source").value = raw;
      put("error", "");
    } catch (e) {
      put("error", e.message);
    } finally {
      el("file").value = "";
    }
  };
  el("draft").onsubmit = (e) => {
    e.preventDefault();
    try {
      const candidate = api.parse(el("source").value, settings());
      text = api.csv(candidate);
      el("roster").value = "local";
      el("after").checked = true;
      el("entry").close();
      update(true);
    } catch (e) {
      put("error", e.message);
    }
  };
  let frame;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      if (doc && !el("valid").hidden) paint();
    });
  });
  demo("notice");
})();
