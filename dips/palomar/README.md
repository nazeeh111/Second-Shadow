# One ground recording, three cadences

**At roughly 40 Hz the detector matched 1,024 of 1,024 full-light injections at 1 km impact, and only 681 with half the light.** Searching at the native rate recovered more diluted signals, but it also raised an alarm on all eight unmodified blocks. Those alarms have unknown origin. This result cannot qualify an Aeolia camera.

[Initial screen](plan.md) · [Clock inventory](inventory.json) · [Separate recorded-time protocol](recorded-times.md) · [Individual masks](results.json) · [First detector run](https://github.com/nazeeh111/Second-Shadow/actions/runs/49015479599) · [Second implementation](https://github.com/nazeeh111/Second-Shadow/actions/runs/49018394929)

## What changed after the first audit

On 29 July 2002 a 5.08 m telescope at Palomar recorded an occultation by the Uranus system through a near-infrared band. The NASA PDS global time series has 695,552 bins with one sample per bin. Its 695,551 intervals include 693,104 of 5.0 ms and 2,447 of 5.1 ms. The initial program allowed a deviation of just 1 µs. **No block passed that timing rule.** It gives no recovery estimate. This outcome remains in the [first inventory](https://github.com/nazeeh111/Second-Shadow/actions/runs/49014974866).

Before inspecting brightness, we published a [separate test](https://github.com/nazeeh111/Second-Shadow/commit/0618d7bcde45b63d0ae4b252aab15a442f4eefd8). It used the actual midpoints on both observed spacings. Of 14 consecutive 48,200-bin windows, eight passed. Flags disqualified six, five of which also failed the ring-distance cut. The final 20,752 bins were incomplete. The largest deviation from the line through a retained block's endpoints was below 97 µs. This checks relative smoothness only. The actual time errors and shutter function remain unverified.

## Paired test

Inject an optical model of a 4.30 km opaque satellite at 14.5 km/s and 1.3 magnitude drop into these observed infrared fluctuations. Integrate each native sample with an assumed 5 ms shutter. Then average either one, five or twenty consecutive samples, preserving the mean of their times. The same block, instant and impact are used across all three rates and both light fractions. Each cell contains 1,024 trials. Parentheses give simultaneous 95% one-sided binomial lower limits in percent, floored to parts per million and then displayed to two decimals.

| Impact (km) | Light fraction | Native, ≈200 Hz | Five bins, ≈40 Hz | Twenty bins, ≈10 Hz |
|---:|---:|---:|---:|---:|
| 0 | 1 | 1,024 (99.43) | 1,024 (99.43) | 1,024 (99.43) |
| 0 | 0.5 | 991 (94.93) | 798 (74.14) | 532 (47.57) |
| 1 | 1 | 1,024 (99.43) | 1,024 (99.43) | 1,024 (99.43) |
| 1 | 0.5 | 969 (92.38) | 681 (62.28) | 384 (33.33) |
| 1.935 | 1 | 1,024 (99.43) | 1,018 (98.39) | 867 (81.31) |
| 1.935 | 0.5 | 521 (46.50) | 72 (5.00) | 12 (0.45) |
| **Unmodified controls triggering** | | **8 / 8** | **0 / 8** | **0 / 8** |

Within the 1 km, half-light pair, changing from native to five-bin sampling lost 289 matches and gained one. Moving from five to twenty bins lost a further 297, with no gains. At a 1.935 km impact, the matched fraction after five-bin averaging was only 72/1,024 for a diluted source. It would be unsafe to apply the full-light central result to the entire event.

These limits concern placements on the eight fixed blocks under the specified model, with a Bonferroni correction for 18 cells. A brightening, drift or signal unrelated to the injection may win the detector search. Unmodified controls with an alarm are retained. The experiment does not establish the false-alarm probability on another night. Binning may leave a midtime interval slightly above 25 ms. These data do not meet a checked field clock specification.

## Reproduce

From the project root with Python 3.14, the first two commands are offline. The full replay also needs a C99 compiler and the public record, about 147 MB. The raw files stay in the ignored work directory.

```sh
python3 dips/palomar/check.py
python3 dips/palomar/test_transfer.py -v
python3 dips/palomar/archive.py --fetch --check
python3 dips/palomar/check.py --raw
python3 dips/palomar/transfer.py --check
```

The primary implementation parses fixed byte positions, then passes timestamps and flux to the frozen detector through a separate process. The independent check reads the file as delimited columns, rechecks the timing and selection rules and recomputes the classifications with a C exposure integral and box search. It shares the underlying diffraction tables and declared pseudorandom draws. It is a retrospective comparison against the published bits. Both implementations retain the original misses. No physical observation or exclusion is created by replay.

Source data come from R. G. French, C. A. McGhee-French and M. K. Gordon (2020), [NASA PDS U0201, Palomar](https://doi.org/10.17189/1518621), product `urn:nasa:pds:uranus_occ_u0201_palomar_508cm:data:2200nm_counts-v-time_occult::1.0`. See the [global series](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/uranus_occ_u0201_palomar_508cm/data/global/), [checksums](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/checksums_uranus_occs_earthbased/manifest-checksum-uranus_occ_u0201_palomar_508cm.txt) and [PDS guide, section 2.4.1](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/uranus_occ_support/document/user_guide/earth-based-uranus-stellar-occultation-user-guide.pdf).
