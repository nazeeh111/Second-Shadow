# Second Shadow

**21 December 2026 · (396) Aeolia · No qualifying deployment.** Even a network covering Earth can miss the moon for more than 5% of phases under one allowed orbit. A night of clean nulls cannot reject the declared family. No field exclusion is issued.

[Observer guide](OBSERVE.md) · [KML map](map.kml) · [Machine certificate](certificate.json) · [Historical reconstruction](archive.md) · [Gaia data](gaia/README.md) · [Injection study](dips/README.md) · [Replay instructions](RUN.md)

## Decision and scope

The [GaiaMoons calendar](https://gaiamoons.imcce.fr/mainevent) lists [this suspected binary](https://gaiamoons.imcce.fr/occ.php?p=111926). We followed the [older page](https://gaiamoons.imcce.fr/occ.php?p=86091) to JPL79. [Event inputs](event.json) transcribe four selectable windows and the [source chart](https://gaiamoons.imcce.fr/occ.php?p=111926) supplies the tenth of a second. The repeated window pairs carry no extra independent weight. The catalog, map and UTC are predictions. GaiaMoons uses a system barycentre. The original forecast's phrase “Primary centre” is a zero-reflex approximation. The hypothetical ±1 km allowance must include any primary reflex, in addition to astrometric and path uncertainty. The nesting proof depends only on relative positions. No independent observers have reported.

We chose the [test family](protocol.md) and [DR4 extension](dr4-protocol.json) before generating coordinates. Evaluate each fixed circular orbit separately. Require a miss probability ≤5% even at the least favorable allowed phase. Also evaluate a distinct experiment with phase uniform at geocentric closest approach. A phase average does not protect a particular phase. Path translation, orbit, star and phase are common across sites. The statistic is a **distinct** secondary stellar dip. False alarms cannot count as successful detections. No claim covers an analysis of residual flux inside the primary dip, differential diffraction signatures, or a joint fit across different nights.

GaiaMoons gives small diameters 4.30 and 4.80 km and large alternatives 38.10 and 38.00 km. [Gaia DR4 astrometric detections](https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_detections/) retain periods 7.088 and 14.293 h. The [physical model](https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_phys_model/) has two size and separation pairs. We carry both radius conventions and both period hypotheses separately. A rotation pole constrains an orbit only under alignment. Neither a scalar separation nor an oscillation period fixes event phase. The family is a stress test, without posterior weights or confidence limits on the orbit.

## Why more stations cannot fix it

Let R and r be the primary and moon radii, a the circular relative radius in km and P the period in seconds. View the orbit edge-on. At phase φ relative to conjunction the projected separation is a |sin φ|. Over the entire ±600 s analysis window the moon stays inside the primary **when the unclipped right hand side is nonnegative** and the distance in phase to the nearer conjunction is at most

    α = asin((R − r)/a) − 2π × 600/P.

For positive α the worst-case miss is 1. The two conjunction arcs give a uniform-phase lower bound 2α/π. A common shift cannot separate nested silhouettes. This proof uses parallel rays, spherical opaque bodies, and the declared geometric dip criterion. Finite stellar components each see the same containment in this model. A simple single star already suffices for the counterexample. Missed frames, cloud and noise cannot recover a distinct geometric dip.

| Allowed example | Lower bound on no detection, uniform phase |
|---|---:|
| GaiaMoons window 2, D 4.30 km, a 104.78 km, P 14.27 h | 6.04% |
| Same family, a 72 km | 11.00% |
| DR4 small branch, 14.293 h, either radius convention | 7.97% |

The first example implies about 8.04 g/cm³ for equal-density spheres by Kepler's law. That is high, so we added the 72 km sensitivity check **after** noticing this. It lies within the original 70.23–139.33 km interval and implies about 2.61 g/cm³. Neither is a measured density. For this period and size, solving the strict 5% inequality at the same orientation gives a < (R − r)/sin(0.025π + 1200π/P), about 115.96 km. Thus the obstruction applies throughout a nontrivial subinterval of the declared radii. The [checker](checker.py) proves strict threshold violations with rational arithmetic using sin x ≤ x and π < 22/7. There is no phase grid, Monte Carlo error or optimization gap for the infeasibility conclusion. Zero lower bounds elsewhere mean this particular argument is inconclusive. They do not license exclusions of individual branches.

## One phase across two nights

A [second forecast](https://iota-india.in/predictions/2026/december/2026-12-30-396-aeolia-tyc-1340-02064-1/) supplies a useful check on the value of another night. Under a constant circular motion, the same starting phase and pole apply to both events. The [joint calculation](epochs/) uses the two astrometric directions and a 20-minute interval containing each search. For the smaller DR4 ratio and 14.293 h period, the maximum over fixed orbit poles of the fraction fully hidden on both nights is 7.0577%. The worst conditional miss is still one. The chart midpoint convention, sensitivity to phase drift, reverse sense and zero rows are explicit. Timing and survey limits still apply. The result cannot establish a field exclusion or an actual ephemeris.

## Which follow-up addresses this failure?

The [December 23 prediction](https://gaiamoons.imcce.fr/occ.php?p=111927) is the only single addition among [three other events](cadence/README.md) that guarantees some protrusion for a complete analysis window for every frozen nominal-period model. The successful event can vary with the orbit. At a wider range of periods even this geometric guarantee requires all four events at ±600 s, and fails at ±746 s. The two December 30 predictions use different stars. This supplementary result leaves the December 21 exclusion test unchanged.

## What measurement could change the decision

Obtain resolved relative astrometry at multiple epochs, sufficient to break period aliases and exclude conjunction through the event. Independently refine the primary path and star multiplicity. A second observing epoch at a different phase can also break the degeneracy, with a joint orbital analysis. The following **invented future measurement** illustrates the required precision. It has no standing as an Aeolia prediction.

Suppose only small companions remain, with projected cross-track displacement in either [−91,−85] or [65,73] km. A shared ±1 km path shift expands these to [−92,−84] and [64,74]. Assume every qualified telescope guarantees a ±1 km core in reference coordinates through all allowed along-track shifts, motion, exposure phases and clock errors. The 18 km total width requires at least nine such cores, even with arbitrary continuous placement. Nine touch exactly at their boundaries. The simulated lower and upper optima coincide. Conditional on full coverage, a union bound of 1% model tails + 2% common loss + 1% detector miss gives 4% at every phase in the revised support. None of these allowances has been established. No margin remains for positioning error. With 50 m uncertainty, unconstrained continuous placement requires at least 5 + 6 cores by interval length alone.

**One-station loss.** On the printed simulated grid at zero height, a credited radius of 0.95 km leaves each of the 20 integer support points reachable only by its own A or B. All 20 A stations suffice. To tolerate one arbitrary missing station each required point must be covered twice, forcing 40. [Replay](attrition.json) verifies all 40 single deletions and all 20 co-located-in-offset pair losses. Losing A−89 from 20 opens 0.10019 km and removes the 4% guarantee. B−89 restores it only if it records. With ideal ±1 km cores, 18 is the corresponding resilient minimum by double coverage length. Neither calculation makes backup weather independent. The 4% guarantee requires the same allowances to hold for the particular surviving mask. In a [separate sensitivity analysis](comparison/README.md#can-the-missing-instrument-depend-on-the-outcome), requiring two hits after a fixed deletion costs 29 ideal stations. An outcome-dependent loss can raise the worst inconclusive probability to 5.91%, requiring 40 stations instead.

| Method on the same simulated grid | Mean geometric hit, 6 | Mean geometric hit, 9 | Worst miss bound, 9 |
|---|---:|---:|---:|
| Second Shadow | 83.33% | 100% | 4% |
| Detection first, exhaustive | 83.33% | 100% | 4% |
| Uniform, optimize weaker mode first | 50% | 20.83% | 100% |
| Uniform, optimize mean | 50% | 50% | 100% |
| Regular or staggered subteams | 83.33% | 98.44% | 100% |

All six-station worst bounds are 100%. Mean columns integrate the union before averaging over a uniform shared shift and uniform displacement within each equally weighted mode. The integer cell boundaries are exact for this grid. The weaker-mode objective can sacrifice the mean, hence the nonmonotone uniform row. The two-subteam comparison adapts the [Arrokoth campaign](https://doi.org/10.3847/1538-3881/ab6ced) null-probability and half-spacing strategy. Our adaptation allows whole-pitch translations between two subteams in addition to their half-pitch offset. Forcing their starts exactly half a pitch apart or using one regular team gives just 50% mean hit at both budgets. We optimized arrays on our common grid, without access to the original executable. [RECON](https://doi.org/10.3847/0004-6256/151/3/73) and [IOTA OccultWatcher](https://occultations.org/observing/software/ow/) inform coordination. No head-to-head superiority over external software is established. The exhaustive mean optimum ties this design.

**Sensitivity to wrong assumptions.** Reuse the nine simulated points with unconstrained phase, static aligned DR4 circular orbits, single star, perfect geometric detection outside the primary stripe and shared shifts −10/0/+10 km weighted ¼/½/¼. [Exact arcsine integration](equator.json) yields 85.08% and 68.28% nominal miss for the area-equivalent branches. The broad uniform array gives 76.06% and 11.15%. These illustrative calculations freeze relative motion and omit optics. They are not bounds. The narrow layout can be much worse without the invented measurement.

**Replaying a published planning method.** The [post-forecast comparison](comparison/README.md) integrates the Gaussian centre and minimum chord rule in Buie et al. over 24 reported Arrokoth offsets. For the 20 km scenario, the chance of no useful chord is 4.87%. Counting a singleton as inconclusive gives 14.17%. With the same budgets and common error law as the Aeolia table, we also optimize both criteria over every grid subset. Giving two chords priority at nine instruments attains 52.08% geometric two-hit probability while leaving 22.92% of the probability mass without even one hit. This is a different objective and cannot qualify a field null.

## Evidence limits

* [NASA PDS v4](https://doi.org/10.26033/ehqs-jp27) supplies timed contacts. Eight measured Linus chords give 32.6 km versus [33 ± 3 km published](https://doi.org/10.1017/S1743921308018875). The fitted position angle differs by 2.8°. This is development data. All 1,227 held-out 2023 events fail the recording-window gate. Zero exclusions among seven satellite-flagged positives cannot estimate a conditional false-exclusion rate.
* [Real Quaoar photometry](https://zenodo.org/records/21185812) supported 10,240 blinded injections. At 0.101 s cadence the 4.30 km central full-light case scored 231/256, with simultaneous lower limit 83.4%. Grazing scored 15/256 and equal-component dilution 3/256. The [SORA](https://sora.readthedocs.io/latest/guidelines/lightcurve.html)-informed forward model uses a strip approximation. Seven other dates yielded just 17/1,408 small-dip matches and one alarm on 11 controls. These are conditional algorithm tests, not independent network trials.
* [Spacecraft telemetry at 40 Hz](dips/forty/README.md) supplied two eligible 241 s blocks. The detector recovered 256 of 256 dips in each long-window cell. The simultaneous 95% lower limit of 97.6172% is conditional on the placement law over those two blocks. It falls short of 99% even before considering transfer.
* [Paired temporal averaging](dips/palomar/README.md) gave 1,024/1,024 full-light matches at 1 km and only 681/1,024 with half the light at roughly 40 Hz. These are eight archival windows at a 5.08 m telescope. Optical templates on infrared noise cannot calibrate a specific field camera.
* A [100 Hz PDS transfer](dips/red/README.md) matched 1,024 full and 849 half-light injections in 1,024 paired draws on five 241 s blocks. The two unmodified blocks that triggered account for all 175 half-light misses. We retained both. An archival placement limit cannot establish field sensitivity.
* The [DR4 field audit](field/README.md) separates a flagged close candidate from a distinct optical neighbour. Blinded [dilution tests](dips/red/README.md#which-star-disappeared) in the five CTIO windows found no matches in 1,024 placements at either faint-only fraction. Resolve the stellar component and aperture throughput independently. A stellar association supplies no asteroid moon position.
* The [CDS duration and sample audit](catalog/README.md) found 104 entries with durations of at least 241 s but none with 9,640 points among 12,558. A published excerpt cannot establish the full recording history.
* [Actual coverage](actual.json) is empty. No empirical path covariance, binary-star clearance, site access, regional loss probability or site-specific efficiencies justify a positive certificate. Field validation remains pending independent recordings. Never promote a missed, unreported or cloudy run to a null.
