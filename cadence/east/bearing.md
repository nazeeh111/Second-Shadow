# How can 1.08° and 0.71449° describe different things?

**Keep the December 30 window. Do not move a telescope on the basis of this comparison.** The [GaiaMoons table](https://gaiamoons.imcce.fr/occ.php?p=111934) calls its 1.08° value the position angle of the asteroid relative to the star at closest approach. The [geocentric calculation](ephemeris.md) finds a normal to the motion at about 0.71449° in astrometric coordinates. A bearing sampled a tenth of a second before that minimum can appear as 1.08°. The available values do not establish when or in which frame the provider computed its angle.

[Plan recorded before the test](https://github.com/nazeeh111/Second-Shadow/blob/2f38cda32fdab7b4809f0d6fa269d9001fe9ffb1/cadence/east/bearing-plan.md) · [Reproduction data](bearing.json) · [Independent calculation](check_bearing.py) · [Unchanged forecast](forecast.json)

## Two directions at one time

A small difference of printed angles is sensitive to rounding. Place an east and a north unit vector at the star and take dot products $E,N$ with the asteroid's unit vector. For this close pair the bearing is $\operatorname{atan2}(E,N)$ east of north and the angular separation is $\arcsin\sqrt{E^2+N^2}$. The [SORA implementation](https://sora.readthedocs.io/latest/_modules/sora/prediction/core.html#occ_params) is one example of evaluating a position angle from relative coordinates at a sampled minimum. No assumption about GaiaMoons using SORA enters this calculation.

| Inputs | Bearing | Separation (mas) |
|---|---:|---:|
| Both printed ICRF directions | 1.058634° | 151.025778 |
| Both printed apparent directions | 1.051806° | 152.025615 |
| Interpolated JPL79 body and printed ICRF star | 0.872532° | 151.293225 |
| Same JPL body and one star inside its display bins | 1.081690° | 151.602698 |
| One apparent pair inside its display bins | 1.080198° | 152.027017 |

The units in the last column are milliarcseconds. We test nearest-value display bins with half widths of 50 µs in right ascension expressed as time, 0.5 mas in declination, 0.005° in bearing and 0.5 mas in separation. These bins concern decimal printing only.

For the fourth row, interpolate the two geocentric Cartesian positions at 15:57:00 and 15:57:15 UTC with weights 2/15 and 13/15. The result at **15:57:13** differs from the printed asteroid by −34.86402 µs of RA time and +0.275682 mas in declination. Choose one star offset of −40 µs and −0.3 mas from the published proper-motion position. Both this bearing and this separation print as reported. The fifth row instead leaves the apparent star fixed and adds 5.4 µs to the printed apparent asteroid RA. These are separate existence examples. Neither identifies the true star or proves they are related by an apparent-place transformation.

## How far from the minimum?

For the fourth row, keep the **same** star through all 29 geocentric points. The minimum now occurs 0.10323517 s after the displayed epoch. The north-side impact is 240.841909 km. The normal at that minimum still has position angle 0.714493°. This is an interpolation check on known data. Its digits make it possible to compare implementations.

For linear westward motion with speed $v$, closest distance $b$ and northern normal at angle $\phi$, a bearing $p>\phi$ in this segment precedes closest approach by

$$
t_{\min}-t=\frac b v \tan(p-\phi).
$$

Here $b$ and $v$ are in the projected plane, so the relation is exact for each straight segment. The [previous precision bounds](geocenter.json) include the common star rotation and independent rounding of the ephemeris samples. The bracketing segment still contains the minimum and extends more than half a second to either side. Its nominal speed exceeds 14.951 km/s and its speed-vector perturbation is below 0.0008 km/s. The possible rotation is below 0.0031° by the perpendicular projection of one velocity on the other's normal. We widen the distance to 238.35–242.36 km, speed to 14.950–14.953 km/s and normal to 0.711–0.718°. For $1.075°\le p\le1.085°$, enclosing the tangent between $x$ and $x/(1-x^2/2)$ for positive $x$ in radians gives **99.318 to 105.823 ms**. A second reader checks both outward limits with 54-digit arithmetic and the original Cartesian rays.

A nearest point on a 20 ms grid would be within 10 ms, and a time rounded to the nearest tenth within 50 ms. Neither explains this angle in the tested astrometric model. Rounding to a full second allows the constructed example. The chart prints a trailing decimal and the page lists an integer second. Neither display establishes which time the pipeline used. The bound covers the tested segment and print model only. It says nothing about a different ephemeris, light deflection, orbital curvature or an apparent-place angle.

## Reproduce the check

```sh
python3 -B -m cadence.east.bearing
python3 -B -m cadence.east.check_bearing
python3 -B -m unittest -v cadence.east.test_bearing
python3 -B -m cadence.east.bearing --fetch
```

The last command also checks the public HTML, including all four coordinate labels and the prior page digest. If any input changes, withhold action pending review. For travel, obtain the current local prediction, the provider's unrounded epoch and coordinate convention, and the relative directions bracketing the minimum. No station shift or negative evidence is assigned here. **ABSTAIN**.
