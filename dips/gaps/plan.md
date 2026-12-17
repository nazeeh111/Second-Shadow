# When can two dips be distinguished?

## Status before the paired replay

This is a separate, post-forecast **development** study. It reuses known 40 Hz spacecraft noise. The previous [single-dip study](../forty/) and the [CTIO peak displacements](../red/) are public. We know their individual responses. We have not scored the following two-body combinations. The registered [ten-observation ground transfer](../nights/plan.md) has a different denominator and awaits source access. The Aeolia family decision remains ABSTAIN.

The test asks whether saving a second separated candidate can recover a dip hidden from a single-peak report, and when the shutter permits evidence of a return to baseline between them. The additional search must never silently turn a primary detection into a confirmed secondary or an inconclusive event into negative evidence.

## Fixed timing and geometry

Use the two eligible 241 s blocks, 2 and 6, of the [Hubble FGS sample](https://science.data.nasa.gov/fits/sample-files) with the SHA-256 and validity checks in [telemetry.py](../forty/telemetry.py). These are summed photon channels in a test-mode recording of NGC 4151. We use a nominal cadence and rectangular exposure of 25 ms, with midpoint zero at the first sample. This does not establish timing accuracy or even constant target flux. Divide the summed channels by the block median. Do not remove windows for alarms or variability.

Use a central chord on a 39.4 km primary and a 1 km impact on a 4.30 km moon at a common 14.5 km/s. Round the half-duration of each geometric chord to the nearest microsecond. The resulting half-widths are 1,358,621 and 131,261 µs. Let g, in µs, be the signed distance in time between the two nearest geometric contacts. The secondary midpoint is the primary midpoint plus or minus the sum of the two half-durations and g. Use both orders at every value

~~~
−300000, −100000, 0, 12500, 25000, 37500, 50000, 100000, 250000, 1000000, 4000000.
~~~

These are controlled one-station test traces. They do not locate any moon, select orbital elements, represent all possible site chords or infer a phase distribution. The first value places the whole shorter geometric dip inside the primary. The second puts it in partial overlap. Zero gives touching contacts.

For each source fraction 1 or 1/2 the same stellar component disappears in both events. The full deficit is that fraction times $1-10^{-0.4(1.3)}$. Keep every measured fluctuation and add the synthetic normalized deficit with a negative sign. Do not thin photons, retune variance or simulate a second star at a different location. This is a detector comparison on fixed noise.

- **Geometric.** Integrate the union of two opaque intervals over each exposure. Count their overlap just once.
- **Optical diagnostic.** Integrate the same rectangular primary and add the 550/700 nm finite-star Fresnel deficit of the 4.30 km disk only outside the primary interval. Use the same fine primitive as the single-dip test. The primary is geometric. This hybrid omits coherent diffraction by two bodies and does not model the HST bandpass. A fringe in a merged event cannot qualify as a distinct geometric dip.

## Paired placements and masking

Use Python 3.14 Random(39620261217). For each of 1,024 draws choose one of the two eligible blocks uniformly with replacement, then choose a primary center uniformly from integral microseconds in [10000000,231000000). Reuse both choices across all 88 combinations of model, fraction, order and gap. Include a primary alone for each draw and fraction and each unaltered block once. Shuffle the 92,162 records with the same generator. An isolated executable receives sample times and fluxes only. It receives no truth, geometry, trial ID, mask, result or block index. Only signal processing is blinded. Seeds and code are public.

Use the original widths in the original order, median, MAD scale, minimum depth 0.18, six-scale threshold, and strict comparison of the summed deficit against the current threshold in the published floating-point order. Exact equality to that threshold leaves the earlier box in place. Keep the best box. Seek a second by the same rule with the first support removed from eligibility. Its sample indices must be disjoint and its center at least 0.30 s from the first. Never recompute the baseline. The second stage cannot change whether the original returned any peak. Retain the location of a quiet sample between the two boxes when present, where normalized light is at least the full-block median minus 0.10. Preserve all wrong peaks.

Score the following separately at each setting.

1. Count a strongest-only match if that one center is within 100 ms of the true moon center.
2. Require a joint match to both true centers within 100 ms, allowing either reported order. Count joint matches that also have a quiet sample between the two fitted boxes separately. Without injection truth, two such candidates require review.
3. For the primary score require a joint match, a quiet sample between the two fitted boxes whose entire exposure lies in the true clear gap, and no corresponding two-center match in the paired primary-only record. This last score is a truth-assisted diagnostic. It cannot be computed from an unknown field recording alone.
4. Count the primary-only triggers for two candidates separated by a quiet sample, regardless of whether they coincide with a trial location. Also report unmodified alarms separately. An unmodified trigger has unknown physical origin. Neither a match nor an alarm is a satellite discovery.

Give simultaneous one-sided 95% Clopper–Pearson limits for the 88 primary scores and the complements of the two primary-only review rates, using Bonferroni over 90 cells and outward rounding to parts per million. The repeated placements randomize only block selection and time. They do not supply independent telescopes, new skies or a frequency of false field exclusions. Other counts are descriptive.

The exact fraction of integer clock phases with a complete exposure in the true gap is $\min(1,\max(0,(g-25000+1)/25000))$. Also give the continuous phase result with the +1 removed. Check the discrete formula by enumeration, and report both the eligible draws and their scored subsets. This is a ceiling for the specified truth-assisted rule, not a bound on all possible uses of a light curve.

## Reproduction and stopping

Publish the generator, second-peak method and diagnostics before any scored two-body run. Keep the first complete valid run, the source version, the masks and the failed attempts. Do not choose a favorable gap or noise subset to issue a certificate. Check detector equivalence against the original for every primary-only control and every injected trace whose zero-based draw number is divisible by 32 (4,866 reference scans including controls), and independently recount the trial records and confidence limits. Failure to reproduce a disposition invalidates it until resolved. Never grant deployment credit from this analysis.
