"use strict";
const bands = [
  {name: "Southern band", start: -92, weights: [4, 12, 16, 16, 16, 16, 12, 4]},
  {name: "Northern band", start: 64, weights: [3, 9, 12, 12, 12, 12, 12, 12, 9, 3]}
];
function measure(on, required) {
  const mass = [0, 0, 0];
  const deficits = [];
  const counts = bands.map(({start, weights}) => weights.map((w, i) => {
    const x = start + i;
    const n = Number(on.has(x)) + Number(on.has(x + 1));
    mass[n] += w;
    if (n < required) {
      const previous = deficits[deficits.length - 1];
      if (previous && previous[1] === x) previous[1] += 1;
      else deficits.push([x, x + 1]);
    }
    return n;
  }));
  const bound = deficits.length ? 100 : required + 3;
  return {first: mass[1] + mass[2], second: mass[2], counts, deficits, bound};
}
function validate(designs) {
  for (const b of [6,9]) for (const p of ["regular","half_stagger","unrestricted"])
    for (const q of ["one_first","two_first"]) {
      const [sites, a, c] = designs[[b,p,q].join("/")];
      const v = measure(new Set(sites),1);
      if (sites.length !== b || new Set(sites).size !== b || v.first !== a || v.second !== c)
        throw Error("The simulation data do not match the advertised layout.");
    }
}
function label(x) {return (x<0?"−":"+") + Math.abs(x);}
function percent(u) {return (u * 100 / 192).toFixed(2).replace(/\.00$/, "") + "%";}
function element(tag, cls, value) {
  const e = document.createElement(tag);
  e.className = cls;
  if (value !== undefined) e.textContent = value;
  return e;
}
function renderTool(designs) {
  const byID = id => document.getElementById(id);
  const form = byID("options");
  let sites, on, required;

  function update() {
    const v = measure(on,required);
    byID("first").textContent = percent(v.first);
    byID("second").textContent = percent(v.second);
    byID("limit").textContent = v.bound + "%";
    byID("limit").className = v.bound === 100 ? "bad" : "";
    byID("why").textContent = (v.bound === 100 ? "No guarantee" : "Conditional guarantee") +
      (required === 1 ? " · one required" : " · two required");
    const layers = byID("tracks");
    layers.replaceChildren();
    let inside = 0;
    bands.forEach(({name,start,weights},i) => {
      const panel = element("div","band");
      const title = element("h3","",name);
      const size = weights.length;
      title.append(element("span","",label(start)+" to "+label(start+size)+" km"));
      const track = element("div","track");
      const ticks = element("div","ticks");
      const pins = element("div","pins");
      const series = v.counts[i];
      track.setAttribute("role","img");
      track.setAttribute("aria-label",name+", stations per kilometre in order: "+series.join(", "));
      for (let j=0;j<=size;j++) {
        const x = start+j;
        const position = 100*j/size+"%";
        if (j<size) track.append(element("div","segment "+["zero","one","two"][series[j]],series[j]));
        if (sites.includes(x)) {
          const pin = element("i",on.has(x)?"pin":"pin absent");
          pin.style.left = position;
          pins.append(pin);
          if (on.has(x)) inside++;
        }
        const tick = element("span","tick",label(x));
        tick.style.left = position;
        ticks.append(tick);
      }
      track.append(ticks,pins);
      panel.append(title,track);
      layers.append(panel);
    });
    const gap = byID("gap");
    gap.className = v.deficits.length ? "alert" : "";
    const short = v.deficits.reduce((k, [a,b])=>k+b-a,0);
    const spans = v.deficits.map(([a,b])=>label(a)+" to "+label(b)).join(", ");
    gap.textContent = short ? (required===1 ? "No station covers " : "Fewer than two stations cover ")+
      short+" km of the 18 km support. Affected intervals in km are "+spans+"." :
      "All 18 km have the required coverage. The ideal intervals just touch, leaving no margin for position error.";
    byID("active").textContent = on.size+" of "+sites.length+" stations usable. "+
      (inside===on.size ? "" : (on.size-inside)+" outside the displayed bands. ")+
      "No backup is assumed.";
    for (const b of byID("stations").children)
      b.setAttribute("aria-pressed",String(on.has(Number(b.value))));
  }
  function reset() {
    const f = new FormData(form);
    const selected = f.get("priority");
    required = selected === "one_first" ? 1 : 2;
    [sites] = designs[[f.get("budget"),f.get("layout"),selected].join("/")];
    on = new Set(sites);
    const group = byID("stations");
    group.replaceChildren();
    for (const x of sites) {
      const b = element("button","","A"+label(x));
      b.type = "button";
      b.value = String(x);
      b.addEventListener("click",()=> {
        if (on.has(x)) on.delete(x);
        else on.add(x);
        update();
      });
      group.append(b);
    }
    update();
  }
  form.addEventListener("change",reset);
  byID("restore").addEventListener("click",reset);
  validate(designs);
  reset();
  byID("tool").hidden = false;
}
if (typeof document !== "undefined") renderTool(globalThis.chordPlans);
if (typeof module !== "undefined") module.exports = {measure,validate};
