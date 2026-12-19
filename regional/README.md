# (396) Aeolia in the eastern United States

**Exploratory timing only. Abstain from exclusion.** The December 21 UTC chart gives different local crossing times on opposite sides of the Atlantic. The [IOTA discussion](https://iotaoccultations.groups.io/g/main/topic/trans_atlantic_gaiamoons/122822051) estimates about 00:44 UTC in parts of North Carolina and Virginia. The target in that thread is (396) Aeolia despite the transposed number in its heading. Confirm the star, asteroid, UTC day and latest timing independently.

[Regional timing chart](../docs/us-east.html) · [One-page print sheet](../docs/us-east.pdf) · [Numerical enclosure](window.json) · [Original German forecast](../forecast.json)

| Item | Eastern US supplement |
|---|---|
| Public rectangular domain | 33–40° N, 75–85° W, −100 to 2,100 m ellipsoidal height |
| Earliest to latest nominal reference crossing, rounded outwards | 00:43:44 to 00:44:30 UTC on Monday 21 December 2026 |
| Exploratory recording interval | 00:41:30 to 00:46:45 UTC, plus recording margins |
| [Eastern Standard Time](https://www.nist.gov/pml/time-and-frequency-division/local-time-faqs) | 7:41:30 to 7:46:45 pm on Sunday 20 December 2026 |
| Status | The target remains between 15° and 27° in the geometric model. No point passes the 30° screen. |

The [original field sheet](../docs/field-sheet.pdf) gives 00:36:00 to 00:40:01 UTC for the German transects. It ends at least 223 seconds before any nominal US crossing in this box. Keep both packets separate. No location or backup is recommended. A fixed telescope with a tested view could still record exploratory data. Success depends on the actual sky, equipment and permission to use the site. No US deployment, station count or weather assessment has been established.

On December 19 the [public reference check](https://github.com/nazeeh111/Second-Shadow/actions/runs/50504485763) found the selected identifiers and printed fields on [GaiaMoons 111926](https://gaiamoons.imcce.fr/occ.php?p=111926) without a known update warning. NASA Horizons matched JPL79, DE441 and all eleven [December 17 samples](../track/horizons.json) exactly. The test checks a subset of page text and one geocentric request. It does not compare maps, provide topocentric updates or establish a unique star solution. [Check the provider again](https://cloud.occultwatcher.net/event/2180-396-360683-401375-U032202) at your location before use. An updated prediction, mismatched star or unexplained discrepancy calls for a new plan.

## What the clock bound covers

The supplement uses the same printed inputs as the [frozen reference](../event.json). This is a **post-forecast calculation**, outside its deployment experiment. No new observation or coverage is assumed. The map uses 11 previously calculated [reference intersections](../cadence/meridians.csv). Their nominal times were also checked by a [separate ERFA calculation](../cadence/sky.md). They are not observer locations.

Let $t$ count seconds from 00:38:16.2 UTC. Use UTC for UT1 and the existing linear fundamental plane with westward speed 14.50 km/s. For WGS84 horizontal radius $\rho$, height coordinate $z$, declination $\delta$, angle $P=1.10^\circ$ and westward hour angle $H$ (negative in this region), the reference crossing is the root

$$
14.50 t = -\rho\sin H\cos P+
(z\cos\delta-\rho\cos H\sin\delta)\sin P .
$$

This sets only the along-track displacement to zero. A root exists even far from the shadow. It supplies no moon direction. The WGS84 site vector has norm below 6,402 km. The projected rotational speed is below 0.47 km/s. Thus the fixed-point map sends [−450,450] seconds into itself and contracts with Lipschitz constant smaller than $0.47/14.50$. Its root is unique for each coordinate triple.

[The checker](bounds.py) uses exact rational constants, integer square root brackets, and alternating Taylor bounds for sine through degree 19. It encloses π with Machin's identity. Products use the known signs on this domain, and angular functions are evaluated on monotone intervals. Applying the map to the entire box and rounding outwards at one millisecond encloses all the roots after three updates in [328.457,372.663] seconds. No station grid or Monte Carlo approximation enters this bound. Over the longer 315 s window a separate enclosure of $\sin\phi\sin\delta+\cos\phi\cos\delta\cos H$ gives the stated altitude interval. The tests also compare 264 coordinate triples with the original floating-point implementation.

The chosen clock interval leaves at least 14 s beyond a 120 s lead and 121 s tail for every **nominal** crossing. It is deliberately longer than the two minutes suggested in the IOTA discussion. It allocates no statistical budget to ephemeris drift, atmospheric refraction, parallax, sky position, topography, reflex motion, orbit phase, instrumental failure or weather. A companion may be obscured by the primary. Missing, saturated, clouded or ambiguous records cannot supply negative evidence. Do not extrapolate beyond this rectangle or treat the envelope as a bound on actual contact times.

## On a private machine

Use Python 3.14. Keep one camera per log. Follow the [clock-column definitions](../field/frames.md) but put `LOCAL` on every row of the [blank template](../field/frames.csv). The variable part of the time error must absorb the full bound unless the constant offset is independently calibrated. Frame counters are unwrapped. Include acquisition margins, keep every interruption and set quality using independent information before viewing the target signal.

~~~sh
python3 -m regional.bounds
python3 -m regional.guide
python3 -m unittest regional.test_region -v
python3 -m regional.clip private/us.csv
python3 -m regional.clip private/us.csv --expect EARLIER_COMMITMENT
~~~

Replace the last token with the 64-character value from the earlier check, recorded with a custodian and a UTC time before opening the target signal. Give an independent reducer the raw data under appropriate privacy conditions. Preserve the timings, comparison stars, unprocessed frames and camera calibration. A log digest alone cannot prove when the log was made. Do not commit raw files or private location details.

The check demands uninterrupted timing at ≥40 Hz, known 20–25 ms exposures, ≥90% duty for each adjacent pair, ≥90% integrated duty, ≤5 ms absolute midpoint error, unbroken frame numbers, no overlapping shutters and full coverage of both window edges. For each possible common offset, minimize each frame’s clipped duration over its residual jitter and the shortest allowed exposure. This gives a trapezoid in the shared offset. The sum is computed only after confirming disjointness. Its exact minimum occurs at an endpoint or a breakpoint of one of those trapezoids. Each breakpoint is an integer number of half-microseconds. Both window endpoints must be exposed for every allowed offset. For each endpoint, take the union of offsets on which some shutter covers it despite jitter. This union must cover the entire allowed offset interval. A 92% duty cycle can still leave both endpoints inside shutter gaps. Begin early, keep extra frames and check the actual shutter phases. The log must have no flags. Any failed timing check exits with status 2. A pass certifies only the supplied timing model. Sensitivity, star identity and the actual physical observations remain unverified. Neither result is eligible for the German planner.

The print source is [guide.tex](guide.tex). Run `python3 -m regional.guide --engine tectonic --offline` with the same cached Tectonic bundle and Poppler to reproduce its bytes. The independent TeX Live check is `python3 -m regional.guide --engine pdflatex`. Both paths rebuild the six printed rows from the same public values and verify the page count, time labels and embedded fonts.
