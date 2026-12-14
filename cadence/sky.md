# Reading the December charts

**A follow-up on December 23 would need a separate network.** At the 56 simulated German points the target is below 6.2° during that day's local reference windows. The points are over 2,616 km from the nominal cross-track reference. On December 21 all 56 clear the sky screen for the actual 00:36:00–00:40:01 UTC packet. No point earns a probability of detection from altitude alone.

[Protocol](visibility-plan.md) · [Source values](chart.json) · [1,139 simulated intersections](meridians.csv) · [Orbit check](precision.json) · [Map on December 23](https://gaiamoons.imcce.fr/data/predictions/2026/Aeolia/2026-12-23_07h15m30s_Aeolia_GaiaDR3pmGaiaDR3_JPL79.png) · [Map on December 30](https://gaiamoons.imcce.fr/data/predictions/2026/Aeolia/2026-12-30_15h57m13s_Aeolia_GaiaDR3pmGaiaDR3_JPL79.png)

## A difference in printed times changes the limit

The [GaiaMoons table](https://gaiamoons.imcce.fr/occ.php?p=111927) gives 07:15:29 UTC. Its map prints 07:15:29.8. The map filename uses the nearest second. Use the printed value for this separate geographic calculation. For the [four-event geometry](proof.md) keep both conventions and all instants in between. These are two representations of one forecast. The discrepancy is not a model of event error.

At the originally registered table times, every allowed orbit in the period stress test has at least one event with some part of the moon exposed during its whole ±745 s interval. Move only event 1 by any amount in [0,0.8] s. The new ±744 s intervals lie inside the old ±745 s intervals. This proves the same property at ±744 s. At ±745 s use the first small model, 56.82 km relative radius, period 12.49951 h and phase 23.684° from the first ray towards celestial west. Keep this one orbit for all dates. Define the signed margin to complete nesting as R − r − ρ.

| Reference and offset | Margin at original times | Margin using map |
|---|---:|---:|
| December 21, −745 s | +2.389 m | +2.389 m |
| December 23, +745 s | −5.158 m | +0.888 m |
| December 30, earlier, −745 s | +0.736 m | +0.736 m |
| December 30, later, +745 s | +1,774.833 m | +1,774.833 m |

Each value is rounded down to whole millimetres under the specified model. All four map values are strictly positive, so there is a nested instant on every date. This one example proves that 744 s is the greatest common integer half-width. It does not establish a measurable probability of a hidden event or metre-scale knowledge of the positions. The [two evaluations](precision.py) use interval trigonometry with different series. The checker reproduces the original proof too.

For the nominal-period test enlarge the total time budget on each affected pair by 0.8 s. For the previous continuous-period hidden examples, trim the upper phase endpoint by twice 0.8 s divided by the period in seconds, rounded outwards in half turns. Every phase so retained at all intervening epochs remains inside the original sufficient bound at the affected event. The 012 lower bound rounds down to **9.70%**. All eight nominal schedule verdicts, the two-event 12.47 km bound and the ±600 s stress result survive. The main field decision remains abstention.

## Screening the reference crossing

The [calendar](https://gaiamoons.imcce.fr/mainevent) includes multiple geographic zones per event. They do not specify where a high, dark-sky observation will be possible. The table below gives illustrative **meridians** crossing the nominal system track. It includes ocean, rough terrain and potentially inaccessible locations. No secondary position, equipment, passband, observer or local sky condition is assumed. Do not use these as travel instructions. The two December 30 entries in the orbit study concern different stars. Only [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934) is used here.

| December 2026 UTC | Longitude | Approximate latitude | Local reference | Star floor | Sun ceiling |
|---|---:|---:|---:|---:|---:|
| 21 | 8° E | 50.05° N | 00:37:46 | 60.8° | −59.6° |
| 23 | 105° W | 43.83° N | 07:15:54 | 67.3° | −69.2° |
| 23 | 100° W | 43.79° N | 07:15:27 | 67.6° | −68.1° |
| 23 | 95° W | 43.63° N | 07:15:00 | 67.2° | −66.5° |
| 23 | 8° E | 15.86° N | Below horizon | −10.2° | +16.2° |
| 30 | 114° E | 23.85° N | 15:57:49 | 84.1° | −82.8° |
| 30 | 120° E | 23.83° N | 15:57:10 | 87.4° | −88.1° |

The primary screen requires at least 30° star altitude and Sun at most −18°. The sensitivity screen uses 20° and −12°. Both add 0.1° clearance. These are [twilight conventions](https://aa.usno.navy.mil/faq/RST_defs) and study choices. G magnitude 12.9, a 99% illuminated Moon only 19.3° away, and catalog uncertainty still require an actual sensitivity test on December 23.

| Event | Integer longitudes passing the primary test, east positive | Sensitivity test | Extra 8.25° E |
|---|---|---|---|
| 21 | −67 through +69 | −80 through +81 | Both pass |
| 23 | −169 through −34 | −180 through −23 | Neither |
| 30 | +56 through +179 and −180 through −178 | +46 through +179 and −180 through −168 | Neither |

The ranges describe only tested meridians. They do not interpolate coastlines or cover location and path errors between grid points. The [primary implementation](visibility.py) solves a linear fundamental-plane trajectory on a rotating WGS84 ellipsoid. The projection uses the apparent direction of date. The orbit calculation retains the ICRF directions. The longitude is fixed while solving latitude and crossing time. Nominal UTC for a below-horizon solution is a mathematical intersection only.

The nominal interval is from 120 s before to 121 s after the local intersection. In the [USNO solar approximation](https://aa.usno.navy.mil/faq/sun_approx) the angular rate of the Sun in inertial space is below 1.03 degrees/day, by differentiation. Together with Earth's rotation below 361 degrees/day, a rate bound of 0.0043 degrees/s covers the change of either altitude. Each time lies within five seconds of a sample. Apply the full 0.0215° allowance before rounding bounds outwards. The fixed German packet uses its own UTC limits in an additional check at all 56 positions. The greatest discrepancies from a separate [ERFA calculation](verify_sky.c) were below 0.021 s along-track, 0.112 km across, and 0.004° for either altitude. All 2,278 comparisons agreed. These are numerical comparisons of related models. Both approximate UT1 by UTC, omit polar motion and atmospheric refraction and rely on the same printed prediction. Neither bounds actual orbital error, topography, weather, equipment performance or passband dilution.

## Reproduce

From the repository root, use Python 3.14. The first three commands require no network. The last fetches the [pinned ERFA source](https://github.com/liberfa/erfa/tree/9915ba38c9365f8b0738269b8c2ac1fdd5f8dee3), runs its tests and compiles the separate reader in a new directory under .work. It needs Git, a C99 compiler and Bash.

~~~sh
python3 -m cadence.precision
python3 -m cadence.visibility
python3 -m unittest cadence.test_precision -v
bash cadence/erfa.sh
~~~
