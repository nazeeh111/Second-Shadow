# What survives a change of sky coordinates?

**All eight printed coordinates can agree without shifting either the sky path or the clock.** The reported position angle is still unexplained. For [Aeolia on December 30](../), keep the published observing window inside its stated region and **abstain from excluding a moon**. Obtain the provider's updated local prediction before travel. No observer data enter this calculation.

[Question fixed before calculation](https://github.com/nazeeh111/Second-Shadow/blob/00c73bd873bc66d245abcf011a6ad0010c1005f2/cadence/east/frame/plan.md) · [Numerical results](comparison.json) · [Earth vectors and rotations](vectors.json) · [Separate calculator](check.py) · [Prior comparison](../direct.md)

[Which instant gives 1.08°?](instants.md) In a two-segment angular model both catalogue alternatives can match the angle a few tens of milliseconds before the printed second. Distance is still decreasing at those instants. No clock correction follows.

## Why the 47 mas difference matters

For [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934), the [recorded Horizons asteroid](../direct-rays.json) at 15:57:13 UTC agrees with the printed astrometric coordinates. Its airless apparent right ascension differs by −3,375.04 µs of time, or −50.6256 milliarcseconds (mas) in that coordinate. Projected onto the sky with the declination factor, the displacement is 47.093 mas west. The [Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html) defines quantity 2 for an Earth observer with Earth orientation corrections to the IAU 1976/1980 model. Replacing just the apparent asteroid with this value, while retaining the apparent star printed on the chart, gives 158.599 mas and a bearing of −16.220°. It mixes two sources whose conventions have yet to be reconciled.

We took the astrometric asteroid and the star through the **same** geocentric reduction. For the asteroid we used its light-time corrected direction and range. For the star we tested both the DR3 fit and the probable DR4 association in the [previous catalogue comparison](../direct-catalogue.json). The latter shares data with DR3. The reduction assumes the propagated star is distant and omits stellar parallax, perspective acceleration and possible multiplicity. These conditional calculations give the following results.

| Input at the published second | Separation in mas | Bearing east of north | All eight coordinates round as printed |
|---|---:|---:|---|
| DR3 with IAU 2006/2000A | 151.63011 | 0.91704° | Yes |
| DR4 association with IAU 2006/2000A | 151.66732 | 0.95929° | Yes |
| DR3 with uncorrected IAU 1976/1980 | 151.63011 | 0.91705° | No |
| DR4 association with uncorrected IAU 1976/1980 | 151.66732 | 0.95931° | No |

The eight entries are the two coordinates of both objects in both frames. All four pairs in the table reproduce a separation rounded to 152 mas. None reproduces a bearing between 1.075° and 1.085°. The 2006/2000A calculation is a compatibility example. It cannot identify the provider's software, select the DR4 match or establish an event time.

### A simultaneous check without translation

These are calculated minus printed coordinates, in microseconds of right ascension time and mas of declination. The limits are ±50 µs and ±0.5 mas. One microsecond of right ascension time corresponds to 0.015 mas in that coordinate. For an east displacement multiply by the cosine of declination.

| IAU 2006/2000A | Astrometric RA | Astrometric Dec | Apparent RA | Apparent Dec |
|---|---:|---:|---:|---:|
| Asteroid, either star | −34.880 | +0.2764 | +6.915 | −0.2397 |
| Star, DR3 | +20.877 | −0.3583 | +32.992 | +0.1496 |
| Star, probable DR4 association | +12.825 | −0.3940 | +24.934 | +0.1142 |

This second check of all eight coordinates uses the calculated directions with zero translation. It followed inspection of the common-shift test below. The narrowest remaining margin across the two fits is 21.2% of one half-bin. These margins describe rounding alone. A different direction within catalogue uncertainty can fail the comparison.

### Can rounding conceal a compatible bearing?

Yes. A counterexample constructed after the nominal comparison moves the printed astrometric star by −10 µs in right ascension time and −0.30 mas in declination. Keep the same JPL asteroid at the same clock second. Under the 2006/2000A calculation all eight coordinates still round as displayed. The apparent separation is 151.57810 mas and the bearing is 1.08014°. The astrometric bearing is only 0.92344°. The example shows why the unrounded input and the definition of the angle both matter. It is synthetic and gives no reason to select this star direction over a catalogue fit.

### How much cancels

Subtract each body's printed apparent position from its transformed direction. Use the same east scale at the printed apparent star declination. Changing only the rotation changes the nominal asteroid's east residual from +0.09648 to +68.85586 mas. The star based on the printed astrometric coordinates moves almost exactly as far. The asteroid minus star residual in that test changes from (−0.07363, −0.74843) to (−0.07359, −0.74843) mas. These differences refer to the JPL astrometric asteroid and the central printed astrometric star. The Horizons query contains no corresponding apparent star direction.

The two rotations are alternatives in a controlled calculation. Neither matches the complete Horizons process. No conversion of an absolute direction error into a correction of the Earth track follows.

## Can the two printed pairs describe one another?

Fix a coordinate axis and let the residuals of the transformed astrometric pair relative to the apparent display be $d_1,d_2$. If the apparent half-width on that axis is $h$, a common shift $s$ must satisfy

$$
s \in [-h-d_1,h-d_1]\cap[-h-d_2,h-d_2].
$$

The largest remaining margin is $h-|d_1-d_2|/2$. At the centers of the printed astrometric bins, the north difference is −1.02622 mas. The half-width is 0.5 mas, so even the best common shift misses by 0.01311 mas. This is a failure at the centers only.

Move the astrometric asteroid north by 0.25 mas and the star south by 0.25 mas, both within their original bins. In the 2006/2000A system the resulting apparent residuals are (+41.785 µs, −0.2675 mas) and (+12.140 µs, +0.2587 mas). Both fit **with zero shift**. In the older, uncorrected rotation a hypothetical common shift of about −69.136 mas east and −2.003 mas north would fit. This is an existence test. It supplies no calibrated astrometric adjustment.

## Calculation and replay

The [C calculation](convert.c) uses [ERFA 2.0.1](https://github.com/liberfa/erfa/tree/9915ba38c9365f8b0738269b8c2ac1fdd5f8dee3) at the three tabulated UTC epochs. It checks TT minus UTC = 69.184 s and uses TT in the [geocentric context](https://github.com/liberfa/erfa/blob/v2.0.1/src/apci13.c). The [solar deflection](https://github.com/liberfa/erfa/blob/v2.0.1/src/ld.c) uses the Sun's position at reception and the retarded object ray. Replacing that finite distance with infinity moves the central asteroid by about (+0.01944, +0.01807) mas. The Earth ephemeris, time approximation and omitted deflectors are limitations. These results are neither physical error bars nor a JPL implementation.

For each distant ray we check the modern rotation against the CIRS result minus the [equation of the origins](https://github.com/liberfa/erfa/blob/v2.0.1/src/atci13.c). The [isolated reader](check.py) uses the stored Earth context and matrices. It independently forms direction vectors, applies solar deflection using a vector identity, separates the velocity terms in aberration, checks rotation handedness, forms tangent bases and reconstructs the angular and display tests. It shares the Earth inputs with the C calculation. The separate source build runs ERFA's own tests and rechecks every output.

From the repository root use Python 3.14. The first three commands are offline. The fourth also needs Git, a C99 compiler and access to the pinned public ERFA source.

~~~sh
python3 -B -m cadence.east.frame.compare
python3 -IB cadence/east/frame/check.py
python3 -B -m unittest -v cadence.east.frame.test_compare
bash cadence/erfa.sh
~~~

The C replay allows $3\times10^{-14}$ absolute difference in the stored floating-point components. The isolated reader tests transformed angles to 0.000003 mas before comparing rounded quantities. These tolerances are numerical checks. No clock change, site shift, revised forecast or field exclusion is authorized.
