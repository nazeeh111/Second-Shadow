# A second night for (396) Aeolia

**23 December 2026, 07:12:45–07:18:15 UTC.** This 330-second supplement applies only within 43–45° N, 95–105° W and −100 to 2,500 m WGS84 ellipsoidal height. It concerns Gaia DR3 **3379109745411574528**. Keep the [first forecast](../forecast.json) and both original clock windows unchanged.

[Web map](../docs/aeolia23.html) · [One-page log](../docs/aeolia23.pdf) · [Geographic overlay](../docs/aeolia23.kml) · [All samples](../docs/aeolia23.csv) · [Plan](north-plan.md) · [Calculation](north.json) · [Independent check](north_check.py)

The [GaiaMoons table](https://gaiamoons.imcce.fr/occ.php?p=111927) gives 07:15:29. The [printed chart](https://gaiamoons.imcce.fr/data/predictions/2026/Aeolia/2026-12-23_07h15m30s_Aeolia_GaiaDR3pmGaiaDR3_JPL79.png) gives 07:15:29.8. A [new comparison](https://github.com/nazeeh111/Second-Shadow/actions/runs/50697992808/job/156440140785) and a [repeat with unit and page checks](https://github.com/nazeeh111/Second-Shadow/actions/runs/50700107014/job/156446772212) matched the archived star, table time, JPL79 elements, lunar conditions and both solution pairs. The public page digest at 00:00:49 UTC on 21 December was `4d475998b4d13c8b388500da3fa7b851c5e87a8e1aec1ad1313988c8a8b672f9`. Check for later updates before use. If the target or prediction changes, stop and recalculate. A table check cannot certify a physical path or the contents of a separately hosted image.

## What to do with a recording

The [regional Gaia comparison](field23/) found no additional catalogue entry within 10″ in the selected partitions. The DR3 and probable DR4 projections differ by 1.34 km across the track. Check each aperture locally. Do not recenter the path or assume that the star is single.

Use a tracking telescope with linear, unsaturated video, an independently verified UTC reference and comparison stars. Require at least 40 Hz, 20–25 ms integrations, at least 90% duty, absolute clock error at most 5 ms and signal-to-noise at least ten per frame. These are screening conditions, with no assumed aperture guarantee. The nearly full Moon is 19.3° from a G=12.9 target. Check the current image, dilution, background and target identity. Test blinded signals on the same equipment and sky. Protect the original video, clock and shutter evidence, and verify site access and conditions separately.

Every point is simulated at zero height. At 105°, 100° and 95° W the preliminary crossings round to 07:15:54, 07:15:27 and 07:15:00 UTC. The alternatives at 104.75°, 100.25° and 95.25° W require fresh local calculations. A meridian cannot replace a recording. The coordinates sample only the system reference line. Actual chords depend on unresolved errors and the physical orbit. A shared orbital phase applies to all stations. Neither a separation range nor a relative phase supplies a unique sky position.

**ABSTAIN.** Preserve and refer every candidate, shoulder, uncertain blend or anomalous duration for independent reduction. Clouded, incomplete or uncalibrated records give no negative evidence. Do not score this target using the 21 December scripts. In the [joint calculation](README.md) the two dates help at the nominal periods, but the wider period stress test admits a phase interval exceeding 13% with containment on both nights. This is a conditional counterexample, without a posterior probability or an instrument model. A real decision needs independent astrometry and calibrated station coverage.

## Private timing log

Use a new copy of the [blank header](../docs/timing23.csv) in an ignored `private/` directory. Follow [the timing columns](../field/frames.md) with `LOCAL` as every ID. Supply one continuous camera log, no coordinates or names. Record each flagged frame. Seal the log before examining the signal. Save its commitment with an independent holder. Never publish a completed file. Exit status 0 means the log passed the timing screen only. Exit status 2 means the timing screen failed or the file could not be read. A readable failed log still prints the reasons. Neither status grants negative evidence.

```sh
python3 -B -m cadence.north_frames private/returns-23-clock.csv
```

The residual offset is shared. It therefore cancels in spacing. Let V be the 330 s recording duration, m the reported midpoint, e the lower exposure bound, r the per-frame timing radius and u one common offset. At fixed u the shortest guaranteed open time within the interval equals

    max(0, min(V, e, m + u + e/2 − r, V − m − u + e/2 − r)).

The pair gate first ensures that exposures cannot overlap. Clipping the shortest exposure at both jitter extremes gives the formula. Between entries and exits of positive support, each term is either zero or a minimum of affine functions. Their sum is concave there, so testing each boundary and both extremes of the allowed common bias suffices. We also require light at each recording endpoint for every common bias, using the union of the bias intervals in which some frame is guaranteed to cover that instant. This timing check does not establish optical performance.

## Why this is the shortest interval on the declared clock grid

Use elapsed UTC t relative to the printed epoch and a fixed epoch correction d anywhere in [−0.8, 0] s. On the rotating observer plane let E and N be east and north coordinates in km and p the printed position angle of 1.10°. The signed along coordinate is

    X(t,d) = E(t) cos p − N(t) sin p + 14.71 (t − d).

The instant of along-track alignment satisfies X = 0. The station's projected speed is below 0.47 km/s, so the root is unique. Its time can be computed even if the site misses every body. [Interval iteration](north.py) encloses the UTC roots throughout the entire box in 07:14:57.822566–07:15:55.610569. Intersecting with each successive image of the bracket preserves every root. Both chart times are included. The required margins are 130 s before and 131 s after crossing. Round the start down and stop up to the nearest 15 s. Using the zero-height 100° W ray alone at the printed epoch would give 07:13:15–07:17:45.

The [second proof](north_check.py) checks the signs at four instants directly. With an admissible start S and stop T every root must lie between S+130 s and T−131 s. The upper bound on X at the first instant is −29.93 km and the lower bound at the second is +79.402 km. Move the start 15 s later and the lower bound becomes +93.051 km at 43° N and 95° W. Move the stop 15 s earlier and the upper bound becomes −39.0075 km at 43° N and 105° W. Both challenges use the table epoch and −100 m ellipsoidal height. These mathematical points demonstrate necessity for the entire box. No team is assigned there. At the table epoch both witnesses use a common timing correction. The eastern crossing occurs no later than 07:14:59.153639, the western one no earlier than 07:15:53.240622. Their separation plus the two margins already requires 315.086983 s even without rounding. On the declared grid 330 s is optimal.

Sky screening uses the [same altitude model](sky.md) at 34 samples over the entire common interval for every illustrated point. We reserve 0.0215° between samples and round each limit outwards to 0.01°. All 14 pass the nominal 30° star and −18° Sun screen. The proof concerns printed inputs and the specified region only, with UTC standing in for UT1. Unmodeled physical errors may exceed all stated allowances.

## Reproduce

Run from the project root under Python 3.14. The checks below leave the published files intact. They need no network.

```sh
python3 -B -m cadence.followup
python3 -B -m cadence.north
python3 -IB cadence/north_check.py
python3 -B -m cadence.north_table
python3 -B -m cadence.north_page
python3 -B -m unittest -v cadence.test_followup cadence.test_north
```

To compare current fields use `python3 -B -m cadence.followup --fetch`. For a fresh print build use `python3 -B -m cadence.north_page --engine pdflatex` with TeX Live and Poppler. The exact offline build uses `--engine tectonic` with cached fonts and packages. The source is [north.tex](north.tex).
