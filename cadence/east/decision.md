# (396) Aeolia · 30 December 2026 · East Asia

**Do not exclude a satellite on the basis of this event.** No telescope count can reach the per-model 5% ceiling. That conclusion holds even if every point on Earth had a perfect camera. A useful observation could still constrain a primary chord or reveal a candidate companion. The project has no confirmed stations, observing permissions or calibrated field data.

[Registered scope](plan.md) · [Forecast](forecast.json) · [Independent check](check.py) · [Clock proof](check_clock.py) · [Stellar measurements from catalogues](stellar.json)

## A different star and clock

[GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934) uses JPL79 with geocentric closest approach at 15:57:13 UTC and Gaia DR3 3376075917951396096. The 20:37:30 reference used in the [India comparison](../../epochs/) belongs to another star. Neither of the two earlier December clocks is interchangeable with this one.

Use **15:54:45–16:00:15 UTC** on December 30 only inside the WGS84 box 23–25° N, 112–122° E, −100 to 4,000 m ellipsoidal height. Keep extra frames at each end and the original UTC record. A clock set to UTC+8 crosses midnight during this recording. Recheck the event and the actual site before travel. Do not use these times after a revision to the ephemeris, target, domain or time convention.

The [proof](clock.json) covers a single rotating WGS84 ellipsoid, UT1 approximated by UTC and the printed linear track with a common epoch displacement of ±0.5 s. We require 130 seconds before and 131 seconds after every along-track zero and 15 s grid endpoints. The outward range in the table below follows from independent monotonicity and signed tests. It is conditional on the printed parameters.

| Crossing | UTC offset from 15:57:13 | Slack after required padding |
|---|---:|---:|
| Earliest | −17.205322 to −17.205321 s | 0.794678 s or more |
| Latest | +50.347214 to +50.347215 s | 0.652785 s or more |

The two examples at 23° N and 4,000 m use 122° E and 112° E respectively. Each is a mathematical point in the box. Neither need be an accessible site. Delaying the start or advancing the end by one tick violates the corresponding pad. A clock based only on the central meridian gives 15:55:15–15:59:45 UTC, leaving less than 102 s on either side at the limiting points. Solving the inequalities in reverse shows the shorter remaining tolerance reaches its limit between 1.171364 and 1.171365 s of total symmetric epoch shift. This sensitivity calculation provides no measured bound on ephemeris or camera error.

For the independent calculation, let $H$ be the site hour angle, $p$ the position angle and $\delta$ the apparent declination. Put $A=\sin H \cos p+\cos H\sin\delta\sin p$ and $C=\cos\delta\sin p$. With observer cylindrical coordinates $(\rho,z)$ in km and epoch displacement $s$, the along-track zero solves

$$
 X(t) = \rho A-z C+14.95(t-s)=0.
$$

The projected spin speed is below 0.47 km/s, so there is only one root. Longitude increases $A$ in the full time box. At an extremal meridian the signs of the latitude and height derivatives follow from $-(M+h)(A\sin\phi+C\cos\phi)$ and $A\cos\phi-C\sin\phi$, respectively, where $M$ is the meridional radius of curvature. The [standalone reader](check_clock.py) verifies the signs and both bracket ends using rational arithmetic. The [optimizer](clock.py) also gives a looser direct enclosure for the complete box. It bounds the signed distance at each endpoint to avoid combining two different Earth rotation times.

## Why a null is inconclusive

Let $R$ and $r$ denote the primary and companion radii, $a$ the relative orbit radius, $P$ the period in seconds and $u$ the absolute cosine between the orbit pole and the sight line. At phase $\theta$ measured from closest alignment the projected separation obeys

$$
 d^2=a^2\left[u^2+(1-u^2)\sin^2\theta\right].
$$

If $d\le R-r$ for the full search, the companion silhouette stays within the primary disk and a distinct geometric secondary dip is impossible. A station can miss both bodies. A shoulder, fringe, blend or uncertain contact still requires independent reduction. A shared path offset cannot separate two nested disks.

* On the fixed edge-on orbit $a=72$ km, $R=19.7$ km, $r=2.15$ km and $P=14.27$ h converted to seconds, the uniform fraction for full containment over a window of length $T$ is $\max(0,2\arcsin((R-r)/a)/\pi-2T/P)$. There are two alignments per turn. Even over 1,201 s the fraction is between **10.9998285% and 10.9998286%**.
* For the entire 70.23–139.33 km range on that solution, $u\le 0.07$ and $|\theta|\le 0.1$ rad ensure $d^2\le a^2(0.07^2+0.1^2)<(R-r)^2$. Trimming the two arcs for 331 s, including the full one-second range of epochs, gives a lower bound of **5.0775579%** of uniform phases. Worst-phase miss probability is one. Do not apply this whole-range figure to the 1,201 s domain.
* The 16 nominal labels preserve duplicate catalogue rows, both size branches, both DR4 periods and both DR4 diameter conventions. They are not additional observations. The [separate check](check.py) verifies every probability endpoint with sine inequalities, including zero bounds, without calling the generating arcsine routine. No sampling uncertainty enters this obstruction.

A hidden phase is common to the entire array. Multiplying station miss probabilities would count that uncertainty many times. Cloud, noise, finite cadence and uncertain detection can only weaken the ideal experiment in this decision rule. The forecast claims no posterior probability and excludes no solution.

**Additional sensitivity, calculated after the plan.** For the 331 s domain at 139.33 km the exact containment fraction reaches 5% at $u$ between 0.078740591 and 0.078740592. At 70.23 km this threshold exceeds 0.230734233. An independent pole constraint above the larger cutoff would remove this particular obstruction on the specified branch. That alone cannot validate timing, cover other branches or prove a 5% miss bound. A resolved relative position with uncertainty and a propagated orbit could narrow both the phase and the required observing region. A separation range does not locate a companion.

## Field checks

At the catalogue epochs the closest listed source in the verified partitions is about **8″ northwest** of the target. Its G-band flux is about 0.94% of the target's in a 10″ ideal aperture. The ideal 1″, 2″, 3″ and 5″ apertures contain no additional identified entry in those fields. Measure the seeing, drift, comparison stars and dilution at the actual aperture. The [relative offsets](offsets.json) are for the catalogue epochs and omit unseen blends. They do not clear the star as single.

The nine verified [products](files.json) have 520,891 DR3 and 2,286,497 DR4 source rows. The 180″ selections contain 323 and 354 entries. One probable association was retained. The regional search found no matching record in either role of the three pair products or in the multiplicity file. A different partition, an unresolved star or incomplete data could change this. The two linear position fits differ by 0.0600641 km across track. Neither incorporates all systematics, nonlinear motion, annual parallax or uncertainty in the asteroid ephemeris. We made no path adjustment. These data are from ESA Gaia and DPAC. See the [credit and use terms](../../gaia/README.md).

The minimum camera screen is tracked linear video at 40 Hz or faster, 20–25 ms exposure, ≥90% duty, independently verified absolute UTC error ≤5 ms and S/N ≥10 per frame. Require all conditions simultaneously. At 40 Hz, 20 ms alone gives only 80% duty. Test with blinded injections into the same camera and field. Preserve interruptions. A failure, missing observation or unknown sensitivity carries no negative evidence.

## Reproduce without private data

Run from the project root with Python 3.11 or later.

~~~sh
python3 -B -m cadence.east.clock
python3 -IB cadence/east/check_clock.py
python3 -B -m cadence.east.stellar --check
python3 -IB cadence/east/verify.py
python3 -B -m cadence.east.forecast
python3 -IB cadence/east/check.py
python3 -B -m unittest -v cadence.east.test_clock cadence.east.test_forecast cadence.east.test_sources cadence.east.test_stellar cadence.east.test_returns
~~~

For a complete source replay with Python 3.14 and DuckDB 1.4.3, use the [regional workflow](../../.github/workflows/region.yml) with only `east=true` or run `python3 -Bu -m cadence.east.stellar --fetch` and `python3 -IB cadence/east/verify.py --inputs .work/east`. Budget about 1 GB for raw data. The second reader uses a wider first cut and independently computes the angles, counts, fluxes, uncertainty and offsets. The [first inventory](https://github.com/nazeeh111/Second-Shadow/actions/runs/51590502813), [field analysis](https://github.com/nazeeh111/Second-Shadow/actions/runs/51592639260), [independent replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/51593291713) and [unit check](https://github.com/nazeeh111/Second-Shadow/actions/runs/51595137952) were public before the event. A different page or data object blocks the pinned comparison.

## Keep returns private

Copy the timing header from `field/frames.csv` and the contact header from `cadence/field23/contacts.csv` into separate files under an ignored `private/` directory. Write **111934** in the event column. Use UTC on December 30, and only the East Asia box. Keep rows for every camera, loss and candidate. Supply the [audited contact fields](../../field/primary-plan.md) only for a primary with two contacts. The survey bound must include the true WGS84 position. Select an independent reducer before scoring. Never post a private file, hash, local timestamp, name or position.

~~~sh
python3 -B -m cadence.east.returns timing private/frames30.csv
python3 -B -m cadence.east.returns contacts private/contacts30.csv
~~~

Timing is a prerequisite only. Contact residuals include one shared clock offset for the midpoint and none for the duration. A verified late contact pair may still be scored without assigning secondary credit. Use `--private-detail` only for a local per-camera comparison. Exit status 2 calls for inspection of the file, timing or candidate. Keep partial and ambiguous records. Without independent measurements the primary residual is undefined and field validation remains pending.
