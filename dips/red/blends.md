# Sensitivity to which star disappears

This is a development follow-up. The original CTIO control peaks, full and half-light outcomes, aperture ratios and [stellar pair checks](../../field/associations.json) have been seen. No new draws have been run. The two DR4 candidates have a G ratio of 0.028101 at displayed precision. The faint component's astrometry and photometry are flagged. No ratio below is a measured camera response. Do not infer the geometry or probability of a stellar or asteroid pair from this experiment.

Keep the five U14 windows, all timing and brightness checks, circular fine-grid diffraction model, impact 1 km, 10 ms integration assumption, nominal 1.3 mag drop and isolated detector from [the first trial](clock.md). Use Python 3.14 Random(39620261221). Prepend five unmodified controls in increasing block order. For 1,024 independent draws choose a block uniformly with replacement, then choose a center uniformly between 3 and 238 s. Append all eight variants in the following order at the same placement. Shuffle the full list once with the same generator. The detection process receives only times and normalized flux.

Let D be the original fractional deficit for complete geometrical obscuration. For an ideal aperture of radius j arcsec around the probable source let qj denote total other light relative to that source from the [DR4 regional summary](../../field/regional.json). The nominal scenario assumes the published drop describes all transmitted stellar light, with the rest of the baseline unchanged. The single disappearing component scales D according to its share of that light. A second convention treats other stars as new flux in the denominator. These are alternative stress tests of the same noise series.

| Case | Multiplier of the same integrated deficit |
|---|---:|
| full | 1 |
| bright1 | 1/(1+q1) |
| bright3 | 1/(1+q3) |
| bright10 | 1/(1+q10) |
| extra1 | 1/(1+D q1) |
| half | 0.5 |
| faint1 | q1/(1+q1) |
| faint3 | q1/(1+q3) |

Only one component is removed at a time. Neither double dips nor a central primary are inserted. A match requires the reported peak within 100 ms inclusive. Use the same five-millisecond grid and boundary-distance check as [the center audit](centers.md). A hit is clear of the control only if the unchanged block would not also match that placement. Count coincidences, wrong locations and silent misses separately. Match every location with the independent C detector on a second reading of the selected raw records. Retain the complete derived peak sequence.

Compute one-sided 95% simultaneous Clopper–Pearson lower endpoints for all eight match and eight clear counts using Bonferroni across 16, rounded down in ppm. The confidence statement is conditional on these five blocks, the model and the random placement law. It concerns neither independent nights nor the December instruments. Retain every block including known alarms. A real ambiguous dip vetoes a null. No trial updates the forecast or licenses a station.
