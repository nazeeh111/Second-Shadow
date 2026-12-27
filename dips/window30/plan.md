# A quiet-camera test for the whole December 30 recording

The [East Asia field instructions](../../cadence/east/) request 330 seconds.
The [241-second optical rehearsal](../sweep/camera.md) was built for
another interval. It can inspect the first part of a longer clip while
missing a late photometric failure. Test the entire requested span in
one calculation. Do not alter the issued forecast, observing decision,
legacy diagnostic, detector or published calibration results.

**This is a new development test on known data.** The geometry,
[earlier CTIO trials](../red/), [Hubble engineering tests](../forty/)
and [existing arrival bounds](../sweep/) are known. No session counts
as an Aeolia observation or an untouched event. Favor recovery throughout
the interval over the average chance of finding a randomly placed dip.

## Private rehearsal

Use a separate quiet rehearsal, with time zero at its chosen start. Keep
the existing six-column format and admission checks. Require a complete
330-second baseline after clock uncertainty, 20–25 ms exposures, no
saturated, missing or flagged rows, signal-to-noise at least 10 per
frame, absolute timing error at most 5 ms, no overlapping shutters and
worst-case spacing at most 25 ms. A declared common offset cancels in
adjacent spacings only if justified independently. Require duty at least
90% at each neighboring pair and across the whole interval under the
clock model. Accept padded recordings and use every sample whose shutter
could touch the window. All retained samples share a single reference
level, the lower median. No recentering or picking the better subclip.

Apply the [frozen local contrast rule](../sweep/challenge.md) to all
eligible tags in the retained clip. A tag needs at least three samples
within 25 ms. The central mean must fall by at least 18% relative to each
of two positive flanks 2.30–2.75 seconds away. Report any blank alarm
before interpreting the sensitivity screen. Check all real arrival
times from 3 to 327 seconds inclusive with a ±100 ms matching tolerance.
The three seconds on either end protect the background comparison.
There is no guarantee for a dip in those two end regions.

Test the same two tabulated optical inputs, a 4.30 km disk, 1 km
impact parameter and 1.3 magnitude drop before dilution. Treat the
stored binary64 primitive values and piecewise linear interpolation as
the model. Report full, half and quarter disappearing light separately.
Do not infer the band's depth or the response of an actual instrument.
The reference speed is 14.5 km/s. Vary its time scale by a continuous
speed factor from 0.98 to 1.08, giving 14.21–15.66 km/s. This stress
interval includes the printed 14.95 km/s. It is not a probability
distribution, a bound derived from relative astrometry or a new
diffraction solution for the December 30 star.

## What counts as an adequate response?

At any nominal sample the added deficit can be a normalized nonnegative
mixture of optical deficits from within 17.5 ms of the tag, shifted
into the past by an extra delay from zero to H. This covers the maximum
half-exposure plus timing error. The additional delay may differ by
sample. Keep the measured baseline fixed. Test H up to 125 ms.
A response time constant does not certify a hard support limit. Outside
the declared support, with nonlinear or negative weights, variable
background, different optics, or appreciable unmodeled noise, withhold
the result.

Use the outward slope bounds over both archived profiles. For each
eligible tag, find the largest whole-microsecond radius r at which the
least allowed contrast drop suffices after including central and
sampling offsets. Use both adjacent slopes at a knot. Search to 225 ms
before clipping to the ±100 ms localization band. For a tag at z, credit
only the intersection of the band with the closed interval
[z − r, z + r − H]. A positive lag shifts the upper endpoint earlier.
The flanks remain outside the optical support even at the slow end,
since 0.98 × (2.30 − 0.10 − 0.0175 − 0.125) exceeds two seconds.

Compute the greatest H in this screen for which the union covers
every arrival. Give a failing arrival if the union is already incomplete
at zero, or immediately above a finite threshold. Distinguish a bound
censored at 125 ms from a sharp threshold within the search. Check
0, 30 and 125 ms explicitly. Give covered durations and keep gaps with
their endpoints. Never interpret a missing guarantee as proof of a miss.
Use a second reader based on direct sample sums, a separate optical
calculation and an independently assembled union. Include a failure late
in the 330-second clip that a 241-second optical check does not flag.

A private positive result requires a quiet blank and full and half light
continuously covered at the declared, independently supported H. Report
quarter light without using it to change that gate. No result authorizes
an exclusion. Never publish raw rehearsal data, filenames or locations.

## Archive populations fixed before the new calculation

1. Take only the five [screened 880 nm U14 CTIO blocks](../red/survey.json)
   numbered 0, 1, 26, 27 and 28 in the public 400 cm record. Recheck label,
   table, sample count, flags, time continuity and sky and ring radii.
   Join consecutive admitted records without interpolation and take
   disjoint chunks of 33,000 samples from the start of each run. Expect
   one chunk from the first run and two from the second. Retain failed
   chunks and remainder counts. Assume a rectangular 10 ms shutter for
   injections. The archival cadence is outside the operator admission
   test for 20–25 ms exposures. Treat this as a signal transfer only.
2. Use all six disjoint 13,200-sample chunks starting at sample zero of
   [Hubble FGS F64Y0106M](../forty/plan.md) and retain the remainder count.
   Require each of four counters in 0–65,535, a positive sum and sum at
   least ten times its square root rounded up. As an additional coverage
   diagnostic report the longest consecutive run satisfying these conditions.
   Do not reposition a failed chunk. The assumed 25 ms shutter and clock
   describe a test fixture. Unusable or absent data receive no credit.

For archived tests put the first nominal midpoint half a cadence after
zero and use the published cadence. Scale each signal to one hundred
million units per lower median, rounding down. Keep all blank
classifications including alarms. Reuse the published source digests.
Do not publish original photometry. Make the full archive replay
opt-in, and provide a small offline check of every deposited result.

## Blinded challenges

For each source with eligible chunks draw 1,024 independent placements
with replacement. Use Python 3.14 Random, seed 396111934 for CTIO and
396111935 for FGS. For each placement select a chunk uniformly, then
select an integer microsecond uniformly in [3,000,000, 327,000,000].
Reuse that placement across both optical profiles, the two speed
endpoints, pure delays of zero and 125 ms, and all three light
fractions. Use exact interpolation at the shifted exposure boundaries
and the lower depth endpoint 698004827959798380 divided by ten to
the eighteenth power. Round the signed integrated decrement down in
signal units. Include one unmodified trial per chunk.

Shuffle all tasks per source. Supply an isolated detector only the
sampling convention and signal, with no truth, epoch labels, injection
flags or selection masks. Score an on-time tag, tags only elsewhere and
no tags separately. Test that no modeled guarantee is contradicted by a
draw. Report a one-sided 95% simultaneous lower confidence limit for
the random-placement match probability using exact binomial tails and
48 reserved comparisons, even if one source has no usable blocks.
These probabilities average over the specified placements. Shared
draws do not create extra recordings. A pre-existing alarm is not an
authenticated false positive, a missed injection is not an observed
moon, and repeated trials cannot establish a physical false-exclusion
rate.
