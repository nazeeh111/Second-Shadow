# When does a reserve telescope arrive in time?

The December 30 [forecast](../cadence/east/forecast.json) is frozen. Its answer is **ABSTAIN**. This is a separate planning exercise. It cannot infer a signed sky position, set a clock, validate a site, infer a false exclusion rate or issue a field exclusion. Nothing here asserts that a camera actually recorded anything.

## Define the decision before solving

Accept a finite list of named alternatives. Each alternative has a **closed** band of possible scalar offsets, or a single point. A band must already enclose every allowed joint position for that alternative. For example, a common path translation shifts the moon relative to every site together. Include its entire range in the band once. Do not draw independent shifts or replace a separation range by a known offset. If one dimension or a union of one-dimensional bands does not capture the joint uncertainty safely, stop upstream.

For each site and band accept any finite union of closed intervals of uniform usable response, clipped to the band. Account upstream for the full observing window, primary overlap and blending, cadence, noise, timing and recovery uncertainty. Outside these intervals no evidence is available. For band $j$ take an upper bound $c_j$ on a common loss and an upper bound $q$ on the conditional probability that a given usable interval fails, given no common loss. Both apply pointwise and uniformly to the named alternative. Credible upper bounds must include calibration uncertainty. At a position, credit the smallest $q$ among applicable sites. Bound the probability of no detection by

$$
c_j+(1-c_j)\min q.
$$

Use one for a missing minimum. Allow arbitrary dependence, including perfectly correlated residual failures. No multiplication across telescopes. The threshold is **at most 5% at every allowed position of every band**. A common loss rate over 5% alone rules out the layout. These are inputs to a conditional calculation. Treat an unsupported response as absent. A point on a target endpoint counts. A gap of any positive width fails.

An available site holds at most one instrument. Lock already assigned sites, bar lost sites and allow standby-only sites. An initial layout must pass before any failures. Choose one contingency family before solving.

1. No further removal.
2. The loss of any one site.
3. Any single-site removal or the simultaneous loss of every site in any one named group. A group can remove potential backups as well. Do not assume separate groups fail together in this exercise.

A removed site and instrument are unavailable. All survivors stay fixed. An idle, eligible site can take one of at most three interchangeable reserve telescopes only after warning and only if its setup delay fits the common notice. Delays include all access, setup and clock checks. Each must allow a usable recording from the first required exposure. Assume parallel activation and no shared travel constraint. Otherwise disable that alternative. No replacement can fill a gap in an existing recording. Require a complete response for each contingency separately. Count all instruments, including prepositioned ones and reserves, before loss. Maximize no average over positions or forecasts.

For each allowed reserve count find the minimum initial count, count distinct minimizing assignments and exhibit a response for every removal. Choose the minimum total, breaking ties in favor of fewer reserves. Find the **least notice** that permits that optimal pair of counts. Show the loss of the guarantee one second earlier if applicable. A proof must allow an independent implementation to recover the geometry, effort, counts, resource trade and activation directions. For actual usable returns, evaluate exactly the specified subset separately with no reallocation. Do not credit an unknown, clouded, partial or uncalibrated row. A possible or ambiguous secondary always vetoes exclusion.

## Predeclare checks

1. Recreate the published [two-image control](../cadence/east/two_images/array.json) and the [pre-existing reserve results](../cadence/east/reserves/reserves.json). Its positions, core widths, translated alternatives and 4% risk bound are synthetic. Reproduce active minima of 13, 8 and 6 on that integer grid for zero, one and two reserves. Re-evaluate the published six-site subset after deleting +68 km and then adding +67 km. Preserve the real forecast and its alternative solutions unchanged.
2. Use the same geometry with illustrative readiness delays, one-second resolution, then force a common group loss. Check mixed precision, fixed and standby-only sites, a single-point target, exact endpoint touches, gaps one millimetre wide and rates around 5%. Document cases where more telescopes cannot help. Identify even very short gaps and certify why the proposed repair is sufficient. Distinguish the design objective from the actual returned subset.
3. After the two implementations are fixed, compare their results on at least 128 independently generated small unfamiliar rosters against literal enumeration of initial and replacement sets. Derive the pseudorandom seed from the SHA-256 of this plan. Include cases with no solution, safe and unsafe redundant arrangements, repeated site intervals and missing responses. Preserve discrepancies, corrected cases and search limits. Reject changed costs, unsupported data and damaged proofs. Do not select on the outcome.

Use integer millimetres and parts per million for inputs. Compare compound risks before rounding. Place no credit outside the declared bands and intervals, no claim on uncovered models, no interpolation across missing coverage and no location or observer identifiers in public evidence. Report the software's finite roster limit explicitly. Keep the full reusable calculation private by default in the sense that a participant's rows stay in their local process. Only synthetic examples belong in this repository.
