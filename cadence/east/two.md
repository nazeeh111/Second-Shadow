# Can the two stars on December 30 break the overlap?

**Only under some assumptions.** At the listed nominal periods, for any one orbit in the registered family, some part of the moon must lie outside the primary disk **throughout at least one** of the two ±780 s intervals. Which one depends on the orbit. Allowing the quoted period errors changes the largest common guaranteed half-width from **1,221 s to 442 s**. Even the nominal model allows overlapping disks at both central instants. **No moon is excluded.**

[Plan before this calculation](plan.md#second-event-on-the-same-day) · [First-event observing guide](README.md) · [Certificate](two.json) · [Construction](two.py) · [Independent checker](check_two.py)

| Period treatment | Half-width | Part protrudes, km | Wholly disjoint, km |
|---|---:|---:|---:|
| Nominal | 0 s | +12.9343 | −11.2167 |
| Nominal | 600 s | +9.3941 | −14.4348 |
| Nominal | 780 s | +8.3042 | −15.4255 |
| Expanded | 0 s | +3.3743 | −19.9068 |
| Expanded | 600 s | −1.2200 | −24.0831 |
| Expanded | 780 s | −2.6228 | −25.3582 |

These are minimax clearances rounded for comparison. Each column and row takes its own minimum. A positive entry guarantees its condition over one whole interval. A negative entry means a single allowed orbit can violate that condition at **some instant in each** interval. Neither entry states how often a separate dip is detectable. A violation at two instants does not imply concealment throughout both intervals.

## Which inputs?

* [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934) uses DR3 3376075917951396096 at 15:57:13 UTC. The [IOTA India chart](https://iota-india.in/predictions/2026/december/2026-12-30-396-aeolia-tyc-1340-02064-1/) is for TYC 1340-02064-1. Use the midpoint of its 20:30–20:45 UT plot, 20:37:30 UTC. These are analysis epochs. [Record from 15:54:45 to 16:00:15 UTC](decision.md) only within the specified East Asia region for the first star. There is no recording order for the second.
* The gap is 16,817 s. The printed inertial rays are separated by approximately 0.04394991°. Hold the directions fixed for this geometry calculation. The [inputs](../targets.json) and [chart](../../epochs/chart.json) are known development data. The two envelopes have half-widths 600 s and 780 s. The latter covers the union over independent shifts of at most 180 s per epoch, whatever their origin. This bound on shifts is hypothetical.
* For each [GaiaMoons row](../../event.json) retain both companion diameters and the full radius range extending one quoted error each way, with the one-kilometre contact guard. For [DR4](../../dr4-protocol.json) cross each nominal scale with either period and both primary-size conventions. Use one unknown circular orbit, phase, period, radius and pole across both dates. Expanded periods range continuously over the printed central value plus or minus one reported error. The 16 labels keep duplicates. There is no prior on labels, poles or periods.

## Exact bound and a realizing orbit

Measure angles in half turns. Use the angle between **lines**, so opposite relative vectors represent the same projected separation. Put $g=16817$, let $\delta$ be the star separation divided by $180^\circ$ and write $P$ for the common period in seconds. At the reference times the two relative position lines differ by

$$
d(P)=\min_{j\in\mathbb Z}\left|2g/P-j\right|.
$$

For these intervals $j=1$ is always closest and $d>\delta$. Let $a$ be relative orbital radius, $R$ and $r$ primary and secondary radii and $k=(R-r)/a$ or $(R+r)/a$. If $\rho_i(u)$ is projected center separation at offset $u$ from reference $i$, the quantity of interest at fixed $P,a$ is

$$
\min_{\mathrm{pole},\ \phi}\ \max_{i=1,2}\ \min_{|u|\le h}\bigl[\rho_i(u)-ak\bigr]
=a\left(\sin\!\left(\pi L\right)-k\right),
\qquad L=\frac{[d-\delta-4h/P]_+}{2}.
$$

Choose any minimizing instant in each closed interval. The two relative lines at those instants remain at least $d-4h/P$ apart by the triangle inequality, since each can move at most $2h/P$. The path via the two sight lines adds $\delta$ to their two deviations. Thus at least one deviation is at least $L$. The projected separation increases with deviation up to a right angle. This is a lower bound over both directions of motion and all poles.

For equality place the orbit in the plane of the two sight lines. Measure angle from the first ray toward the second and use signed angular speed $2s/P$ with $s=\mathrm{sign}(2g/P-1)$. At the first reference time set phase $(\delta-d)/2$. At the second the phase is $(\delta+d)/2$ modulo a half turn. Offsets $(sb,-sb)$ with $b=\min(h,P(d-\delta)/4)$ put the two lines at deviations $-L$ and $+L$ from their respective rays. One orbit attains both values. This proves equality without independently fitting phases.

For a fixed diameter pair the physical margin is increasing in $a$ or constant. The lower endpoint of the GaiaMoons interval therefore suffices even for a negative margin. For area-equivalent DR4 scaling, both radii and $a$ acquire the same factor. We carry both ends of the outward square-root interval when multiplying a signed term. The residual before clipping is affine in $1/P$ on each certified branch, so its minimum occurs at an endpoint. The signed threshold

$$
H(P)=\frac{P}{4}\left[d(P)-\delta-\frac{2\arcsin k}{\pi}\right]
$$

is affine in $P$ there. A positive margin requires $h<H(P)$ strictly. If its minimum is nonpositive there is no passing nonnegative half-width. The checker verifies each zero by forward sine inequalities. It never rounds a zero up to a passing integer.

## Limiting cases

* For nominal periods the last positive half-width for protrusion is 1,221 s. The small DR4 scale at period 7.088 h limits both diameter conventions at the same zero near 1,221.609 s. In the area convention the signed margins at 1,221 and 1,222 s are approximately +12.38 m and −7.96 m.
* The expanded limit is 442.33679 s on GM1.1 and its duplicate GM3.1. At 442 and 443 s the signs change from +2.60 m to −5.11 m. At 600 s choose period 44,100 s, $a=56.82$ km and diameter 4.80 km. Start at phase about −0.11854005 half turns with negative angular speed in the chosen plane. The first window's opening and the second window's closing both give a center separation about 1.220 km below the 17.3 km containment threshold. This directly refutes a guarantee at 600 s.
* For strict disjointness, even at $h=0$ the large GM1.2 and GM3.2 cases overlap in the limiting orbit. A primary occultation and the possible satellite event could still give one continuous drop. See the [separate contact analysis](../../overlap/).

**What a period measurement could change.** After the registered comparison, hold the radius bounds and all other assumptions fixed. Only the small-moon GM1.1 and GM3.1 rows fail protrusion at 600 and 780 s in the expanded set. They lie on the branch $2g/P<1$. Solving the strict inequality gives

$$
P>\frac{2g+4h}{1-\delta-2\arcsin(k)/\pi}.
$$

A supported lower bound of 44,886 s for those rows suffices at 600 s. At 780 s one needs at least 45,783 s if reporting integer seconds. These are conditional sensitivity results. They would repair only the protrusion guarantee. They give no confidence in a predicted position, camera sensitivity, observing coverage or exclusion.

## Check independently

~~~sh
python3 -B -m cadence.east.two
python3 -IB cadence/east/check_two.py
python3 -IB cadence/east/vectors.py
python3 -B -m unittest -v cadence.east.test_two
~~~

The first command reconstructs every byte from rational arithmetic, haversines and an arcsine series with an explicit remainder. The second uses no local imports. It checks a rectangular dot product, independent inputs and period branches, all 64 threshold intervals, 300 signed margins with phase and time witnesses, and both inverse sensitivities. Integers in the certificate enclose millimetres, microseconds and trillionths of the specified angular units. These are arithmetic enclosures, far narrower than the precision of the physical inputs. There is no sampling confidence interval, discretization of phase or trial count of independent events.

The [third reader](vectors.py) propagates a three-dimensional unit vector at the same angular velocity for both dates. It independently evaluates both offsets for all 300 examples. At 443 s in the expanded GM1.1 example, reversing the angular velocity and recentering gives +36.40 m instead of −5.11 m. For ±600 s, raising the period from 44,885 to 44,886 s changes the margin from −0.866 to +0.655 m. For ±780 s the step from 45,782 to 45,783 s changes it from −0.647 to +0.844 m. These checks use floating point to expose a sign error or swapped direction. The standalone inequalities provide the numerical bounds.
