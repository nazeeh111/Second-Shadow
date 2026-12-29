"use strict";

// Exact arithmetic in millimetres. All unit cells are closed by continuity
// when their interior is covered. Isolated covered endpoints have zero mass.
function createCoverage(data) {
  const km = 1000000;
  const grid = [...data.grid];
  const all = (1 << grid.length) - 1;
  function requireThat(ok) {
    if (!ok) throw new Error("Invalid simulated coverage input.");
  }
  requireThat(
    data.field === "ABSTAIN" &&
      grid.length === 13 &&
      grid.every((p, i) => p === (i < 7 ? i - 91 : i + 60)),
  );
  function mask(sites) {
    let m = 0;
    for (const site of sites) {
      const i = grid.indexOf(site);
      requireThat(i >= 0 && !(m & (1 << i)));
      m |= 1 << i;
    }
    return m;
  }
  function validate(active, lost) {
    requireThat(
      Number.isInteger(active) &&
        Number.isInteger(lost) &&
        active >= 0 &&
        lost >= 0 &&
        active <= all &&
        lost <= all &&
        !(active & lost),
    );
  }
  function positions(bits) {
    validate(bits, 0);
    return grid.filter((_, i) => bits & (1 << i));
  }
  function squared(z) {
    return z > 0 ? BigInt(z) ** 2n : 0n;
  }
  function massAt(t, a, b) {
    return (
      squared(t - a + km) -
      squared(t - b + km) -
      squared(t - a - km) +
      squared(t - b - km)
    );
  }
  const pieces = [];
  const bands = data.bands.map(([a, b], index) => {
    const first = index ? 7 : 0,
      end = index ? 13 : 7;
    requireThat(Number.isSafeInteger(a) && Number.isSafeInteger(b) && a < b);
    const left = a - km,
      right = b + km;
    requireThat(
      Math.floor(left / km) === grid[first] &&
        Math.ceil(right / km) === grid[end - 1],
    );
    const scale = 4n * BigInt(km) * BigInt(b - a);
    let total = 0n;
    const parts = [];
    for (let i = first; i < end - 1; i++) {
      const low = Math.max(left, grid[i] * km);
      const high = Math.min(right, grid[i + 1] * km);
      const weight = massAt(high, a, b) - massAt(low, a, b);
      requireThat(high > low && weight > 0n);
      total += weight;
      const piece = { index, i, low, high, weight, pair: 3 << i };
      parts.push(piece);
      pieces.push(piece);
    }
    requireThat(total === scale);
    return { first, end, left, right, parts, scale };
  });
  requireThat(bands.length === 2 && pieces.length === 11);
  function fraction(top, bottom) {
    let x = top,
      y = bottom;
    while (y) [x, y] = [y, x % y];
    return [top / x, bottom / x];
  }
  function mean(a, b) {
    return fraction(a[0] * b[1] + b[0] * a[1], 2n * a[1] * b[1]);
  }
  function percent([a, b]) {
    const value = (2000000n * a + b) / (2n * b);
    if (value === 1000000n && a < b) return ">99.9999%";
    if (value === 0n && a > 0n) return "<0.0001%";
    return (Number(value) / 10000).toFixed(4).replace(/\.?0+$/, "") + "%";
  }
  function assess(active) {
    validate(active, 0);
    const results = bands.map(({ parts, scale }) => {
      let hit = 0n,
        twice = 0n,
        missed = 0;
      const gaps = [];
      const levels = parts.map(({ pair, low, high, weight }) => {
        const selected = pair & active;
        if (selected) hit += weight;
        if (selected === pair) twice += weight;
        if (!selected) {
          missed += high - low;
          if (gaps.length && gaps.at(-1)[1] === low) gaps.at(-1)[1] = high;
          else gaps.push([low, high]);
        }
        return selected === pair ? 2 : selected ? 1 : 0;
      });
      return {
        levels,
        missed,
        gaps,
        hit: fraction(hit, scale),
        two: fraction(twice, scale),
      };
    });
    const [negative, positive] = results;
    const missing = negative.missed + positive.missed;
    return {
      results,
      missing,
      upper: missing ? 100 : 4,
      hit: mean(negative.hit, positive.hit),
      two: mean(negative.two, positive.two),
    };
  }
  // Exchange a left endpoint for the right one whenever possible.
  // Future cells only touch the right endpoint. -1 means blocked.
  function repair(active, lost) {
    validate(active, lost);
    let additional = 0;
    for (const { pair, i } of pieces) {
      if (pair & (active | additional)) continue;
      if ((lost & pair) === pair) return -1;
      const upper = 2 << i;
      additional |= lost & upper ? 1 << i : upper;
    }
    return additional;
  }
  function blocked(lost) {
    validate(0, lost);
    const piece = pieces.find(({ pair }) => (lost & pair) === pair);
    return piece ? positions(piece.pair) : [];
  }
  return {
    grid,
    all,
    bands,
    mask,
    positions,
    assess,
    repair,
    blocked,
    percent,
  };
}

if (typeof module !== "undefined" && module.exports)
  module.exports = { createCoverage };
