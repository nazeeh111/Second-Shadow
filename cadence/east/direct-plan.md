# Direct checks on the Aeolia bearing examples

December 26, 2026 UTC. We have seen the [two examples](bearing.json), the [15 s geocentric grid](horizons.json), the [earlier catalogue summary](stellar.json) and its projected offsets, and the printed event. The prior values include information from the same public star and orbit. This is a follow-up diagnostic with no held-out claim. Freeze these comparisons before reading the new event-time rays or evaluating two-coordinate catalogue residuals.

## Finer time sampling

Ask [Horizons](https://ssd.jpl.nasa.gov/horizons/manual.html) once for minor planet 396, Earth geocentre, December 30 at 15:57:12, :13 and :14 UTC. Retain ICRF astrometric and airless apparent right ascension and declination, range and range rate. Use observer quantities 1, 2 and 20 in decimal degrees with extra precision. Require JPL79, DE441, the known public table, star and all four direction labels, or stop and mark the input change. Do not fit a time displacement or move a sample to minimize a mismatch.

1. Compare the central astrometric ray to the earlier Cartesian interpolation. Report the two components and angular distance. Check the asteroid coordinate display bins in each frame at exactly :13, including the effect of the last printed digit of the new values. Assess the two frames separately. Apparent coordinates use the Horizons convention. The provider may use a different convention.
2. Revisit the fixed ICRF example with no star adjustment. Calculate the new bearing, separation, time to the minimum, projected impact, speed and normal. Evaluate both adjacent straight segments. Report whether the central numbers fit the bins and whether the 15 s timing bound contains the new minimum. This is a consistency test, not a proof of physical interpolation error.
3. Compare the direction of motion on the two one-second segments using each frame's own printed star. Check whether the apparent transformation supplied by Horizons brings a normal inside 1.075–1.085°. Do not rotate the star in one frame and leave the asteroid in another.

## Check actual catalogue fits

Independently recover the DR3 target and the probable DR4 association from the nine [public products](files.json). Preserve the product hashes and both labels. Follow the earlier tangent-plane propagation to the same epoch in Julian years, with no parallax or radial-velocity term. Verify that the previous scalar offsets are recovered but do **not** derive either component from a scalar. Compute both components from the catalogue and proper motion. Store only the derived offsets and aggregate results. No catalogue extracts or observer data.

For each catalogue fit compute, separately, the astrometric bearing, separation and closest-approach geometry on the existing 15 s grid and the new one-second rays if available. Report the measured differences from the display bins. In each comparison require **one** pair of directions passing both the position and relative-angle bins. Include mismatches. The two fits are correlated and neither is an observation of this occultation. Preserve the original intervals and abstention. No new pole or phase information follows.
