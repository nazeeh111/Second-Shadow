# Which arrivals can a camera rule out?

**Five of eight new eligible files met the registered criterion on archived noise.** Three of six still pass after dropping both records of a double star. In those calculations a simulated optical dip was added to the recorded flux. A real detector can smooth that dip. At U102, 10 ms sampling coexisted with a reported 125 ms response. Applying a two-stage response removes most of the on-time guarantee.

**Aeolia remains ABSTAIN.** This is a software experiment on public Uranus photometry. No file below is an Aeolia station. Missing or clouded records have zero negative weight. The geometric obstruction in the [forecast](../../forecast.json) persists at perfect detector sensitivity.

[Inspect the timing gaps](https://nazeeh111.github.io/Second-Shadow/arrivals.html) · [Block counts and durations](blocks.csv) · [Research note, 5 pages](arrival.pdf) · [Single-file LaTeX bundle](arrival-source.tar.gz) · [Build and numerical checks](article.py)

[Before reading the data](plan.md) · [Inputs](inputs.md) · [Exact rules](challenge.md) · [Results](decisions.json) · [Independent recount](audit.json) · [Reproduction ledger](replay.md)

For a private quiet clip, run the [continuous camera rehearsal](camera.md). A second implementation reproduced every timing interval on the two usable Hubble test blocks. No field observation was involved.

## Inspect a time or a trial

The [offline explorer](../../docs/arrivals.html) starts on the earlier of the two silent half-light injections. The second button moves to the other case. The colored band shows the continuous timing bounds. The points below refer to actual injection trials. Select a different record, original block number, fraction or gap. The timing bounds change with the recording and light fraction. The camera response comparison is separate and always concerns U102A.

The [CSV](blocks.csv) records 72 blocks at three fractions. Durations are integer microseconds within the 235 s arrival range. Each trial count is local to the block. The sum of the three timing durations is always 235,000,000. In each file the number of trial outcomes across its blocks is 1,024 per fraction. An unmodified block can raise several nearby alarms. The CSV counts all local tags and the web inventory counts blocks with at least one tag.

Run both commands from the project root to check the published page against the commitments and independently compare the visible results with every disclosed trial byte. The time lookup uses closed inner and outer sets. Gaps include domain endpoints only when those endpoints lie outside the outer set.

~~~sh
python3 -B -m dips.sweep.atlas
node dips/sweep/atlas-test.cjs
~~~

## What passed?

We screened all 46 registered tables from 32 observations. Of 911 whole blocks, 808 failed a timing, quality or geometry requirement. Another 31 passed the other cuts with an interval exceeding 25 ms. All 72 fast blocks from 15 files entered the experiment. No later normalization failure removed a file. We required **both** zero alarms on every unmodified fast block and guaranteed localization within 100 ms for **every real arrival** from 3 through 238 seconds on every such block, at full and half disappearing light. Each table uses one or more disjoint 241 s windows. We never join ingress to egress across missing time.

| Sampling group | Files selected / scheduled | Observations selected / scheduled | U identifiers selected / scheduled | Passing files | Passing observations | Passing U identifiers |
|---|---:|---:|---:|---:|---:|---:|
| Previously unused identifiers | 8 / 22 | 8 / 17 | 8 / 16 | 5 | 5 | 5 |
| Earlier identifiers at other telescopes | 7 / 24 | 6 / 15 | 3 / 7 | 2 | 2 | 2 |

The five new passing files were U28, U84, U102A, U102B and U134. U83, U137 and U144 triggered on unmodified data. U14 Las Campanas egress and U36 Maunakea egress passed in the separate repeat group. U14 Las Campanas ingress triggered twice at the block level. The observation appears once in the passing count because one file passed. The record-level statuses survive in each summary's outcomes table.

### One time series, two components

[French et al., §4.21](https://doi.org/10.1016/j.icarus.2023.115474) report two components of U102 during the same IRTF observation on July 8, 1992. The [post-disclosure comparison](overlap.json) found different table digests but matching signal and time column digests over all 648,975 rows. Fast blocks 22, 23 and 24 also match after independent normalization and removal of the first time tag. All 15 files were checked, leaving 69 distinct normalized blocks. A different hash alone cannot prove independent noise.

Counting that recording once gives four passes in seven new files. Omitting both U102 entries gives three in six with 23 fast blocks. These are sensitivity analyses. The registration counts archive IDs, with no independence assumption. The main yes-or-no result requires at least one pass.

## What went wrong in the blind test?

Each row below represents 15,360 challenges on fixed historical noise. The three procedures receive the same 1,024 center, block, timing and optical choices per file at each fraction. The local detector retains every qualifying tag. One-peak and two-peak searches use the earlier scoring procedure. A matched alarm can also be present on the unmodified block. The column marked **Away** excludes those coincidences from matched counts.

| Light fraction | Procedure | Matched | Away | Misplaced only | Silent |
|---|---|---:|---:|---:|---:|
| Full | Local | 15,341 | 14,656 | 19 | 0 |
| Full | One peak | 12,307 | 12,306 | 3,053 | 0 |
| Full | Two peaks | 13,056 | 13,050 | 2,304 | 0 |
| Half | Local | 15,028 | 14,343 | 330 | 2 |
| Half | One peak | 12,288 | 12,287 | 3,072 | 0 |
| Half | Two peaks | 12,292 | 12,286 | 3,068 | 0 |
| Quarter | Local | 9,437 | 8,752 | 2,089 | 3,834 |
| Quarter | One peak | 7,376 | 7,375 | 3,448 | 4,536 |
| Quarter | Two peaks | 7,437 | 7,431 | 3,387 | 4,536 |

The local test vetoed 16 of 72 unmodified blocks. Each peak test vetoed 12. At half light, 2,737 draws produced a match with the local rule alone relative to the two-peak search. One went the other way. The returns have different review burdens. These are paired outcomes at fixed input resources.

Both silent half-light trials occurred in the first CTIO 1.5 m U14 block. The injections at 79.312231 and 79.355335 s lie in an **open** gap from 79.110 to 79.670 s in even the optimistic set. No assignment within the unfiltered assumptions can produce an on-time local alarm there. The empty sets occurred on two specific draws. The entire gap is not necessarily silent.

A hypothetical policy that excluded on silence would make 0, 2 and 3,834 false rejections at the three fractions for the local detector. Treating misplaced alarms as negatives would add 19, 330 and 2,089. No field exclusions were made and the field false-exclusion rate remains unknown. Each reported statistical limit is conditional on a recording and the specified placement law. [An independent check](audit.py) reconstructs the placements and evaluates complete integer binomial tails for all 405 limits. The family error budget covers 1,242 potential claims at 5% in total. With 1,024 matches in one cell the lower limit is 99.0165%. No independence of files or simultaneous observing stations is assumed.

## Does electronics delay matter?

The [first response calculation](response.md) tested all seven fast blocks from U14 CTIO, U102A and U137 at the time constants described by [French et al.](https://doi.org/10.1016/j.icarus.2023.115474) Their paper reports the U14 step-response estimate in §4.8.1 and the U137 model in the discussion of Fig. 34. We tested both one and two identical low-pass stages as model alternatives. The initial half-light localization guarantee over U102A's 705 s drops from 705 s to 41.455 s for two stages without timing correction. Subtracting the assumed mean delay of 250 ms raises that sufficient bound to 581.78325 s.

A [sharper test](sharp.md) uses the exact positions of the five central and 92 flank samples. It asks which arrivals can both succeed and fail as the shutter weighting and timing change. A sample cannot play both roles in any on-time alarm. An adverse exposure assignment can therefore move every eligible alarm candidate in the unfavorable direction at once. This construction permits different timing errors and shutter weightings at every exposure, and a different assignment for each arrival. It does not require a physical shutter to behave this way over a night.

**Half light, two 125 ms stages, U102A.** Each row partitions the same 705 s. Durations below retain microsecond units in the files. Guaranteed means for both optical profiles and every allowed exposure. Impossible means no exposure in this model can localize. Either outcome is achievable for each optical profile separately. Unresolved means the bounds do not decide.

| Grid | Delay subtracted | Guaranteed (s) | Impossible (s) | Either (s) | Unresolved (s) |
|---|---:|---:|---:|---:|---:|
| 250 µs | 0 ms | 180.454250 | 225.654750 | 287.374250 | 11.516750 |
| 250 µs | 250 ms | 626.949250 | 42.588000 | 33.676750 | 1.786000 |
| 25 µs | 0 ms | 183.149325 | 228.130900 | 292.570950 | 1.148825 |
| 25 µs | 250 ms | 627.628200 | 42.697975 | 34.503750 | 0.170075 |

On the registered 250 µs grid, the uncorrected either-outcome duration exceeds half of the earlier 571.99725 s gap by 1.375625 s. The [separate enumeration](direct.json) reproduced every half-light component count and duration at that resolution, then refined it. At the finer resolution at least 150.7591 s shift from impossible before to guaranteed after the specified correction. This follows from the corrected lower length minus the uncorrected upper length. The 25 µs grid subdivides the same 250 µs optical slopes. It supplies no additional optical information. Neither grid bounds error in the real diffraction calculation.

## What should observers record?

Preserve the original clock evidence, an independent step or flash test through the whole camera and timestamp chain, the exposure weighting, the light split of a double star, noise and saturation information, and the complete usable windows. A high frame rate alone cannot validate timing. Keep private locations and raw files private. Use the [observer packet](../../OBSERVE.md) and [camera rehearsal](../disc/README.md) separately. A stronger sensitivity test alone cannot remove a moon hidden by the primary.
