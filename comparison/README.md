# What changes if one short chord is inconclusive?

**(396) Aeolia still requires abstention.** A second telescope on a useful chord can help distinguish a short dip from an artifact. Neither a first nor a second chord is available when the companion is geometrically hidden. This post-forecast comparison changes the planning objective on the [hypothetical tighter support](../protocol.md) only.

[Plan before this optimization](plan.md) · [Results with offsets](results.json) · [Independent checker](check.py)

## A check against a published campaign

Buie et al. ([AJ 159, 130](https://doi.org/10.3847/1538-3881/ab6ced), [open text](https://arxiv.org/pdf/2001.00125), Sections 4.2 and 4.5) used shared Gaussian prediction draws and a circular body, counting sufficiently long chords. They also considered a rule where one short chord could be inconclusive. We reconstructed that method on reported positions, using only the rounded transverse offsets in Figures 2 and 3 for the 24 mobile sites on 3 June 2017. Table 8 gives a total cross-track uncertainty of 44.614 km for may25a. This is a development check against a known outcome. The plot offsets supply neither private locations nor audited time series.

If the diameter is $D$, a chord of at least $D/2$ requires $|x-y|\le D\sqrt{3}/4$ for centre $x$ and offset $y$. We integrate the same Gaussian centre over the intervals where the number of such chords is below the threshold. We use the reported offsets directly. Planning jitter is inappropriate for a replay with realized positions. The [implementation](arrokoth.py) works with rational upper and lower sums instead of drawing a finite Monte Carlo sample.

| Diameter | Inconclusive criterion | Probability | Envelope allowing ±50 m per plotted offset |
|---:|---|---:|---:|
| 40 km | zero chords | **3.0394%** | 3.0308–3.0480% |
| 40 km | zero or one | 5.3308% | 5.3171–5.3446% |
| 20 km | zero chords | 4.8739% | 4.8610–4.8867% |
| 20 km | zero or one | **14.1679%** | 13.9538–14.3821% |

The bold rows agree with the published rounded 3% and 14%. This independently reconstructs a documented method. It does not identify the authors' precise computational settings or reproduce the original IDL executable. The last column allows arbitrary simultaneous changes, with the Gaussian scale held fixed. It does not account for trajectory systematics. The machine-readable numerical intervals are at most $10^{-10}$ wide in probability before offset uncertainty.

For positive $z$, integrate odd and even Taylor bounds of $e^{-t^2/2}$ through orders 31 and 32 in $t^2/2$ over $[0,z]$. The sign of the remainder follows from the derivative of the exponential. Use symmetry for negative $z$, outward rational bounds for the square root and Gaussian normalizer, and outward rounding at $10^{-12}$. Contract and expand every hit interval to bound offset rounding. A second implementation unions intersections of consecutive groups of sites and evaluates those intervals with the error function.

## Matched simulated resources

The postulated Aeolia location is uniform in one of two equally weighted bands before adding a common uniform path error. At 4.30 km the half-diameter test allows a wider reach than the stipulated 1 km core. Every method gets the same narrower core, nominal instrument, observing window, 28 allowed offsets and number of stations. Budgets are fixed. There is one A site per offset. See the [original comparisons](../RESEARCH.md) for the weakest-mode objective as well.

| Budget | Allowed placement | Optimize one, chance of ≥1 / ≥2 | Optimize two, chance of ≥1 / ≥2 |
|---:|---|---:|---:|
| 6 | Regular | 50.00 / 0% | 47.92 / 39.58% |
| 6 | Staggered | 83.33 / 0% | 47.92 / 39.58% |
| 6 | Any grid subset | 83.33 / 0% | 47.92 / 39.58% |
| 9 | Regular | 50.00 / 50.00% | 50.00 / 50.00% |
| 9 | Staggered | 98.44 / 0% | 50.00 / 50.00% |
| 9 | Any grid subset | **100.00 / 0%** | 77.08 / **52.08%** |

The numbers are geometric averages. Each optimization breaks ties using the other hit probability. The staggered class allows two balanced regular subteams with equal pitch, a half-step and optional whole-pitch translations. The unrestricted two-chord result is an upper bound on that utility for **any** method using the same resources. This reimplementation combines the published chord criterion with exact optimization on the common grid. The original Arrokoth team did not optimize this hypothetical moon model.

The [optimizer](matched.py) sweeps the offsets in order. An open unit cell receives one hit per selected endpoint. The shared path distribution integrates to integer weights in units of 1/192. For each prefix, station count and last selection, discard only scores no better in either coordinate than another score in the same state. All such states admit the same continuations. [Enumeration](check.py) verifies the complete frontier independently. Beyond the bands there are eight zero-weight offsets. Any placement there can be moved to an unused support point, improving at least one coordinate. The two searches find six nondominated probability pairs with six stations and nine pairs with nine stations.

## Worst-case coverage for two useful recordings

In this sensitivity study only, the chance of an inconclusive result is at most 5% where at least two stations cover every admissible point. The sum allows 1% shared tail, 2% common loss and 1% detector loss per chosen instrument. It needs no independence assumption. These allowances remain unverified. Every six- and nine-station design fails that stronger uniform guarantee.

| Sites available per offset | Credited radius | No attrition | One fixed loss |
|---|---:|---:|---:|
| A | 1 km, ideal | 20 | infeasible |
| A and B | 1 km, ideal | 18 | 29 |
| A | 0.95 km, printed points | infeasible | infeasible |
| A and B | 0.95 km, printed points | 40 | infeasible |

At 1 km, an interior point of an open unit cell forces $k$ selections on its two endpoints together, where $k$ equals two plus the number of permitted losses. In each odd-length chain use disjoint pairs. The remaining endpoint requires at least $\max(0,k-m)$ instruments when the capacity per offset is $m$. This gives the matching lower bounds. At 0.95 km each integer knot forces $k$ selections at its own offset alone. The code verifies the resulting intervals and all credited single deletions using the simulated coordinates at zero height for the eroded case. Two stations at the same nominal offset are distinct instruments. This provides no guarantee of weather diversity.

### Can the missing instrument depend on the outcome?

The table applies to any fixed deletion with unchanged bounds for the surviving instruments, including when those bounds have been verified conditional on the quality mask. Lock the mask independently of candidate dips. Geometry alone cannot justify this assumption.

For a separate [outcome-dependent stress test](selective.py), allow one loss to remove a successful recording. At a location with $n$ covering instruments and $k$ required hits, suppose the model tail and common outage have combined probability at most 0.03. Conditional on neither event, each detector misses with probability at most 0.01, with arbitrary dependence. For $n>k$ the sharp upper bound on an inconclusive result is

$$
0.03 + 0.97\min\!\left(1,\frac{0.01m}{n-k}\right).
$$

Here $m=n-1$ for a fixed loss with calibrated survivors, and $m=n$ for a loss that can remove a success. Fewer than $k$ remaining successes requires at least $n-k$ detector failures in that pool. Markov's inequality gives the bound. It is attained by failing a uniformly chosen subset of exactly $n-k$ detectors with the displayed conditional probability, and failing none otherwise. When $n\le k$, one loss alone can make the result inconclusive. [Exact fractions](selection.json) check every failure pattern up to the largest local occupancy of four.

With two required hits the 29-instrument design has three instruments over every open unit cell. A fixed loss gives at most 4.94% using conditional probabilities. Losing a successful recording can raise this to **5.91%**. Fourfold coverage gives 4.94% even then. Both endpoints of every unit cell must supply both available sites. All **40 ideal stations** are necessary and sufficient under this stronger rule. With 0.95 km cores at most two instruments reach a knot, so this two-hit test cannot tolerate a loss. With one required hit and two covering instruments, outcome-dependent loss raises the sharp conditional bound from 3.97% to 4.94%. These hypothetical bounds do not validate retrospective deletion of an ambiguous dip.

## Replay

Use Python 3.14 from the checkout root. No network, third-party dependencies or private sites are needed.

```sh
python3 -m comparison.matched
python3 -m comparison.check
python3 -m comparison.selective
python3 -m comparison.selective --coverage coverage.csv
python3 -m unittest comparison.test_selection -v
```
