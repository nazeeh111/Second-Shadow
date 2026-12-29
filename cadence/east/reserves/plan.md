# How much warning is needed to use a replacement?

The [two-image exercise](../two_images/) already found one six-position solution and the thirteen integer positions needed for any one loss without notice. Its input readings are synthetic. This follow-up asks about the decision between those two cases. It does not change the [Aeolia forecast](../forecast.json) or its **ABSTAIN** decision. No observers, travel times or resolved images are available.

## Freeze the resource model

Use the signed alternatives and outward-rounded bands in [array.json](../two_images/array.json) at revision `ceb2245964d6da4ea8a9de743ef8bd71cb7b9b0d`, SHA-256 `852a413b09611afb7e2e6ace7e5fdd025b4eda5daeecdcd848c51f989a187383`. Include one shared ±1 km path shift. Each active station covers a closed interval of radius 1 km. A gap of any positive width fails the worst-position criterion. Score a fully covered layout at the pre-existing 4% simulated upper bound. Use 100% otherwise. The target is 5%. Mean geometry uses the [prior scoring convention](../two_images/array-plan.md). It is separate from this test. Keep the 16 real catalogue alternatives outside this simulation.

Start from distinct integer offsets from −91 through −85 and +67 through +72 km inclusive. Other integer offsets in the original grid cannot reach either band. Distinguish three states at each position.

- Active stations have the stipulated complete response.
- An available position has no credit. A spare telescope can occupy it only before observations start.
- A lost position cannot be reused, even by a different telescope.

Initially all unused positions are available. Require full initial coverage. In turn lose **each** initially active telescope and its location. No other locations fail in this design test. Keep every survivor fixed. For each of zero, one and two reserve telescopes, find the fewest initial active stations permitting restoration for every such loss. Also report the total instruments including reserves and count all minimizing initial layouts. Use greatest mean two-station coverage, then lexicographically smallest sorted offsets to break ties at equal initial count. Compare with the known six-position choice, the two optimized uniform solutions, the detection-first choice and staggered solution, all at the original budget of six.

With warning, the location of the failure is known in time to place all required reserves at distinct still-available offsets and obtain complete usable coverage from the first required exposure. No transfer, extra travel, response reliability or simultaneity is inferred. **Without sufficient warning apply the zero-reserve result.** A spare, a partial recording, an interruption, a cloud report or a missing observation supplies no negative evidence.

## Verification and scope

Independently check all 8,192 initial subsets, including empty and fully deployed cases. For the interactive rehearsal also allow arbitrary sets of unavailable sites. Find the minimum number of additional offsets without using an unavailable site, or report impossibility. Check every disjoint active and lost assignment against a separate exhaustive method. Describe the limitations of this grid. In a separate sensitivity calculation allow distinct stations anywhere on a 0.5 km lattice and on the real line. Bound the minimum no-notice single-loss count using the original attainable inner intervals and exhibit placements if possible. Do not infer access or practical independence from a spacing.

Report conditional simulated results only. No change in a sky position, field schedule, calibration, claimed false exclusion rate or observation status is permitted by this exercise.
