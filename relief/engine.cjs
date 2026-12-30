"use strict";
// Exact planning on the declared one-dimensional uncertainty sets. No field verdict.
const Relief = (() => {
  const P = 1000000,
    TARGET = 50000,
    TOP = P * P;
  const header = "site,band,left_km,right_km,miss_ppm,ready_s,group,state";
  const need = (ok, text) => {
    if (!ok) throw Error(text);
  };
  const bits = (n) => {
    let total = 0;
    for (; n; n &= n - 1) total++;
    return total;
  };
  const entry = (x, limit, where) => {
    need(
      /^(0|[1-9][0-9]*)$/.test(String(x)) &&
        ["number", "string"].includes(typeof x) &&
        +x <= limit,
      where + " must be a whole number from 0 to " + limit + ".",
    );
    return +x;
  };
  const valid = (t) => /^[A-Za-z0-9][A-Za-z0-9_ .+-]{0,31}$/.test(t);
  function mm(s, label) {
    need(
      /^-?(0|[1-9][0-9]{0,5})(\.[0-9]{1,6})?$/.test(s),
      label + " needs signed km with at most six decimal places.",
    );
    const [a, b = ""] = s.replace("-", "").split(".");
    return (
      (s.startsWith("-") ? -1 : 1) *
        (Number(a) * P + Number(b.padEnd(6, "0"))) || 0
    );
  }
  function km(v) {
    const s = String(Math.abs(v)).padStart(7, "0");
    const d = s.slice(-6).replace(/0+$/, "");
    return (v < 0 ? "-" : "") + s.slice(0, -6) + (d ? "." + d : "");
  }
  function parse(text, config = {}) {
    need(
      typeof text === "string" && text.length <= 50000,
      "Use a plain text roster of at most 50,000 characters.",
    );
    const rows = text
      .replace(/^\uFEFF/, "")
      .split(/\r\n?|\n/)
      .filter((x) => x.trim())
      .map((x) => x.split(x.includes("\t") ? "\t" : ",").map((v) => v.trim()));
    need(
      rows.length >= 2 &&
        rows.length <= 193 &&
        rows[0].length === 8 &&
        rows.shift().join(",") === header,
      "Start with " + header + " and use 1–192 rows.",
    );
    const bands = [],
      sites = [],
      responses = [];
    for (const [i, r] of rows.entries()) {
      const at = "Row " + (i + 2);
      need(r.length === 8, at + " needs eight cells.");
      const [site, band, x, y, m, time, group, state] = r;
      const a = mm(x, at),
        b = mm(y, at),
        q = entry(m, P, at + " miss rate");
      need(
        a <= b && valid(band),
        at + " needs a named band and ordered interval.",
      );
      if (site === "*") {
        need(
          state === "target" &&
            time === "" &&
            group === "" &&
            !bands.some((z) => z.name === band),
          at + " needs a unique target and empty ready_s and group.",
        );
        bands.push({ name: band, a, b, q });
        continue;
      }
      need(
        valid(site) && (!group || valid(group)),
        at +
          " needs a site code and optional group using letters, digits, space, +, - or _.",
      );
      need(
        ["free", "fixed", "spare", "lost"].includes(state),
        at + " state must be free, fixed, spare or lost.",
      );
      const delay = entry(time, 86400, at + " preparation seconds");
      let k = sites.findIndex((v) => v.name === site);
      if (k === -1) {
        k = sites.length;
        sites.push({ name: site, delay, group, state });
      }
      const old = sites[k];
      need(
        delay === old.delay && group === old.group && state === old.state,
        at + " conflicts with another row for this site.",
      );
      responses.push({ k, band, a, b, q });
    }
    for (const [items, limit, key] of [
      [bands, 32, "bands"],
      [sites, 20, "sites"],
    ]) {
      need(
        items.length && items.length <= limit,
        "Use 1–" + limit + " " + key + ".",
      );
      need(
        new Set(items.map((t) => t.name.toLowerCase())).size === items.length,
        "Use consistent capitalization for " + key + ".",
      );
    }
    const groups = [...new Set(sites.map((s) => s.group).filter(Boolean))];
    need(
      new Set(groups.map((v) => v.toLowerCase())).size === groups.length,
      "Use consistent group capitalization.",
    );
    need(
      responses.every((r) => bands.some((b) => b.name === r.band)),
      "Declare every referenced band with a target row.",
    );
    const loss = config.loss ?? "one";
    need(
      ["none", "one", "group"].includes(loss),
      "Loss must be none, one or group.",
    );
    const spares = entry(config.spares ?? 2, 3, "Reserve count"),
      warning = entry(config.warning ?? 0, 86400, "Notice in seconds");
    return { bands, sites, responses, loss, spares, warning };
  }
  function csv(p) {
    return (
      [
        header,
        ...p.bands.map((t) =>
          ["*", t.name, km(t.a), km(t.b), t.q, "", "", "target"].join(","),
        ),
        ...p.responses.map((r) => {
          const s = p.sites[r.k];
          return [
            s.name,
            r.band,
            km(r.a),
            km(r.b),
            r.q,
            s.delay,
            s.group,
            s.state,
          ].join(",");
        }),
      ].join("\n") + "\n"
    );
  }
  const ids = (p, m) =>
    p.sites.flatMap((v, i) => (m & (1 << i) ? [v.name] : []));
  const select = (p, f) =>
    p.sites.reduce((m, s, i) => (f(s) ? m | (1 << i) : m), 0);
  function scenarios(p) {
    const list = [];
    if (p.loss !== "none")
      for (const [i, s] of p.sites.entries())
        if (s.state !== "lost") list.push(1 << i);
    if (p.loss === "group")
      for (const name of new Set(p.sites.map((s) => s.group).filter(Boolean))) {
        const mask = select(p, (s) => s.group === name && s.state !== "lost");
        if (bits(mask) > 1) list.push(mask);
      }
    return list;
  }
  function atoms(p) {
    const cells = [];
    for (const t of p.bands) {
      const rows = p.responses.filter(
        (r) => r.band === t.name && t.a <= r.b && r.a <= t.b,
      );
      const ends = [
        ...new Set([
          t.a,
          t.b,
          ...rows.flatMap((r) => [Math.max(t.a, r.a), Math.min(t.b, r.b)]),
        ]),
      ].sort((u, v) => u - v);
      if (ends.length === 1) ends.push(ends[0]);
      for (let j = 1; j < ends.length; j++) {
        const a = ends[j - 1],
          b = ends[j];
        const risks = p.sites.map(() => TOP);
        for (const r of rows)
          if (r.a <= a && b <= r.b)
            risks[r.k] = Math.min(risks[r.k], t.q * P + (P - t.q) * r.q);
        cells.push({
          band: t.name,
          a,
          b,
          risks,
          hit: risks.reduce(
            (m, x, k) => (x <= TARGET * P ? m | (1 << k) : m),
            0,
          ),
        });
      }
    }
    return cells;
  }
  function prepare(p) {
    const list = atoms(p),
      events = scenarios(p);
    const free = select(p, (s) => s.state === "fixed" || s.state === "free");
    const fixed = select(p, (s) => s.state === "fixed");
    const pool = (w) =>
      select(p, (s) => ["free", "spare"].includes(s.state) && s.delay <= w);
    const order = [...new Set(list.map((c) => c.hit))].sort(
      (a, b) => bits(a) - bits(b) || a - b,
    );
    const clauses = [];
    for (const mask of order)
      if (!clauses.some((u) => (mask & u) === u)) clauses.push(mask);
    const covers = (m) => clauses.every((c) => m & c);
    function audit(mask) {
      const gaps = [];
      let worst = 0;
      for (const x of list) {
        let least = TOP;
        for (let m = mask; m; m &= m - 1)
          least = Math.min(least, x.risks[31 - Math.clz32(m & -m)]);
        worst = Math.max(worst, least);
        if (least > TARGET * P) {
          const prev = gaps.at(-1);
          const target = p.bands.find((v) => v.name === x.band);
          const joinCovered = p.responses.some(
            (v) =>
              v.band === x.band &&
              v.a <= x.a &&
              v.b >= x.a &&
              mask & (1 << v.k) &&
              target.q * P + (P - target.q) * v.q <= TARGET * P,
          );
          if (prev && prev.band === x.band && prev.b === x.a && !joinCovered)
            prev.b = x.b;
          else gaps.push({ band: x.band, a: x.a, b: x.b });
        }
      }
      return { sites: ids(p, mask), upper_ppm: Math.ceil(worst / P), gaps };
    }
    function returned(names) {
      need(
        Array.isArray(names) && new Set(names).size === names.length,
        "Use distinct site codes.",
      );
      const mask = select(
        p,
        (s) => s.state !== "lost" && names.includes(s.name),
      );
      need(
        bits(mask) === names.length,
        "Unknown or barred site in the usable list.",
      );
      return audit(mask);
    }
    function firstSet(active, allow, max) {
      if (covers(active)) return 0;
      const menu = allow & ~active;
      // Increasing submask order for deterministic ties. Few reserves by design.
      function find(limit, avail, used) {
        if (!limit) return covers(active | used) ? used : null;
        let best = null;
        for (let r = avail; r; r &= r - 1) {
          const bit = r & -r;
          if (best !== null && bit > best) break;
          const value = find(limit - 1, r ^ bit, used | bit);
          if (value !== null && (best === null || value < best)) best = value;
        }
        return best;
      }
      for (let count = 1; count <= max; count++) {
        const add = find(count, menu, 0);
        if (add !== null) return add;
      }
      return null;
    }
    function play(active, r, w) {
      need(covers(active), "Initial coverage is incomplete.");
      const action = events.map((out) => {
        const base = active & ~out;
        const activate = firstSet(base, pool(w) & ~out, r);
        need(activate !== null, "A contingency is not covered.");
        const after = audit(base | activate);
        need(!after.gaps.length, "A recovered position is missing.");
        return {
          out: ids(p, out),
          add: ids(p, activate),
          upper_ppm: after.upper_ppm,
        };
      });
      return { initial: audit(active), action };
    }
    function explain() {
      const initial = audit(free);
      if (initial.gaps.length) return { kind: "initial", all: initial };
      const mobile = pool(p.warning);
      for (const out of events) {
        const survivors = free & ~out;
        if (firstSet(survivors, mobile & ~out, p.spares) !== null) continue;
        const all = audit((free | pool(86400)) & ~out);
        const timely = audit((free | mobile) & ~out);
        return {
          kind: all.gaps.length
            ? "geometry"
            : timely.gaps.length
              ? "notice"
              : "count",
          out: ids(p, out),
          all,
          timely,
        };
      }
      throw Error("Missing obstruction.");
    }
    return {
      list,
      clauses,
      events,
      free,
      fixed,
      pool,
      audit,
      returned,
      play,
      explain,
      covers,
      firstSet,
    };
  }
  // Bit m of a large integer denotes subset m of the site menu. Each column
  // below contains exactly the subset indices that include a given site.
  function algebra(n) {
    const size = 1 << n,
      all = (1n << BigInt(size)) - 1n;
    const step = Array.from({ length: n }, (_, i) => 1n << BigInt(i));
    const columns = step.map((s) => {
      let x = ((1n << s) - 1n) << s;
      for (let z = s * 2n; z < BigInt(size); z *= 2n) x |= x << z;
      return x;
    });
    function each(m, f) {
      for (; m; m &= m - 1) f(31 - Math.clz32(m & -m));
    }
    function needAny(mask) {
      let x = 0n;
      each(mask, (i) => {
        x |= columns[i];
      });
      return x;
    }
    function project(value, mask) {
      let x = value;
      each(mask, (i) => {
        const lower = x & (all ^ columns[i]);
        x = lower | (lower << step[i]);
      });
      return x;
    }
    function plusOne(value, allowed) {
      let x = value;
      each(allowed, (i) => {
        x |= (value & columns[i]) >> step[i];
      });
      return x;
    }
    const sizes = [1n];
    for (const z of step)
      for (let k = sizes.length; k > 0; k--)
        sizes[k] = (sizes[k] ?? 0n) | (sizes[k - 1] << z);
    function first(x) {
      need(x !== 0n, "No witness.");
      return (x & -x).toString(2).length - 1;
    }
    const count = (x) => x.toString(2).replace(/0/g, "").length;
    return {
      all,
      columns,
      each,
      needAny,
      project,
      plusOne,
      sizes,
      first,
      count,
    };
  }
  function solve(p, usable = null) {
    const C = prepare(p),
      n = p.sites.length;
    const received = usable === null ? null : C.returned(usable);
    const core = {
      format: "ss-relief-2",
      roster: csv(p),
      warning: p.warning,
      loss: p.loss,
      spares: p.spares,
      field: "ABSTAIN",
      exclusions: [],
      received,
    };
    if (!C.covers(C.free))
      return { ...core, status: "blocked", reason: C.explain() };
    const A = algebra(n);
    let full = A.all;
    for (const mask of C.clauses) full &= A.needAny(mask);
    let initial = full & (A.all ^ A.needAny(((1 << n) - 1) ^ C.free));
    A.each(C.fixed, (i) => {
      initial &= A.columns[i];
    });
    // Adding the same upper set of eligible sites commutes with projecting
    // a lost group away only if those removed sites are also barred as spares.
    function at(w, r) {
      const eligible = C.pool(w);
      const results = Array(r + 1).fill(initial);
      for (const out of C.events) {
        let after = A.project(full, out);
        for (let k = 0; k <= r; k++) {
          results[k] &= after;
          if (k < r) after = A.plusOne(after, eligible & ~out);
        }
      }
      return results;
    }
    const panels = at(p.warning, p.spares);
    if (!panels.at(-1))
      return { ...core, status: "blocked", reason: C.explain() };
    let best = null;
    const frontier = panels.map((v, r) => {
      if (!v) return null;
      const active = A.sizes.findIndex((y) => (v & y) !== 0n);
      const opts = v & A.sizes[active];
      if (!best || active + r < best.total)
        best = { total: active + r, active, reserves: r };
      return {
        active,
        count: A.count(opts),
        ...C.play(A.first(opts), r, p.warning),
      };
    });
    const choices = [
      ...new Set([
        0,
        ...p.sites.filter((s) => s.delay <= p.warning).map((s) => s.delay),
      ]),
    ].sort((a, b) => a - b);
    function earliest(reserves) {
      const active = best.total - reserves;
      function possible(w) {
        return at(w, reserves)[reserves] & A.sizes[active];
      }
      let lo = -1,
        hi = choices.length - 1;
      while (hi - lo > 1) {
        const mid = (hi + lo) >> 1;
        if (possible(choices[mid])) hi = mid;
        else lo = mid;
      }
      const notice = choices[hi],
        mask = A.first(possible(notice));
      return {
        total: best.total,
        active,
        reserves,
        notice,
        ...C.play(mask, reserves, notice),
      };
    }
    const chosen = earliest(best.reserves);
    let flexible = chosen;
    // Repartitioning the same fleet can change the warning needed.
    for (let k = best.reserves + 1; k < frontier.length; k++) {
      if (frontier[k] && frontier[k].active + k === best.total) {
        const option = earliest(k);
        if (option.notice < flexible.notice) flexible = option;
      }
    }
    return { ...core, status: "planned", frontier, best: chosen, flexible };
  }
  return { parse, csv, prepare, solve, header, km, mm };
})();
if (typeof module !== "undefined" && module.exports) module.exports = Relief;
