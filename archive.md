# What a timing report can establish

For offline replay use `python3 replay_event.py`. It refits all 30 published contact points in a translated plane, rounded to the nearest metre, with timestamps and report identifiers removed. The independent numerical check allows 0.01 km, 0.01 mas and 0.01° against the full projection.

For the full audit run `python3 archive.py` from the project root with Python 3.10+ and [Herald et al., Asteroid Occultations v4.0](https://doi.org/10.26033/ehqs-jp27) at `data/pds.zip` ([direct download](https://sbnarchive.psi.edu/pds4/non_mission/smallbodiesoccultations_V4_0.zip)). The script pins the zip digest, checks headers and counts against the XML labels and joins the March 2024 Asteroid and AsteroidTimes tables on SEQ_NUM. See [counts and fits](data/archive.json) and [projected contacts](data/archive_contacts.csv). Only the asteroid tables enter this test.

## Development · Japan, 7 November 2006

![Measured contact pairs for Kalliope and Linus, each on its own scale](data/archive.svg)

For TYC 1886-01206-1 near 19:48–19:50 UTC, sequence 996 contains eight G/B satellite pairs (OBS_NUM 12–19) and nine D/R primary reports. We fit seven complete primary pairs (22–27 and 31). Row 29 lost ingress to cloud, and 30 lacks measured times. The paper reports eight primary stations. Its station list cannot be matched one-to-one from the published summary. Twelve M/M rows and two P/P predictions supply no constraints. Row counts can overstate the number of independent sites. Rows 4 and 6 repeat an observer and position.

| Reduction | Primary axes km | Linus diameter km | Separation mas | PA east of north |
|---|---:|---:|---:|---:|
| [Sôma et al. 2008, pp. 130–131](https://doi.org/10.1017/S1743921308018875) | 209 ± 40 × 136 ± 26 | 33 ± 3 | 246 ± 11 | 313.8° ± 2.7° |
| Video weight 5, visual 1 | 186.3 × 111.1 | 32.6 | 244.7 | 316.6° |
| Equal weights | 181.8 × 115.9 | 32.9 | 245.9 | 316.7° |

We project WGS84 sites perpendicular to the apparent star, propagate contact times to the fundamental plane by light travel time and subtract PDS cubic east/north motion in Earth radii with hours from 19.8 UT. The satellite includes the tabulated linear relative rates in mas/h, treating RA as tangent east. The scale is 4730.29 mas per 6378.137 km. We use mean sidereal rotation with UTC approximating UT1, reported elevation as ellipsoidal height, and omit higher relative terms. Algebraic least squares fits a free primary ellipse and a satellite circle to centered contacts. No fitted PDS size or separation enters the regression.

The 2.8° PA difference slightly exceeds the published 2.7° uncertainty. Uneven limb sampling, timing quality and fit choices limit agreement. The mean absolute fractional radial discrepancy of the weighted fit, with each contact counted once, is 3.9% for the primary and 9.7% for Linus. The paper found a near-equal double star at about 0.7 mas (about 0.94 km projected), so a single edge can combine two steps. We have no video here to deblend them. This reconstructs a known positive, without validating a detection threshold.

## Why the null gate stays closed

The [independent catalog check](catalog/README.md) looked for a second source of coverage information. Of 12,558 VizieR asteroid light curves, 104 report a duration of at least 241 s. None has the 9,640 points needed to document the packet at 40 Hz. This limits the archived product only.

Of 39,155 rows for 9,645 events, 9,730 P/P and 10 artificial e/f rows are removed. Of 29,415 remaining rows, 22,851 list timing sources, 16,388 supply both uncertainty fields and 7,474 list S/N. None of these fields establishes frame continuity, exposure, clock residuals or dip recovery. The XML defines D and R as contact times. In 10,385 of 10,396 M/M rows the time strings coincide. Even an unequal pair can be an indeterminate dip (sequence 7252). The 42 structured fields lack recording bounds and usable intervals. Unmanaged comments could help locate recordings but cannot on their own demonstrate sensitivity. The D_EVENTCODE label warns that cloud failures are usually omitted. Absence, weather loss, visual misses and predictions never count as clean negatives.

The [local split](data/archive_protocol.txt) was written before inspecting other event outcomes. The withheld 2023 subset covers only the archive's available portion of the year. The structured-window requirement alone abstained on all 1,227 events (3,719 rows), including seven events with satellite codes. All seven escaped false exclusion because the test rejected nothing. There is no empirical error estimate for qualified layouts. These flags are retrospective reports, not independent orbital truth. This tests only archival admissibility. Testing power requires actual time series and blinded recovery.

## Cross-platform replay

The original PDS v4.0 archive SHA-256 ends in `fc169`. In [this independent Linux rebuild](https://github.com/nazeeh111/Second-Shadow/actions/runs/50066425261) the raw bytes, the rounded contact CSV, the SVG and every non-development value of the public JSON matched. The strict check failed because 22 floating-point values differed in the known-event fits. The largest absolute difference was below 2 × 10⁻¹² in the printed units. The video-weighted diameter changed from 32.62018512943545 to 32.620185129435605 km. Both round to 32.62 km.

The [published summary](data/archive.json) stays immutable. The archived [Linux fits](data/linux-fit.json) replace just its development subtree when reconstructing the second known byte string. The entire JSON then has to match the digest shown by the original failed run. The reader accepts exactly those two serializations and requires the same bytes on standard output and disk. It also checks the original ZIP, the public SVG and every de-identified contact exactly. There is no floating-point tolerance in the acceptance rule. A third result needs a separate review even when visually identical.

Use `python3 verify_sources.py --dataset pds --fetch` to replay in a disposable directory. The checker consumes a local `data/pds.zip` first if present. No original station coordinates are copied into the published products. Keep raw data in private working storage.
