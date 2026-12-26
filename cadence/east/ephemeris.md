# Which part of the East Asia prediction can the orbit check confirm?

**Keep the [December 30 observing interval](README.md) and abstain from exclusion.** The same JPL79 solution is consistent with the printed time and impact parameter at the three [predeclared tolerances](ephemeris-plan.md). A literal reading of the printed angle gives a different direction on the sky. Neither the chart nor this calculation clears a one-kilometre observing strip. Check an updated local prediction with the provider before travel. Do not shift a telescope or its clock by the values below.

[29 samples](horizons.json) · [Calculation](geocenter.json) · [Independent reader](check_orbit.py) · [Frozen field prediction](forecast.json) · [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934)

## What was checked

The [plan](https://github.com/nazeeh111/Second-Shadow/commit/f23ffaf880c6bad1695fc3afd63fa26a581027d6) preceded the request. The [first job](https://github.com/nazeeh111/Second-Shadow/actions/runs/51904574288) verified the public page and chart. The ephemeris reader stopped on an unexpected millisecond header. No numerical series was retained from that attempt. The [fix](https://github.com/nazeeh111/Second-Shadow/commit/657e750f1f126492fd4e4274ee4fa371a1d89b32) accepts a milliseconds column only with exactly zero milliseconds at every requested time. The request did not change.

The [repeat](https://github.com/nazeeh111/Second-Shadow/actions/runs/51904734362/job/160476131640) checked the same chart and retrieved JPL79 and DE441 between 05:45:09 and 05:45:14 UTC on December 26. The input is geocentric astrometric ICRF, not the apparent star direction from the field clock. The [separate regional check](https://github.com/nazeeh111/Second-Shadow/actions/runs/51903734915/job/160472950075) read nine Gaia files totaling 967,194,504 bytes for this star and confirmed the archived results. An association is still conditional. The check cannot certify an unblended target or an observed chord.

| Interval between samples | North-side impact (km) | Difference from chart (km) | Time relative to 15:57:13 UTC (s) | Speed (km/s) |
|---:|---:|---:|---:|---:|
| 15 s | 240.35429 | −1.12902 | +0.04434 | 14.95159 |
| 30 s | 240.35434 | −1.12897 | +0.04449 | 14.95141 |
| 60 s | 240.35440 | −1.12892 | +0.04449 | 14.95141 |

The printed 0.152″ at 2.1905 au gives 241.48331 km. The finest and coarsest interpolants differ by 0.108 m in impact. The nominal discrepancies meet the 5 km and 1 s checks and the change meets the 100 m check. These figures refer to geocentric closest approach. The apparent precision of the last digits is for reproduction. No interpolation error bound on the physical trajectory follows.

## Directions matter

For asteroid range $r$ and unit vector $u$, each projected point is $p=r(e\cdot u,n\cdot u)$ in the star's east and north frame. For a segment with starting point $p$ and constant slope $v$ over $h$ seconds, take the minimum at $t=\mathrm{clip}(-p\cdot v/\|v\|^2,0,h)$. Select the global minimum. The asteroid moves westward. The northern unit normal at the minimum is $(v_N,-v_E)/\|v\|$.

The normal makes an angle of **0.71449°** east of north in these axes. The printed position angle is **1.08°**. Treating the printed angle literally in the same axes, subtract a straight line at 14.95 km/s with normal $(\sin p,\cos p)$ and forward direction $(-\cos p,\sin p)$. Across the 29 samples the normal residual ranges from −22.767 to +17.271 km. The along-track residual ranges from +0.655 to +1.115 km. This test concerns conventions as well as transcription. The chart specifies the body's position angle at closest approach. We have not established that its rounded angle is an astrometric velocity normal. Even allowing the rounding below, the fitted 15 s normal remains under 0.721°, below 1.075° for the printed angle rounded to the nearest 0.01°. The computed normal starts below 0.715°. Its unit-vector change is bounded by twice the slope error divided by a lower bound on speed, less than the chord for 0.006°. This rules out those printing effects alone if the two numbers describe the same normal. Resolving the difference needs the provider's angle definition, frame, epoch and unrounded positions bracketing closest approach. Do not use the difference as a physical path displacement.

At the printed epoch the normal residual is −1.12968 km. Subtracting just the [regional fit](stellar.json) offset gives −0.56929 km for DR3 or −0.50922 km for the DR4 association. These are projections along the stipulated chart normal at a single epoch. They share data and omit parallax and possible orbital motion. They are not two independent observations. No along-track correction was reconstructed from a scalar.

## What the uncertainties mean

Follow the [Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html), observer quantities 1, 20, 36 and 37. Theta runs from increasing right ascension toward increasing declination. At each sample express the fixed normal or tangent in the moving east and north frame. For components $(x,y)$, the support of the ellipse along that vector, in its given angular units, is

$$
\sqrt{a^2 (x\cos\theta+y\sin\theta)^2+
      b^2 (y\cos\theta-x\sin\theta)^2}.
$$

Convert arcseconds to radians and multiply by the tabulated range. The three-sigma supports range from **1.36344 to 1.36356 km across** and **10.64022 to 10.64024 km along**. These are two projections of one formal orbit ellipse. Their extremes generally occur at different points. They cannot be assigned independently to different telescopes. No calibrated probability, lunar phase, joint temporal covariance or upper bound on total path error is supplied.

| Independent rounding intervals around the published entries | Max change in impact | Max change in closest time | Max change in either support |
|---|---:|---:|---:|
| Horizons entries only | 0.005721 km | 0.001203 s | 0.012418 km |
| Also vary the printed star direction | 1.991561 km | 0.134042 s | 0.012418 km |

Each decimal entry is allowed half a last place. The star moves by up to 0.00075″ in the RA coordinate and 0.0005″ in declination. Varying both together at the four corners changes the nominal impact differences to between −1.93712 and −0.32093 km. These examples are not used as bounds. The chart parameters being subtracted are fixed. Their own rounding, the velocity convention, the orbit solution and instrumental errors are outside this table.

For the bound let $e$ limit point displacement and $q$ limit speed-vector displacement. Each endpoint can move by the range error plus the enlarged range times the sum of angular errors in radians, with a 1 mm numerical allowance. Independent errors of size $E$ at the two endpoints give $2E/h$ in the slope. A star change is one common rotation. Its additional effects are bounded by the sum of rotation magnitudes times the longest ray, and times the largest three-dimensional chord speed, respectively. The code verifies strict signs of $p\cdot v$ at adjoining endpoints, ruling out a switch to any other segment. On the winning segment the shift of the perpendicular foot is at most

$$
\frac{\|p_*\|q+e(\|v\|+q)}{(\|v\|-q)^2}.
$$

Here $p_*$ is the nominal minimizing point. The numerator bounds the perturbed point–velocity dot product there. The denominator bounds its derivative below. For support, add the rotations of the two coordinate bases, a unit-direction change of at most $2q/(\|v\|-q)$ and the ellipse-angle error. Multiply by the enlarged major radius and add the axis and scale contributions. Verify the printed marginal widths and area separately.

## Reproduce

From a clean checkout with Python 3.12 or later run

```sh
python3 -B -m cadence.east.geocenter
python3 -B -m cadence.east.check_orbit
python3 -B -m unittest -v cadence.east.test_orbit cadence.east.test_geocenter
```

Both readers verify the [forecast](forecast.json) and [clock](clock.json) against their original hashes. Moving a recording endpoint by a second fails both readers. The [calculation](geocenter.py) subtracts decimal angles before floating-point evaluation. The [separate reconstruction](check_orbit.py) uses Cartesian rays with 54-digit decimal arithmetic. It caught a 0.11 mm discrepancy when the first implementation subtracted nearly equal floating-point coordinates. The final calculation passes the unchanged tolerance.

For a fresh public check, run `python3 -Bu -m cadence.east.orbit .work/east/current.json --fetch` with a new private path. The [API request](https://ssd-api.jpl.nasa.gov/doc/horizons.html) divides 420 s into 28 subintervals. Keep the raw response outside version control. The archived series retains decimal strings, signature, timestamps, request, solution and original SHA-256. Compare samples and identifying fields rather than the hash alone because the response includes its production time.
