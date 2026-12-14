# Can the frame log establish the stated observing interval?

This optional pre-signal test supplements the [frozen forecast](../forecast.json). We know the archive audit, injection outcomes, camera rehearsal and coverage examples. We have no event frames. A real test would compare the separately recorded acquisition log to a later observing report. Frame validity must be assigned from time codes, shutter evidence, comparison stars and independent diagnostics before inspecting the occulted object's signal. Preserve all flags. A missing record provides no support for a null.

## Input and timing model

One station may have a common unknown UTC offset and also independent bounds on individual timestamp residuals. Allow arbitrary dependence within the bounds. For reported UTC midpoint tᵢ, assume actual midpoint tᵢ + b + δᵢ with |b| ≤ B fixed through the sequence and |δᵢ| ≤ Jᵢ. Durations lie in [lᵢ, uᵢ]. Supply measured bounds on open-shutter duration, including uncertainty in how that duration relates to the timestamp. Units below are microseconds. Unknown absolute timing is ineligible. If the common part has not been established, assign all uncertainty to residuals. A changing bias or drift must be included in the residual bound. A frame rolling through the aperture without a verified common usable integration needs a separate analysis.

* Use all frames of the preselected clip, in native order per ID, with recorded frame counters unwrapped before import. Require no gaps, flags or overlaps. Require 20000 ≤ lᵢ ≤ uᵢ ≤ 25000 and B + Jᵢ ≤ 5000 throughout.
* Bound successive spacings by the difference of the two reported midpoints plus or minus the sum of their residual bounds. The common offset cancels in this difference. The shortest spacing must be at least half the sum of the two upper exposure limits. The longest must be at most 25000. Require **each** lower exposure limit to be at least nine tenths of that longest spacing. This allows the stated shutter dead time.
* With the worst absolute clock uncertainty, the latest opening of the first integration must be at or before 00:36:00 UTC and the earliest closing of the last at or after 00:40:01 UTC on 21 December 2026. Include at least 9,640 frames. A preselected clip may include padding. Treat every loss in that clip as disqualifying for the full-window test.
* Preserve a digest of the log before inspecting the target. An independent holder must record this commitment and its time. A digest by itself proves neither its creation time nor the trustworthiness of the timestamps.

## Decision tests

A later privately supplied null must independently satisfy the original [return requirements](../RUN.md#observer-returns). Both reported maxima must cover the corresponding interval and clock bounds computed here. Only intersect the two eligible sets. Never delete a candidate or ambiguity. Never excuse a missed frame using a negative light curve. Require a separate external audit of all error budgets conditional on the surviving mask before returning a nonvacuous **hypothetical** bound. Otherwise return 100%. Even perfect agreement has no power to reverse the Aeolia veto.

Check interval arithmetic against direct endpoint enumeration with exact rational values. Test one-microsecond failures at the bracket and clock limits, bad indices, flags, malformed input, changed receipts, shared versus varying errors, and a lost A−89 with and without B−89. Recheck the original empty return. A saturated or missing record, incomplete archive or synthetic test cannot validate an observer.
