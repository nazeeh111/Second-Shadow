# Planning for a lost station

**[Try the offline rehearsal](https://nazeeh111.github.io/Second-Shadow/coverage30.html)** · [Download the HTML file](../../../docs/coverage30.html) · [Plan fixed before this comparison](https://github.com/nazeeh111/Second-Shadow/commit/158b06886d35a4f5f2c592bd3f06d879099e64c0) · [Results and repairs](reserves.json) · [Independent check](audit.py)

## The decision changes with the warning time

Imagine losing one telescope in the [six-position example](../two_images/). If you know which telescope failed while there is still time to move and start recording, two spares can cover any one loss. One spare would require a different starting layout. If you can only find out during or after the event, an empty location cannot help.

These minimum counts are for a simulation with integer cross-track offsets, in kilometres. Every starting layout must cover both alternative ranges. Each reserve is a separate instrument. The lost instrument and its position are unavailable. No surviving instrument moves.

| Warning | Minimum active | Spares | Instruments including spares | Minimizing layouts | Mean two-hit rate of the chosen layout |
|---|---:|---:|---:|---:|---:|
| Before the first exposure | 6 | 2 | **8** | 4 | 16.9961% |
| Before the first exposure | 8 | 1 | **9** | 6 | 58.4530% |
| None | 13 | 0 | **13** | 1 | 100% |

In each row the chosen layout maximizes the average probability of two simultaneous geometric hits among the minimizing layouts. An exact tie selects the lexicographically smallest list of offsets. No probabilistic assumption about station failure times enters this comparison. The advance-warning counts depend on having access to the required empty sites and time to place, calibrate and synchronize the spares before recording. No such access has been demonstrated.

**The real [Aeolia decision](../decision.md) remains ABSTAIN.** There are no measured signed positions or confirmed station locations in this exercise. The 4% simulated upper bound assumes a 1% common model failure budget, 2% regional outage budget and 1% conditional signal loss budget. A gap makes the worst-position upper bound 100%, even if the mean simulated hit rate is 99.7697%. Neither bound transfers to the campaign. Missing or clouded records supply no negative evidence.

## Which sites can substitute for a loss?

The six-position layout is −90, −88, −86, +68, +69 and +71 km. Supposing every other position on the grid is still usable, one minimum response for each loss is shown below.

| Lost offset | Add before recording | Number of spares |
|---:|---|---:|
| −90 | −91 and −89 | 2 |
| −88 | −89 and −87 | 2 |
| −86 | −87 and −85 | 2 |
| +68 | +67 | 1 |
| +69 | +70 | 1 |
| +71 | +70 and +72 | 2 |

For example, removing +68 opens a gap from +67.011784 km inclusive to +68 km exclusive. It is 988.216 m wide. Adding +67 restores full coverage if that instrument records the complete interval. If both +67 and +68 are unavailable, no permissible addition can recover the gap. Selecting a position in the rehearsal cycles through active, lost and empty. Reopening a lost site is a new hypothetical scenario.

**Counts alone do not determine protection.** Of the 166 eight-station layouts covering both bands initially, only six meet the one-spare condition. For example, adding +67 and +70 to the original six covers both bands. If −88 is lost, the negative band needs both −89 and −87 to fill the gap.

With only one spare, start at −90, −89, −87, −86, +68, +69, +70 and +71 km instead. A failure at +69 or +70 leaves continuous coverage. Each of the other six failures needs one addition.

At the six-station budget, the maximized mean, the minimax choice and the [adapted Arrokoth stagger](../../../comparison/) all need two spares in the worst case. Both uniform optimizations on the [original 28 candidates](../../../certificate.json) concentrate in the positive band and fail before a loss. That list includes −92 through −83, −71, −51, −31, −11, +9, +29, +49 and +64 through +74. An equally spaced array restricted to this list cannot use all the intermediate offsets available on a contiguous grid. The [follow-up](spacing.md) permits every integer and then every real position. With equal spacing the mean can reach 71.770225%, but five or six stations still leave a gap. All five methods keep their earlier placements. The replacement analysis does not lend extra instruments to any baseline.

## A counting proof

Each telescope covers a closed interval with a 1 km radius. The two ranges to cover after a shared primary shift are [−90.298921, −85.971216] and [+67.011784, +71.200843] km. Every unit segment meeting the interior of a range can be covered only by its two integer endpoints. The endpoint locations form two separate paths with seven and six vertices. An empty position means one without a working telescope.

- **Two spares.** Empty positions cannot be adjacent. Otherwise the intervening segment is uncovered from the start. The largest empty sets on the two paths have four and three positions. This leaves at least six active stations. The constraint also suffices. When one active station fails, put an instrument on each empty neighbor of the lost position. There are at most two.
- **One spare.** Two empty positions two steps apart would require two replacements if their middle station failed. Thus empties need separation at least three steps on each path. At most three and two positions can be empty. Eight active stations are necessary and sufficient. Each possible loss has at most one empty neighbor.
- **No warning.** Even one empty position would allow the loss of its neighbor to uncover an interval. All thirteen positions are forced.

For $k$ empty positions on an $n$-vertex path, requiring at least $d$ steps between successive positions leaves $\binom{n-(d-1)(k-1)}{k}$ choices. Subtract $(d-1)(j-1)$ from the position of the $j$th empty vertex to remove the extra spacing. The two path counts multiply. This gives four minimum layouts for two spares and six for one spare.

For an arbitrary collection of active, available and lost positions, scan the segments from left to right. At the first uncovered one choose the right endpoint if it is available. Any completion must take an endpoint. Replacing a proposed left endpoint by the right keeps the already covered segments covered and can help the next one. If only the left endpoint is available it is forced. If neither is available the gap cannot be filled. This proves the returned addition count is minimal.

### Dependence on the grid

Twelve distinct active telescopes suffice without warning on a half-kilometre lattice. Start with −90, −88, −86, +67, +69, +71 and also observe at each of these offsets plus 0.5 km. Either set alone covers both ranges. Conversely, the certified [attainable inner intervals](../two_images/array.json), with the common shift included, contain six possible center positions more than 2 km apart. The [witnesses](reserves.json) use the two ends and the midpoint of each interval. Any one loss must leave one telescope covering each of these points, so two distinct initial telescopes per point are needed. A single station cannot serve two points. Twelve is also a lower bound with freely chosen real offsets. This argument gives no guarantee of independent weather, safe access or actual station spacing.

## Reproduce

At the repository root use Python 3.12 or later and Node.js 22 or later. Both readers work offline. The first replays the signed position certificate. The reserve reader checks the layout scores with exact trapezoid areas under the convolution of the uniform component and shared-shift distributions. It independently tries all spare combinations at the declared budgets. It also computes the minimum number of additions for every disjoint assignment of active and lost sets by trying every possible next instrument.

```sh
python3 -IB cadence/east/two_images/audit.py
r=cadence.east.reserves
python3 -B -m "$r.study"
python3 -IB cadence/east/reserves/audit.py
python3 -B -m "$r.study" --lost 68
python3 -B -m "$r.study" --lost 67 68
python3 -B -m "$r.study" --active -90 -88 -86 68 70
python3 -B -m "$r.page"
python3 -B -m unittest -v "$r.test_reserves"
node cadence/east/reserves/verify.cjs
```

When `--active` is omitted the reader starts from the six-station layout and removes the listed losses. With `--active`, give exactly the surviving active stations, omitting any entries also declared lost. An empty additions list means the surviving array works already. A null result means a gap cannot be repaired on this grid.

The [browser calculation](engine.cjs) and [isolated Python audit](audit.py) agree on all 8,192 subsets and all 1,594,323 assignments of the three station states. The Python audit hashes the ordered stream of exact rational scores separately from the stream of minimum addition counts. The latter uses increasing lost masks, then decreasing active submasks of the remaining grid. Each byte is the minimum count, or 255 for impossible. Both the browser code and the Python placement solver are checked against this [record](audit.json). These counts enumerate inputs and carry no frequencies of occurrence in nature.
