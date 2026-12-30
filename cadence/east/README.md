# East Asia · (396) Aeolia · 30 December 2026

**Window closed.** [The first project check](after.md) at 16:56:12 UTC on 30 December found no submitted recordings. The outcome is unknown. Preserve any late returns privately and [check them against the camera roster](reconcile.md). The linked forecast materials describe the original plan.

[Check the terrestrial limit](earth/) for the full analysis interval. A moon can extend a single disappearance. The moving-disk calculation still requires abstention even for an ideal array across Earth.

[Open the map](https://nazeeh111.github.io/Second-Shadow/aeolia30.html) · [Print the two-page map, finder and private log](../../docs/aeolia30.pdf) · [Reference points](../../docs/aeolia30.csv) · [KML](../../docs/aeolia30.kml)

**The requested window was 15:54:45 to 16:00:15 UTC.** On a UTC+8 clock this ran from 23:54:45 on December 30 to 00:00:15 on December 31. Use UTC in every log. The window applied only within 23–25° N, 112–122° E and −100 to 4,000 m above the WGS84 ellipsoid. The [GaiaMoons prediction](https://gaiamoons.imcce.fr/occ.php?p=111934) concerns **DR3 3376075917951396096**. The India prediction later that day is a different star.

**No exclusion deployment qualifies.** The forecast tests a separate secondary drop. Even a complete set of perfect light curves can miss a fully hidden moon. [Decision and proof](decision.md) · [Pre-analysis plan](plan.md) · [Frozen forecast](forecast.json). A precise primary timing or independently confirmed companion signal would still be useful. Refer any shoulder, candidate or ambiguous contact for independent reduction.

**Could the later star help?** The [two-star test](two.md) and [six-page note](note/) show why the answer depends on the period measurement. For at least one of the two events the companion must protrude throughout a ±780 s interval at fixed nominal periods. Including all quoted period ranges cuts the common guarantee to ±442 s. Partial protrusion can still produce one continuous dip. No second site or second clock is specified.

**[December 26 orbit and star checks](ephemeris.md)** · The nine Gaia inputs and the [chart](chart.json) matched. A 29-sample [Horizons replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/51904734362) agrees within the registered geocentric timing and impact tolerances. The two directions differ if the printed angle is read in the same frame. Do not infer a location, retime a station or move the observing window from this comparison.

[Check the 1.08° bearing](bearing.md) · A pair of coordinates inside the printed ranges can reproduce the bearing at the displayed second. Its continuous minimum comes roughly a tenth of a second later. Keep the interval and abstention unchanged.

[One-second JPL and catalogue checks](direct.md) · Both propagated catalogue fits agree with the printed separation. Neither reproduces 1.08° at the printed time. The apparent right ascension is also inconsistent with the specified Horizons convention. Obtain an updated local prediction before travel.

[Check both directions together](frame/) · Applying a common IAU 2006/2000A reduction lets both catalogue fits reproduce all eight displayed coordinates. Neither fit explains the 1.08° bearing at the printed second. Do not shift the path using a difference between absolute apparent positions.

[What one earlier image could establish](resolution/) · For a resolved pair, keep both components of its displacement, their uncertainties and the precise time. A lower bound on distance alone cannot guarantee separate shadows while retaining every candidate. The hypothetical image times in the [six-page paper](resolution/separation.pdf) do not change the recording window or authorize travel. [LaTeX source](resolution/separation-source.tar.gz).

[What two resolved images would tell us](two_images/) · The signed component across the track can constrain a restricted simulation. Two component measurements alone still cannot locate every allowed companion to within 4 km. Keep the complete relative positions and the original calibration. None of the simulated offsets are field coordinates. [Read the seven-page study](two_images/positions.pdf) · [Download LaTeX](two_images/positions-source.tar.gz).

[Rehearse a lost station](https://nazeeh111.github.io/Second-Shadow/coverage30.html) · Switch off an offset in the synthetic two-image example and see whether a distinct position can replace it in time. The [warning study](reserves/) checks every subset and distinguishes advance redeployment from a loss during recording. The field decision stays ABSTAIN.

## Match a camera to both primary contacts

Use the [optional local check](reconcile.md) to connect the clock log and the independently reduced report for each camera. Record the roster, usable intervals and failures before inspecting the signal. Retain every camera, including unreported ones. This checks for a whole usable exposure before, inside and after the primary on one clock. A local timing result cannot certify a null.

## In the field

1. Use the guide to identify the star, nominal crossing and nearby sources. Public marks are **simulated**. Four fall over water. For 112°, 117° and 121° E the map marks possible alternatives at 112.25°, 116.75° and 120.25° E respectively. The coastline screens out open water only. No road, access, weather, permission, horizon or observer has been verified. Survey a safe location privately and recompute its circumstances before use. Never interpret the central crossing time as the start or stop time.
2. Verify linear response, tracking, adequate comparison stars and the dilution from the faint northwestern source. Test ≥40 frames/s, 20–25 ms exposures, ≥90% duty, S/N ≥10 per frame and independently verified absolute UTC error ≤5 ms together. At exactly 40 frames/s the exposure must be at least 22.5 ms. Check blinded recovery in actual recordings. A technical pass alone earns no sensitivity credit.
3. Keep original files, raw timestamps, losses, calibration and any candidate private. Copy the [frame header](../../docs/timing30.csv) and [contact header](../../docs/contacts30.csv) to a private directory. Use event 111934. Follow the [two return checks](decision.md#keep-returns-private). A cloudy, absent, clipped or uncalibrated recording supplies no negative evidence. Do not submit logs, timestamps, hashes or observer locations in public issues.

## When the evidence existed

The [plan push](https://github.com/nazeeh111/Second-Shadow/actions/runs/51589413691) completed at 12:56:51 UTC on December 24 before the four recorded regional jobs. The [forecast](https://github.com/nazeeh111/Second-Shadow/actions/runs/51595799638) passed its public replay at 13:36:31 UTC. The [guide replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/51598997128), [second TeX build](https://github.com/nazeeh111/Second-Shadow/actions/runs/51599035591) and [live and offline browser tests](https://github.com/nazeeh111/Second-Shadow/actions/runs/51599193083) used the same later revision. The last three checks ran concurrently.

Run `python3 -IB cadence/east/history.py` to verify the fixed content and [nine receipts](history.json). Add `--history` for the file appearances and ancestry in a full clone. Add `--live` with GitHub CLI read access while the service retains the records. This establishes the order of recorded work. The calendar, earlier analyses and chart were already known. It does not establish a blind choice of event, a successful observation or outside review.

## Check the packet

Run the [separate numerical readers](decision.md#reproduce-without-private-data) first. From the repository root the following commands compare every public asset with the forecast and source files.

~~~sh
python3 -B -m cadence.east.table
python3 -B -m cadence.east.page
python3 -B -m cadence.east.booklet
python3 -B -m unittest -v cadence.east.test_assets test_public
python3 -B public_packet.py --check
~~~

The [offline observer packet](https://nazeeh111.github.io/Second-Shadow/aeolia30.zip) contains the map, the printed sheet, all reference points, the clock and camera checks, blank forms, the forecast and its local readers. Extract the archive and open `index.html`. The [verification instructions](offline/) include the original ZIP digest, supported commands and failure tests. The [map alone](../../docs/aeolia30.html) also works locally if you save the five linked downloads separately. JavaScript links the selection to the map. All rows, clocks and the field checklist remain readable with scripting disabled. The [browser tests](browser.cjs) run inside [the static guide check](../../.github/workflows/guide.yml).

The [booklet builder](booklet.py) generates the LaTeX and both vector figures. Use `python3 -B -m cadence.east.booklet --engine pdflatex` with TeX Live and Poppler for a second typesetting check. With the original cached Tectonic environment use `--engine tectonic` for the [exact build](booklet.json).

The outline comes from [Natural Earth 1:10m land](https://github.com/nvkelso/natural-earth-vector/blob/9380cca83db5f9aef52d5e762765100745f84b27/10m_physical/ne_10m_land.shp), [public domain](https://www.naturalearthdata.com/about/terms-of-use/). Download the pinned 7,166,824-byte SHP file to a separate folder and pass its path to `python3 -B -m cadence.east.land`. This verifies the SHA-256, reproduces the simplified layer and compares the water classification of each reference against the full source. The map cannot resolve local hazards. See the [Gaia credit and source limitations](../../gaia/README.md).
