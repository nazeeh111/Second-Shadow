"use strict";
(() => {
  const config = __CLOCK_INPUTS__;
  const $ = (id) => document.getElementById(id);
  const write = (id, s) => {
    $(id).textContent = s;
  };
  const format = (v) => v.toLocaleString("en-US");
  const ms = (us) =>
    format(us / 1000n) + "." + (us % 1000n).toString().padStart(3, "0") + " ms";
  const demos = [...document.querySelectorAll("[data-example]")];
  const labels = {
    clock: "Absolute UTC uncertainty exceeds 5 ms.",
    cadence: "Some frame spacings can exceed 25 ms or run backward.",
    counter: "The native counter does not advance by exactly one.",
    shared_offset: "The common clock bound changes within the log.",
    duty: "An exposure can cover less than 90% of an adjacent step.",
    overlap: "Adjacent exposures can overlap.",
    flagged: "The log includes flagged frames. Preserve the original flags.",
    short: "There are too few timed frames for the selected window.",
    exposure: "The exposure interval falls outside 20–25 ms or is reversed.",
    start: "The window start is not guaranteed.",
    end: "The window end is not guaranteed.",
    integrated_duty: "The full-window duty guarantee is below 90%.",
  };
  const windows = {
    de: [
      "21 Dec 2026 · 00:36:00–00:40:01 UTC",
      "241 s · German station IDs · Simulated sites",
      "2026-12-21T00:36:00.025Z",
    ],
    us: [
      "21 Dec 2026 · 00:41:30–00:46:45 UTC",
      "315 s · LOCAL only · Below 30° altitude",
      "2026-12-21T00:41:30.025Z",
    ],
    north: [
      "23 Dec 2026 · 07:12:45–07:18:15 UTC",
      "330 s · LOCAL · Event 111927 · Gaia DR3 3379109745411574528",
      "2026-12-23T07:12:45.025Z",
    ],
    east: [
      "30 Dec 2026 · 15:54:45–16:00:15 UTC",
      "330 s · LOCAL · Event 111934 · Gaia DR3 3376075917951396096",
      "2026-12-30T15:54:45.025Z",
    ],
  };
  let mode = "",
    sequence = 0,
    originalHeading = "",
    originalState = "";
  function clean() {
    sequence++;
    originalHeading = originalState = "";
    $("results").dataset.state = "idle";
    $("file").value = "";
    $("expect").value = "";
    $("readouts").hidden = $("receipt").hidden = true;
    $("exposed").hidden = true;
    for (const id of [
      "rows",
      "pass",
      "error",
      "high",
      "step-note",
      "digest",
      "compare",
      "problems",
      "step-desc",
      "exposed",
    ])
      write(id, "");
    $("bar").setAttribute("width", 0);
    demos.forEach((b) => b.setAttribute("aria-pressed", "false"));
    write("kind", "Timing only");
    write("title", "No timing file selected");
    write("why", "Choose a timing CSV or try a simulated log.");
  }
  function show(result, demo) {
    const { records, passed, total, high, error, counts, duty } = result.stats;
    const good = passed === total && records > 0;
    const simulated = Boolean(demo);
    const limit = BigInt(high);
    const root = $("results");
    root.dataset.state = good ? "pass" : "fail";
    write(
      "kind",
      simulated ? "Simulated log · Example only" : "Private log · Timing only",
    );
    write(
      "title",
      records === 0
        ? "No frame records"
        : good
          ? "Timing checks passed"
          : passed
            ? "Some logs failed"
            : "Withhold timing credit",
    );
    let note = good
      ? "Timing meets the selected rules. Weather, clock calibration and detection sensitivity still need independent checks."
      : "Keep every record and review the issues below. Failed timing supplies no negative evidence.";
    if (demo === "jitter")
      note =
        "One microsecond of jitter per frame can add two microseconds to a 25 ms step. A constant clock offset cancels from the spacing.";
    if (demo === "quiet")
      note =
        "Every 24 ms shutter has a 25 ms step. A common 3 ms offset cancels when comparing adjacent frames.";
    if (demo === "cloud")
      note =
        "A cloud flag blocks credit even when the timestamps and exposure durations look perfect.";
    if (demo === "missing")
      note =
        "One missing record leaves a 50 ms gap. A long file can still have a break in coverage.";
    if (!records)
      note =
        "This file has a header but no recordings. No timing evidence is available.";
    write("why", note);
    write("rows", format(records));
    write(
      "pass",
      records
        ? passed + " of " + total + (total === 1 ? " log" : " logs")
        : "None",
    );
    write("error", result.stats.timed ? ms(BigInt(error)) : "—");
    write("high", limit > 0n ? ms(limit) : "—");
    $("bar").setAttribute("width", Math.min(500, Number(limit) / 100));
    $("bar").setAttribute("fill", limit > 25000n ? "#a34319" : "#166970");
    const text =
      limit === 0n
        ? "No positive step to display."
        : limit > 25000n
          ? format(limit - 25000n) + " µs above the limit."
          : limit === 25000n
            ? "At the limit. No spacing margin."
            : format(25000n - limit) + " µs below the limit.";
    write("step-desc", ms(limit) + " upper step bound. " + text);
    write("step-note", text + (limit > 50000n ? " Scale ends at 50 ms." : ""));
    if (mode !== "de") {
      $("exposed").hidden = false;
      write(
        "exposed",
        duty === null
          ? "Integrated duty withheld."
          : "Minimum integrated duty " + (duty / 10000).toFixed(4) + "%.",
      );
    }
    for (const [key, n] of Object.entries(counts).sort()) {
      const li = document.createElement("li");
      li.textContent =
        labels[key] + (total > 1 ? " Affected logs " + n + "." : "");
      $("problems").append(li);
    }
    $("readouts").hidden = false;
    if (!simulated && records) {
      originalHeading = $("title").textContent;
      originalState = root.dataset.state;
      write("digest", result.report.log_commitment);
      $("receipt").hidden = false;
    }
  }
  function fail(message) {
    $("results").dataset.state = "fail";
    write("kind", "Timing check stopped");
    write("title", "Withhold timing credit");
    write("why", message);
  }
  async function run(file, demo) {
    clean();
    const token = sequence,
      region = mode;
    if (demo)
      demos
        .find((b) => b.dataset.example === demo)
        .setAttribute("aria-pressed", "true");
    write("kind", demo ? "Simulated log" : "Private timing log");
    write("title", "Checking frames…");
    write("why", "No timing verdict yet.");
    if (!globalThis.crypto?.subtle) {
      fail(
        "The built-in SHA-256 function is unavailable. Use the packet’s Python reader.",
      );
      return;
    }
    if (file?.size > 134217728) {
      fail(
        "The browser limit is 128 MiB. Use the Python reader on the full file.",
      );
      return;
    }
    try {
      const bytes = demo
        ? FrameClock.example(region, demo)
        : new Uint8Array(await file.arrayBuffer());
      if (token !== sequence) return;
      const result = await FrameClock.inspect(bytes, region, config);
      if (token === sequence) show(result, demo);
    } catch {
      if (token === sequence)
        fail(
          "Unable to read this log. Check the window, exact header, timing fields and quality flags. No file contents are shown.",
        );
    }
  }
  function choose(region) {
    if (mode === region) return;
    const demo = demos.find((b) => b.getAttribute("aria-pressed") === "true")
      ?.dataset.example;
    mode = region;
    clean();
    for (const id of Object.keys(windows))
      $(id).setAttribute("aria-pressed", String(id === region));
    const [time, constraint, example] = windows[mode];
    write("time", time);
    write("constraint", constraint);
    write("sample-utc", example);
    $("rollover").hidden = mode !== "east";
    if (demo) run(null, demo);
  }
  $("expect").addEventListener("input", () => {
    const candidate = $("expect").value.trim(),
      saved = $("digest").textContent;
    const ok = /^[a-f0-9]{64}$/.test(candidate) && candidate === saved;
    $("compare").dataset.match = ok ? "yes" : "no";
    if (originalHeading) {
      write(
        "title",
        !candidate || ok ? originalHeading : "Digest mismatch · Withhold",
      );
      $("results").dataset.state = !candidate || ok ? originalState : "fail";
    }
    write(
      "compare",
      candidate === ""
        ? ""
        : ok
          ? "Matches the earlier digest."
          : "No match. Withhold credit and preserve both copies.",
    );
  });
  for (const name of Object.keys(windows)) $(name).onclick = () => choose(name);
  for (const b of demos) b.onclick = () => run(null, b.dataset.example);
  $("empty").href =
    "data:text/csv;charset=utf-8," +
    encodeURIComponent(FrameClock.header + "\n");
  $("choose").onclick = () => {
    clean();
    $("file").click();
  };
  $("file").onchange = () => {
    const value = $("file").files[0];
    if (value) run(value, null);
  };
  $("forget").onclick = clean;
  window.addEventListener("pagehide", clean);
  function initial() {
    if (location.hash === "#111934") return "east";
    if (location.hash === "#111927") return "north";
    return location.hash === "#us" ? "us" : "de";
  }
  choose(initial());
  window.addEventListener("hashchange", () => choose(initial()));
  run(null, "jitter");
})();
