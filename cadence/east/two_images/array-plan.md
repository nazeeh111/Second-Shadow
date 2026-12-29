# Propagate the two mock components to the original station grid

This is an extension after the [affine design search](plan.md) and the [two additional questions](followup.md). The optimization has returned 8,460 s as the best earlier lead for the 3 km restricted test, with the later lead fixed at 900 s. Use these two epochs for both restricted examples. Do not optimize the deployment until the following rules are fixed.

## Conditional precision

Use the two restricted hypothetical trajectories specified in the follow-up, in the same fixed normal coordinate. Round the nominal signed readings to the nearest millimetre. Allow at each epoch a separate signed error of up to 500 m including rounding, in addition to one common displacement of up to 250 m. Both components at both times must have the same sign within each alternative. Compute the full interval of event components consistent with the two readings, the errors, the 14–15 h period and radii 100–126 km. Verify the endpoint orbits. Confirm that intermediate displacements are attainable before using an interval length as a necessary coverage bound. Otherwise give a conservative upper layout only.

For the separate +70 km example the initial arithmetic indicates a possible failure at 500 m. Also bound the largest symmetric separate error that would fit the entire positive component band for these two equal readings. Keep the 250 m common error. Identify an admissible counterexample if a larger error can fail. Label this as a follow-up after inspection.

## Matched resources

Use exactly the [original abstract comparison](../../../protocol.md) including the common primary translation of ±1 km and the conditional ±1 km credited core. Keep the two alternative restricted readings separate. They are hypothetical reductions of a pair of images, not four independent images. Allow every radius, phase and period consistent with each reduction. Cover both of the resulting translated sets with the same deployed array. Check the continuous geometric minimum as well as the minimum on the original integer grid. Quote a gap if they differ. Use conservative outer endpoints at one millimetre for deployment and inner endpoints for lower bounds.

At the smallest successful grid budget and one fewer station, compute the best minimum mode coverage, detection first, both optimized uniform objectives and the original equal-pitch Arrokoth adaptation with optional half-step stagger. Use the original lexicographic tie criteria. For means only, take a uniform displacement on each outward-rounded component interval and an independent common uniform translation on [−1,+1] km. Give both alternatives equal weight. These are comparison scores, never the exclusion criterion. Apply the original settings for outages and missed signals only if the entire continuous support is covered. Test a single deletion at every selected position and list whether any distinct available replacement can restore the result. Recheck the original nine-position array on its original domain.

The grid has no geodetic meaning for December 30. No new observational data, campaign deployment, calibrated performance or field exclusion can be inferred. Keep every actual Gaia label and the separate field veto.
