# How much does a backup that always works cost?

**The field decision is still ABSTAIN.** These are conditional simulations of a different network. No orbital pole constraint, joint support, observer, camera performance or site availability has been established. Do not deploy at tabulated positions on the basis of this calculation. Every coordinate is generated mathematically.

In the [earlier 228-camera simulation](../backup.md), losing CA057 and CB058 together defeats coverage even with one camera left in each pair. Suppose we want each pair to work independently of all the others. The two members must be on the two different meridians. **Four extra cameras suffice and are necessary** in the kinematic model. With the additional density restriction it takes two extra cameras relative to its separate one-loss minimum. Either row of a paired design is itself sufficient. The stronger guarantee applies to *every* choice of surviving members, including an alternating sequence of meridians.

| Hypothetical support | One complete row, minimum sites | Minimum for any one fixed loss | Interchangeable pairs, lower and upper | New camera total | Critical two-camera losses |
|---|---:|---:|---:|---:|---:|
| [Kinematic](../plan.md) | 114 | 228 | 116–116 | 232 | 116 / 26,796 |
| [Density limited](../density/plan.md) | 111 | 222 | 112–112 | 224 | 112 / 24,976 |

These counts concern a 1 km geometric core and the exact assumptions in the [plan](plan.md), frozen before searching. They do not supply a threshold for detecting a real moon. In particular, the first row retains extreme densities. Neither row drops a Gaia branch from the actual forecast. The density experiment intersects the same rectangles separately with 0.8 to 5.5 g/cm³ under circular, equal-density two-body motion. Both short-period intersections are empty under that additional assumption.

[Placement K](full.csv) · [Placement R](density.csv) · [Matched uniform alternative](shifted.csv) · [Lower witnesses K](full-rectangles.csv) · [Lower witnesses R](density-rectangles.csv) · [Proof](proof.json) · [Loss audit](returns.json)

## Replay and try a loss

Use the repository root. The first command reruns the floating search. The second checks the printed tables directly, using rational enclosures with outward rounding. The numerical cross-check independently projects a tilted pole in three dimensions and solves for each actual crossing. It tested 52,000 station and orbit combinations and 912 latitude cutoffs. The uniform comparison and the returned masks are separate checks.

~~~sh
python3 -m cone.slots.propose
python3 -m cone.slots.check
python3 -m cone.slots.crosscheck
python3 -m cone.slots.uniform
python3 -m cone.slots.returns
python3 -m unittest cone.slots.test_slots -v
python3 -m cone.slots.returns --family full --missing KA057 KB058
python3 -m cone.slots.returns --family full --missing KA057 KB057
python3 -m cone.slots.returns --family density --missing RA001 RB001 RA002
~~~

In the first removal example the conditional bound stays at 4%. In the second and third it becomes 100%. The program gives a minimum pre-event repair and rejects unknown and duplicate simulated identifiers. A replacement is possible only before the event. Count each slot that has lost both cameras once. Keep the records of unusable or absent cameras out of any inference. Here the returns are entirely simulated and each field answer is ABSTAIN.

## Why fewer pairs cannot work

The lower bound permits continuous latitudes from 48° to 52° and arbitrary pairing across 8.00° and 8.25° E. Fix one allowed orbit, path shift and phase. To work under every surviving choice and every independent station error, there must be one pair whose **two** cameras are individually robust in this state. Otherwise select one vulnerable member in each pair, make its permitted error and retain only those members. No selected camera is credited. This argument uses separate errors per camera and keeps every orbital quantity shared.

For a necessary condition, set every along-track station error to zero. A camera robust to its normal error needs nominal aligned residual in [−0.95,+0.95] km. On a fixed meridian that residual increases strictly with geodetic latitude. To see this, differentiate the rotating ellipsoid coordinates at fixed time. For latitude $\phi$ and meridional radius of curvature $M$, $(r',z')=M(-\sin\phi,\cos\phi)$. The along derivative is at most $M$ in magnitude. With event position angle $\alpha$, declination $\delta$, ground speed lower bound $L$, normal rate bound $W$ and orbital speed bound $V$, the total derivative divided by $M$ is at least

$$
\cos\alpha\cos\phi\cos\delta-|\sin\alpha|-\frac{W+V}{L-V}>0.550.
$$

The dropped hour-angle term has nonnegative sign on the time interval. The final term covers variation in the implicit crossing time. Thus a valid pair must lie inside a rectangle in the two latitude coordinates. Crossing the low or high cutoff on either axis rules that pair out. There is no latitude mesh.

Both witness families use the first size branch, primary radius 19.99 km, ratio 0.0988 and the plane attaining the maximum normal amplitude. For K take separation ratio 4.95 and period 7.058 hours, implying about 26.503 g/cm³. For R use 4.7762 and 14.685 hours, implying 5.49973 g/cm³ rounded outward at the top. For each row of the witness CSV, the first column is the normal orbital displacement at the given epoch in microseconds from closest approach. The next two signs set the sine quadrant and angular sense. Common path shifts are along (km) and normal (mm). The [orbit basis](../backup.md#why-the-rule-works) supplies the full moving position. Each latitude cutoff in nanodegrees is paired with a time guess in microseconds. Time guesses narrow the solve, never the orbital support.

The verifier brackets each root inside [−42,−18] s and bounds the residual there. Each outer cutoff misses by more than 2.26 mm. For every two rectangles, one latitude axis separates them. The smallest separation is at least 92 nanodegrees for K and 93 for R. The 6,670 and 6,216 pairwise tests force 116 and 112 distinct pairs. The very small separations concern a proof over continuous design variables. They are not requested pointing accuracy.

## Constructive upper bound

Let $i$ index nominal pairs south to north starting at zero. K uses heights in km given by
$$
107.255(2i/115-1)+0.000007\,i(i-115).
$$
R uses $103.82(2i/111-1)$. Compute each latitude separately and round to six decimals. Reconstruct the nominal time and height at each printed point. Keep common translations of up to 10 km per axis and independent site errors up to 50 m per axis. At either end, combine the [endpoint envelope](../README.md#upper-bound-from-moving-crossings) with the corresponding radius and amplitude caps. The spare endpoint margins exceed 4.64 m and 15.25 m.

For neighbors on *any* two meridians, let $d$ be the absolute nominal time difference, $\rho$ the difference of rotation radii in absolute value, $r$ their maximum and $\Omega$ the spin rate. For longitude difference $\Delta\lambda$ in radians, bound the change of projected rotation rates at equal elapsed times after nominal alignment by

$$
D_x=\rho u_x+H,\qquad D_y=\rho u_y+H\sqrt{\sin^2\alpha+\cos^2\alpha\sin^2\delta},
\qquad H=\Omega r(|\Delta\lambda|+\Omega d).
$$

Here $u_x,u_y$ bound the projected rates per unit rotation radius on the full domain. This follows from the chord being no longer than its arc and the projected coefficient norms. Let $U=7.4$ s bound either shift in alignment time, $E=0.05$ km and $V_y$ bound normal orbital speed by normal amplitude times maximum angular speed. Integrating the two rates over their common elapsed shift and bounding the remaining duration gives

$$
J=\frac{2E+Vd+UD_x}{L-V},\qquad
P=2E+UD_y+WJ+V_y(d+J).
$$

The absolute difference of the time shifts is at most $J$. The normal residual increment differs from the nominal height increment by at most $P$. For each neighboring pair of slots all four combinations have positive increment smaller than 2 km. The least spare gaps exceed 0.656 m on K and 10.37 m on R. Starting and ending on opposite sides, or already inside the core, the chosen sequence cannot skip the whole 2 km interval. A single argument covers all $2^{116}$ or $2^{112}$ choices.

**A matched uniform baseline also attains the minimum.** The first [equal-origin grid](uniform.csv) with 116 pairs missed the sufficient inequality at one of 460 steps by about 3.2 mm. This did not prove a physical gap. Retaining the same nominal uniform spacing and shifting the second row origin 0.4 m in the normal coordinate [passes all 460 checks](shifted.json), with 0.393 m to spare. This last adjustment followed inspection of the failed bound. We verified the printed positions against their exact target spacing by reevaluating the normal coordinate on the enclosed nominal root. Counting distinct sites, there is no gain over this uniform alternative.

## Which loss probabilities matter?

For every pair choose a state attaining the average of the two nominal heights at −30 s through the orbit and a permitted translation. Between that time and either crossing the change is bounded by $12 V_y+UW+E$. On each printed grid the two selected sites always hit and every other site is outside. The certificate checks these inequalities over every pair and every site. Consequently the exact minimal failures for these layouts are the double losses within one pair. We also tested every actual combination of two simulated deletions.

For each fixed state and independent station errors there is at least one such pair of hits. Under a dropout law independent of geometry the sharp worst chance of losing all geometric hits is the largest pairwise joint loss probability $Q$. With state-dependent losses, a uniform conditional limit on all the pairs still suffices. To add the **assumed**, separately justified 4% residual allowance after any surviving hit, require $0.04+0.96Q\leq0.05$, hence $Q\leq 1/96$. No conditional losses have been measured. A 5% independent marginal would give 4.24% total for each fixed state. Perfectly correlated losses within one pair at that same marginal could instead permit 8.8%.

The probability of having at least one uncovered state after a full night is different. For $n$ pairs there are $3^n$ sufficient masks and $2^n$ minimum masks. With independent loss probability $p$ per camera, the chance of an empty pair is $1-(1-p^2)^n$ for the network. At 5% this gives 25.20% and 24.45% respectively. Compare 54.06% for the earlier 228-site grid with its different pairing rule. In all cases recheck the observed mask before inference. Unknown correlations, signal-dependent selection or failed calibration require abstention.
