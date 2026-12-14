# What happened in the two windows with alarms?

**No field credit.** The same detector matched 1,024 of 1,024 full-light injections and 849 of their paired half-light injections. All 175 misses occurred in two windows that also triggered on the unmodified recording. Keep those windows in the result. A detector returning the single strongest peak can report a different time from the one being tested.

[Sampling rule](plan.md) · [Integration and timing](clock.md) · [Counts and masks](result.json) · [Peak comparison](centers.md) · [Evidence limits](../../RESEARCH.md)

## A fixed screen before inspecting brightness

We took the ground-based 880–890 nm subset of Table 1 of the [PDS guide](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/uranus_occ_support/document/user_guide/earth-based-uranus-stellar-occultation-user-guide.pdf). These six observatory and event combinations give eight tables for three Uranus events. We fixed the [file list and screen](https://github.com/nazeeh111/Second-Shadow/commit/8b3e2ed1b3af93c0321a3331d58ce2a1354c5873) before reading brightness. The [first run](https://github.com/nazeeh111/Second-Shadow/actions/runs/49257073143) used too small a download limit. We sized each table from its verified PDS label, kept all checksums and criteria, and [repeated the full survey](https://github.com/nazeeh111/Second-Shadow/actions/runs/49257947107).

| Event and telescope | Rows | Step in ms | Whole blocks | Eligible |
|---|---:|---:|---:|---:|
| U2 Teide 155 cm | 23,465 | 5 | 0 | 0 |
| U14 Cerro Tololo 400 cm | 720,000 | 10 | 29 | 5 |
| U14 Las Campanas 100 cm, ingress | 74,923 | 52 | 16 | 0 |
| U14 Las Campanas 100 cm, egress | 74,250 | 52 | 16 | 0 |
| U14 Pic du Midi 106 cm | 5,980 | 100 | 2 | 0 |
| U14 Teide 155 cm, ingress | 115,697 | 30 | 14 | 0 |
| U14 Teide 155 cm, egress | 117,958 | 30 | 14 | 0 |
| U149 Lowell 180 cm | 32,877 | 250 | 34 | 0 |

Each complete block spans at least 241 s between its first and last time tags. Only [Cerro Tololo, 22 April 1982](https://doi.org/10.17189/1518622) yielded contiguous, single-sample blocks at ≥40 Hz with every note flag zero, projected sky distance above 30,000 km and ring radius above 55,000 km. Of its 29 blocks, 24 failed the ring test, 13 the sky test and 18 the flag test. These sets overlap. The final 21,071 samples are too short. Allowing flag 1 changes no decision. The [inventory](survey.json) includes the PDS identifiers and original checksums.

## What a match means

After the timestamp audit we [fixed the integration model](https://github.com/nazeeh111/Second-Shadow/commit/87c50acc12d2d22c58d9578574a70a8e9281e146). Use a 10 ms rectangular shutter, a 4.30 km opaque disk, 1 km impact, a 14.5 km/s track, a 1.3 mag full depth and the same [visible-light diffraction profile](../disc/) as at Palomar. We injected this template into 880 nm noise. The shutter and optical model are assumptions. We have no absolute clock calibration or independent measurement of the real star's angular size, passband or flux dilution.

In each of 1,024 independent draws choose a block uniformly from 0, 1, 26, 27 and 28 and a time uniformly from 3 to 238 s. Inject the same dip at 100% and 50% amplitude in separate copies. The isolated [detector](../detector.py) receives only relative time and flux in the shuffled [trial](trial.py). A match requires its answer within 100 ms of the injected center. In the [blind run](https://github.com/nazeeh111/Second-Shadow/actions/runs/49259449107), 849 placements matched at both fractions, 175 only at full light. The simultaneous one-sided 95% lower limits for the full-light and half-light match probabilities are 99.4382% and 79.4751%. Each exact binomial test spends 1/320 of tail probability across the original 16 possible file and fraction cells. The repeated use of recorded noise supports an inference only about random placement in these fixed windows.

| Block | Untouched alarm | Full light | Half light | Half-light placement interval |
|---:|:---:|---:|---:|---:|
| 0 | Yes | 202/202 | 35/202 | 10.5930–25.9218% |
| 1 | Yes | 203/203 | 195/203 | 90.5674–98.8603% |
| 26 | No | 187/187 | 187/187 | 96.8467–100% |
| 27 | No | 216/216 | 216/216 | 97.2642–100% |
| 28 | No | 216/216 | 216/216 | 97.2642–100% |

The [per-block intervals](conditional.json) are exploratory. They condition on the block counts and spend 1/400 in each of 20 exact tails across all ten cells. At full light the lowest per-block endpoint is 96.8467%. No computation here bounds recovery at the worst individual time. Combining the three quiet windows after seeing their outcomes would hide the failure in block 0.

## Did the detector miss silently?

**No.** At half light all 175 missed placements returned an off-center peak. The [prespecified follow-up](https://github.com/nazeeh111/Second-Shadow/commit/27d772886c8fc9944b67da4ac3a996f453335120) held the schedule, detector and masks fixed. Python and the separate C scan agreed on all 2,053 relative times or non-triggers within 1 ns of numerical tolerance. The inferred positions are on a 5 ms grid. The agreement tests the software and says nothing about the observatory clock.

| Window | Untouched peak from block start | Missed injections | Same peak to numerical precision | Other off-center peaks |
|---:|---:|---:|---:|---:|
| 0 | 75.785 s | 167 | 160 | 7 |
| 1 | 49.495 s | 8 | 6 | 2 |

In the other three windows the control was silent and both fractions matched on all 619 placements. No additional missed peaks lie within 100 ms of either original peak. Repeated times are consistent with competition for the detector's maximum. Their physical origins remain unknown.

In block 0 the untouched alarm alone would have localized draw 85, centered at 75.864 s. This is the only such draw. Excluding potential coincidences from the numerator leaves **1,023/1,024** full-light matches and **848/1,024** half-light matches. We kept the original decision rule and confidence limits. A trigger with an uncertain origin needs review before any field null could count.

The [relative centers](peaks.b64) are base64-encoded, big-endian unsigned 16-bit counts of 5 ms steps, in the shuffled draw order. The value 65535 denotes silence. No absolute times or recorded flux values are in the file. [centers.json](centers.json) reports all outcome types with counts of exact and 100 ms coincidences. Each 100 ms column includes its exact matches.
## Reproduce

In a clean checkout with Python 3.14, run the offline checks first. They reconstruct the draws, check all masks, recalculate the exact limits on a grid of one part per million and reconstruct the peak comparison. They cannot prove historical blindness.

```sh
python3 dips/red/check.py
python3 dips/red/conditional.py
python3 dips/red/centers.py
for test in survey trial check centers
do
  python3 "dips/red/test_${test}.py" -v
done
```

For the full source replay also install a C99 compiler and allow a few hundred MB in the ignored `.work/red` directory. The first command retrieves all 16 label and data products and checks the PDS manifests. It reads no numerical brightness. Subsequent commands compare a fresh detector run with the frozen masks, recompute the selection with a separate CSV reader and repeat every center in Python and C. The C scan shares the diffraction integral with the Python model. This is independent evidence on timing, selection and scoring given the optical model.

```sh
python3 dips/red/survey.py --fetch --check
python3 dips/red/trial.py --check
python3 dips/red/centers.py --raw
git diff --exit-code
```

The [first raw check](https://github.com/nazeeh111/Second-Shadow/actions/runs/49259880548) verified classifications before adding peak locations. The [time replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/49262207605) reproduces the numerical comparison. Do not publish raw photometry, identify observers or infer the cause of an unmodified trigger from a localization statistic. These data grant no sensitivity or coverage to an Aeolia observing station.

## Which star disappeared?

The [regional stellar check](../../field/) motivates a new stress test on the same five known blocks. We [specified the eight fractions](https://github.com/nazeeh111/Second-Shadow/commit/051ff88bbce8ca24b768b14fe8bc9629679e423c) before the new placements. The [blind replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/49278424167) passed only normalized flux and sample times to the detector. A C implementation reread the source rows and reproduced every center or absence within 1 ns on the 5 ms grid, including the five controls. That agreement checks the algorithms. It gives no sub-frame timing accuracy.

Each row uses the **same new 1,024 placements**. The eight rows are dependent. The right column is a one-sided 95% lower bound simultaneous over the eight match and eight control-discounted counts. It conditions on the five recorded windows and the stated placement and injection law. No unchanged control would have matched these new placements. These are separate draws from the first test above.

| Disappearing light | Fraction of nominal depth | Located | Other peak | Silent | Lower bound |
|---|---:|---:|---:|---:|---:|
| All | 1.000000 | 1,024 | 0 | 0 | 99.4382% |
| Probable source, 1″ | 0.972667 | 1,024 | 0 | 0 | 99.4382% |
| Probable source, 3″ | 0.950174 | 1,024 | 0 | 0 | 99.4382% |
| Probable source, 10″ | 0.929169 | 1,024 | 0 | 0 | 99.4382% |
| Extra light added at 1″ | 0.980763 | 1,024 | 0 | 0 | 99.4382% |
| Half | 0.500000 | 857 | 167 | 0 | 80.3115% |
| Faint candidate, 1″ | 0.027333 | 0 | 411 | 613 | 0% |
| Faint candidate, 3″ | 0.026701 | 0 | 411 | 613 | 0% |

The faint-only average nominal deficit is below the detector's minimum box depth. For each faint case every off-center peak reproduced the untouched peak exactly. At half light 160 of 167 misses did so. A silent or displaced result does not establish absence. A G-band catalog ratio is a scenario parameter. The secondary photometry and motion are flagged, atmospheric seeing changes the effective aperture and the actual passband, optical response, clock, impact and primary overlap remain unmeasured. These trials do not certify a site or turn the five blocks into independent nights.

```sh
python3 dips/red/test_blends.py -v
python3 dips/red/blends.py
python3 dips/red/blends.py --fetch
```

The first two commands check the draw list, [8,197 reported centers or absences](blends.b64), [block counts and confidence endpoints](blends.json) offline. Only the last command downloads the original CTIO label and time series and runs both detectors. It requires Python 3.14 and a C99 compiler.
