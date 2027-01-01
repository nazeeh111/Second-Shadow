# When is a second date worth pursuing?

**No deployment or field exclusion.** For the five January 2027 [calendar marks](plan.md), only the **6 January 00:07 and 05:40 UTC** pair survives the widest shared period range, both scale boxes and a hypothetical 5° bound on all pairs of sightlines. Drop either date and no surviving pair passes that same screen. At 30° none passes. These are test intervals around calendar minutes. They do not locate the shadow, identify the stars or establish the times from a station.

## What one date cannot do

We used the two [Gaia DR4 satellite tables](../../gaia/) and the [Gaia analysis](https://arxiv.org/html/2612.04628v1) under the [predeclared scenarios](plan.md). The rotation pole in the selected physical model is (67°, 13°). The free-plane test below additionally admits an edge-on plane. This relaxation is a sensitivity question. It confers no Gaia probability on other poles. Under equal albedo, with area-equivalent radius 32.639 km and satellite-to-primary radius ratio k, divide the tabulated radius by √(1+k²) to obtain primary radius R. We test separation sR as a circular orbital scale. Neither branch provides an oriented position.

| Mean branch | s | k | Primary radius | Moon diameter | Orbit scale |
|---|---:|---:|---:|---:|---:|
| 1 | 7.65 | 0.1854 | 32.09 km | 11.90 km | 245.50 km |
| 2 | 9.01 | 0.8808 | 24.49 km | 43.15 km | 220.68 km |

A whole satellite disk lies inside the projected primary when the direction of its center makes an acute angle at most **α = arcsin((1−k)/s)** with the undirected sightline. This uses parallel rays and opaque circular disks. In an allowed edge-on plane through a reference ray, take one uniform phase for all stations. In degrees, at least

$$\max\{0,(\alpha-\gamma-360H/P)/90\}$$

of the phases keep it contained for the whole interval. Here H is the half-width and P the common period in the same units. The ray may move by γ from the reference. This follows by shrinking the two conjunction intervals by the maximum orbital sweep and direction change. With H = 240 s, P about 35.999 h and γ = 0.2°, branch 1 gives **at least 5.82885343%** (6.05107565% at zero drift). An aligned phase can hide the moon with certainty. Even perfect recording in that interval at arbitrarily many sites cannot satisfy a 5% separate-dip criterion over the entire declared family. For branch 2 the bound at 0.2° is zero, which settles nothing.

## Why the two brightest dates do poorly

Let β = arcsin((1+k)/s). Overlap or tangency requires distance to the sightline axis at most β. For center gap g, two half-windows H and one unknown period between Pmin and Pmax, all possible accumulated angles fill

$$[360\max(0,g-2H)/P_{\max},\quad 360(g+2H)/P_{\min}].$$

Measure the minimum distance d to **any** multiple of 180°. This includes interior coincidences. If each date had even one instant of contact, the triangle inequality for undirected unit vectors would give d ≤ 2β + δ, where δ bounds the angle between any two relevant rays. Thus **δ < d − 2β** ensures that at least one entire window is disjoint. For the free-plane family this threshold is sharp using only a direction cap. At the minimizing times choose the orbit plane to contain the reference axes and put the two rays toward each other along the shorter arc, within β of the respective satellite directions. Constant rays so constructed realize contact at both dates whenever the nonnegative cap permits it. Equality never earns a guarantee.

At the widest period stress (the printed period ±3.927 h) and worst scales, the 5 h 33 min pair AB gives d above 48.84035° and the allowable total angle has its boundary between **18.46759997° and 18.46759998°**. For 0.2° errors on both central directions, a central angle strictly below 18.06759997° suffices, conditional on those errors bounding the entire windows. At a 5° total cap even a 2,928 s half-width clears the geometric test. The next second fails it. AC has a negative margin at zero cap. The other eight pairs admit a half-turn coincidence, including **AE**, the brightest pair. Failing this sufficient test says nothing about a particular known geometry.

## Reproduce or transfer

From the repository root use Python 3.12 or later. The first two commands check the target against [the public result](screen.json). The catalogue counts require the two original Parquet files in a private directory and DuckDB. The source readers verify their hashes before use.

~~~sh
python3 -B -m cadence.hamburga.screen
python3 -B -m cadence.hamburga.check
python3 -B -m unittest -v cadence.hamburga.test_screen
python3 -B -m cadence.hamburga.budget --pair AB --cap 5 --half 240
python3 -B -m cadence.hamburga.budget --custom 21600 110000 140000 7 0.25 --cap 4
python3 -B -m cadence.hamburga.screen --gaia gaia
python3 -B -m cadence.hamburga.check --gaia gaia
~~~

The five custom arguments are the gap, minimum and maximum period in seconds, minimum s and maximum k. The budget solver inverts both adjacent half-turn inequalities. It rounds inward, reports whether the next second is ruled out, and withholds equality. The sine bounds use directed fixed-point arithmetic. A second reader checks inverse angles with rational alternating sums, tests possible half turns in elapsed time and independently joins the original tables. Entries for angles and percentages in the result are pairs of outward-rounded integers divided by 100,000,000.

The join retains 719 physical rows and 1,200 signal rows across 718 objects. Of 1,438 branch slots, 988 have paired means. Crossing slots with signals gives 2,402 combinations, of which 640 lack a pair. The single-epoch test obstructs 615 and leaves 1,147 unresolved among the rest. At least one obstruction occurs on 366 objects. Another 127 have tests without an obstruction and 225 lack a resolved test. These are conditional screens, with correlated signals and no population interpretation.

## What would change the decision

Obtain authenticated predictions with star identities and time-dependent directions, the path and its uncertainty, and a defensible bound on orbital phase drift. The optional reader accepts a saved geocentric [Horizons](https://ssd-api.jpl.nasa.gov/doc/horizons.html) response via `python3 -B -m cadence.hamburga.horizons RESPONSE.json`. No verified response was available for this release. Geocentric and coplanar comparisons are withheld. A calendar minute alone cannot justify a map or travel. Even after a geometry pass one needs feasible land sites, shared path errors, stellar multiplicity, actual cadence and clocks, diffraction, blinded sensitivity calibration, weather and independently replayed joint usable coverage. No January recordings or negative evidence enter this calculation.
