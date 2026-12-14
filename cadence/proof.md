# A geometric test for four dates

**Scope.** Use the fixed catalog inputs and one constant-speed circular relative orbit, in a common elapsed time. All arcs below use the direction of the star in ICRF, held fixed across its event. Angles in analytic expressions are radians unless specified. For orbital separation a and angular distance δ between the two unoriented lines defined by the instantaneous relative vector and the sight line, projected separation is a sin δ. The angular distance takes values in [0, π/2]. It is a metric on unoriented lines, obtained by minimizing spherical distance over the two signs.

Index the December 21, 23 and 30 GaiaMoons events by 0, 1 and 2 and the IOTA India December 30 event by 3. The centers measured from the first are 0, 196632.8, 832736.8 and 849553.8 seconds. Write W for a common window half-width in seconds. A nominal ±600 s window shifted by up to S seconds independently per event sweeps exactly ±W with W=600+S. This convention checks every instant in the enlarged interval. If each enlarged interval has a bad instant, the shifts can put one such instant inside each shifted interval. These extremes are a sensitivity analysis, with no inferred timing distribution. The extra term represents uncertainty in the event-to-orbit time relation. It does not relax the [5 ms UTC screening target](../OBSERVE.md) for the camera.

**Scope of the 745 s result.** All constants below use the whole-second table time for event 1. The [supplementary calculation](sky.md) includes its published chart at +0.8 s and proves a common integer limit of 744 s. The original table computation is preserved here.

## Quantifier order

Test whether for **every** allowed orbit, phase and pole there **exists** a listed event such that **all** times in that window have separation greater than R−r. Here R is the primary and r the companion radius. This guarantees that some companion area extends beyond the primary silhouette. Replace the threshold by R+r to ask for disjoint disks. Either threshold concerns only projected geometry. Failure needs just one admissible orbit with one offending instant per event. This is weaker than an orbit hidden for the whole duration. A lower bound on null probability requires the latter or some other sufficient cause of a miss.

## Pair certificate

Let q be the angle between stars i and j, Δ the gap between event centers, ω=2π/P the common angular rate, and d the distance of ωΔ from a multiple of π. At any times in the two intervals the relative vectors are at least d−2ωW apart on the projective sphere. Choosing the closest approach to each ray separately and applying the triangle inequality gives

$$
\max_{l\in\{i,j\}}\min_{|t-T_l|\le W}
  \frac{\rho_l(t)}a \ \ge\
  \sin\left(\frac{[d-q-2\omega W]_+}{2}\right).
$$

The sine is increasing here. Take the largest such bound among pairs within a schedule. Multiplying by the least admissible a is conservative, since R and r are fixed per model. Within each Gaia DR4 ratio alternative both radius conventions are evaluated. Relative thresholds are identical in those two conventions. The computed millimetre floors serve exact reproducibility, with no implication of millimetre astrometry.

At W=780, pair 01 certifies protrusion for all 16 entries. An orbit plane through ray 0 and any orthogonal tangent suffices for the following counterexamples. Take phase zero at ray 0 and propagate by ωt. To bound angular distance to ray i from above use its distance to ray 0 plus the distance of the orbital angle to a multiple of π.

| Schedule | Branch at the smallest allowed a | P (h) | Phase (degrees) | Sample offsets (s) | Condition witnessed |
|---|---|---:|---:|---|---|
| 0 | GM2 small |14.27|0|0|nested|
| 02 | GM1 small |14.54|16|0, +400|nested|
| 03 | GM2 small |14.27|−7|0, 0|nested|
| 0123 | GM1 large |14.54|49.5|−400, 0, 0, +400|overlap|

Every sample lies in its event window even if that window is displaced by up to 180 s. The first three rows prove minimality and uniqueness of 01 among the three single additions. The last rules out a universal disjoint-disk guarantee even with all four. It uses the large companion stress case with a=51.65 km. The family specification includes that edge. This is not an inference of orbital plausibility at that edge.

## Continuous period stress

For the sensitivity calculation only, extend each nominal P to its listed value ± its reported error. Keep all size choices and circular-radius endpoints as before. A period change is common to all events. At the least a write α=arcsin((R−r)/a). If there is a nested instant in every window, then in each pair for some integer k,

$$
|2\Delta/P-k|\le (2\alpha+q)/\pi+4W/P .
$$

[Search](compare.py) intersects the resulting half-turn frequency intervals. [Replay](check.py) intersects intervals in period itself. For positive k and b=(2α+q)/π these are [(2Δ−4W)/(k+b),(2Δ+4W)/(k−b)]. The data exclude zero winding and b<1. Every integer meeting the bounds on the left or right endpoint is included. Empty intersection certifies protrusion. A nonempty set is only a necessary condition, since simultaneous projections must be consistent in a common plane.

For a stronger negative example, put the plane through ray 0. Work in units of π, with frequency f=2/P, α now divided by π and $e_i$ the distance to ray 0 divided by π. Choose integer windings $k_i$, with $k_0=0$. Intersect the phase intervals
$$
[k_i-fT_i-\alpha+e_i+fW,\ k_i-fT_i+\alpha-e_i-fW].
$$
Any initial phase in the intersection assures nesting throughout all windows by the triangle inequality. To search for a width exceeding 5%, require every left endpoint plus 0.050001 to be less than or equal to every right endpoint. These are linear conditions on f at fixed windings. The certificate records particular feasible periods and inner intervals when available. The checker verifies those intervals directly. Failure to find such an interval has no positive interpretation.

## A sharper four-event check

The following interpolation argument refines the registered pair screen after inspecting its unresolved band. It is a post hoc mathematical result for the printed inputs. At W=745 the only unresolved row, counting exact duplicates once, is the small GM1 companion at a=56.82 km. For every other row the necessary period intersection is empty. For this row all surviving periods in hours lie inside [12.49952,12.508]. It suffices to exclude simultaneous nesting at a=56.82 km, since increasing a only reduces the angular cap. Write $s=17.30/56.82$ and $\alpha=\arcsin s < 17.72630^\circ$.

Suppose each window has a nested instant. Let m be a unit normal to the orbital plane, and $n_i$ a star direction. Then $|m\cdot n_i|\le s$ because that plane contains a vector within α of the line. Let β denote the longitude of the projection of a ray onto this plane, oriented with orbital motion. The shortest longitude distance modulo π to the orbital angle at the nested instant is at most α. Indeed, the absolute dot product is the projected length times the absolute cosine of that difference. At the center of each window the distance is at most $\theta=\alpha+\omega W<24^\circ$.

Set $\lambda=T_1/T_2$ and let n(t) be the unit-speed shorter great-circle arc from $n_0$ to $n_2$, of length $q=q_{02}<2.155^\circ$. Its interpolated point at λq is within 0.0089 degrees of $n_1$. This follows by comparing the following dot product with $\cos(0.0089^\circ)$.
$$
n(\lambda q)\cdot n_1
=\frac{\sin((1-\lambda)q)\cos q_{01}+\sin(\lambda q)\cos q_{12}}{\sin q}.
$$
Along this arc the absolute normal component is at most $s/\cos(q/2)$ by the positive sine weights in spherical interpolation. The short arc connecting its interpolant to $n_1$ changes the normal component by at most its length in radians. Both arcs therefore satisfy $|m\cdot n|\le M=0.305$.

Along any such great circle parameterized by arc length let $u=m\cdot n$ and $v=m\cdot(n\times n')$. Then v is constant, $u^2+(u')^2+v^2=1$ and on a continuous lift
$$
\beta'=\frac{v}{1-u^2},\qquad
|\beta''|=\frac{|2vuu'|}{(1-u^2)^2}\le\frac{M}{1-M^2}.
$$
Thus $|\beta'|<1.051$ and $|\beta''|<0.337$. Choose the lifts along these arcs so that the first three longitudes are within 3 degrees of β₀. The endpoint error for linear interpolation is bounded by the second derivative times $\lambda(1-\lambda)q^2/2$. Adding the connecting arc and expressing the bound in degrees gives
$$
|\beta_1-(1-\lambda)\beta_0-\lambda\beta_2|
\le 1.051(0.0089^\circ)
+0.337\,\frac{\lambda(1-\lambda)}{2}(2.155)^2\frac{\pi}{180}\ {\rm degrees}
<0.01182^\circ .
$$

Now subtract the angular lift at event 0. The winding integers at 1 and 2 must be 9 and 37, respectively, by the surviving period range and $2\theta+3^\circ<90^\circ$. Subtracting the interpolated center angles from the angle at 1 cancels both the common initial phase and the frequency exactly. The longitude error would imply
$$
180^\circ|9-37\lambda|-2\theta <0.01182^\circ .
$$
Yet the left side exceeds 0.01186 degrees even at the fastest surviving period. This contradiction proves the result for all four events at W=745. In particular, treating pairwise hypothetical poles as independently adjustable would have left an artificial ambiguity.

## Witnesses and minimality of the stress schedule

For a direct construction let w be celestial west, the unit tangent at ray 0 pointing to decreasing right ascension. The relative vector in units of a is $n_0\cos(x+\omega t)+w\sin(x+\omega t)$. Test the absolute dot product against $\cos\alpha$ with the small GM1 companion at 56.82 km.

| Events | P (h) | x (degrees) | Offsets in event order (s) |
|---|---:|---:|---|
| 023 | 12.4164 | −22.29 | +590, −590, +590 |
| 0123 | 12.49951 | 23.685 | −746, +746, −746, +746 |

The first witness has nested instants inside ±600 s. The other triples 012 and 013 each admit a stronger full-duration 5% veto even at W=780, as recorded in the inner phase intervals. Every smaller schedule containing 0 is a subset of one of these triples. Thus all four are necessary **among this menu** at W=600, and suffice through W=745. The second construction supplies nested instants at W=746. The largest whole-second half-width with this mathematical guarantee is 745. This number is sensitive to the fixed star rays, times, error ranges and prescribed circular motion. It is neither an ephemeris measurement nor a timing tolerance for a camera.

### Numerical checks

The planner uses rational arithmetic with an arcsine series and a positive remainder bound. The replay independently brackets π by a Machin identity, encloses sine and cosine by alternating series and verifies each reported cap by forward inequalities. It verifies the angular inputs from the directions via dot products. Times are exact printed decimals, the output scale is 10¹² and machine intervals round outwards. The checker tests the strict comparisons directly. The continuous proof has no Monte Carlo or time-grid uncertainty. This formal precision makes the calculation reproducible, without conferring comparable physical accuracy.
