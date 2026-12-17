# When is there a second dip?

**Two fitted boxes need not mean two events.** All 2,048 primary-only controls on two known Hubble blocks produced two boxes. None had a quiet sample between them. Both unaltered blocks were silent. The strongest-only detector missed the satellite center in every one of 90,112 two-body trials. A second candidate permitted localization, but the result depended on a visible return to baseline and the spacing of the contacts.

This is a development experiment after the frozen forecast. The [earlier single-dip test](../forty/) used the same two blocks. The source was [NASA's HST FGS sample](https://science.data.nasa.gov/fits/sample-files), F64Y0106M, test-mode engineering data. See the [telemetry description](https://hst-docs.stsci.edu/fgsdhb/chapter-2-fgs-data-products/2-1-engineering-telemetry-data). The experiment does not calibrate a field camera, identify a sky position or modify any exclusion.

[Plan and detector before scoring](https://github.com/nazeeh111/Second-Shadow/commit/c435922b0c993a4dd3b950e85bcb1bc8e9a51f7d) · [First blinded scan](https://github.com/nazeeh111/Second-Shadow/actions/runs/50019879835) · [Independent recount and fresh raw replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/50025711687) · [All 88 cells](results.json) · [Derived box positions](positions.b64)

## Which timing test is being applied?

Imagine a 4.30 km moon passing just before or just after a central primary chord. The [protocol](plan.md) moves the satellite center in both directions. We use the midpoint definition given there. The signed gap is the absolute time between the two centers minus the sum of both geometric half-durations. In the nested case this differs from measuring the distance between the nearest endpoints. At −300 ms the centers differ by 1,189,882 µs. The shorter interval is fully inside the larger one, with its nearer end 37,478 µs inside. It pairs 1,024 randomized centers and window choices across the 11 gaps. Each gap has eight cells consisting of the two orders, two light fractions and two models. The geometric calculation integrates a union. The optical diagnostic clips a circular diffracted satellite deficit at a geometric primary. Both affect the same stellar component.

The shortest exposure that can lie wholly between the events is the nominal 25 ms rectangular shutter. For a uniform **continuous** phase, the probability of at least one full exposure in a gap of length $g$ is zero through one shutter, then rises linearly to one at two shutters. With integer microsecond timing, an exposure fits at equality. The difference is at most one residue in 25,000. This is a ceiling for a particular diagnostic. A more informative use of partially exposed samples may behave differently.

| Gap (ms) | Draws with full exposure | Both centers matched | Quiet sample between fits | Credited | Lowest bound |
|---:|---:|---:|---:|---:|---:|
| -300 | 0 | 2–13 | 0 | 0 | 0.0000% |
| -100 | 0 | 503–655 | 0 | 0 | 0.0000% |
| 0 | 0 | 442–885 | 0 | 0 | 0.0000% |
| 12.5 | 0 | 822–996 | 0–2 | 0 | 0.0000% |
| 25 | 0 | 951–991 | 0–42 | 0 | 0.0000% |
| 37.5 | 486–499 | 979–1019 | 265–642 | 163–236 | 12.3983% |
| 50 | 1024 | 1022–1024 | 739–939 | 680–744 | 61.4375% |
| 100 | 1024 | 1024 | 932–983 | 932–983 | 87.7503% |
| 250 | 1024 | 989–1024 | 989–1024 | 989–1024 | 94.3229% |
| 1000 | 1024 | 1024 | 1024 | 1024 | 99.2706% |
| 4000 | 1024 | 1024 | 1024 | 1024 | 99.2706% |

All counts are per 1,024 draws. Ranges are the extrema among the eight settings at the specified gap. Two centers must both match within 100 ms. The quiet-sample column counts two fitted candidates with a flux sample at least the median minus 0.10 between them, regardless of the true event times. Credit requires both true centers, a qualifying quiet sample **wholly inside the true gap** and no match to both centers in the paired primary-only control. That credit uses information unavailable in an unknown observation.

The last column gives the smallest one-sided 95% simultaneous lower limit among the eight cells, rounded downward. The Bonferroni family contains all 88 credited rates and two complements of primary-only review rates. With no quiet-gap triggers on 1,024 primary-only draws per fraction, each conditional upper bound is 0.7294%. Neither a repeated draw nor a repeated detector call is another night. Do not infer a frequency of false positives or false field exclusions.

At −300 ms all 4,096 geometric pairs over both light fractions and both orders are observationally identical to their paired primary-only controls. The checker enforces equality of the entire disclosed response. At 25 ms no draw landed on the single eligible clock residue. At 50 ms every draw admitted at least one whole exposure but only 680 to 744 of 1,024 earned credit. Even with a geometric gap, noise, integrated light and the fitted supports matter.

## Reproduce

Use Python 3.14. The first two commands run without downloading photometry. The full blinded replay loads the SHA-256 checked NASA FITS sample, compiles the C reader and a diffraction routine, and verifies the decoded locations against the retained file. A C compiler is needed. Use the verified local copy without `--fetch`, or choose a documented [source](../forty/telemetry.py).

~~~sh
python3 -m unittest dips.gaps.test_model dips.gaps.test_audit -v
python3 -m dips.gaps.audit
python3 -u -m dips.gaps.measure --fetch mirror --check
~~~

The independent [checker](audit.py) regenerates the placements, validates widths, supports and relative times, enumerates the shutter phases and recomputes the scores and confidence bounds with integer arithmetic. Verifying the actual flux cut requires the raw replay. The original and additional scans also agreed on 4,866 reference traces. The disclosure includes only relative sample positions, aggregate counts and synthetic profiles.

## What changes between machines?

The [first Linux run](https://github.com/nazeeh111/Second-Shadow/actions/runs/50019879835) and the second Linux run had the same decoded SHA-256. A third run on macOS arm64 with Apple Clang 21.0.0 gave a different checksum. The [archive comparison](https://github.com/nazeeh111/Second-Shadow/actions/runs/50063581012) checked both original ZIP digests and both derived streams. The original [optical model](../disc/field.c) was rebuilt on each system. The two tables of 8,001 integrated deficits differed by up to 1.943 × 10⁻¹⁶ s. They are fixed here as little-endian binary64 values at 250 µs intervals, compressed with zlib and encoded with base64.

The [first result](positions.b64) remains the registered record. Across 92,162 traces, the [ARM result](positions-macos.b64) changed the strongest box on 38 and the second box on 15 of those. All 38 came from 16 optical settings with the moon first. Both quiet flags agreed throughout. One descriptive joint count changed. All 88 credited counts and all 90 confidence endpoints agree. The [profile comparison](ports.py) checks these differences.

In zero-based row 73,993 the satellite passes first at half light with a 25 ms gap. Two candidate primary boxes have 104 samples each, starting at 3,533 and 3,535. Subtracting the serial prefix sums ties them for the Linux profile. For the macOS profile the first sum is one binary64 step smaller. Exact summation of the represented samples gives a difference of −2⁻⁵³ on both. The different choice of primary changes the strongest available second box. The satellite time errors are 54,967 and 104,967 µs. Thus 957 joint matches become 956. No qualifying clear exposure exists in this draw. Review remains necessary, and neither outcome earns credit.

For the registered native reproduction, use the commands above on the recorded Linux toolchain. The native `--check` rejects a different byte stream, including the known macOS variant. For cross-platform checks use the commands below. The first compares the disclosures offline. The second holds the software fixed while replaying the 38 changed traces from raw photometry on both profiles. The third repeats every signal and reference detector call. The full check takes longer. Omit `--fetch mirror` for the verified local FITS copy. The two matrix entries of [ports.yml](../../.github/workflows/ports.yml) both run on Linux, each with one fixed synthetic profile.

~~~sh
python3 -m dips.gaps.ports
python3 -m dips.gaps.ports --raw changed --fetch mirror
python3 -u -m dips.gaps.ports --raw all --every --fetch mirror
~~~

The archived table is an intervention to localize numerical sensitivity. Its platform label identifies the build that produced it. The comparison does not isolate a particular compiler, processor or library routine.

A complete disclosure contains 92,162 records. Base64 decode, decompress the single zlib stream and check SHA-256 `f6a09b144d7b53bb748a907d47f18f5d4b98c7d1fbf738a483e332584824ec0f`. Each record is six little-endian signed 16-bit integers. The first four specify half-open sample intervals in peak rank order. The last two are the first quiet sample between the boxes and the first such sample with a whole exposure in the true gap. Missing values use −1. Record order is two controls, the two groups of primary-only trials, then the 88 groups of paired trials in [the registered order](motion.py). All indices are relative to the original block. No flux arrays are distributed.

[What happened on six other ground recordings?](../nights/) There a second candidate could rescue an isolated dip displaced by a pre-existing feature. The controls and scoring rule differ from this two-body diagnostic.
