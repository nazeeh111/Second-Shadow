# What if a uniform array could move off the grid?

**Even with arbitrary spacing and start, a single regular array of five or six telescopes can cover at most 71.770225% on average.** The mean is over two synthetic alternatives. Every regular array of that size leaves a gap in at least one band. A six-station layout that permits unequal spacing closes both gaps. An adapted two-group stagger ties it on single-hit coverage and the worst-position bound. The unequal layout has 16.9961% mean double coverage, compared with zero for the stagger. There is still no basis for any [Aeolia field exclusion](../decision.md).

[Scope fixed after the original study](https://github.com/nazeeh111/Second-Shadow/commit/b4884600023c1282ed31d4a9828170df5c0a48f3) · [Verified layouts and scores](spacing.json) · [Independent reader](certify_uniform.py) · [Try losing a station](https://nazeeh111.github.io/Second-Shadow/coverage30.html)

The first comparison used a [list of 28 candidate offsets](../../../certificate.json). A reviewer proposed six evenly spaced offsets at −91, −59, −27, +5, +37 and +69 km. The four intermediate positions are absent from that list. The new comparison allows every integer kilometre in the original range and then allows arbitrary real locations. The worst-position test is unchanged.

## Same resources, different restrictions

Each cell gives the smaller geometric hit rate of the two bands followed by the equally weighted mean, in percent. The first objective maximizes the smaller rate before breaking ties on mean and then double coverage. The mean-first objective uses the order mean, double coverage, smaller rate. Each uniform control optimizes its start and pitch together. Every instrument between the two bands counts.

| Positions and objective | Five, smaller / mean | Six, smaller / mean |
|---|---:|---:|
| Original 28, worse band first | 0.9597 / 36.6691 | 0 / 50 |
| Original 28, mean first | 0 / 50 | 0 / 50 |
| All integers −92 to +74, worse band first | 45.1450 / 57.8284 | 44.1885 / 44.6667 |
| All integers −92 to +74, mean first | 44.1885 / 58.2835 | 0 / 50 |
| Any real offsets, either objective | **70.9037 / 71.770225** | **70.9037 / 71.770225** |
| [Staggered groups](../../../comparison/), original list | 99.5393 / 99.7652 | 100 / 100 |
| Unequal spacing, either registered objective | 99.5393 / 99.7697 | 100 / 100 |

Use exactly the stated count. An extra station must fit the progression. Extending a five-point progression in either direction can take it outside the permitted interval. The dense-grid solutions at five are −88, −49, −10, +29, +68 km for the worse band and −87, −48, −9, +30, +69 km for the mean. At six, the dense worse-band solution is −87, −56, −25, +6, +37, +68 km. Twelve dense arrays and six on the original list tie at a 50% mean. The double-coverage rule uniquely selects +67 to +72 km in steps of one. For instance, −91 to −86 km in steps of one also achieves the 50% mean, with slightly less double coverage. The certificate reports how many layouts remain after each criterion.

The stipulated 4% miss bound requires complete geometric coverage. Every five-station choice leaves a worst-position bound of 100%. So does every six-station uniform choice. The unequal and staggered six-station layouts alone in this comparison reach 4%. The real measurements needed to adopt the two bands are absent. Compare [replacement requirements](README.md) separately.

## Proof for arbitrary real starts and pitches

Let the unshifted component in each band be uniform on $[a,b]$. One uniform common path shift in $[-1,1]$ km is added before checking all stations. A telescope covers a closed radius of 1 km. For any chance of a hit, a telescope must lie in $[a-2,b+2]$. The two padded ranges are less than 6.33 km wide each. A regular array of at most six that touches both must have pitch exceeding 29 km. Hence it can contribute at most one useful telescope in each band. If it misses a band entirely, its smaller hit rate is zero and its mean is at most one half.

The sum of two uniform variables has a symmetric trapezoidal density, decreasing away from its central plateau. Sliding a fixed-width interval toward the center can only increase its mass. Put the extreme stations exactly at the midpoints of the two unshifted components. The equally spaced intermediate stations lie within the original bounding range. This attains both separate one-station maxima at once.

At displacement $u$ from a midpoint, the fraction of allowed common shifts left uncovered is $|u|/2$ for $|u|\le 2$ km, using kilometres throughout. This covers the component widths here. Averaging gives hit rate $1-(b-a)/8$, hence **70.9036875%** and **72.6367625%**. Their average is exactly **71.770225%**. No sampling, step rounding or numerical extrapolation is needed.

## How long a regular line would be required?

| Placement domain | All working | Any one position lost without notice |
|---|---:|---:|
| Original 28 sites, regular | Infeasible | Infeasible |
| Integer kilometres, regular | 82 | 164 |
| Arbitrary offsets, regular | 81 | 163 |
| Integer kilometres, unequal | 6 | 13 |
| Arbitrary offsets, unequal | 6 | 12 |

The two alternative center ranges are each longer than 2 km and their outer endpoints span 161.499764 km. The [verified attainable inner endpoints](../two_images/array.json) span 161.499762 km. Necessity uses the shorter span. Construction uses the longer.

For complete coverage the pitch cannot exceed 2 km. For two hits at every point it cannot exceed 1 km. With larger pitch the pairwise overlaps are either empty or disjoint intervals shorter than 1 km. None can cover a whole band. The gap in the original list between −51 and −31 km already rules out either small pitch on any progression bridging the bands.

For $n$ stations of pitch $p$, one-hit coverage spans at most $2+(n-1)p$ km. Double coverage starts no farther left than the second station minus 1 km and ends no farther right than the penultimate station plus 1 km. It spans at most $2+(n-3)p$ km. The two inequalities give the continuous minima. At integer sites, the left and right stations used in the respective endpoint inequalities must be at most −90 and at least +71 km. Their separation must therefore be at least 161 km, strengthening each count by one.

Witnesses run from −89.5 to +70.5 by twos, or −90.5 to +71.5 by ones, for continuous placement. On the integer lattice use −90 through +72 by twos, or −91 through +72 by ones. These long lines are mathematical controls. No access, scheduling or staffing is implied.

## Check the results

From the root with Python 3.12 or later, run

```sh
python3 -B -m cadence.east.reserves.uniform
python3 -IB cadence/east/reserves/certify_uniform.py
python3 -B -m unittest -v cadence.east.reserves.test_uniform
```

The producer enumerates start and pitch. The independent reader enumerates endpoint pairs, integrating exact trapezoid areas at each station boundary. They check **24** original and **3,403** dense arrays at five stations and **16** original and **2,706** dense arrays at six. The reader verifies the continuous bound, both placements for each minimum, every required deletion and all scope fields.
