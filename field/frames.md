# Checking actual frame coverage in private

Use this optional test **before opening the target photometry** and again when the return is ready. It is for the December 21 Aeolia packet. It checks timing evidence for one synchronized clip per ID. It never looks for dips, certifies clock hardware or authorizes a field exclusion. [Clock model and decisions](frame-plan.md) · [Blank log](frames.csv) · [Return format](../coverage.csv)

## Before inspecting the star

1. Keep original recordings, time codes, comparison stars, shutter measurements, frame numbers and clock checks with the observer. Export a private copy of the log into an ignored folder such as `private/frames.csv`. Preserve every sample and flag for the time interval chosen in advance. Collect margin on both sides of **00:36:00 through 00:40:01 UTC**, allowing for clock uncertainty.
2. Start with the exact CSV header. Assign quality from independent timing and transparency evidence. Use the following fields. No sky position, observer identity or signal value belongs in this log.

| Field | Meaning |
|---|---|
| ID | Assigned ID from the packet. Each ID denotes one station. IDs may be interleaved. |
| frame | Native unwrapped integer counter in order, increasing by one. |
| mid_utc | UTC mid-exposure with Z, for example `2026-12-21T00:36:00.025000Z`. At most six fractional digits. |
| exp_min_us, exp_max_us | Lower and upper bounds on true exposure duration. Unsigned whole microseconds. |
| shared_us | Upper bound on the magnitude of one constant time offset for the whole clip. Same value on every frame. |
| jitter_us | Remaining absolute timing bound per frame, including drift and unmodeled shutter effects. Use an externally established worst case. |
| quality | `ok` only for usable frames. Other codes are `clock`, `gap`, `cloud`, `dropped`, `saturated`, `missing` and `unknown`. For flagged rows leave unknown timing fields blank. Every populated field must be valid. |

3. At 40 Hz, a fixed and independently demonstrated 3 ms timestamp bias bound can cancel from a 25 ms interval. An additional 1 µs of variability at each end permits 25.002 ms and fails this robust check. If a constant component cannot be justified, use zero for the shared component and put the entire independently established bound into jitter. If timing is unknown, flag the clip. A passing log cannot by itself establish how the weather or noise affected sensitivity.

Run from the repository root using Python 3.14. Keep the output private.

```sh
python3 -m field.frames seal private/frames.csv
```

Have an independent custodian record the returned 64-character `log_commitment`, time and project revision before any review of the occulted star. The commitment binds the exact input bytes including line endings, the schedule, allowed IDs and check rules. Preserve the original even after a correction. The digest alone supplies no time stamp. The output gives a digest and aggregate counts. One station can have more than one reason for failing.

## After independent reduction

Complete the [regular return](../RUN.md#observer-returns) separately. Replace `RECORDED_DIGEST` with the earlier commitment. Keep both private files on the same machine. The command reads them without uploading or updating either.

```sh
python3 -m field.frames check private/frames.csv private/returns.csv --expect RECORDED_DIGEST
```

A reported null must pass both reviews. Either a missing timing record or an understated frame or clock bound removes credit. Any unresolved blend, candidate or ambiguous result triggers review, including when that station lacks valid timestamps. Preserve partial observations for follow-up. A data error stops the calculation.

## Review the surviving instruments

The first check gives a `review_sha256` digest of the original commitment, exact return bytes and sorted surviving IDs. Keep this receipt private. The default hypothetical upper bound is **100%**. A second team can compare its independently recorded IDs and budget limits to this exact set without publishing IDs or positions.

The [original protocol](../protocol.md) requires a common path or model tail of at most 1%, a shared regional loss of at most 2%, and at most 1% probability of missing a dip at each otherwise qualified camera within the credited core. All three limits must be established **conditional on the exact surviving set**. No independence assumption is needed. When n cameras cover every allowed position, a conservative upper bound on fewer than n usable hits is the shared 3% plus n times 1%. The two outputs require minimum overlap one and two. No campaign evidence currently establishes these budgets.

Only if an independent audit supports those limits, copy [survivors.csv](survivors.csv) privately. Supply one row per independently verified survivor, using the same review digest on every row. Include the ID and three conservative upper bounds in integer parts per million, rounded up. The shared path and regional ceilings are 10,000 and 20,000 ppm respectively. The per-recording ceiling is 10,000 ppm. The common limits refer to the entire network. Repeating them per row does not grant a separate tail allowance per station. Preserve the audit, underlying calibration, time and version privately.

```sh
python3 -m field.frames check private/frames.csv private/returns.csv --expect RECORDED_DIGEST --mask-audited private/survivors.csv
```

A stale digest, substituted ID, missing ID or bound above a ceiling withholds the attestation and restores 100%. A duplicate ID or malformed cell is an input error. A candidate always takes precedence over an audit. Successful receipt matching checks consistency and does not establish the claimed probabilities. A passing rehearsal on another telescope cannot supply them. **No setting changes the actual family verdict from ABSTAIN.**

## Replay the synthetic case

```sh
python3 -m field.replay_frames
python3 -m unittest field.test_frames -v
```

The [saved outcome](frame-replay.json) uses 21 simulated sites with 9,641 frames each. One cloudy frame at A−89 invalidates its entire clip. If B−89 supplies its own clean recording, 20 positions qualify under the assumed checks. Without the backup report only 19 survive. The one-hit bound changes from 4% to 100% under explicitly stipulated conditional budgets. With no budget attestation it is 100% either way. None of these records came from an observer.
