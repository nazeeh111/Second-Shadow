"""Render only the public, hash-verified field sheet and simulated coordinates."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "docs"
PROJECT = "https://github.com/nazeeh111/Second-Shadow"
SNAPSHOT = "main"


def public_files():
    recorded = {
        name: digest
        for digest, name in (
            line.split() for line in (ROOT / "SHA256SUMS").read_text().splitlines()
        )
    }

    def read(name):
        path = ROOT / name
        content = path.read_bytes()
        if path.is_symlink() or hashlib.sha256(content).hexdigest() != recorded[name]:
            raise ValueError("unexpected public input " + name)
        return content

    if len(read("coverage.csv").splitlines()) != 1:
        raise ValueError("only a blank return form may be distributed")
    contacts = read("cadence/field23/contacts.csv")
    if len(contacts.splitlines()) != 1 or not contacts.startswith(
        b"camera,primary,secondary,event,"
    ):
        raise ValueError("only a blank contact form may be distributed")
    points = read("sites.csv")
    if {r["status"] for r in csv.DictReader(points.decode().splitlines())} != {
        "SIMULATED"
    }:
        raise ValueError("public points must be simulations")
    field = read("observe.html").decode()
    proof = json.loads(read("attrition.json"))
    if proof["field"] != "ABSTAIN" or len(proof["ideal_after"]) != 9:
        raise ValueError("forecast mismatch")
    # The observer view must stay useful with scripting disabled and without cookies.
    field = field.replace('href="RUN.md"', f'href="{PROJECT}/blob/{SNAPSHOT}/RUN.md"')
    receipt = json.loads(read("field/after.json"))
    follow = json.loads(read("cadence/field23/after.json"))
    northern = read("docs/aeolia23.html").decode()
    east = json.loads(read("cadence/east/forecast.json"))
    result = json.loads(read("cadence/east/after.json"))
    if (
        result["event"] != east["event"]
        or result["star_dr3"] != east["star_dr3"]
        or result["as_of_utc"] != "2026-12-30T16:56:12Z"
        or result["field"] != "ABSTAIN"
        or result["usable_recordings"] != 0
        or result["claim_of_no_dip"] is not False
        or result["primary_residual_s"] is not None
        or result["false_exclusion_rate"] is not None
        or result["miss_upper"] != 1
        or result["exclusions"] != []
        or result["independent_validation"] != "PENDING"
    ):
        raise ValueError("review the East Asia return status")
    next_sheet = read("docs/aeolia30.html").decode()
    references = list(csv.DictReader(read("docs/aeolia30.csv").decode().splitlines()))
    if (
        east["event"] != 111934
        or str(east["star_dr3"]) != "3376075917951396096"
        or east["date"] != "2026-12-30"
        or east["recording_utc"] != ["15:54:45", "16:00:15"]
        or east["confirmed_deployments"] != 0
        or east["station_minimum"] is not None
        or east["field_validation"] != "PENDING"
        or east["exclusions"] != []
        or east["null_action"] != "ABSTAIN"
        or len(references) != 14
        or {(r["event"], r["deployment"], r["decision"]) for r in references}
        != {("111934", "SIMULATED", "ABSTAIN")}
        or any(
            len(read(f"docs/{name}30.csv").splitlines()) != 1
            for name in ("contacts", "timing")
        )
        or not all(
            word in next_sheet
            for word in ("3376075917951396096", "15:54:45", "16:00:15", "ABSTAIN")
        )
    ):
        raise ValueError("review the East Asia forecast and public forms")
    if (
        receipt["event"] != "Second-Shadow-Aeolia-111926-v1"
        or receipt["coverage_rows"] != 0
        or receipt["coverage"]["field"] != "ABSTAIN"
        or receipt["contacts"]["timing_summary"] is not None
        or receipt["independent_validation"] != "PENDING"
        or receipt["exclusions"] != []
        or follow["event"] != 111927
        or follow["contacts"]["reports"] != 0
        or follow["claim_of_no_dip"] is not False
        or follow["usable_recordings"] != 0
        or follow["field"] != "ABSTAIN"
        or follow["exclusions"] != []
        or follow["primary_residual_s"] is not None
        or "window has closed" not in northern
        or "07:12:45" not in northern
        or "07:18:15" not in northern
    ):
        raise ValueError("review the separate dates and return status")
    if hashlib.sha256(read("docs/aeolia30.zip")).hexdigest() != (
        "2feb0fd02b0285c12b55a426d5f0a0122ecdd5731a754677d82a9b794badb2b3"
    ):
        raise ValueError("unexpected East Asia download")
    read("docs/response30.html")
    read("docs/coverage30.html")
    read("docs/relief.html")
    when = receipt["as_of_utc"][11:19]
    body = f"""
<div id="observations">
<p><a href="aeolia30.html">30 December map and times · Archive →</a>
<span>East Asia · <b>15:54:45–16:00:15 UTC</b> · Gaia DR3 3376075917951396096</span>
<span><strong>Window closed.</strong> No recordings had reached the project at the <a href="{PROJECT}/blob/{SNAPSHOT}/cadence/east/after.md">{result["as_of_utc"][11:19]} UTC check</a> on 30 December. The outcome is unknown. <strong>Abstain from exclusion.</strong></span>
<span>The <a href="https://gaiamoons.imcce.fr/occ.php?p=111934">forecast</a> applies within 23–25° N, 112–122° E and −100 to 4,000 m above the WGS84 ellipsoid. The interval crosses midnight on UTC+8 clocks.</span>
<span class="downloads"><a href="aeolia30.zip" download>Download the 30 December packet</a> · ZIP, 1.05 MB · <a href="aeolia30.pdf">Print the East Asia map</a></span>
<span>Extract and open index.html. <a href="{PROJECT}/tree/{SNAPSHOT}/cadence/east/offline">Verify the files</a></span>
<span><a href="response30.html">Rehearse the camera</a> · <a href="frame-check.html#111934">Check the 30 December frame log offline</a></span></p>
<div class="archived"><strong>21 December archive</strong> · Both recording windows have closed.
The <a href="{PROJECT}/blob/{SNAPSHOT}/field/after.md">first check at {when} UTC</a> had no usable reports.
The result is unknown. No moon model is excluded.</div>
<p><a href="aeolia23.html">23 December map and times →</a>
<span>Different star · North-central US <b>07:12:45–07:18:15 UTC</b></span>
<span><a href="frame-check.html#111927">Check the 23 December frame log offline</a> · Timing only</span></p>
<div class="archived"><strong>23 December archive</strong> · The window has closed.
No reports had reached the project at the <a href="{PROJECT}/blob/{SNAPSHOT}/cadence/field23/after.md">24 December check</a>.
The outcome remains unknown.</div>
</div>
<nav aria-label="Observing packet">
<a href="field-sheet.pdf">Print map and run log</a>
<a href="us-east.html">Eastern US times</a>
<a href="recovery.html">Test dip recovery</a>
<a href="arrivals.html">Inspect missed dips</a>
<a href="contact.html">One dip or two?</a>
<a href="{PROJECT}/tree/{SNAPSHOT}/field">Check the star</a>
<a href="{PROJECT}/archive/refs/heads/{SNAPSHOT}.zip">Download offline packet</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/dips/disc/README.md#private-camera-rehearsal">Camera rehearsal</a>
<a href="frame-check.html">Check a timing CSV</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/field/frames.md">Verify frame timing</a>
<a href="coverage30.html">Rehearse a failure on two simulated bands</a>
<a href="relief.html">Plan for late reserves and shared outages</a>
<a href="chords.html">Try a station loss</a>
<a href="calendar.html">Compare dates</a>
<a href="moving.html">Test paired backups</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/paper/aeolia.pdf">Research note</a>
<a href="{PROJECT}/blob/{SNAPSHOT}/RESEARCH.md">Why abstain</a>
<a href="{PROJECT}/tree/{SNAPSHOT}/epochs">Two-night test</a>
<a href="{PROJECT}">Code and evidence</a>
</nav>"""
    field = field.replace(
        "Field sheet 01 &nbsp; · &nbsp; 21 December 2026 UTC",
        "(396) Aeolia &nbsp; · &nbsp; December 2026 UTC",
    ).replace(
        "<h1>(396) Aeolia &nbsp; / &nbsp; Germany</h1>",
        "<h1>21 December archive · Germany</h1>",
    )
    field = field.replace(
        "<title>Second Shadow • Aeolia field sheet</title>",
        "<title>Second Shadow · Aeolia forecasts and return checks · December 2026 archive</title>",
    )
    field = field.replace("</header>", "</header>" + body)
    note = (
        '<p id="regional-clock"><b>Eastern US observers</b> · The German interval ends '
        'before the nominal US crossing. See the separate <a href="us-east.html">US clock '
        "sheet for Sunday evening, December 20 EST</a>. Low altitude, no US sites selected.</p>"
    )
    field = field.replace("</aside>", "</aside>" + note, 1)
    if field.count('id="regional-clock"') != 1:
        raise ValueError("regional caution missing")
    track = json.loads(read("track/comparison.json"))
    if (
        track["orbit"] != "JPL79"
        or track["same_solution_number"] is not True
        or track["field_validation"] is not False
        or track["stations_cleared"] != 0
        or track["status"] != "ABSTAIN"
    ):
        raise ValueError("review the geocentric check")
    directions = track["scenarios"]
    width = min(row["cross_km"] for row in directions["printed"]["formal_projection"])
    spread = abs(
        directions["dr3"]["impact_km"] - directions["dr4_probable"]["impact_km"]
    )
    info = (
        f'<p id="track-check"><a href="{PROJECT}/tree/{SNAPSHOT}/track">'
        "17 December geocentric check</a> · Horizons returned the same JPL79 solution as the chart. "
        f"The formal three-sigma orbit ellipse extends {width:.2f} km to each side across the track. "
        f"The DR3 and probable DR4 star fits give closest approaches {spread:.2f} km apart. "
        "Do not move a station or change the recording time from these differences.</p>"
    )
    field = field.replace("<p><b>Check the star.", info + "<p><b>Check the star.")
    if field.count('id="track-check"') != 1:
        raise ValueError("missing ephemeris caution")
    field = field.replace(
        "</style>",
        """#observations{margin-top:18px}
#observations .archived{font-size:15px;color:#314b57}
#observations p{border-left:4px solid #006269;padding:10px 16px;background:#e4eee9;margin:12px 0 18px}
#observations p a{font-weight:700}
#observations p:first-child{border-top:3px solid #006269;border-left:0;padding:18px 20px}
#observations p:first-child>a:first-child{font:normal clamp(24px,4.8vw,34px)/1.18 Georgia,serif}
#observations p:first-child span{margin-top:8px}
#observations .downloads{border-top:1px solid #91b6ad;padding-top:12px}
#observations .downloads a:first-child{background:#055e56;color:white;border-radius:5px;padding:10px 14px;display:inline-block;text-decoration:none}
#observations .downloads a:first-child:hover{text-decoration:underline}
#observations p:nth-of-type(2){border-color:#829590;background:#edece6}
#observations span{display:block;font-size:14px;margin-top:3px;font-variant-numeric:tabular-nums}
#observations span b{display:inline-block;white-space:nowrap;margin-right:4px}
@media(max-width:580px){#observations span b{display:block}}
@media print{#observations{display:none}}
nav{display:flex;flex-wrap:wrap;gap:7px 20px;font-size:14px;margin:15px 0}
nav a{font-weight:600}a:focus-visible{outline:3px solid #b65412;outline-offset:4px}
@media print{nav{display:none}h1{font-size:26pt}section{grid-template-columns:1fr 1fr}svg{max-height:170px}}
</style>""",
    )
    field = (
        field.replace('<html lang="en">', '<html lang="en"><head>')
        .replace("</style><main>", "</style></head><body><main>")
        .replace("</main></html>", "</main></body></html>")
    )
    if field.count("<nav ") != 1 or field.count("openstreetmap.org/") != 18:
        raise ValueError("public map lost required links")
    header = read("publication/head.html").decode()
    citation = read("publication/citation.html").decode().removesuffix("\n")
    if field.count("<style>") != 1 or field.count("</main>") != 1:
        raise ValueError("publication placement")
    field = field.replace("<style>", header + "<style>").replace(
        "</main>", citation + "</main>"
    )
    return {
        "index.html": field.encode(),
        "aeolia.pdf": read("paper/aeolia.pdf"),
        "map.kml": read("map.kml"),
        "coverage.csv": read("coverage.csv"),
        "contacts23.csv": contacts,
        "sites.csv": points,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    for name, content in public_files().items():
        dest = WEB / name
        if dest.is_symlink():
            raise ValueError("linked public file")
        if args.check:
            if dest.read_bytes() != content:
                raise ValueError("stale " + name)
        else:
            dest.write_bytes(content)
    print("Verified public map, 18 simulation links and blank form")


if __name__ == "__main__":
    main()
