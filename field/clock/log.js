// Independent, read-only implementation of the four published timing windows.
"use strict";
const FrameClock = (() => {
  const header =
    "ID,frame,mid_utc,exp_min_us,exp_max_us,shared_us,jitter_us,quality";
  // Seconds from 21 December 00:00:00 UTC. Use the actual day in
  // each timestamp so a log for another star cannot pass on time of day.
  const limits = {
    de: [2160, 241],
    us: [2490, 315],
    north: [198765, 330],
    east: [834885, 330],
  };
  const flags = [
    "ok",
    "clock",
    "gap",
    "cloud",
    "saturated",
    "missing",
    "dropped",
    "unknown",
  ];
  const utf = new TextEncoder();
  const min = (a, b) => (a < b ? a : b);
  const max = (a, b) => (a > b ? a : b);
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  const ensure = (value) => {
    if (!value) throw new Error("Invalid timing log");
  };
  const hex = (bytes) =>
    Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  function joined(a, b) {
    const body = new Uint8Array(a.length + b.length);
    body.set(a);
    body.set(b, a.length);
    return body;
  }
  async function commit(raw, meta) {
    const bytes = Uint8Array.from(meta.seed.match(/../g), (s) =>
      parseInt(s, 16),
    );
    const combined = joined(joined(utf.encode(meta.prefix + "\0"), bytes), raw);
    return hex(
      new Uint8Array(
        await globalThis.crypto.subtle.digest("SHA-256", combined),
      ),
    );
  }
  function days(y, m, d) {
    const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
    const lengths = [
      31,
      leap ? 29 : 28,
      31,
      30,
      31,
      30,
      31,
      31,
      30,
      31,
      30,
      31,
    ];
    ensure(y > 0 && m >= 1 && m <= 12 && d >= 1 && d <= lengths[m - 1]);
    let t = y - 1;
    return (
      365 * t +
      Math.floor(t / 4) -
      Math.floor(t / 100) +
      Math.floor(t / 400) +
      lengths.slice(0, m - 1).reduce((a, b) => a + b, 0) +
      d -
      1
    );
  }
  const origin = days(2026, 12, 21);
  function utc(s, start) {
    const parts =
      /^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.(\d{1,6}))?Z$/.exec(s);
    ensure(parts && s === parts[0]);
    const [y, m, d, h, n, a] = parts.slice(1, 7).map(Number);
    ensure(h < 24 && n < 60 && a < 60);
    return (
      BigInt((days(y, m, d) - origin) * 86400 + h * 3600 + n * 60 + a - start) *
        1000000n +
      BigInt((parts[7] || "").padEnd(6, "0"))
    );
  }
  // Every valid field contains only a restricted alphabet. Quoting a whole
  // field is fine, but a comma, quote or linebreak inside a value is invalid.
  function fields(line) {
    ensure(line.length <= 1024 && !line.includes("\r"));
    const parts = line
      .split(",")
      .map((v) =>
        v.length >= 2 && v.startsWith('"') && v.endsWith('"')
          ? v.slice(1, -1)
          : v,
      );
    ensure(parts.length === 8);
    return parts;
  }
  function visit(row, start, bad) {
    const a = row.slice(1, -1),
      nums = [];
    for (let j = 0; j < a.length; j++) {
      const s = a[j];
      if (s === "" && bad) nums.push(null);
      else if (j === 1) nums.push(utc(s, start));
      else {
        ensure(/^[0-9]{1,18}$/.test(s));
        nums.push(BigInt(s));
      }
    }
    if (nums.includes(null)) return null;
    const [i, t, l, u, b, j] = nums;
    return { i, t, l, u, b, j };
  }
  function state() {
    return {
      n: 0,
      good: 0,
      faults: new Set(),
      error: 0n,
      high: 0n,
      first: null,
      last: null,
      inside: 0n,
      border: [],
    };
  }
  function add(st, f, duration, regional) {
    st.n++;
    if (f.l < 20000n || f.u < f.l || f.u > 25000n) st.faults.add("exposure");
    st.error = max(st.error, f.b + f.j);
    if (st.error > 5000n) st.faults.add("clock");
    if (st.last) {
      const a = st.last,
        delta = f.t - a.t,
        r = a.j + f.j;
      if (f.i !== a.i + 1n) st.faults.add("counter");
      if (f.b !== a.b) st.faults.add("shared_offset");
      if (delta <= r || delta + r > 25000n) st.faults.add("cadence");
      if (2n * (delta - r) < a.u + f.u) st.faults.add("overlap");
      if (10n * min(a.l, f.l) < 9n * (delta + r)) st.faults.add("duty");
      st.high = max(st.high, delta + r);
    } else st.first = f;
    st.last = f;
    if (!regional || st.faults.size) return;
    const radius = f.l + 2n * (f.j + f.b);
    const low = 2n * f.t - radius,
      high = 2n * f.t + radius;
    if (low > 0n && high < duration) st.inside += 2n * f.l;
    else if (low <= duration && high >= 0n) st.border.push(f);
  }
  function illuminated(st, bound, p) {
    // Time and offset use half-microseconds here.
    let frontier = -bound;
    const ranges = st.border
      .map((f) => {
        const r = f.l - 2n * f.j,
          q = p - 2n * f.t;
        return [q - r, q + r];
      })
      .filter(([a, b]) => a <= b)
      .sort((x, y) => cmp(x[0], y[0]));
    for (const [a, b] of ranges) {
      if (a > frontier) return false;
      if (b >= bound) return true;
      frontier = max(frontier, b);
    }
    return false;
  }
  function finish(st, regional, seconds, later) {
    const faults = st.faults,
      duration = BigInt(seconds) * 2000000n;
    // The 23 and 30 December protocols count unflagged rows here.
    // Every flagged row vetoes the run for all four windows.
    if ((later ? st.good : st.n) < seconds * 40) faults.add("short");
    if (!regional) {
      const a = st.first,
        b = st.last;
      if (!a || 2n * (a.t + a.b + a.j) > a.l) faults.add("start");
      if (!b || 2n * (b.t - b.b - b.j) + b.l < duration) faults.add("end");
      return null;
    }
    if ([...faults].some((v) => v !== "short")) return null;
    if (st.n === 0) {
      faults.add("start");
      faults.add("end");
      faults.add("integrated_duty");
      return null;
    }
    const bound = st.first.b * 2n;
    if (!illuminated(st, bound, 0n)) faults.add("start");
    if (!illuminated(st, bound, duration)) faults.add("end");
    // On each interval of fixed positive terms the sum of minima of
    // affine functions is concave. Only zero crossings and the two
    // extremes of the common offset can minimize it.
    const cuts = new Set([-bound, bound]);
    const trapezoids = st.border.map((f) => {
      const r = f.l - 2n * f.j;
      const a = -2n * f.t - r,
        b = duration - 2n * f.t + r;
      for (const t of [a, b]) if (t >= -bound && t <= bound) cuts.add(t);
      return [a, b, 2n * f.l];
    });
    let least = duration + 1n;
    for (const b of cuts) {
      let sum = st.inside;
      for (const [x, y, height] of trapezoids)
        sum += max(0n, min(height, min(b - x, y - b)));
      least = min(least, sum);
    }
    ensure(least <= duration);
    if (least * 10n < duration * 9n) faults.add("integrated_duty");
    return Number((least * 1000000n) / duration);
  }
  async function inspect(raw, mode, meta) {
    ensure(
      raw instanceof Uint8Array &&
        raw.length <= 134217728 &&
        Object.hasOwn(limits, mode),
    );
    const later = mode === "north" || mode === "east",
      regional = mode !== "de",
      [start, span] = limits[mode];
    const clips = new Map(),
      okIds = new Set(meta[mode].ids),
      quality = {};
    const body = new TextDecoder("utf-8", { fatal: true }).decode(raw);
    let offset = 0,
      n = 0;
    while (offset < body.length) {
      const newline = body.indexOf("\n", offset),
        end = newline < 0 ? body.length : newline;
      const next = fields(
        body.slice(offset, end - (body[end - 1] === "\r" ? 1 : 0)),
      );
      offset = end + 1;
      if (n++ === 0) {
        ensure(next.join(",") === header);
        continue;
      }
      const id = next[0],
        q = next.at(-1);
      ensure(okIds.has(id) && flags.includes(q));
      if (!clips.has(id)) clips.set(id, state());
      const st = clips.get(id);
      quality[q] = (quality[q] || 0) + 1;
      const flag = q !== "ok";
      if (flag) st.faults.add("flagged");
      const f = visit(next, start, flag);
      if (f) {
        if (!flag) st.good++;
        add(st, f, BigInt(span) * 2000000n, regional);
      }
    }
    ensure(n > 0);
    if (regional && !clips.size) clips.set("LOCAL", state());
    let high = 0n,
      error = 0n,
      passed = 0,
      duty = null;
    const counts = {};
    for (const st of clips.values()) {
      duty = finish(st, regional, span, later);
      if (!st.faults.size) passed++;
      for (const reason of st.faults)
        counts[reason] = (counts[reason] || 0) + 1;
      high = max(high, st.high);
      error = max(error, st.error);
    }
    const stamp = await commit(raw, meta[mode]);
    const common = { log_commitment: stamp, field: "ABSTAIN" };
    const report = later
      ? {
          ...common,
          event: meta[mode].event,
          quality,
          duration_seconds: span,
          faults: Object.keys(counts).sort(),
          duty_lower_ppm: duty,
          passes_timing_only: passed === 1,
          field_credit: false,
        }
      : regional
        ? {
            ...common,
            quality,
            usable_timing_only: passed === 1,
            duty_lower_ppm: duty,
            duration_seconds: 315,
            faults: Object.keys(counts).sort(),
            scope: "US timing supplement, no station ID or location",
            coverage_credit: false,
          }
        : {
            ...common,
            field_credit: false,
            logged: clips.size,
            timing_pass: passed,
            timing_failures: counts,
            scope: "timing only",
          };
    return {
      report,
      stats: {
        records: n - 1,
        timed: [...clips.values()].reduce((sum, st) => sum + st.n, 0),
        high: String(high),
        error: String(error),
        passed,
        total: clips.size,
        counts,
        duty,
      },
    };
  }
  function example(mode, example) {
    ensure(
      Object.hasOwn(limits, mode) &&
        ["quiet", "jitter", "cloud", "missing"].includes(example),
    );
    const [start, span] = limits[mode];
    const rows = [header];
    for (let i = 0; i <= span * 40; i++) {
      const t = new Date(
        Date.UTC(2026, 11, 21) + start * 1000 + i * 25,
      ).toISOString();
      const at = i === 4800,
        q = at && example === "cloud" ? "cloud" : "ok";
      const jitter = example === "jitter" ? 1 : 0;
      const id = mode === "de" ? "A-89" : "LOCAL";
      if (at && example === "missing") continue;
      rows.push([id, i, t, 24000, 24000, 3000, jitter, q].join(","));
    }
    return utf.encode(rows.join("\n") + "\n");
  }
  return { inspect, example, header, utc };
})();
if (typeof module !== "undefined" && module.exports)
  module.exports = FrameClock;
