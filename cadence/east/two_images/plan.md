# What precision would two resolved images need?

This is a follow-up design calculation for [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934). It follows the [one-distance analysis](../resolution/). No resolved images have been supplied. The forecast, [field decision](../decision.md), recording times and site status remain unchanged. Do not interpret any example as an observation or a travel recommendation.

## What the instrument would have to supply

At two earlier instants in a common fixed event plane, measure the **signed** displacement of the moon center relative to the primary center, perpendicular to the predicted track. Positive points toward the positive cross-track axis of the layout under test. Both exposures need the same direction, component identity and length scale. A distance, a wobble amplitude or a separation range cannot give these data. A real reduction would have to bound frame transformations, distance, light time, photocenter effects, finite exposure, timestamp, the relevant epoch and all other projection errors. Preserve the original two-dimensional astrometry, calibration, uncertainties and covariance.

For the design exercise use the quoted instant 2026-12-30 15:57:13 UTC as time zero. Hold the newer image at a lead of 900 s. Put the earlier image at any of the **151** integer leads 1800, 1860, …, 10800 s. These choices study information at a short lead. Weather, resolution, visibility and the feasibility of changing a deployed array in 15 minutes are untested. The conclusions apply to this menu. If a continuous relaxation is also bounded, label it separately.

## Freeze the error model and decision before comparison

For one circular orbit the true component has the form

$$
y(-t)=a\cos(\omega t)+b\sin(\omega t),\qquad a^2+b^2\le R^2,\qquad\omega=2\pi/P .
$$

Here $t$ is a lead in seconds, $P$ a single period in seconds, and $R$ an upper bound on relative orbital radius in km. Allow every phase, orientation and sense. Use the same coefficients and period for both images and every station. The error of each signed reading is a common additive offset in $[-0.25,0.25]$ km plus a separate term in $[-E,E]$ km. This box allows any dependence. There is no Gaussian, independence or uniform-phase assumption. It is a stress specification, not an error estimate. Include the entire residual error in $E$. Also report the remaining budget after reserving $\max(2\pi R/P)$ times 1 s, rounded up to a whole metre, for individual timestamp error.

Test these two families separately.

1. **Restricted.** $R=126$ km and $14\le P/3600\le15$. This is the motion component of the [earlier artificial two-band comparison](../../../protocol.md). Its orbit radii run from 100 to 126 km. The component can have arbitrarily small amplitude even for large radii.
2. **Expanded.** Use every one of the [16 named alternatives](../resolution/) with the same expanded radius and period limits, including the two DR4 periods, both size branches and both radius conventions. No weighting. One estimator has to cover all of them. Use the true maximum radius of each alternative in its own component bound. Repeated rows do not add evidence.

Target worst absolute prediction error at time zero at most **3 km** and, separately, **4 km**. These are half the widths of the earlier simulated bands $[-91,-85]$ and $[65,73]$ km. They do not follow from resolved measurements of Aeolia or its candidate satellite. Optimize the allowable per-image error $E$ over all real affine estimators of $y(0)$ from the two measurements and over the specified time menu. Require the guarantee for the continuum of periods, phases, orientations and errors. If no nonnegative budget works, give a certificate or report an unresolved gap. Report ties or a bracket for any unresolved comparison. Do not infer optimality among nonlinear rules.

Compare with the best single-image affine estimate at 900 s, constant-velocity extrapolation, and exact circular continuation at a fixed 14.5 h period. For the last two methods allow the same earlier image menu. Test all using their worst error over the declared family, regardless of the period used to set their weights. If the fixed rule fails even at zero error, report that failure. Do not silently change to a different moon subfamily.

## Verification and use

Use separately implemented lower and upper checks, including time and coefficient rounding. Report the realized guarantee of stored coefficients. Test that the replay rejects a swapped epoch, an altered solution or coefficient and a falsely favorable bound. Compare against explicit attainable orbits and errors. Use no Monte Carlo credit.

For a hypothetical transfer to an array, require the entire predicted interval to fit inside a band. Check that a proposed demonstration pair can arise from a real circular trajectory in the stated family. Otherwise label compatibility unresolved. Keep the primary path translation separate and common to all sites. If both bands are needed as alternatives, retain both. Only the abstract interval comparison in the old protocol can be reused. Its geographic realization was for another event. A component fit alone cannot establish diameter, primary position, signal recovery, useful coverage, stellar multiplicity, or the 5% miss bound. Never make an exclusion or assign a physical site from this calculation.
