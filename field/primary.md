# Did the primary arrive early or late?

The [frozen forecast](../forecast.json) asks for an observed primary chord midpoint minus the local crossing time. The [timing rule](primary-plan.md) was published [before the event](https://github.com/nazeeh111/Second-Shadow/commit/e9ca629b125df2caaedb6bf7227eab2b3e3613d8). The crossing time comes from the printed barycentric chart. A residual can include a real offset of the primary from the barycentre. Chord geometry, clock, orbit, stellar position and Earth orientation can all contribute. This comparison cannot distinguish them.

**Keep the whole reduction private.** Do not enter a name or address. A time and residual can still identify a site. Keep photographs, original time tags, verified UTC offset, location and all run logs on a private system. Before viewing the target signal, record the usable intervals and seal the [frame log](frames.md). Check the chart and target identity, resolve blends and obtain an independent reduction. Save interruptions and unresolved dips even on a lost or partial recording.

This file only scores the primary. Always file the separate [observer return](../RUN.md#observer-returns) for the planned German stations. Report an ambiguous or candidate dip for independent reduction regardless of timing completeness. The [US supplement](../regional/) is exploratory and grants no German coverage. No row submitted to this program can exclude a moon.

## Private operator steps

From the checkout root, run the blank form first. It must report zero records, zero scored timings and a null timing summary. No observation is inferred from an empty form.

```sh
python3 -B -m field.primary field/primary.csv
python3 -B -m unittest -v field.test_primary
```

Copy [primary.csv](primary.csv) to a new file called `private/returns-primary.csv` on your own machine. Preserve the column order. Use one row per camera and keep the original run log as a separate document. Never post this file. The default command reports counts. Run the second command only on a private terminal with logging disabled.

```sh
python3 -B -m field.primary private/returns-primary.csv
python3 -B -m field.primary private/returns-primary.csv --private-detail
```

| Columns | What to enter |
|---|---|
| camera | Unique anonymous code, 1 to 48 ASCII letters, digits, hyphens or underscores, beginning with a letter or digit |
| primary | `two_edges` for an independently checked pair, `partial` for incomplete or unverified contacts, `no_primary` for a reviewed absence, `unclear` for ambiguity, `loss` for an unusable series or `missing` for a known camera without a series |
| secondary | `candidate`, `ambiguous`, `unassessed` or `no_candidate`. A flag survives even on a lost series. A missing or unassessed series earns no credit. |
| window | `DE` or `US` according to the selected observing interval. This label cannot move the prediction. |
| lat_N, lon_E, height_m | Surveyed WGS84 latitude and east longitude in signed decimal degrees, ellipsoidal height in metres. The supported height range is −1000 to 10000 m. |
| survey_m | Nonnegative radius in metres covering survey, site and coordinate rounding error in Earth-fixed space, at most 10000 m |
| usable_start_utc, usable_end_utc | Conservative UTC bounds on continuous usable data around both contacts. After a gap, enter only the verified segment containing the pair. |
| D_min_utc, D_max_utc | Earliest and latest disappearance time on the corrected camera clock, including all errors except the single offset below |
| R_min_utc, R_max_utc | Corresponding reappearance bracket. It must begin strictly after the disappearance bracket. |
| shared_us | Absolute residual offset bound shared by both contacts in whole microseconds. Include drift and noncommon errors in the two brackets. |
| audited | `yes` only after independent checks of identification, contacts, uncertainties, survey and usable interval |

For every state except `two_edges`, supply only the first four fields and twelve empty fields. Use complete UTC timestamps on 21 December 2026 such as `2026-12-21T00:37:45.100000Z`. Keep up to six fractional digits. Round time bounds outwards and the usable span inwards. A bad row blocks the comparison. Preserve any possible signal for review before correcting it. A verified pair can be timed entirely outside the nominal window on the event date. Private output reports whether the usable segment overlaps that window and whether both edges fall inside. A gap before both contacts does not change the residual.

## Reading the result

The private times are integer microseconds from 00:38:16.200000 UTC, except the duration and signed residual, which are differences in microseconds. A positive interval is late, a negative interval early. An interval containing zero is unresolved. The reported counts do not imply independent trials or a confidence level. The code trusts an independent audit. It cannot authenticate a file, estimate a light curve or validate a site.

**Worked simulation.** The test uses 50.05325° N, 8° E, 0 m and a 3 m survey bound. For invented contacts at 00:37:45.110000–45.130001 and 00:37:47.750001–47.790001 UTC with 4 ms common error, the midpoint is between −29.774000 and −29.735999 s from geocentre. The duration is 2.620000–2.680001 s, independent of the common offset. The residual is +44 to +38,468 μs relative to the unrounded crossing computed from the printed chart. The chart has limited precision. No real contact is asserted.

## Why the interval encloses the model

The [interval calculation](crossing.py) uses a bounded sine series and integer square roots from the [US calculation](../regional/bounds.py), with signed products and quadrant reduction. The frozen speed is −14.50 km/s. With E and N denoting east and north coordinates, its root is the fixed point of (N sin PA − E cos PA) / 14.50. The chart marks this nominal crossing even for a station that misses the disk.

For the supported sites the Earth-fixed norm, including survey allowance, is below 6420 km. The projected rotation speed is below 0.47 km/s, so the root is unique and lies within ±450 s. Start with this range. At each step, rotate the nominal site over the entire current interval and pad its along-track projection by the survey radius. Projection onto a unit vector cannot increase a displacement. Divide by the speed, round both endpoints outwards to integer microseconds and intersect with the preceding interval. Each intersection still contains every possible root. Stopping early can widen the result. It cannot create precision. These intervals enclose arithmetic and declared measurement bounds only. They omit the unknown physical forecast error.

Tests exercise all 56 simulated positions, the US box corners, 42 global sites at three projected offsets, and the shared clock term at joint interval corners. The public result suppresses IDs, locations, timestamps and residual magnitudes. Small counts can still be sensitive. Release them only under an appropriate sharing agreement.
