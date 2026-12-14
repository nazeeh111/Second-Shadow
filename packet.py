"""Build an offline field sheet, point layers and nominal primary track."""

import csv
import json

from geometry import base, solve

with (base / "sites.csv").open() as f:
    sites = {r["ID"]: r for r in csv.DictReader(f)}
plan = json.loads((base / "certificate.json").read_text())["hypothetical"]["layout"]
rows = []
layers = []
for y in reversed(plan):
    row = f'<tr role="row"><th scope="row" role="rowheader">{y:+d} km</th>'
    for letter in "AB":
        s = sites[f"{letter}{y:+d}"]
        lat, lon = s["lat_N"], s["lon_E"]
        title = s["ID"] + " · " + s["nominal_UTC"] + " UTC · SIMULATED"
        row += f'<td role="cell"><a href="https://www.openstreetmap.org/?mlat={lat}&amp;mlon={lon}#map=15/{lat}/{lon}">{float(lat):.5f}°</a></td><td role="cell">{s["nominal_UTC"]}</td>'
        layers.append(
            f"<Placemark><name>{title}</name><Point><coordinates>{lon},{lat},0</coordinates></Point></Placemark>"
        )
    rows.append(row + "</tr>")
for d in (-19.7, 0, 19.7):
    points = " ".join(f"{i / 10},{solve(i / 10, d)[0]},0" for i in range(60, 111))
    layers.append(
        f"<Placemark><name>System reference {d:+g} km · illustrative</name><LineString><tessellate>1</tessellate><coordinates>{points}</coordinates></LineString></Placemark>"
    )
(base / "map.kml").write_text(
    '<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>AEOLIA • SIMULATION ONLY</name>'
    + "".join(layers)
    + "</Document></kml>"
)


def chart(lo, hi):
    s = '<svg viewBox="0 0 370 210" role="img" aria-label="Simulated latitude and longitude grid, north up">'

    def Y(lat):
        return 180 - 148 * (lat - lo) / (hi - lo)

    for i in range(5):
        lat = lo + (hi - lo) * i / 4
        z = Y(lat)
        s += f'<path stroke="#c4d2d7" d="M60 {z}H360"/><text x="2" y="{z + 4}">{lat:.2f}°</text>'
    for x, title in [(100, "A · 8.00° E"), (303, "B · 8.25° E")]:
        s += f'<path stroke="#aebfc8" d="M{x} 28V185"/><text text-anchor="middle" x="{x}" y="16">{title}</text>'
    for y in plan:
        a, b = [float(sites[f"{k}{y:+d}"]["lat_N"]) for k in "AB"]
        if not lo < a < hi:
            continue
        s += f'<path stroke="#72969a" stroke-dasharray="4 4" d="M100 {Y(a)}L303 {Y(b)}"/><circle cx="100" cy="{Y(a)}" r="4.5" fill="#106464"/><rect x="299" y="{Y(b) - 4}" width="8" height="8" fill="#ac501c"/><text x="112" y="{Y(a) - 3}">{y:+d}</text>'
    return s + "</svg>"


# Keep table roles explicit when narrow screens stack each time under its latitude.
html = (
    """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Second Shadow • Aeolia field sheet</title>
<style>
*{box-sizing:border-box}body{background:#f6f5ef;color:#102f3d;margin:0;font:16px/1.46 system-ui,sans-serif}main{max-width:920px;margin:auto;padding:30px}header{border-top:5px solid #0e6464;padding-top:14px}
h1{font:clamp(34px,5vw,58px)/1.06 Georgia;margin:16px 0}h2{font-size:22px;margin-bottom:6px}p{margin:7px 0 14px}
.k{font-weight:700;letter-spacing:1.8px;font-size:12px;text-transform:uppercase}
aside{background:#fae8d9;border-left:5px solid #ad4b17;padding:12px 18px;margin:18px 0}
a{color:#006269;text-underline-offset:3px}table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse;font-size:14px;text-align:right}td,th{padding:6px 8px;border-bottom:1px solid #cbd3d1}th:first-child{text-align:left}section{display:grid;grid-template-columns:1fr 1fr;gap:18px}img,svg{width:100%;background:white}svg{font:12px system-ui;fill:#123849;padding:7px}small{font-size:13px}li{margin:8px 0}div.scroll{overflow:auto}
@media(max-width:650px){section{grid-template-columns:1fr}main{padding:15px}td,th{padding:5px}}
@media screen and (max-width:520px){
  table,thead,tbody{display:block}
  tr{display:grid;grid-template-columns:23% 1fr 1fr;align-items:center;border-bottom:1px solid #becac7}
  td,th{border:0;padding:4px 0;text-align:center;white-space:nowrap}
  tr>*:first-child{grid-area:1/1/3/2;text-align:left}
  tr>*:nth-child(2){grid-area:1/2}
  tr>*:nth-child(3){grid-area:2/2}
  tr>*:nth-child(4){grid-area:1/3}
  tr>*:nth-child(5){grid-area:2/3}
  tr>*:nth-child(2n){padding:8px 0 2px}
  tr>*:nth-child(3),tr>*:nth-child(5){padding:0 0 8px}
  tbody tr:nth-child(odd){background:#edf1ec}
  tbody a{font-weight:600;display:block}
  thead th:nth-child(3),thead th:nth-child(5){font-size:12px;letter-spacing:.1em}
}
@media print{main{padding:0}body{background:white;font-size:11pt}article{break-before:page}td,th{padding:3px}img{max-width:450px}a{color:inherit}}
</style><main><header class="k">Second Shadow &nbsp; / &nbsp; Field sheet 01 &nbsp; · &nbsp; 21 December 2026 UTC</header>
<h1>(396) Aeolia &nbsp; / &nbsp; Germany</h1>
<aside><b>Exploratory only · Abstain from exclusion.</b> These nine pairs illustrate a separate, hypothetical astrometric constraint. Even 50 m of residual error spoils the nine-point cover. These simulated points have no confirmed access, operators or weather. Neither band is a predicted moon position. A null cannot rule out the declared family.</aside>
<section><div><b>Record 00:36:00–00:40:01 UTC</b><br>Rehearse by 00:16. Keep the full interval.<br>Predicted local crossing near 00:37:46.</div>
<div><b>Gaia DR3 3378935816413954176 · G 13.8</b><br>ICRF 06h 39m 06.4170s &nbsp; +21° 31′ 03.839″<br>Star altitude about 60–62°.</div></section>
<h2>Two simulated transects</h2><p>North up, WGS84. Labels give signed offsets in the shadow plane in km. Separate latitude ranges omit the central track. Orange squares are substitutions for the matching teal circles. <a href="map.kml">Open KML</a> · <a href="sites.csv">All test points</a></p>
<section><div class="k">North · °N"""
    + chart(50.70, 50.84)
    + """</div><div class="k">South · °N"""
    + chart(49.09, 49.21)
    + """</div></section>
<div class="scroll"><table role="table" aria-label="Simulated latitudes and nominal UTC crossings"><thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">Offset</th><th scope="col" role="columnheader">A · 8° E</th><th scope="col" role="columnheader">UTC</th><th scope="col" role="columnheader">B · 8.25° E</th><th scope="col" role="columnheader">UTC</th></tr></thead><tbody role="rowgroup">"""
    + "".join(rows)
    + """</tbody></table></div>
<small>Click latitude for surrounding terrain. Times are nominal along-track crossings, even where the primary misses. Digits support replay only. Neither coordinates nor UTC residuals have field precision.</small>
<article><h2>Before travel</h2>
<p><b>Check the star.</b> At catalog epoch a flagged DR4 candidate lies about 0.42″ from the probable match. A separate optical source is listed near 2.59″. Compare a fresh image and several apertures. Treat an unresolved blend or double step as ambiguous.</p><ol>
<li>Check the <a href="https://gaiamoons.imcce.fr/occ.php?p=111926">latest map, finding chart and target identifier</a> and OccultWatcher. A newer solution, timing discrepancy, field mismatch or unbounded error requires a fresh plan. Do not move a frozen prediction.</li>
<li>Scout legal, accessible ground and a clear horizon. Record GPS coordinates and height at the telescope. If moving to B, recalculate the offset and interval. A and B may share clouds. Coordinate independently, keep raw data private until the first reduction is locked.</li>
<li>Use a tracked video system tested on this field. Aim for 40 Hz or faster, 20–25 ms integrations with ≥90% duty cycle, linear unsaturated counts, S/N ≥10 per frame on combined light and stable comparison stars. At exactly 40 Hz, use 22.5–25 ms. A 20 ms exposure needs at least 45 Hz. Verify actual shutter duty. Verify UTC mid-exposure to 5 ms or better with GPS/PPS, before and after, including shutter and latency. Save original frames, frame counters, UTC log, finder image, darks, flats, passband, aperture, gain and sky conditions. Validate on the actual system. No aperture alone qualifies.</li>
<li>Log every gap and cloud interval. Preserve the primary, possible double steps, short events and all negative runs. Mark ambiguity or any candidate for review. Compare multiple stars for transparency changes. Test recovery on masked baseline clips with the actual timestamps and response. Exchange hashes and reports after independent reductions. Follow the <a href="RUN.md">replay rules</a>.</li></ol>
<section><div><h2>System reference track</h2><p>GaiaMoons JPL79, 6 August update. The chart follows the system barycentre. A primary reflex offset is possible. Westward motion, 14.50 km/s in the sky plane. Geocentric closest approach 00:38:16.2 UTC. Estimated main-body maximum duration 2.7 s. Moon 53° away, 87% lit.</p><p><a href="https://gaiamoons.imcce.fr/occ.php?p=111926">Full source chart</a> · <a href="coverage.csv">Blank return form</a></p></div><div><h2>What a null means</h2><p>The primary can completely cover a smaller moon. Even a flawless recording can miss it. Preserve the full sequence for independent analysis.</p></div></section></article></main></html>"""
)
(base / "observe.html").write_text(html)
