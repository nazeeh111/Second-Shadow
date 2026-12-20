# Test a camera against every possible dip time

[Rehearsal CSV format](../disc/README.md#private-camera-rehearsal) · [Plan before scoring](https://github.com/nazeeh111/Second-Shadow/blob/00d4f2dd331bb403f7c9708bab945c27757cc053/dips/sweep/camera-plan.md) · [Known telemetry replay](camera-fgs.json) · [Explore timing gaps](https://nazeeh111.github.io/Second-Shadow/arrivals.html)

**Use a quiet rehearsal, never the actual event recording.** This local check asks if the detector can always locate a particular added optical signal on this fixed baseline. It cannot authenticate a camera, shutter, clock, site or star. No outcome authorizes an exclusion. Aeolia stays **ABSTAIN**.

## Run locally

From a clean checkout, use Python 3.14 and a CSV saved under the ignored `private/` folder. Nothing is uploaded. The ordinary output goes to the terminal. To read from standard input use `-` instead of a path. Keep the output private.

~~~sh
python3 -B -m dips.sweep.camera private/rehearsal.csv
~~~

Use the [same six columns](../disc/rehearsal.csv) as the earlier injection test. Times are integer microseconds from the chosen rehearsal start. Do not include names, coordinates or dates. Every unreviewed, missing, clouded or otherwise unusable frame must remain flagged. Require measured 20–25 ms exposures, S/N ≥10 per sample, total timing error ≤5 ms, sampling at least 40 Hz, no overlap and at least 90% open time on each adjacent pair, including uncertainty. The separate minimum integrated duty covers the whole 241 s. Give the recording enough padding to bracket the full window under the stated clock bounds. The extent check does not require the shutter to be open at the exact endpoints. At 24 ms spacing and 21.6 ms exposures, a clip spanning time zero can still have a 2.4 ms shutter gap centered there. The tested arrival interval starts three seconds inside the window.

By default every timestamp error can vary from frame to frame. Use `--shared-us 3000` only if independent measurements establish that 3,000 µs bounds a constant displacement and that every remaining jitter is bounded by the listed total minus 3,000 µs. This affects spacing, not the total timing bound. A clip at exactly 40 Hz can fail spacing with just 1 µs of unaccounted jitter. Never tune this argument to a desired result.

## Interpret the output

* **WITHHOLD** means the numerical or acquisition check failed. The process exits with code 2. No data can be inferred from a withheld clip.
* **REVIEW BLANK** takes priority over all timing bounds. The local search found at least one candidate in the original clip. Inspect the recording, comparison stars and timing. Keep the attempt in the record.
* **INCOMPLETE OPTICAL COVERAGE** means full or half light lacks a guarantee somewhere. It is possible for the sufficient bound to be inconclusive even where an ordinary injection succeeds.
* **CONDITIONAL OPTICAL PASS** requires a quiet unmodified clip and continuous localization within ±100 ms of every arrival from 3 through 238 s, for full and half light. This applies to two specific 1 km optical profiles with 1.3 magnitude depth before dilution, fixed additive noise, the supplied time bounds and nominally tagged frames. Quarter light is always reported separately. Exit code 0 means the calculation completed. Check the status explicitly.

For each denominator of the disappearing fraction, the guaranteed and outer sets list closed intervals in microseconds. An impossible interval is `[start, stop, includes_start, includes_stop]`. Other times are undecided. Values are relative to the original start, even with padded samples. An alarm outside the allowed tolerance is still possible at a center with no possible timed match. The [local test](challenge.md) requires an 18% decrement relative to both flanks. The computation uses the original lower median with exact decimal input and two outward-rounded optical profiles. The first and last 3 seconds provide baseline support.

A true camera can have persistence, a causal filter, rolling integration or a different response across its detector. The [delayed camera calculation](sharp.md) illustrates how badly these assumptions can fail. Measure the actual response and time reference independently. Use the [blinded placement rehearsal](../disc/README.md#private-camera-rehearsal) separately. Retain the original logs, unsuccessful runs and flagged frames. This diagnostic never sets an injection attestation or establishes sensitivity at a target site.

## Replay with publicly recorded counts

F64Y0106M is HST test telemetry. The [earlier results](../forty/) were known. A nominal 25 ms shutter and sample spacing, zero clock error, and a count uncertainty equal to the ceiling of the square root of the summed counts are test assumptions. No such timing or response was calibrated here. Seven of nine complete 241 s blocks had invalid counters or nonpositive sums. The last 2,928 samples were too short. Both surviving blocks had 9,640 samples and no unmodified alarms.

| Block | Guaranteed at full light (s) | Guaranteed at half (s) | Guaranteed at quarter (s) | Impossible at quarter (s) | Undecided at quarter (s) |
|---:|---:|---:|---:|---:|---:|
| 2 | 235 | 235 | 135.904000 | 60.100000 | 38.996000 |
| 6 | 235 | 235 | 135.376750 | 59.912500 | 39.710750 |

The [second reader](camera_check.py) sums each candidate window directly, reconstructs the lower and upper optical slopes, and merges all closed intervals with a separate endpoint sweep. It compares every tag, interval, inclusion flag, duration and status. The [replay](camera_fgs.py) reads the counters again at fixed byte offsets. Selection, input and outcome digests are public. No private clip is used in these commands.

~~~sh
python3 -B -m unittest -v dips.sweep.test_camera
python3 -B -m dips.sweep.camera_fgs --fetch mirror
python3 -B -m dips.sweep.camera_fgs
~~~

The fetch option downloads only the [pinned public FITS file](../forty/telemetry.py) if absent. Later runs use the local copy. Two agreeing computations check software behavior. They do not validate a physical instrument, a population of observing sites or a manufactured sensor.
