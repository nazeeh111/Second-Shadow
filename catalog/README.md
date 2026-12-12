# A long recording can still lack enough samples

[Test plan](plan.md) · [Aggregate results](catalog.json) · [Live source replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/49016899480) · [VizieR B/occ description](https://cdsarc.cds.unistra.fr/viz-bin/ReadMe/B/occ?format=html)

The [NASA PDS timing archive](../archive.md) lacks structured recording bounds. A separate source, the asteroid part of Herald et al.'s **B/occ** catalog at CDS, lists both a duration and the number of light-curve points. Its published sample-count range was known when we registered this audit. We checked the actual rows as a second source of coverage evidence. We queried no observer coordinates or names.

| Index subset | Entries | Duration ≥241 s | Samples ≥9,640 | Both | Most samples |
|---|---:|---:|---:|---:|---:|
| All asteroid records | 12,558 | 104 | 0 | 0 | 6,137 |
| 2024–2025 only | 7,705 | 41 | 0 | 0 | 5,985 |

At the 25 ms maximum allowed exposure and with a separate point for each exposure, an uninterrupted 241 s window requires at least 9,640 samples. The largest entry could represent at most **153.425 s** of such exposures. Even the shorter protected interval of 240 s needs 9,600. For a 20 s clip, 1,122 records have both the duration and 800 points. Meeting either or both necessary conditions says nothing about real frame gaps or the original shutter setting. An archived excerpt or binned series can lose evidence present in a longer original recording.

Using only the calendar date and numbered asteroid produced 827 candidate index entries for 659 distinct keys covering 662 of the 1,227 disclosed PDS holdout events. Three keys each cover two events. One designation lacked a positive numeric identifier. All seven satellite-flagged events had at least one proxy. None passed either full-window screen. The Kalliope development case returned zero proxy entries. A same-day association is not a station match. A difference in calendar day can also hide a real match. **There is no new exclusion or estimate of false-exclusion risk.**

## Reproduce

Use `python3 catalog/test_scope.py -v` offline. Run `python3 catalog/scope.py --fetch --check` for the public source replay. The latter reads the original PDS v4 ZIP, verifying its SHA-256. The only requested VizieR fields are Date, Dur, Np, Num and Seq. The response stays in the ignored local work folder. Each row becomes a calendar date, integer designation, duration in centiseconds, point count and sequential index. The canonical hash covers the sorted rows in compact JSON lines. Server-generated headers and fractional date-time fields do not enter it. A changed version must be evaluated separately.

The first ASU download returned HTTP 404. The successful run checked the [Harvard VizieR mirror](https://vizier.cfa.harvard.edu/viz-bin/VizieR?-source=B/occ/asteroid). The [workflow](../.github/workflows/catalog.yml) tries the CDS endpoint first. It rejects any unexpected columns or incomplete snapshot. The source is Dave Herald and coauthors, *Occultation light curves*, CDS catalog B/occ (2016, ReadMe revision 8 July 2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The table here reports aggregated counts derived from the asteroid index by Second Shadow.
