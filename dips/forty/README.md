# What does a perfect replay say about sensitivity?

**All 256 placements per full-window condition matched.** Accounting for 24 tested conditions, this gives a 97.6172% simultaneous lower limit under the specified injection distribution. It falls short of the hypothetical 99% requirement. Moreover, the placements reused just two nonoverlapping portions of a single Hubble engineering record. No ground instrument qualifies through this result.

[Plan before scoring](https://github.com/nazeeh111/Second-Shadow/commit/b046c7aa27a344acd28a47914deac351ac3a821d) · [Source and assumptions](plan.md) · [Original Linux run](https://github.com/nazeeh111/Second-Shadow/actions/runs/48971486941) · [Outcomes for every injected dip](results.json)

## Recording

The four photon counters in HST FGS record F64Y0106M sample at a nominal 25 ms interval. Its header identifies test-mode telemetry of NGC 4151. This exercise has neither absolute timing residuals nor a confirmed stable star. We use 25 ms model exposures on a nominal grid. Raw channel validity and positivity of the channel sum are checked before any injection. We kept 102 of 112 whole 20 s blocks and two of nine whole 241 s blocks. Among the short blocks, 36 sample positions had out-of-range channels and 445 sums were nonpositive. The trailing 88 or 2,928 samples, respectively, do not form complete blocks.

One unmodified 20 s block triggered the detector. Both unmodified long blocks were quiet. The triggers have unknown ground truth. Long and short blocks overlap across analyses. The two long blocks are disjoint in time, with no claim of statistical independence.

## Recovery

For each cell we compared an additive dip in normalized flux with a paired thinning and brightening model on integer counts. The input uses a 4.30 km opaque disk, projected speed 14.5 km/s and magnitude change 1.3. Light fraction 0.5 represents occultation of only one equally bright stellar component. Each pair shares its center, impact and noise segment. All 7,680 paired outcomes agreed. This says nothing about the equivalence of the two photometric models in general.

| Impact (km) | Light fraction | 20 s hits per model | Lower limit | 241 s hits per model | Lower limit |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 1,017 / 1,024 | 98.2025% | 256 / 256 | 97.6172% |
| 0 | 0.5 | 1,017 / 1,024 | 98.2025% | 256 / 256 | 97.6172% |
| 1 | 1 | 1,011 / 1,024 | 97.3687% | 256 / 256 | 97.6172% |
| 1 | 0.5 | 1,011 / 1,024 | 97.3687% | 256 / 256 | 97.6172% |
| 1.935 | 1 | 1,018 / 1,024 | 98.3501% | 256 / 256 | 97.6172% |
| 1.935 | 0.5 | 1,009 / 1,024 | 97.1039% | 256 / 256 | 97.6172% |

The long-window analysis retained a different subset of the noise. Better observed recovery there does not establish that longer windows increase sensitivity. Repeated injections randomize placement on fixed data. They do not resample weather, stellar flux, telescope, clock, observer or night.

## Check it

The result file stores the hit for repetition `i` as bit `i` of a hexadecimal integer, least significant bit first. The offline checker regenerates the shuffled schedule, reads every bit, recomputes the paired differences and certifies the reported floors using exact integers. The first two commands need only Python 3.14.

```sh
python3 dips/forty/audit.py
python3 dips/forty/test_audit.py -v
python3 dips/forty/experiment.py --fetch mirror --check
python3 dips/forty/audit.py --raw
python3 dips/forty/test_telemetry.py -v
```

The last three commands also check a 2.54 MB public FITS file and require a C compiler for the optical calculation. Use `--fetch nasa` for the original or `--fetch github` with the GitHub CLI. The same byte count and SHA-256 are required regardless of source. The published Linux run and a fresh macOS replay each produced SHA-256 `925fd1c1e703e22290d1d7df21087b0c98ca4740d239c54e75ccf2d1a644481f`. The raw file stays in the ignored local work directory.

## Planning an independent calibration

At a fixed sample size, with a family of 24 one-sided intervals and zero misses, the simultaneous 95% lower limit is `(0.05/24)^(1/n)`. Reaching 99% requires at least **615** trials per cell. Allowing one miss requires **838**, and two misses **1,031**. With 108 predeclared cells, for example nine cameras with twelve conditions each, the corresponding minima are 764, 1,004 and 1,210. These are fixed-sample requirements conditional on the placement experiment. Do not keep adding trials until a threshold passes. No number of repeats here qualifies an actual camera. The [private rehearsal](../disc/README.md#private-camera-rehearsal) checks field inputs separately.
