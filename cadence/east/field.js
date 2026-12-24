"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const choice = $("point"),
    rows = [...document.querySelectorAll("tbody tr")],
    marks = [...document.querySelectorAll(".pick")];
  const write = (name, text) => {
    $(name).textContent = text;
  };
  function show(index) {
    const row = rows[index],
      columns = [...row.children].map(
        (cell) => cell.dataset.value || cell.textContent,
      );
    choice.value = String(index);
    marks.forEach((m, j) =>
      m.setAttribute("aria-pressed", String(j === index)),
    );
    rows.forEach((r, j) => r.setAttribute("aria-current", String(j === index)));
    const [lon, lat, utc, mask, star, sun] = columns;
    write("middle", utc + " UTC");
    write("east", lon + " E");
    write("north", lat + " N");
    write("height", star + " min");
    write("depth", sun + " min");
    const t = new Date(
      Date.parse("2026-12-30T" + utc + "Z") + 8 * 3600000,
    ).toISOString();
    write("local", t.slice(11, 19) + " on " + t.slice(8, 10) + " Dec · UTC+8");
    const water = mask === "Water";
    $("mask").classList.toggle("stop", water);
    const caution = water
      ? "Over water. Skip this point as a station."
      : row.dataset.alt === "true"
        ? "Alternate only. Confirm terrain, permission, access and sky conditions."
        : "Land on the map. Verify the horizon, permission, weather and access.";
    const secondary = row.dataset.fallback;
    write(
      "mask",
      caution +
        (secondary
          ? " Screen " + secondary + "° E separately as a backup."
          : ""),
    );
  }
  marks.forEach((m, j) => {
    m.addEventListener("click", () => show(j));
    m.addEventListener("keydown", (e) => {
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        show(j);
      }
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        const k = Math.max(
          0,
          Math.min(rows.length - 1, j + (e.key === "ArrowRight" ? 1 : -1)),
        );
        show(k);
        marks[k].focus();
      }
    });
  });
  choice.addEventListener("change", () => show(Number(choice.value)));
  show(Number(choice.value));
})();
