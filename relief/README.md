# How much warning would the backups need?

A coordinator has six active cameras and two reserves. A call comes in that a site will be lost. Is there time to cover its part of the shadow? What if the same cloud takes the only available replacement?

The [decision and evaluation plan](plan.md) was fixed at [04adc31](https://github.com/nazeeh111/Second-Shadow/commit/04adc31683a6fda65668df0075b9318edd742427). This tool accepts new site lists and gives directions for each modeled failure. All bundled inputs are **simulations**. The separate [December 30 Aeolia forecast](../cadence/east/forecast.json) stays **ABSTAIN**, with zero confirmed sites and no exclusions. The real alternatives cannot be narrowed to these synthetic bands.

## Start with the timing example

Use Node 22+ and Python 3.11+, standard libraries only. Run from the repository root. Proof files are created only on new paths. Run real planning inputs locally under the ignored `private/` directory and keep them private.

~~~sh
node relief/plan.cjs relief/notice.csv --warning 450 --proof plan450.json
python3 -IB relief/check.py relief/notice.csv plan450.json --warning 450
node relief/plan.cjs relief/notice.csv --warning 449 --proof plan449.json
python3 -IB relief/check.py relief/notice.csv plan449.json --warning 449
~~~

The 13 positions and translated bands come from an [earlier example](../cadence/east/two_images/array.json) with **invented signed measurements**. Readiness delays and the Valley group are illustrative. The notice for a replacement must include everything up to the first required usable exposure. The optimizer minimizes the total number of instruments, including reserves. Given a tie, it prefers fewer reserves. For the chosen counts it then minimizes the necessary notice.

| Warning available | Active | Reserved | Total | Least warning for those counts |
|---:|---:|---:|---:|---:|
| 0 s | 13 | 0 | 13 | 0 s |
| 359 s | 7 | 2 | 9 | 300 s |
| 360 s | 8 | 1 | 9 | 360 s |
| 449 s | 8 | 1 | 9 | 360 s |
| 450 s | 6 | 2 | 8 | 450 s |

**Two different deadlines can apply to the same fleet.** At 449 seconds the tie rule prefers eight active plus one spare. Those counts need at least 360 seconds. A coordinator still deciding how to assign the same nine telescopes can instead use seven active plus two spares with 300 seconds. At 299 seconds even that change is too late to preserve the total. The proof records the preferred allocation under `best` and the assignment requiring the least notice at that total under `flexible`. These plans can start from different positions. Choose before committing the deployment. This second comparison was added after the first verification of the generated cases.

With 450 seconds, place W90, W88, W86, E68, E70 and E72. If W90 is lost, bring W91 and W89 into service. W89 needs 450 seconds. At 449 seconds even replanning all six initial positions cannot maintain an eight-instrument guarantee. With more warning other arrangements may work.

Try `--loss group --warning 3600` on the same menu. The simultaneous loss of E67 and E68 leaves a **988.216 m gap** even if every other site is used. More notice or duplicate instruments at the same remaining positions cannot close it. New coverage would be required on the eastern band between +67.011784 and +68 km, independent of the failed group. Any new site also needs a plan for its own outages.

## Recheck the actual usable subset

The older [grid](grid.csv) assumes any needed reserve can be ready immediately. At zero, one and two reserve instruments the minimum initial counts are 13, 8 and 6. There are 1, 6 and 4 minimizing layouts respectively. [active.txt](active.txt) is one previously studied layout. The files below are rehearsals, never observer reports.

~~~sh
node relief/plan.cjs relief/grid.csv --usable relief/active.txt --proof before.json
node relief/plan.cjs relief/grid.csv --usable relief/interrupted.txt --proof missing.json
python3 -IB relief/check.py relief/grid.csv missing.json --usable relief/interrupted.txt
node relief/plan.cjs relief/grid.csv --usable relief/restored.txt --proof restored.json
python3 -IB relief/check.py relief/grid.csv restored.json --usable relief/restored.txt
~~~

The middle solve exits 2 by design. Removing E68 changes the conditional upper bound from 4% to 100%. A full usable recording from E67 instead would restore 4% on this particular layout. A spare arriving late supplies no such recording. A 100% upper bound means no guarantee, without a claim that missing a real object is certain. The proposed initial panel and the returned set are separate in the proof. The verifier requires the original usable list if one was supplied. Empty lists count as zero coverage.

**Check selection before crediting a site.** The common and per-site upper bounds must hold conditional on each credited contingency, activation decision and rule selecting usable recordings, including the particular returned set if used for inference. For example, suppose B misses precisely when A is lost and A is lost in 4% of trials. B's pooled 4% miss rate would give a false guarantee after losing A. In those trials B misses with certainty. Use a conservative bound across all applicable cases or withhold the response. Hardware calibration on marginal or differently selected data cannot establish this requirement. The checker does not test it.

Use one unique site code per line. Include only sites whose full responses and calibration hold. Treat missing, late, clouded, mistimed or uncalibrated recordings as absent. If a response was usable only over a narrower interval, recompute its support under the predeclared rules before evaluating a new conditional scenario. Never infer usability from a non-detection or fill a gap by changing a file after inspecting an outcome. A potential secondary or an ambiguous disappearance requires independent review and vetoes rejection.

## Supply your own menu

The CSV header is exact. Tab-separated cells also work. Do not embed delimiters, quote marks or private coordinates. Use opaque codes. The offset axis is in kilometres, with up to six decimal places (one millimetre). It is a signed common uncertainty coordinate, never a prediction inferred solely from a separation. The response interval from a particular site can differ between alternatives. Intervals may overlap and be disjoint across rows. Use a new band name for each alternative or separate component.

~~~csv
site,band,left_km,right_km,miss_ppm,ready_s,group,state
*,West,-2,1,20000,,,target
A,West,-2,0,30612,40,Valley,free
B,West,0,1,30612,60,Ridge,fixed
C,West,-2,1,30612,90,Hill,spare
~~~

* Each `*` target row gives one closed band and the upper probability of a **common** failure at any position in it. Leave `ready_s` and `group` empty. Upstream, include the entire allowable common path error in each band's possible positions once. Never average together bands or infer a direction from a range. If the joint physical model has no valid one-dimensional envelope, stop.
* A site row gives its full closed response interval, conditional failure bound given no common failure, seconds to activate as a reserve, optional outage group and state. Keep the same seconds, group and state on all rows for a site. Bounds are integer parts per million. Round uncertain supports inward, targets outward and upper failure bounds upward. No measured recovery bound means omit that response or give a miss bound of 1,000,000.
* `free` sites can start active or accept a reserve. `fixed` sites must start active. `spare` sites can only take reserves. `lost` sites are barred. The `--loss` family is `none`, `one` (default) or `group`. The last tests every single-site removal plus every entire nonempty group, one event at a time. No probabilities are assigned to these outages. Model any additional common-mode risk separately. No presumed independence across cameras.
* Each camera can be used once. Survivors stay in place. After a particular failure, simultaneously activate at most `--spares` new sites, each within `--warning` seconds. Defaults are two and zero. This needs genuinely interchangeable reserve instruments and independent parallel access with enough time for alignment, clock and validation. If that is unsupported, use zero spares or a stricter menu. An active site is assumed ready from the start. Never enter a post-start repair as if it supplied a missing observation.
* Up to 20 site codes, 32 named bands, 192 rows, 3 reserves and 86,400 seconds of lead time. Labels start with an ASCII letter or digit and contain at most 32 letters, digits, spaces, underscores, plus signs, periods or hyphens. Use consistent capitalization. Order of the first site rows determines ties. Treat a different table or set of assumptions as a different calculation.

[precision.csv](precision.csv) also has a single-point alternative, a mandatory position, a standby-only option and a barred site. The earliest qualifying warning for a single loss is 45 s. At 44 s the standby replacement for Second is too late. With 2% common failure, a conditional miss of 30,612 ppm yields 49,999.76 ppm overall. At 30,613 ppm it is 50,000.74 ppm, just over the threshold. Both rates are synthetic.

## Why the answer is exact for these inputs

For a given position and alternative let $c$ be the common failure bound. Let $q_i$ be the applicable conditional miss bound of each site still operating there. The chance of no detection is bounded above by

$$
c+(1-c)\min_i q_i.
$$

All cameras missing implies any given camera missed. The bound allows perfectly dependent failures. The smallest bound is sharp without more assumptions because the conditional miss events could be nested under a single uniform random variable. If no response applies, set the bound to one. Compare integer products before rounding for display. Physical omissions such as overlap or a compromised photometric window belong in the upstream response model. The code cannot establish these inputs.

Split each target at all clipped interval endpoints. On every open span the set of available responses is constant. Closed intervals covering the interior extend to both ends. A singleton target is tested directly. The solver needs no sampled grid. A gap record gives the two limiting coordinates of a failed span. Its endpoints may themselves be covered. An isolated covered point separates the gaps on its sides. A zero-width gap marks an uncovered singleton target. There is no discretization allowance beyond the declared input rounding.

One bit of a large integer represents each subset of sites. The planner intersects tests for acceptable response on every span. For each possible removal $F$, it evaluates the surviving subset after deleting $F$. Write $G_0$ for the family of initial sets whose survivors pass and $E$ for timely, intact locations that can take a reserve. Recursively compute

$$
G_{j+1}=G_j\ \cup\ \{A:\exists i\in E,\ A\cup\{i\}\in G_j\}.
$$

By induction this describes exactly the subsets recoverable with at most $j+1$ activations. Intersect across removals and require initial coverage, all fixed sites and no barred or standby-only sites in the initial choice. Count the successful subsets by cardinality. Test distinct readiness times by binary search for the minimum total's chosen pair of counts. The returned actions choose the fewest new sites and then the smallest numeric site mask in input order. No layout sampling or random solver is involved.

A failure certificate uses monotonicity. Starting every eligible initial site cannot make a response harder. Any extra survivor that a smaller plan would activate is already present. Any extra site hit by the outage is unavailable to both. Thus if even that initial set fails, no smaller one can pass. The reason distinguishes a gap at the start, a gap after removal even with all possible stations, a timing restriction and insufficient reserves.

The [Python reader](check.py) reconstructs the table independently. It tests endpoints and interior half-coordinates, merges intervals for gaps, builds the sets that fail under **every** usable activation, and counts layouts independently. It verifies the exact witness and all replies, including the one-second-lower boundary. The checker validates a conditional result, including a valid impossibility proof. It does not authenticate evidence. A verified obstruction is still an obstruction.

## Reproduction

~~~sh
python3 -IB relief/fixtures.py
python3 -B relief/test_plan.py -v
python3 -B relief/unseen.py
~~~

The [192 generated cases](generated.json) were seeded from the frozen plan after both implementations existed. Separate literal enumeration searched every initial and contingent subset on each small menu and checked a half-millimetre lattice including all integer endpoints and intervening cells. All 55 feasible and 137 infeasible outcomes agreed on the first run. The checks included 77 grouped-outage cases and 128 usable lists. Four required positive notice for the chosen optimum. These are regression data, without claims about the prevalence of field failures. The original digest covers the initial certificate fields. The replay also compares the later fleet threshold to a separate minimum over all tied allocations.

The solver exits 0 for a passing conditional design with no failing returned set, 2 for a blocked layout or failed usable subset, 1 for malformed input or I/O failure. The checker exits 0 for a verified claim and 1 for rejection. Never act on malformed, unverified or incomplete output. Physical validation remains pending.
