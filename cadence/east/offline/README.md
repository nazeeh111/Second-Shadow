# East Asia in one download

[Download the 1.05 MB ZIP](https://nazeeh111.github.io/Second-Shadow/aeolia30.zip) · [Print the map and log](../../../docs/aeolia30.pdf) · [Check GaiaMoons event 111934](https://gaiamoons.imcce.fr/occ.php?p=111934)

**Exploratory only. Abstain from exclusion.** This packet is for Gaia DR3 3376075917951396096 on 30 December 2026. The interval is **15:54:45 to 16:00:15 UTC**. Use it only in the WGS84 box from 23° to 25° N and 112° to 122° E at ellipsoidal heights from −100 to 4,000 m. Recheck the latest event, position, site suitability and access independently. No locations are confirmed. A missing or clouded recording supplies no negative evidence.

## Before leaving

1. Check the original ZIP against SHA-256 `2feb0fd02b0285c12b55a426d5f0a0122ecdd5731a754677d82a9b794badb2b3`. On macOS run `shasum -a 256 aeolia30.zip`. On Linux run `sha256sum aeolia30.zip`. On Windows use `Get-FileHash -Algorithm SHA256 aeolia30.zip`. Stop if the digest differs.
2. Extract the entire ZIP. Open `Aeolia-111934/index.html` locally. The map, finder, reference times, camera response rehearsal, frame checker, blank logs and private analysis tools work without a server. The KML overlay requires a viewer. Links marked with an arrow require a connection. The map itself contains the site list and a printable field-sheet link.
3. Check your camera before travel. Use tracked linear video, at least 40 frames per second, exposures of 20–25 ms, at least 90% duty cycle, per-frame signal-to-noise of 10 or better and verified absolute UTC error no larger than 5 ms. At 40 frames per second the minimum exposure for duty cycle is 22.5 ms. Preserve guard frames before and after the entire UTC interval. On a UTC+8 clock the recording crosses midnight.
4. From the extracted folder, `python3 -IB verify.py` checks the 73 file digests, original decision, recording window, a synthetic 13,201-frame log and simulated failure cases in memory. Expect `ABSTAIN`, zero exclusions and no field credit. Python 3.12 or later is sufficient. The map and printed packet do not require Python.

## Preserve the evidence

Keep private data outside the extracted packet. Make copies of the three blank forms. Use separate camera IDs and follow the [roster and independent reduction protocol](../reconcile.md). Preserve original data and all losses. The example paths below must point to local copies. The clock check precedes inspection of the target. The last two commands are for use after independent reduction.

```sh
python3 -IB verify.py timing /path/to/clock-C1.csv
python3 -IB verify.py contacts /path/to/contacts.csv
python3 -IB verify.py reconcile /path/to/private-folder
```

The command reads only the specified records and packaged inputs. It never writes a report, sends data or prints the input path on failure. Terminal output and log commitments are private. Exit 2 means review. Retain uncertain contacts, changed logs and incomplete recordings. Refer any candidate for independent reduction regardless of the timing result. A passing frame check alone supports no exclusion.

## Rebuild

From the full repository, use `python3 -B -m cadence.east.offline.bundle` to reproduce every byte and compare the public ZIP. Then run `python3 -B -m unittest -v cadence.east.offline.test_packet`. The test loads the extracted files from another directory, checks downloaded blank forms, verifies every local HTML link and exercises copied synthetic timing, contacts and roster files. It also tests a switched event, an extra archive member, corruption and missing records.

Only the [enumerated files](sources.json), [start page](index.html), [offline checker](verify.py) and generated checksums are included. The archive is stored without compression or host-dependent times. Inputs come from [a04d00d](https://github.com/nazeeh111/Second-Shadow/commit/a04d00d56c1a813a2a7bc4828c648ab52a1fe0b0). The [forecast](https://github.com/nazeeh111/Second-Shadow/commit/eafda3bf10d66ea8a1431b6cabec4f92be541cbc) predates this packaging. The analytic dependencies include other dates. Their observation times do not apply here. Consult the full repository for links inside technical Markdown and for the original evidence.
