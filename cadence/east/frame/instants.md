# Which instant can have a bearing of 1.08°?

A short interval **before** 15:57:13 UTC on December 30 can reproduce the printed bearing, separation and all eight sky coordinates together. The model's nearest point is **after** that second. A bearing taken at a nearby sample and one taken at the minimum can therefore lead to different conclusions. This is a consistency test with no observed timing residual.

[Registered diagnostic](https://github.com/nazeeh111/Second-Shadow/blob/7d0f4be1abee2cd11a09ab4dc95b9fb75c67f050/cadence/east/frame/time-plan.md) · [Full record](instants.json) · [Rational calculation](instant.py) · [Independent reader](check_instant.py) · [Observer packet](../)

## Fixed inputs

Take the [three geocentric rays](../direct-rays.json) from the archived JPL79 calculation. For the asteroid and each of two fixed proper-motion star fits use the [paired apparent positions](README.md) with the same IAU 2006/2000A rotation and finite-distance deflection for the asteroid. Keep the DR4 association conditional. These two fits share observations. The printed star alone permits other directions, including [a synthetic example](README.md#can-rounding-conceal-a-compatible-bearing) that matches the angle at the printed second. The time intervals here apply **only to the named fits**.

The clock origin is the printed second. The signed offsets in the table are milliseconds. The first two columns give the angle-bin crossing times to the nearest microsecond in the plane. The witness is one **illustrative** integer millisecond used to re-evaluate both rays on the sphere. The minimum is for angular distance in the plane, with no Earth rotation, site displacement, orbit fit or range rescaling.

| Star | Enter 1.085° | Leave 1.075° | Witness | Spherical separation at witness (mas) | Bearing there | Time of minimum | Bearing at minimum |
|---|---:|---:|---:|---:|---:|---:|---:|
| DR3 | −47.223 | −44.411 | −46 | 151.63096 | 1.08065° | +8.356 | 0.88733° |
| Probable DR4 match | −35.351 | −32.538 | −34 | 151.66806 | 1.08020° | +20.248 | 0.88732° |

Either example fits rounding to a whole second. The intervals do not overlap. The separation stays inside the 151.5–152.5 mas bin across each interval. Each astrometric or apparent coordinate stays inside its display bin by over one fifth of the half-width. Right ascension uses ±50 µs of time and declination uses ±0.5 mas. We used the archived astrometric positions and linear changes in both apparent directions. The star's astrometric direction is constant on these segments.

The shortest interval from leaving the angle bin to reaching minimum distance exceeds 52.76 ms in the first case and 52.78 ms in the second. A tolerance of 50 ms around the nominal minimum is therefore insufficient. That comparison is sensitive to precision. For example, add −0.001, −0.001 and +0.001 mas respectively to the three north samples and leave east unchanged. The gaps drop to 49.34248 and 49.36042 ms.

A UTC clock sampled at exact tenths is a separate test. Even after widening both windows by the full 0.433 ms stress allowance below, both lie strictly between −100 ms and 0 ms. Neither includes a UTC tenth. The earlier [astrometric test](../bearing.md) used a different system of axes and physical distance. Its sensitivity values answer a different question.

## How the endpoints were checked

Write the relative offsets in east and north mas as $x=(\alpha_a-\alpha_s)\cos\delta_0$ and $y=\delta_a-\delta_s$, with east scale fixed at the printed apparent star declination and angles converted to mas before rounding. Store each component to the nearest $10^{-6}$ mas at −1, 0 and +1 s. On each piece use a line through adjacent samples, then restrict the analysis to ±0.5 s. With $y>0$ the bearing $p$ is east of north. The crossing and stationary equations are

$$
x-y\tan p=0, \qquad x\dot{x}+y\dot{y}=0.
$$

In each case $x$ decreases while $y$ increases. There is one crossing of each positive bin edge. The two affine segments have separate velocities. Minimize the squared norm on each closed segment and compare both answers including the join. On the interval of matching bearings the distance decreases, so checking its endpoints suffices. Each coordinate residual is affine as well. The independent calculation verifies signs on both sides of every crossing and the minimum using adjacent integer nanoseconds. It also scans 1,001 integer millisecond offsets per fit. The fine numerical brackets apply to the recorded linear model only. Last-place differences can change the minimum by microseconds. The spherical checks apply to the individual witnesses.

### A precision check

Allow each of the six stored components for one fit to change independently by at most 0.004 mas. This explicit stress test covers perturbations of the size of final-place rounding in the printed JPL directions. It is not a confidence region for the orbit, a bound on provider error or a physical interpolation error.

At a matching bearing $x/y\ge\tan(1.075^\circ)$. Each velocity component changes by at most 0.008 mas/s, since the knots are one second apart. Since the east velocity stays negative, an upper bound on the radial numerator divided by $y$ is

$$
 \dot y + 0.008 + (\dot x + 0.008)\tan(1.075^\circ).
$$

All four segment bounds are below −0.0226 mas/s. The apparent separation is still decreasing whenever the bearing matches, even after these changes. For a bin edge with slope $q=\tan p$, a displacement of either endpoint changes $x-qy$ by at most $0.004(1+q)$ mas. Divide by the magnitude of the original linear slope to bound the shift of a crossing by **0.433 ms**. The separate checker tests all 16 corners of both segment endpoints for each of four crossings. It does not infer that all eight coordinates still pass for arbitrary changes.

## Replay

~~~sh
python3 -B -m cadence.east.frame.instant
python3 -IB cadence/east/frame/check_instant.py
python3 -B -m unittest -v cadence.east.frame.test_instant
~~~

The producer encloses each tangent with rational alternating sums. The checker uses an independent decimal calculation of π and sine and cosine, a vector calculation on the sphere and the saved Earth reductions. Neither validates the reduction model against observations. Without the provider's unrounded epoch, star, definition of minimum and coordinate convention, the alternatives remain unresolved. **Keep the published window inside the designated region. Apply no timing or location correction and abstain from a moon exclusion.**
