# Can this recording see a 4.30 km satellite?

The [predeclared comparison](https://github.com/nazeeh111/Second-Shadow/commit/2e3823e1c8fed8d8573453ca2abefafa656850ab) reuses two published [Quaoar light curves](https://zenodo.org/records/21185812). On the faster series the circular model recovered 212 of 256 injections at the proposed 1 km core edge. The simultaneous one-sided 95% lower limit is **75.14%**. The planning exercise would require independently demonstrated recovery of at least 99%. The slower series produced no matches. Neither recording justifies that assumption for Aeolia.

## Reproduce the comparison

Use Python 3.14 and a C99 compiler from the repository root.

```sh
python3 dips/disc/recovery.py --check
python3 dips/disc/test_disc.py -v
```

The first command rebuilds the optical grid, checks the unchanged detector and input digests, sends shuffled time and flux series to an isolated process, compares two resolutions and checks every count and the decision digest. The second command tests measurement gates, interval inversion, accounting and two complete 241-second virtual rehearsals. The virtual series check plumbing only.

| Impact (km) | Occulted fraction | Strip | Circle | Gained | Lost | Circle lower limit |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 229 | 228 | 0 | 1 | 82.38% |
| 1 | 1 | 214 | 212 | 0 | 2 | 75.14% |
| 1.935 | 1 | 13 | 20 | 9 | 2 | 3.80% |
| 0 | ½ | 3 | 3 | 0 | 0 | 0.097% |
| 1 | ½ | 1 | 1 | 0 | 0 | 0.0008% |
| 1.935 | ½ | 0 | 0 | 0 | 0 | 0% |

Each entry uses 256 random placements on the Silla series at a median cadence of 0.101 s. Strip and circle share draws. This follow-up uses a different seed from the original [development test](../README.md). The 13 blank segments showed no alarms. [All results](sensitivity.json) include SOAR at 1 s cadence. Exposure is assumed equal to the median interval in each file. The synthetic deficit is added to existing normalized flux, retaining the actual noise and possible systematics. Changes in photon variance during a dip are omitted.

These are conditional proportions. For k hits in n independent draws on the fixed blocks, invert the probability of at least k hits at level 0.05/24 using integer arithmetic. The endpoint is rounded down to parts per million before display rounding. Pairing cells does not require independent cells for Bonferroni control. The detector sees the entire 20-second block and returns only one peak. A nearby unrelated trigger may match by chance. There is no inference about independent skies or real weather.

## Optical check

Take a circular obstacle of radius $R=2.15$ km. A point source projects distance $r$ from its center. Write $q=R^2+r^2-2Rr\cos\theta$ and let $L$ be wavelength times distance, in square kilometres. The complementary scalar Fresnel field is

$$
U(r)=1+\frac{1}{2\pi}\int_0^{2\pi}
R(R-r\cos\theta)\,\frac{e^{i\pi q/L}-1}{q}\,d\theta .
$$

This follows by applying the divergence theorem to the transparent-disk integral with radial vector field $x(e^{i\pi |x|^2/L}-1)/|x|^2$, then applying Babinet. The apparent singularity is removable. The on-axis amplitude has unit modulus. See [Nihei et al. on finite stars and occultation profiles](https://arxiv.org/abs/astro-ph/0703460), [Barnett on nonsingular boundary integrals](https://arxiv.org/abs/2010.05978) and the [IOTA discussion of circular and elongated shadows](https://tno.iota-es.de/JOA/JOA2022_4.pdf#page=13).

[The C solver](field.c) samples the even angular integral and tabulates intensity on a 4 m radial grid. A uniform projected stellar disk of radius 50 m is represented by four equal-area annuli and 12 angles per annulus. Intensities at 550 and 700 nm have equal weight. The integration primitive has a 0.5 ms step and truncates deficits beyond ±2 seconds. [A separate area integral](optics.py) uses 224 radial Gauss–Legendre nodes and 768 azimuths. Twelve point-source comparisons agreed to absolute intensity error below $10^{-9}$. Doubling the angular and stellar sampling and halving the grid spacings changed the exposure-averaged unit-depth deficit by at most 0.000559 on the diagnostic grid. None of 3,072 circle classifications changed. This comparison gives no rigorous field error bound. Irregular limbs, other source profiles, passbands, blends, occultation of both components, fast background changes and a nearby primary can change detectability. The geometric certificate does not rely on these approximations.

## Private camera rehearsal

Use a quiet, event-free baseline from the actual instrument tracking the proposed field. Check gain linearity, sky subtraction, aperture, transparency, comparison stars, dropped frames, hardware timestamps and shutter mode independently. Keep the raw video, clock tests and all records private. Do not remove inconvenient segments. Predeclare weights, seed, session count, trial count and exclusions before looking at results.

1. Create a new file under the ignored `private/` directory. Use the exact [CSV header](rehearsal.csv). Times are integer microseconds relative to the proposed rehearsal start. Record enough padding before and after to cover the full 241 seconds including clock uncertainty.
2. Each row contains a mid-exposure time, open-shutter duration, independently established absolute clock error bound, positive net flux and its positive one-sigma uncertainty in the same units, then `ok` only for a reviewed usable sample. A cloud, gap, low S/N, unknown timing, saturation, invalid field or unresolved blend must fail the screen. Include a flagged row for any such interval. No name, address, coordinates or absolute epoch is needed.
3. At 40 Hz use 22.5–25 ms exposures for at least 90% duty. A 20 ms exposure needs 45–50 Hz and the shutter must actually support that duty. The checker assumes one nonoverlapping exposure per frame. It rejects any interval longer than 25 ms or individual exposure shorter than 20 ms. Both neighbors must cover at least 90% of each interval.
4. Run the sampling check, then the full blinded diagnostic. These examples predeclare one session. Set the total session count before a multi-session exercise. Keep every result, including failed checks.

```sh
python3 dips/disc/rehearse.py private/rehearsal.csv
python3 dips/disc/rehearse.py private/rehearsal.csv --trials 1024 --sessions 1 --seed 39620261222
```

The full run uses every valid frame for each search, including the uninjected control. It applies the exposure integral separately for every frame, uses 12 cells covering three offsets, two light fractions and constant clock shifts of ±5 ms, and corrects for the declared number of sessions. It tests a fixed baseline locally, with no network access. Each true center is uniform in seconds 3–238. A shifted maximum must land within 0.1 s of the unshifted injection. A blank alarm always needs review. This procedure cannot validate sub-frame timing jitter, star multiplicity, atmospheric tails, detector authenticity, independent network losses or the entire continuous parameter space. A recording digest is private metadata. Never use this output to assert `injection_audited=yes` by itself. The field decision stays **ABSTAIN**.
