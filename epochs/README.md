# One unknown phase across two occultations

**Even combining the two December nights cannot exclude the whole family.** In one allowed DR4 stress case the projected satellite disk stays inside the primary silhouette throughout both search windows for 7.0577% of uniformly distributed initial phases. The bodies can reverse their depth order. Some allowed starting phases have a guaranteed geometric miss. Those are lower bounds on the risk of a null. The statement is conditional on the geometry and recording spans specified here. No observing site, detection efficiency or outcome is inferred.

[Plan and scope](plan.md) · [Chart inputs](chart.json) · [All intervals](joint.json) · [First forecast](../forecast.json) · [Analytic calculation](geometry.py) · [Independent inequalities](check.py)

## What is being compared?

| Predicted event | Target | Reference UTC | Interval considered |
|---|---|---|---|
| [GaiaMoons JPL79](https://gaiamoons.imcce.fr/occ.php?p=111926) | Gaia DR3 3378935816413954176 | Dec 21, 2026 00:38:16.2 | 00:28:16.2–00:48:16.2 |
| [IOTA India](https://iota-india.in/predictions/2026/december/2026-12-30-396-aeolia-tyc-1340-02064-1/) | TYC 1340-02064-1 | Dec 30, 2026 20:37:30 | 20:27:30–20:47:30 |

The first interval includes the shorter 241 s [German field window](../OBSERVE.md). The second midpoint bisects the [public chart](https://iota-india.in/media/vbl-oEn1h9ZZf7wt/30-dec-26-396-aeolia-c97c3e80.png) span 20:30–20:45 UT. We allow 150 s more on each side. This is an analysis convention. It supplies neither a particular site's predicted time nor a second deployment order. The chart was inspected on December 12, 2026. We transcribed the astrometric star coordinates separately from the of-date line. We do not redistribute the map.

Treat the two catalog directions as fixed rays in the same inertial frame. Their angular separation is 2.1983584°. Elapsed time is 849,553.8 s. For the long-period small DR4 branch the two epochs are separated by 33 half turns plus 3.84524° of orbital phase. An orbit plane containing both directions can align this small excess with the sight-line change. One phase draw fixes the state on both nights. Multiplying the one-night fraction by itself would give about 0.64% and miss the obstruction.

## Exact maximum over orbit poles for full containment

Measure angles in **half turns**. Work on the circle of circumference one because reversing the relative vector preserves containment. Write

* t = asin((R − r)/a)/π for the half-width of the cone around the star axis,
* h = 2H/P for the phase advance in half a window of H seconds,
* d = distance of 2Δ/P to the nearest integer for the time Δ between window centres,
* q for the acute angle between star axes divided by π.

For these rows, q ≤ d, d + q < 1/2 and 2t + q < 1/2. The maximum, over **fixed** orbit poles and senses, of the uniform fraction hidden throughout both windows is

    L = max(0, 2(t − h) − d + q).

**Upper bound.** For one direction the dot product of the orbit unit vector with the star direction is a sinusoid with amplitude at most one. Full containment requires absolute dot product at least cos(πt). The admitted phases in a half turn form at most one arc of length at most 2t. Requiring a complete window shrinks this length by 2h, or leaves no arc of positive length. Each arc is shorter than half the circle, so their nonempty intersection is one arc.

If that intersection has length w > 0, choose the phase from either end, and the time from either end of each window. In a comparison of two such allowed vectors, one from each night, all relative angular offsets between d and d + w + 2h are attainable before folding, by continuity. These may come from different members of the admitted arc. By the triangle inequality for unoriented lines, their acute separation cannot exceed 2t + q. The continuous interval cannot reach 1/2, so d + w + 2h ≤ 2t + q.

**Attainment.** Fix the plane through both sight lines. Each full-window arc then has maximal length max(0, 2(t − h)). Choose the sense that puts their centers d − q apart. Their intersection attains L. Reversing direction gives the larger offset d + q on these inputs. The plane is chosen once per geometry, before the initial phase. This is an extremum of the containment fraction. Additional causes of a miss can only increase the probability of no distinct dip.

| Stress case | One-night fraction | Two nights, maximizing sense | Reverse coplanar sense |
|---|---:|---:|---:|
| DR4 smaller ratio, P = 14.293 h | 7.9726% | 7.0577% | 4.6151% |
| DR4 smaller ratio, P = 7.088 h | 3.2313% | 0 | 0 |
| GaiaMoons 2, 4.30 km, a = 72 km | 11.0037% | 4.7665% | 2.3239% |
| GaiaMoons 2, 4.30 km, a = 70.23 km | 11.4073% | 5.1701% | 2.7274% |

The two DR4 primary radius conventions cancel in (R − r)/a. Both larger-branch aliases give zero here. A zero row leaves other sources of misses unresolved. The shorter periods, other sizes and repeated GaiaMoons rows stay in the machine result. None is assigned a posterior weight. The conditional tests do not establish an astrometric orbit.

## Sensitivity and verification

Let P run from 14.291 to 14.295 h, q from 2/180 to 2.5/180 and the additional phase shift between centers have magnitude at most 2 × 180 s / P. Use the smallest one-night half-width and intersect the shifted arcs over all endpoints of these monotone ranges. The common interior arc occupies at least **5.3707751042%**. These are sensitivity assumptions, much narrower in period than Gaia's quoted uncertainty. No data here bound the effective phase slip from differential light time or orbital evolution across the actual gap. These would have to fit the assumed phase allowance. As a countercheck, adding 530 s to the nominal time of propagation gives 4.9976% for this particular containment calculation. That perturbation exceeds the assumed range and says nothing about the actual phase drift. Extending the analysis to other windows requires a new calculation.

The original planner's field disposition stays **ABSTAIN**. A new night only helps resolve this particular obstruction when the propagated intervals do not overlap so much. Constrain viewing geometry and the orbital clock with resolved relative astrometry, and independently establish coverage and recovery.

```sh
python3 -m epochs.geometry --check
python3 -m epochs.check
python3 -m unittest epochs.test_joint -v
```

The first path bounds the haversine, square root and positive arcsine series. The second reads source hashes, verifies the dot product with alternating series and Machin's identity for π, then inverts the reported endpoints with forward sine inequalities. The grid of 10⁻¹² in the file is used only for outward rounding of reported bounds, or inward rounding of the common phase set. Neither calculation estimates phase mass by sampling. The file precision is arithmetic precision only.
