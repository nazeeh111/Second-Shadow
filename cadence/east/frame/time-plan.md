# Which time is being printed?

December 26, 2026 UTC. The [paired reduction](comparison.json) and all three one-second samples have been inspected. The DR3 and probable DR4 fits both match eight coordinate bins under IAU 2006/2000A at the printed time. Neither matches the printed bearing there. A nearby earlier instant is plausible given the signs of the two velocity segments. This is an adaptive diagnostic. It does not change the forecast.

Use the [pinned astrometric samples](../direct-rays.json) and the paired apparent positions with the 2006/2000A rotation. For each star separately, form two affine segments through the three apparent relative vectors in a common tangent-plane approximation. Use constant east scale at the printed apparent star declination. Include both star and asteroid motions. Compare against a spherical evaluation at the samples and any reported witness. Restrict possible offsets around 15:57:13 UTC to ±0.5 s for this comparison only.

Find the offsets giving bearings in the printed bin 1.075–1.085° east of north. Check simultaneous separation in 151.5–152.5 mas and all eight coordinate bins. Retain failure cases. Report a concrete integer millisecond witness if one exists. Separately minimize distance over both segments including the join, and compare the bearing at the model minimum with the displayed angle. Bound numerical uncertainty in the interval calculation, test changes on both sides of each crossing, and report the effect of input precision where material.

Keep separate the offset from the printed epoch, the offset from the minimum, a possible rounding convention and a measured timing residual. A fit at an earlier instant cannot demonstrate the algorithm used by the provider. There is no new timing, site or exclusion decision.
