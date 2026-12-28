# Will the camera miss a short dip?

A rehearsal for the [December 30 Aeolia recording](../../cadence/east/). Use a **separate quiet 330 s clip** with the same camera, settings, comparison stars, timing system and reduction. Do not use an event recording as a blank. **Abstain from exclusion** even if the rehearsal passes. [The forecast](../../cadence/east/forecast.json) and its observing window stay fixed.

A trial asks whether the detector is guaranteed to tag a modeled secondary dip within 100 ms of its center, at **every** real arrival time from 3 to 327 seconds after the rehearsal starts. The first and last three seconds are essential background. They receive no guarantee. The [plan](plan.md) was [committed before this calculation](https://github.com/nazeeh111/Second-Shadow/commit/7c0de1534b88302e4326a3f63851c87b1e9dce25). Earlier outcomes on these sources were known.

[Four-page note](delay.pdf) · [LaTeX source](delay-source.tar.gz) · [Check the numerical tables](article.py)

**A perfect sample score can leave gaps.** Both quiet CTIO segments together matched 680 of 680 half-light placements in each condition, even at 125 ms. The continuous screen still left 45 intervals without a guarantee at that delay. Two sampled centers actually lay in those gaps and triggered alerts. The counts on the quiet subset are a follow-up analysis. The registered results below retain the noisy segment.

## Use the self-contained browser

Open the [rehearsal viewer](https://nazeeh111.github.io/Second-Shadow/response30.html) for the archive examples. Select **Private check** to save [one offline HTML file](../../docs/response30.html). Open it directly from disk before choosing a quiet CSV. The hosted page accepts no files. The local page makes no network requests and writes no recording to storage. Keep the browser, computer and any screen sharing private.

The browser accepts 13,200–25,000 unquoted rows with the header below, UTF-8 and LF or CRLF line endings, up to 16 MiB. Use Python for quoted cells and longer padding. The browser works in exact integer photometric units and searches the delay threshold by repeated interval unions. It labels its output as a preview. Confirm it with the two independent Python calculations before using it to assess the setup.

## Run a private check

Use Python 3.14 from the repository root. Keep the input and output outside any shared or versioned directory. Pipe the bytes on standard input to avoid putting the filename in the diagnostic. This example assumes **independent evidence** that the extra delay is at most 30,000 microseconds. Replace that value with your justified bound.

```sh
python3.14 -B -m dips.window30.camera - --lag-us 30000 < "$QUIET_CSV"
```

The first line must read

```csv
mid_us,exposure_us,clock_bound_us,flux,sigma,quality
```

* Use integer microseconds relative to the start of the intended 330 seconds. Include padding on either end if available. Each clock bound includes all absolute uncertainty in the midpoint. Supply linear positive net flux and its positive one-sigma uncertainty in the same units. Require `ok` on every frame. Never fill gaps or remove poor frames.
* The exposure must be 20–25 ms. Require a signal-to-noise ratio of at least 10 per frame, absolute clock error at most 5 ms, nonoverlap, worst spacing at most 25 ms and shutter duty of at least 90% locally and overall. Coverage must reach both ends even at the clock limits. The screen uses one lower median for samples whose shutters could touch the recording window.
* Leave `--shared-us` at zero unless a timing audit establishes a single constant offset across the run. Its bound can cancel in adjacent differences only. The remaining independent error of each frame is its total bound minus this common bound. Never subtract a common component twice.
* Specify a hard upper limit on additional delay in the interval 0–125,000 µs. A fitted response time constant, nominal cadence or manufacturer's mean delay is insufficient. If support is unknown, treat any calculation as exploratory and withhold judgement. Inspect saturation, sky drift, calibration and comparison-star quality independently.

| Result | Action |
|---|---|
| WITHHOLD | The data, timing model, software or independent check failed. Recover the inputs or repeat the rehearsal. |
| REVIEW BLANK | Inspect pre-existing alerts before interpreting artificial injections. Do not select a quiet subinterval after seeing the answer. |
| INCOMPLETE COVERAGE | At least one full or half light arrival lacks a guarantee. Check the gaps, improve the setup or obtain a tighter response measurement. |
| CONDITIONAL REHEARSAL PASS | Both required fractions cover every arrival under the supplied assumptions. Keep the field abstention. |

The reported `limit_us` is the largest covered delay for this sufficient rule, censored at 125,000 µs. A null value means gaps already at zero. For a finite threshold, `first_failure` gives an example at one microsecond more. Divide `arrival_twice_us` by **2,000,000** to get seconds. Each gap is [left time, right time, includes left, includes right] in microseconds. A gap signals missing proof. It does not predict a physical miss. Quarter light is a diagnostic.

## What the public recordings show

The two surveys supply **development noise**. No 2026 field data are present. The [CTIO record](../red/) samples every 10 ms, outside the operator exposure gate. The [Hubble engineering record](../forty/) samples every 25 ms. The modeled shutters and clocks do not calibrate those instruments.

| Archive and zero-based identifier | Blank tags | Full light limit | Half light limit | Half light gaps at 125 ms | Time without proof |
|---|---:|---:|---:|---:|---:|
| CTIO U14, first sample 0 | 455 | ≥125 ms | gaps at zero | 822 | 33.425735 s |
| CTIO U14, first sample 626626 | 0 | ≥125 ms | 81.619 ms | 32 | 0.244386 s |
| CTIO U14, first sample 659626 | 0 | ≥125 ms | 96.295 ms | 13 | 0.138253 s |
| Hubble F64Y0106M, chunk 4 | 0 | ≥125 ms | ≥125 ms | 0 | 0 s |

The two quiet CTIO cases first lose half light coverage at **129.8198615 s** for 81.620 ms and **194.1824535 s** for 96.296 ms. Random trials restricted to integer microseconds could miss a one-microsecond open gap entirely. All four cases have quarter light gaps at zero extra delay. Five other fixed Hubble chunks failed screening. The longest eligible run was 17,752 samples. No shifts or interpolated substitutes were used.

### Random placements

Per source we drew 1,024 placements with replacement across the admitted chunks, then tested each placement under 24 combinations of profile, speed, delay and dilution. A separate process saw only a sampling convention and the challenged signal. Four untouched controls bring the total to **49,156 replies**, including the 49,152 injections. Rows below show the range across the two stored optical profiles and the two speed endpoints. Each count is out of 1,024. Lower bounds are rounded down to four decimal places in percent.

| Signal | Matches at 0 ms | Matches at 125 ms | Lowest simultaneous lower bound at 125 ms |
|---|---:|---:|---:|
| CTIO full | 1,024 | 1,024 | 99.3316% |
| CTIO half | 1,019 | 1,015 | 97.8083% |
| CTIO quarter | 857–864 | 667–705 | 60.4160% |
| Hubble full | 1,024 | 1,024 | 99.3316% |
| Hubble half | 1,024 | 1,024 | 99.3316% |
| Hubble quarter | 684–718 | 405–446 | 34.8793% |

The one-sided 95% family uses an exact binomial tail with error 0.05/48 for each condition. It concerns the **random placement distribution on these fixed records**. The same times recur across conditions. Of the 1,024 CTIO placements, 23 already matched an alarm on the unmodified segment. We keep them in the predeclared count. A matching tag alone cannot attribute a dip to an injection. No guaranteed trial contradicted the bound. Neither these trials nor the blanks estimate the physical false-exclusion rate.

### Scope of the numerical check

A 4.30 km disk passes at a 1 km impact parameter in two tabulated, piecewise linear optical models. Use a 1.3 magnitude intrinsic drop, speeds of 14.21–15.66 km/s, and full, half or quarter disappearing light. Hold the recorded baseline fixed. Allow a nonnegative normalized response over ±17.5 ms from sampling and clock uncertainty plus a causal delay between zero and the declared limit. We bound the central deficit at every allowed offset. The lower of two background means 2.30–2.75 seconds away sets the 18% threshold. The sum reader in [independent.py](independent.py) checks [the interval solver](delays.py) at the boundary and the next microsecond.

Changed noise, signed filters, shifts of the background, optical mismatch, binary-star structure outside this dilution model or response tails outside the stated support void any transfer. There is no measured lag or calibrated photon-noise model for the December 30 setup.

## Repeat the study

```sh
python3.14 -B -m unittest -v dips.window30.test_rehearsal
python3.14 -B -m dips.window30.audit fgs
python3.14 -B -m dips.window30.audit ctio
```

The small offline replay reconstructs the shuffled schedules, recounts all answers, checks controls, timing, coverage totals and simultaneous endpoints, and compares canonical uncompressed receipts to fixed SHA-256 values from [the public run](https://github.com/nazeeh111/Second-Shadow/actions/runs/52178460814). The deposits contain tags and summaries only. The offline check cannot derive an unsampled threshold from a few saved durations. The full replay below recalculates the thresholds and checks them with a second algorithm before comparison.

```sh
for source in fgs ctio
do
  python3.14 -Bu -m dips.window30.transfer "$source" --fetch
  python3.14 -Bu -m dips.window30.audit "$source" --file ".work/window30/$source/receipt.json.z"
done
```

A C++ compiler and access to the pinned public archives are needed for the full replay. The [manual archive workflow](../../.github/workflows/telemetry.yml) offers the same test with `calibration=window30`. A separate local Mac run reproduced the Hubble result byte for byte after decompression. The CTIO raw replay ran on the public Linux runner. No raw photometry or private observer coordinates are deposited.

## Reproduce the paper

From the root, run `python3.14 -B -m dips.window30.article --check` to compare the one-file archive, both numerical tables and the post hoc breakdown to all replies. The [separate recount](diagnostic.py) reports 992 matches out of 1,001 placements without a prior alert for CTIO half light at 125 ms. It conditions on 341 and 339 draws in the two quiet clips and uses exact integer arithmetic for the 66.9018% probability of drawing no center in those 45 gaps. This probability concerns where the injections land.

Run `python3.14 -B -m dips.window30.article --from-package --engine pdflatex --render` with TeX Live and Poppler to typeset the extracted source twice plus a final reference pass. The command checks page headings, values, fonts and warnings, then renders every page under `.work/window30/typeset`. Use `--engine tectonic` with a populated offline bundle to repeat the local build. Add `--exact` only to compare against the original toolchain. The anonymous source leaves author names and affiliations to the submitter.

## Validate the browser

```sh
python3.14 -B -m dips.window30.page
python3.14 -B -m dips.window30.probe
```

The first command compares a fresh build with the distributed HTML, including the policy hashes for its script and style. Add `--write` only to rebuild it. The second compares all reported values with Python using Node.js and synthetic stress cases. After a raw replay, repeat with `--archive fgs` and `--archive ctio` to compare every saved gap as well. The [guide workflow](../../.github/workflows/guide.yml) drives the deployed page and an offline copy at 14 widths. The only file selections in its tests are generated examples.
