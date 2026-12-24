# Check a camera log before viewing the star

[Open the timing checker](https://nazeeh111.github.io/Second-Shadow/frame-check.html) · [Blank CSV](../frames.csv) · [German timing rules](../frame-plan.md) · [Eastern US timing rules](../../regional/README.md)

**Aeolia, 21, 23 and 30 December 2026 UTC.** Save the HTML file, disconnect and open it locally on a trusted machine. In a project checkout the file is `docs/frame-check.html`. Verify it against the published revision before using private data. The checker makes no network requests for the calculation. It uses the browser's built-in SHA-256 function, accepts at most 128 MiB and stores no readings in browser storage. Keep raw logs, timing evidence and the report private. No screen can certify the clock, identify the occulted star, establish sensitivity or turn a null into an exclusion.

1. Before inspecting the target photometry, select the exact recording window. Choose the eight-column timing CSV. Never provide a return form, location, name or brightness data here. Preserve the original counters and keep every flagged row. Use the declared interval, including its padding. Use the [column guide](../frames.md). Export UTF-8 with one record per line. Only complete fields can be quoted.
2. On December 21 Germany uses the public station IDs and can compare several interleaved logs. The 241 s interval runs from 00:36:00 to 00:40:01. The eastern US supplement uses one `LOCAL` camera per file from 00:41:30 to 00:46:45. It is outside the altitude screen. Selecting a new window clears any private result. A demo supplies no receipt.
3. Record the digest with a separate custodian, UTC and code revision before opening the signal. The digest binds the exact bytes, including line endings, to the corresponding window and checks. It cannot authenticate a timestamp. Clear the report when finished. Keep failed recordings. If the same file gives a new digest, preserve both versions and withhold credit.
4. For the independent second reading use `python3 -B -m field.frames seal private/frames.csv` for Germany or `python3 -B -m regional.clip private/frames.csv` for the US supplement. Require the two commitments and timing outcomes to agree. If the browser cannot process the original file, keep it intact and use the Python tool. Follow the [private return instructions](../frames.md#after-independent-reduction) separately for any German report. Submit no private data to the project. Refer any possible dip for independent inspection.

## Choose the star before reading a log

| Date in 2026 UTC | Timing window | Direct checker | Python reader for one local file |
|---|---|---|---|
| 30 Dec | 15:54:45–16:00:15 | [East Asia, 111934](https://nazeeh111.github.io/Second-Shadow/frame-check.html#111934) | `python3 -B -m cadence.east.returns timing private/frames.csv` |
| 23 Dec | 07:12:45–07:18:15 | [Northern US, 111927](https://nazeeh111.github.io/Second-Shadow/frame-check.html#111927) | `python3 -B -m cadence.north_frames private/frames.csv` |

Each of these 330 s windows needs at least 13,200 unflagged rows, covered endpoints and at least 90% integrated duty at every allowed common clock shift. Any flag vetoes the run. The label in the first column must be `LOCAL`. A plain offline copy starts on the 21 December German example. Check the date, event, printed UTC range and DR3 identifier after opening it. Changing windows discards the previous reading and any comparison digest.

For [East Asia](../../cadence/east/), UTC+8 runs from 23:54:45 on 30 December to 00:00:15 on **31 December**. Never write local times under a UTC label. The [23 December packet](../../cadence/field23/) is for another star. An event-specific domain, the SHA-256 of its frozen clock file and the original CSV bytes bind each digest. Files from the wrong event do not pass the coverage check. Independent UTC verification remains necessary even if a file is internally consistent.

## Timing contracts

Both readers use integer microseconds, counter continuity, the bound on the shared offset, independent bounds on residuals, worst-case exposure and per-pair duty. An ideal 25,000 µs interval plus two 1 µs residuals permits 25,002 µs. A constant offset cancels in this difference. The absolute clock bound still includes it. Do not relabel drift as a constant to pass.

The German screen checks that the first and last shutters bracket the required interval. It does not require illumination exactly at either endpoint. The US supplement checks endpoint illumination and minimum integrated duty under a common clock shift. The browser implementation works in half microseconds. It computes the common-shift interval over which each shutter guarantees an illuminated endpoint. Their union must cover all allowed shifts. For duty, each individual lower overlap is a minimum of affine functions clipped below at zero. Between consecutive zero crossings the set of positive terms is fixed, hence the sum is concave and its minimum is attained at an endpoint. The browser only needs the zero crossings and shift limits. The Python checker separately includes the breakpoints of the positive segments.

## Replay

~~~sh
python3 -B -m field.clock.build
node field/clock/static.cjs
python3 -Bu -m field.clock.compare
python3 -Bu -m field.clock.compare --later
python3 -Bu -m field.clock.compare --telemetry
python3 -Bu -m field.clock.compare --telemetry --later
~~~

Use Python 3.14 and Node 22 or later. The final two commands use the [previously pinned public HST FITS data](../../dips/forty/telemetry.py). If absent, restore them first with `python3 -Bu -m dips.sweep.camera_fgs --fetch mirror`. The script generates temporary test files. It reads no observer files.

The [57 controls](controls.json) compare responses including digests, failures and strict input rejection. The [16 additional cases](public-flags.json) transfer counter range and nonpositive-sum flags from HST test telemetry onto **synthetic** 25 ms sampling and exposures with zero clock error. Two of nine 241 s blocks passed the test, and none of seven 315 s blocks did. Both segmentations use the same recording. The timestamps do not describe the spacecraft or any observer. These counts measure software agreement only.

The [70 later-date tests](controls-later.json) include the wrong event, a correct time on the wrong date, UTC+8 mislabeled as UTC, one second missing, one flagged record at the minimum count and exact 90% duty. For each date both readers passed six timing cases, withheld 21 and rejected eight malformed inputs. The [12 telemetry checks](public-flags-later.json) reuse the same six disjoint blocks of public flags on each later date. Both readers passed the fifth block and withheld the other five. All timestamps are simulated. No event rate or camera recovery probability can be estimated from these repeated tests.

The offline page does not judge a recording's scientific outcome. Missing data and cloud never supply negative evidence. **Field status remains ABSTAIN.**
