# (396) Aeolia · 21 December 2026

**First check at 00:46:52 UTC · ABSTAIN.** No recording or reduced report had been supplied to this project. We have no measurement of the primary midpoint and no evidence for or against a secondary dip. Independent field validation is pending. A false exclusion rate cannot be estimated.

| Region | Frozen UTC interval | Interpretation |
|---|---|---|
| German transects | 00:36:00–00:40:01 | Simulated points, no confirmed deployment |
| Eastern United States | 00:41:30–00:46:45 | Exploratory, low target altitude |

The [original forecast](../forecast.json) and [timing rule](primary-plan.md) were published before both intervals. At [the revision checked](https://github.com/nazeeh111/Second-Shadow/commit/1a3538be48ef772b6478c7b09260349b41d78ec1), both public templates consisted of their headers. There was no supplied private return directory or local return CSV. The repository check found no issues and only two closed pull requests, both last updated on 14 December. These checks describe the available material only. We did not monitor telescopes. Observations elsewhere, including late reports, remain possible.

## What the empty input means

The [machine-readable receipt](after.json) records zero rows, zero usable intervals, zero timed chords and an undefined residual. Both hypothetical target bands remain uncovered. The conditional upper bound on a miss is 100% with either one or two required hits. This is the uninformative bound for this input. It estimates neither the occurrence of a moon nor the detection efficiency of a telescope. We did not count any simulated camera, clear sky forecast, stated intention to observe or missing report as a null light curve.

Even complete coverage cannot repair the [geometric obstruction](../overlap/) in the frozen family. The predicted hidden-phase fraction for one allowed model already exceeds the 5% ceiling. No candidate or clean chord was supplied to score, and no orbit was excluded.

## Reproduce the first check

```sh
python3 -B -m field.after
python3 -B planner.py coverage.csv
python3 -B -m comparison.selective --coverage coverage.csv
python3 -B -m field.primary field/primary.csv
python3 -B -m unittest field.test_after field.test_primary
```

The first command binds the two schedules and exact blank inputs by content, recomputes the three decisions, and checks the recorded time against both ends. The check is a historical record. It cannot establish receipt time independently or check an external catalogue. The [last pre-window comparison](https://github.com/nazeeh111/Second-Shadow/actions/runs/50700547745) checked GaiaMoons 111926, JPL79 and publication identifiers. The checks of predictions supply no observing data.

## A late recording can still be useful

Keep the original recording, quality decisions, comparison stars and time sources. Follow the [private return instructions](../RUN.md#observer-returns) on a separate copy. Do not edit the public templates or publish station identifiers, exact times, coordinates or raw private logs. Keep candidates and ambiguities for independent reduction. Score the [primary contacts](primary.md) separately, including measurements arriving after this first check. Report a coverage gap where a recording is absent or unusable. Any later disposition needs its own date and evidence.

The [European reporting guide](https://iota-es.de/about_sodis.html) describes [SODIS](https://sodis.iota-es.de/). The [North American instructions](https://occultations.org/observing/reporting-observations/) direct observers to [IOTA Hub](https://iota-hub.com/). A campaign listing or portal search cannot establish sensitivity, continuity, blend clearance or shutter timing. No observations were submitted on anyone's behalf.

The [23 December guide](../cadence/north.md) concerns a different star. Its simulated references and window have no role in this receipt.
