# Ten PDS observations for a detector transfer test

Registered after the [original field forecast](../../forecast.json), the CTIO U14 and Palomar U0201 trials and the [CTIO peak audit](../red/centers.md). These earlier results are development data. The event analysis remains **ABSTAIN**. This study tests a detector on archival noise. No observation here can establish an Aeolia null.

## Before loading brightness

The [NASA PDS bundle index](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/) lists two previously tested ground instruments, Cerro Tololo 400 cm and Palomar 508 cm. Take **all other** entries for those instruments. There are ten observations of nine Uranus events. U25 at two facilities counts as one event with two recordings. No other instrument will be substituted. We used the index and general [file guide](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/uranus_occ_support/document/user_guide/earth-based-uranus-stellar-occultation-user-guide.pdf) for this selection. The new numerical brightness series have not been inspected for this experiment.

The first job downloads published checksum manifests and XML labels only. Locate every global counts-versus-time occultation table, including separated ingress and egress tables. Retain identifiers, table dimensions, field specifications, band from the file name, and raw checksums. Never publish a raw table, XML label or private site position. Fail on an absent or inconsistent manifest. Record failures separately from scientific exclusions.

Before reading any signal, screen the corresponding fixed-width time series. Use integer microseconds and the lower median of the consecutive time differences as a nominal period. Start at record zero with disjoint blocks of one plus the ceiling of 241 seconds divided by that period. An incomplete tail contributes no observation. Keep a block only if

- the first and last sample midpoints span at least 241 seconds,
- the time differences are all positive and at most 100 milliseconds,
- every bin represents exactly one sample and every note flag is zero,
- every sky-plane radius exceeds 30,000 km and every ring-plane radius exceeds 55,000 km, and
- there is no missing, special or invalid value in a required field.

Classify a surviving block as fast only when **every** step is at most 25 ms. The slower class is a diagnostic on real sampling, never resampled to the requested cadence. Count all screening failures, including overlaps. No trimming based on measured brightness, scatter or presence of alarms. This mask provides no shutter, absolute clock or stability certification. The buffers do not establish absence of genuine astronomical events. Stop with no estimate if no block is eligible. A late normalization failure must be reported.

## Next decision fixed before the quality screen

The question is whether retaining a second, temporally separate candidate recovers injected dips displaced by the global peak. Test both procedures on exactly the same shuffled recordings. Report the additional review burden on unmodified blocks. A second candidate cannot turn a clip with no alarm into one with an alarm under the common threshold. It can change localization. Score the absence of any returned peak separately from an alarm at the wrong time. Never classify a control alarm as a demonstrated false positive.

Freeze every eligible block, the shutter assumption, masks, optical template, sampling and shuffle rules, detector code, confidence family and denominator before starting the independent brightness job. Include the 4.30 km, 1 km impact case at full and half light, with the same optical approximation as the [earlier disk test](../disc/). Retain off-center and quiet misses separately. Do not select new dates after seeing the achieved sensitivity.

All results are conditional on these fixed historical records. Multiple placements on one recording do not add nights, atmospheres or instruments. No physical false-exclusion rate is identifiable here. The original deployment rule, observer requirements, checker, issued forecast and UTC windows stay fixed.
