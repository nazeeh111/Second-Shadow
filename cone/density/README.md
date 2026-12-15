# How much did the extreme densities matter?

**The full forecast still requires abstention.** The separate [orbital-plane experiment](../README.md) allows all Cartesian combinations of rounded parameters in the two DR4 size branches. Its 114-station lower bound uses a density of about 6.46 g/cm³. If we additionally require consistency with the [density range used in the DR4 analysis](https://arxiv.org/html/2612.04628v1) under the two-body assumptions below, the conditional minimum falls by only three sites. It becomes **111 simulated telescopes**, or **222 to withstand one arbitrary fixed deletion**. We have no evidence for the orbital-plane hypothesis, joint support or recovery allowance needed to use either design for exclusion.

[Prior specification](plan.md) · [Simulation table](simulated.csv) · [Witnesses](certificate.json) · [Verified bounds](proof.json) · [Numerical replay](numerical.py)

## Which parameter combinations survive?

Let $s$ be separation divided by primary radius and $k$ the radius ratio. Circular motion and uniform equal density give $\rho=3\pi s^3/[GP^2(1+k^3)]$. Use [the nominal value of G](https://physics.nist.gov/cuu/pdf/all.pdf). Within either size branch the minimum density occurs at the smallest $s$, largest $k$ and longest $P$. The result is independent of radius convention. Compare this minimum with the stipulated 800–5,500 kg/m³ range.

| Size branch | Hours | Density minimum, rounded down (kg/m³) | Intersection |
|---|---|---:|---|
| 1 | 7.058–7.118 | 10,722 | Empty |
| 2 | 7.058–7.118 | 9,893 | Empty |
| 1 | 13.901–14.685 | 2,519 | Nonempty |
| 2 | 13.901–14.685 | 2,324 | Nonempty |

This is a check of our parameter rectangles. It does not assign either wobble measurement to an orbit, reproduce the catalog fit, exclude a period from the data, or revise the frozen family. We retain all four tests under both radius conventions. Only this additional physical restriction produces empty cases.

## Upper bound

The secondary's barycentric radius satisfies
$$
 B^3\le\frac{J^3\,5500\,G P_{\max}^2}{3\pi(1+k_{\min}^3)^2}, \qquad J\le19.99\ \mathrm{km}.
$$
Use seconds for period and SI for $G$ and density. The coefficient multiplying $J^3$ is dimensionless. This gives $B<95.386$ km and, in the original pole cone, normal amplitude $A<94.723$ km. Substitute these two upper limits in the [endpoint envelope](../README.md#upper-bound-from-moving-crossings). The original speed and limb tests still apply to this subset. On each meridian, 111 targets uniformly spaced from −104.1 to 104.1 km suffice. After rounding the latitudes and allowing station errors the smaller endpoint and gap margins exceed 295 m and 6.37 m. An entire row survives each single loss in the combined layout. No mixed-row result is transferred to these new positions.

## Lower bound with a different time origin for each orbit

The [checker](check.py) uses $k=0.0988$, $s=4.7762$, $R=19.99$ km and $P=14.685$ h. The density lies between 5,499.729 and 5,499.730 kg/m³ under the nominal constant. Use the common pole giving maximum normal amplitude, with the same sense as the [earlier witnesses](../README.md#lower-bound-without-a-latitude-or-phase-grid). For a height $y$ clamp $q_0$ to ±94.72 km, set the normal path translation $b=y-q_0$ and $w=\sqrt{A^2-q_0^2}$. Let $p_0$ be the along component of the corresponding orbit vector. Set the other path translation and along station error to zero.

We specify the phase of this orbit at its own reference time $t_*=-30+p_0/14.8$ seconds. This is the same time for **every station** for this orbit. Put $u=t-t_*$ at actual alignment. A nominal crossing is within 4 s of −30, the ground along velocity differs from 14.8 by at most 0.04 km/s, and the orbital speed is $v=B\omega$. The alignment equation gives
$$
 |u|\le \frac{4+0.04 B/(14.76\times14.8)}{1-v/14.76}<E=4.1\ \mathrm{s}.
$$

For two consecutive witnesses let $D$ bound the distance between their initial vectors and $d$ bound the absolute difference of their initial along components. Use the sum of the absolute component differences in the orbit basis for $D$ and their projections onto the along axis for $d$. At equal elapsed times the two velocities differ by at most $\omega D$. Compare the two alignment equations, subtract the initial along difference, and bound the ground velocity error by 0.04. This yields
$$
 |\Delta u|\le H=\frac{0.04d/14.8+\omega ED}{14.76-v}.
$$
The two actual crossing times differ by at most $d/14.8+H$. With $W=0.022$ km/s the ground normal speed bound, the separation of the required normal offsets is therefore at least
$$
 \Delta y-\tfrac12(\omega E)^2|\Delta q_0|-\omega E|\Delta w|-vH-W(d/14.8+H).
$$
All 110 signed separations exceed 1.90 km with a minimum spare distance of more than 0.726 m. The 50 m independent site offsets mean each witness needs at least one individually robust telescope within 0.95 km before that error. One telescope cannot satisfy two witnesses at any allowed continuous latitude. Each witness needs two telescopes for one arbitrary fixed loss.

## Reproduction and limits

The separate numerical program constructs three-dimensional orthogonal vectors and solves all 24,642 printed site and witness alignments. The smallest observed adjacent gap is about 1.900727 km. Exactly one site in each row is robust to the normal error for each witness. Missing one telescope in a single row gives only the trivial conditional upper bound, while the other complete row suffices under the assumed 4% risk budget. The rational enclosures cover the continuous domain. The field decision remains ABSTAIN.

~~~sh
python3 -m cone.density.place
python3 -m cone.density.check
python3 -m cone.density.numerical
python3 -m unittest cone.density.test_density -v
~~~
