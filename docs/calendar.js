"use strict";

// Only the displayed phase example uses floating point arithmetic. Decisions
// come from the independently verified, integer-valued certificate.
function finding(inputs, code, stress, shift) {
  const cell = inputs.models[code];
  if (!Object.hasOwn(inputs.models, code) || !Number.isInteger(shift) ||
      shift < 0 || shift > 180 || typeof stress !== "boolean") {
    throw new Error("Unsupported calendar case");
  }
  const half = 600 + shift;
  const certain = stress ? code === "0123" && half <= inputs.threshold : cell.floor > 0;
  const title = certain ? "Protrusion guaranteed" : "Protrusion uncertain";
  const header = code.length + (code.length === 1 ? " event" : " events") + " · ±" + half + " s";
  let detail, reason;
  if (!stress && certain) {
    reason = "For every orbit, at least one window has at least " +
      (cell.floor / 100).toFixed(2) + " km of excess separation beyond the nesting threshold throughout.";
    detail = "This lower bound includes the full 180 s shift allowance. The successful date can depend on the orbit.";
  } else if (!stress) {
    reason = code === "0" ?
      "One allowed orbit hides the moon for the entire original search window over at least 11% of uniformly distributed phases." :
      "One allowed orbit puts the moon fully inside the primary at some instant in each selected window.";
    detail = "Adding December 23 gives the only two-event guarantee at the listed periods.";
  } else if (cell.hidden) {
    reason = "At " + String(cell.hidden[0] / 1000000) + " h, one allowed orbit stays hidden in every selected window for at least " +
      (cell.hidden[1] / 100).toFixed(2) + "% of uniformly distributed starting phases.";
    detail = "This example uses the 4.80 km companion at 56.82 km separation. Even all four dates need a shift allowance of 144 s or less for the guarantee.";
  } else if (code === "023") {
    reason = "A 12.4164 h orbit can nest at one instant on each of the three dates, even with no extra shift.";
    detail = "Both December 30 events are included. Add December 23 and keep the extra shift at 144 s or less to pass this geometric test.";
  } else if (!certain) {
    reason = "At 12.49951 h and the December 23 chart time, an allowed orbit can nest in every window once the half-width reaches 745 s.";
    detail = "At ±745 s, the whole-second table time alone would still pass. The chart puts December 23 0.8 s later. A single nested instant gives no detection probability.";
  } else {
    reason = "All four events are necessary for the wider period ranges. At least one whole window must expose some of the moon.";
    detail = "This holds through ±744 s for both December 23 times. At ±745 s it holds for the table time but fails for the chart time, 0.8 s later.";
  }
  return {certain, title, reason, detail, header};
}

function arc(inputs, index, period, shift) {
  if (!inputs.periods.includes(period) || !Number.isInteger(index) || index < 0 || index > 3 ||
      !Number.isInteger(shift) || shift < 0 || shift > 180) throw new Error("Unknown phase curve");
  // period is in thousandths of an hour. One half turn is 18 * period tenths of a second.
  const span = 18 * period;
  const point = (inputs.tt[index] % span) / span;
  const edge = (600 + shift) * 10 / span;
  const segments = [];
  for (const center of [point - 1,point,point + 1]) {
    const left = Math.max(center - edge,0);
    const right = Math.min(center + edge,1);
    if (right > left) segments.push([left,right]);
  }
  return {point, segments};
}

function attach(inputs) {
  const get = name => document.getElementById(name);
  const labels = ["Dec 21","Dec 23","Dec 30 · 1","Dec 30 · 2"];
  const items = Array.from(document.querySelectorAll('.event input:not(:disabled)'));
  function make(parent, tag, text, cls) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    parent.append(el);
    return el;
  }
  function draw(code, shift) {
    const period = Number(get("period").value);
    const chart = get("chart");
    chart.replaceChildren();
    const scale = make(chart,"div","","scale");
    make(scale,"span");
    const axis = make(scale,"div","","ticks");
    for (let i = 0; i <= 4; ++i) make(axis,"b",45 * i + "°").style.left = (25*i)+"%";
    for (let i = 0; i < 4; ++i) {
      const {point, segments} = arc(inputs,i,period,shift);
      const track = make(chart,"div","","position");
      const used = code.includes(String(i));
      track.dataset.use = used ? "yes" : "no";
      const who = make(track,"span",labels[i]);
      who.setAttribute("aria-label",labels[i] + (used ? ", included" : ", not selected"));
      const band = make(track,"div");
      band.setAttribute("aria-hidden","true");
      for (const [a,b] of segments) {
        const box = make(band,"i");
        box.style.left = (100*a)+"%";
        box.style.width = (100*(b-a))+"%";
      }
      make(band,"em").style.left = (100*point)+"%";
      make(track,"span",(180*point).toFixed(2)+"°","value");
    }
  }
  function update() {
    const code = "0"+items.filter(item=>item.checked).map(item=>item.value).join("");
    const shift = Number(get("padding").value);
    const expanded = document.querySelector('input[name="model"]:checked').value === "expanded";
    const answer = finding(inputs,code,expanded,shift);
    get("slip").textContent = "±" + shift + " s";
    get("count").textContent = answer.header;
    get("verdict").dataset.certain = String(answer.certain);
    get("finding").textContent = answer.title;
    get("reason").textContent = answer.reason;
    get("detail").textContent = answer.detail;
    get("all").textContent = code === "0123" ? "Keep first only" : "Select all four";
    draw(code,shift);
  }
  get("all").addEventListener("click",()=>{
    const use = !items.every(item=>item.checked);
    items.forEach(item=>{item.checked=use;});
    update();
  });
  get("calendar").addEventListener("input",update);
  update();
  get("calendar").hidden=false;
}
if (typeof document !== "undefined") attach(scheduleInputs);
if (typeof module === "object") module.exports={finding,arc};
