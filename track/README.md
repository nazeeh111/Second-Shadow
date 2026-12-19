# Is the printed Aeolia track precise enough to choose a 1 km strip?

**No.** Even holding the printed star direction fixed, projecting the formal JPL orbit ellipse across the track gives a semi-width of **1.44 km**. The printed positions of the star introduce separate ambiguity. The December 17 Horizons result uses **JPL79**, the same solution number as GaiaMoons. This checks the scale and consistency of the forecast. It provides no new observation. Do not move a station or retime a recording from this comparison.

[Plan before acquisition](plan.md) · [Geocentric request](https://github.com/nazeeh111/Second-Shadow/actions/runs/49966877499) · [Numerical samples](horizons.json) · [Full comparison](comparison.json) · [Frozen chart inputs](../event.json)

## December 19 follow-up

The [single public request and independent metadata checks](https://github.com/nazeeh111/Second-Shadow/actions/runs/50504485763) ran against [this revision](https://github.com/nazeeh111/Second-Shadow/commit/1e42dc9b9f2f762a30adc83c585b437e883b0c56). A local request was blocked before reaching Horizons. The subsequent public workflow read only geocentric and public metadata. It compared the complete timestamp and decimal strings in every retained row.

| Service | UTC on December 19 | Result | Raw SHA-256 |
|---|---|---|---|
| [Horizons](https://github.com/nazeeh111/Second-Shadow/actions/runs/50504485763/job/155834866592) | 15:23:29 | JPL79, DE441, eleven timestamps and all 110 numerical entries matched | `b8bcd8ec34f51aafb7965efd873f4a15a2d93aad1a374fce91a93fd164934e09` |
| [DataCite](https://github.com/nazeeh111/Second-Shadow/actions/runs/50504485763/job/155834866789) | 15:23:32 | Version DOI, article title and year matched | `c99f110acbaa2bce49814a162d9dc8656a18a8ba99ca52b0ecf6c257d8056474` |
| [GaiaMoons](https://github.com/nazeeh111/Second-Shadow/actions/runs/50504485763/job/155834866772) | 15:23:37 | Selected printed fields present, no recognized update warning | `14829d1647dc44ebf5e2649616a42902068932de20d33459182b06c4546e7764` |

The [checker](freshness.py) checks presence of text on the prediction page. It cannot detect every change to a chart or certify the absence of a more recent event. Neither the original [German forecast](../forecast.json) nor the [US timing supplement](../regional/) has operational clearance. Recheck each site's own prediction before observing.

## Conditional comparisons with the chart

Use the printed closest approach of 1.906″ at 2.2023 au, or 3,044.386 km in the chart calculation, and 00:38:16.2 UTC on December 21. Negative distance differences mean a smaller geocentric impact parameter. Negative time differences mean earlier. No entry gives a local correction. The regional positions are linear tangent-plane extrapolations of the [available catalog fits](../field/README.md). They omit parallax and possible orbital motion. Their shared observations rule out treating them as independent estimates.

| Assumed line of sight | Impact difference (km) | Time difference (s) |
|---|---:|---:|
| Printed ICRF direction | −0.903 | −0.1175 |
| Regional DR3 fit | −0.588 | −0.029 |
| DR4 probable association | −4.443 | +0.383 |
| DR4 other candidate, flagged astrometry | +74.192 | +36.353 |

The nominal projected speed is 14.496 km/s versus 14.50 km/s printed. The difference in closest approaches for the two DR4 assumptions is about 79 km. Even the DR3 and probable DR4 choices differ by 3.85 km, more than the diameter of a 1 km half-width detection core. No probability attaches to these alternatives. The second DR4 candidate is faint, flagged and possibly spurious. These figures cannot establish that a ±10 km path bound holds or fails in the sky. They cannot identify the occulted source, a satellite position or the distribution of the path error. The [observation window](../OBSERVE.md) and abstention stand.

## Two calculations

The [Horizons observer table](https://ssd.jpl.nasa.gov/horizons/manual.html) gives a geocentric, light-time corrected direction in ICRF coordinates (quantity 1) and a range (20). Let $r_i$ be its position vector in kilometres. For line of sight $s$, [one calculation](compare.py) uses the two coordinates along its east and north unit vectors. The [second calculation](independent.py) uses $r_i-(r_i\cdot s)s$ in three dimensions. Both join successive samples by straight lines and minimize norm over the whole polyline. The catalog offsets are inverted as gnomonic coordinates. Neither calculation uses apparent-of-date angles in an ICRF subtraction. Neither includes Earth rotation, a station, differential light time to the station, primary reflex motion or an occultation fit.

For unit cross-track direction $n$ drawn perpendicular to the minimizing segment, project $n$ onto the local east and north basis at each asteroid sample. With components $x,y$, angle $\theta$ from increasing right ascension towards north, and axes $a,b$ in radians, the formal half-width at range $R$ is

$$
 R \sqrt{a^2(x\cos\theta+y\sin\theta)^2+
         b^2(y\cos\theta-x\sin\theta)^2}.
$$

The [JPL Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html), Observer Table, Specific Quantities, item 37, **Theta** and its diagram, defines the positive direction from increasing RA toward increasing declination. In the basis above the major direction is $(\cos\theta,\sin\theta)$. A sign error preserves the area and both coordinate projections. At the printed direction it would give 1.702 km at 00:38 instead of 1.444 km. A signed test at 45° distinguishes these cases.

At both bracketing epochs the axes in quantity 37 are 6.69 and 0.66 mas with $\theta=-6.273^\circ$. The projections along east and north are consistent with the more coarsely printed 7 and 1 mas in quantity 36. The semi-major axis itself spans 10.69 km. The across-track half-width is 1.444 km. The quoted three-sigma ellipse is a model of the asteroid's formal uncertainty. Its errors are common to all stations. It is neither a hard bound nor a calibrated detection probability. It omits star uncertainty and may miss systematic errors. The recorded axis rounding allowance holds the chosen direction fixed.

## What the digits support

Assume ordinary rounding to the last printed digit. One Horizons **sample** can move by at most $\epsilon=0.005752$ km from angle and range rounding. We use the sum of the two angle errors in radians times an upper range, plus the range error. The same bound holds at any fixed time on the interpolant by convexity, and therefore for the minimum distance. Each other segment in these four comparisons is farther by more than $2\epsilon$. Over a 60 s interval the velocity can change by at most $u=2\epsilon/60$. At the unperturbed minimum distance $b_0$ and speed $v$, the change in the perpendicular-foot time is bounded by

$$
 \frac{b_0u+\epsilon(v+u)}{(v-u)^2}.
$$

This follows from orthogonality of the nominal displacement and velocity. The shift is below 0.0033 s for each line of sight and cannot reach a segment endpoint. Removing alternate samples changes the interpolated minimum by under 0.0004 km and 0.0003 s. The largest residual at an omitted point is below 0.0047 km. These last comparisons do not bound the error of replacing a continuous ephemeris by segments.

Separately, half a printed unit in the chart's range and closest approach permits up to 0.868 km of variation in their product. The printed stellar right ascension and declination have half-steps of 0.75 and 0.5 mas, giving a conservative combined bound of 1.997 km on the projected minimum at fixed tabulated asteroid positions. The chart's printed time has a half-step of 0.05 s. These are sensitivity calculations on printed inputs. They do not bound unmodeled astrometry or apportion the differences in the table.

## Before observing

The [GaiaMoons prediction](https://gaiamoons.imcce.fr/occ.php?p=111926) and [frozen inputs](../event.json) should agree before the field sheet is used. Read the provider's current chart at the actual observing location. Keep the coordinates private. A script can flag changes on the public event page. It cannot validate the map tiles, a different feed, a topocentric prediction, the star identification or the instrument.

Run either of these at the repository root. The first makes one request to the fixed public event URL, without any station details. The second checks the original bytes of a separately acquired HTTP response offline. A browser's re-saved page may have different markup.

~~~sh
python3 -B -m track.freshness --chart
python3 -B -m track.freshness --chart-file private/response.html
~~~

**Stop on any change or failed check.** Exit code 2 means the reference is unconfirmed. Keep the original forecast. Check with the provider and review the prediction separately before using the packet. Never update the expected hash just to make a changed page pass. Success means only that the public page matches an earlier response. The answer to the exclusion question stays ABSTAIN in either case.

The [reader](chart.py) compares values within their own table rows. It checks the prediction identifier, nominal time to the whole second printed on that page, source, stellar directions, magnitude, drop, angular geometry, signed speed, distance, RUWE, primary diameter and both alternatives for the period, separations and diameter, including their displayed uncertainties and signal-to-noise ratios. The page presents two distinct numerical sets. Each occurs twice among the four frozen entries. Repetition does not imply extra probability. The decimal 0.2 s in the chart time comes from the accompanying prediction map. The HTML check cannot independently confirm that digit. A separate digest covers the entire response including additional markup, alongside the hashes for the frozen event and forecast.

| Check on December 19, 2026 UTC | Result | Public run |
|---|---|---|
| 15:23 | Earlier identifier screen and all 11 Horizons rows | [First receipt](https://github.com/nazeeh111/Second-Shadow/actions/runs/50504485763) |
| 22:32 | Same HTML digest and same JPL79/DE441 samples | [Repeat](https://github.com/nazeeh111/Second-Shadow/actions/runs/50548329002) |
| 22:40 | Complete digest and table comparisons including both diameter branches | [Chart-only run](https://github.com/nazeeh111/Second-Shadow/actions/runs/50549077307/job/155973849088) |

All three chart responses had SHA-256 `14829d1647dc44ebf5e2649616a42902068932de20d33459182b06c4546e7764`. The response contents are outside this distribution. The [tests](test_chart.py) alter individual rows, including a speed sign and a column exchange, leave stale values elsewhere in the page and reject an otherwise matching reconstruction. The manual workflow's chart setting skips the Horizons request. The all setting also checks the ephemeris samples and published citation.

## Reproduce or check a newer ephemeris

Run from the project root with Python 3.14. The first three commands are offline.

~~~sh
python3 -m track.compare
python3 -m track.independent
python3 -m unittest track.test_source track.test_compare -v
python3 -m track.source --fetch .work/track/new.json
python3 -m track.compare --raw .work/track/new.json
~~~

The last two commands require a new path and use only one [NASA/JPL Horizons API](https://ssd-api.jpl.nasa.gov/doc/horizons.html) request. Follow the [one-request policy](https://ssd-api.jpl.nasa.gov/doc/index.php). No user coordinates are sent. Compare the numeric rows and solution identifiers. A new HTTP response can have a different digest because its generation time changes. The response digest identifies the raw input from the public run. The numerical sample file also has its own digest. The raw response is outside the distribution.

**Acquisition deviation.** The plan called for one request. Two local connection attempts failed before reaching the service. Three serial public requests followed, one per workflow run, to resolve parsing differences. Only the [third response](https://github.com/nazeeh111/Second-Shadow/actions/runs/49966877499) supplies the eleven samples. No partial rows were combined or selected by value.

The [first attempt](https://github.com/nazeeh111/Second-Shadow/actions/runs/49966531723) rejected API version 1.2 because the current documentation lists 1.3. Its change log adds documentation for the time scale. The [second](https://github.com/nazeeh111/Second-Shadow/actions/runs/49966707568) rejected minute labels where seconds had been requested. The reader now accepts versions 1.2 and 1.3 and requires either exact minute labels or the same epochs with zero seconds. No sample, target, reference frame or decision criterion changed. Any materially different result belongs in a new review. Keep the frozen packet for its original test.
