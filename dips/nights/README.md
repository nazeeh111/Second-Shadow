# Ground transfer inventory

The [selection plan](plan.md) fixed the ten observations before reading their brightness. These are other dates for the 400 cm telescope at Cerro Tololo and the 508 cm telescope at Palomar. U25 occurs at both facilities. At Cerro Tololo the ingress and egress are separate files. Nothing here changes the field forecast.

## What the registry establishes

The NASA [PDS Search API](https://nasa-pds.github.io/pds-api/guides/search/endpoints.html) reports **11 global count tables** from nine occultations. The [verified inventory](registry.json) includes all product identifiers, versions, sizes and published digests. The eleven tables total 2,725,967,592 bytes. Their 2,200 nm bands differ from the optical template. They will test performance on recorded noise under the stated transfer assumptions.

| Event | CTIO tables | Palomar tables |
|---|---:|---:|
| U11 | 1 | 0 |
| U12 | 1 | 0 |
| U16 | 0 | 1 |
| U23 | 1 | 0 |
| U25 | 2 | 1 |
| U36 | 1 | 0 |
| U103 | 0 | 1 |
| U138 | 0 | 1 |
| U9539 | 1 | 0 |

The [initial job](https://github.com/nazeeh111/Second-Shadow/actions/runs/50004645126) and [second job](https://github.com/nazeeh111/Second-Shadow/actions/runs/50005085029) encountered HTTP 521 from the Ring-Moon Systems Node. An [independent source check](https://github.com/nazeeh111/Second-Shadow/actions/runs/50006422878) found the same status at the archive index, manifest and global directory. The central registry had the bundle and data collection. The first [registry reader](https://github.com/nazeeh111/Second-Shadow/actions/runs/50008145882) rejected NASA's HTTPS redirect. The [corrected reader](https://github.com/nazeeh111/Second-Shadow/actions/runs/50008981820) followed the official API to pds.mcp.nasa.gov and enumerated the individual members of each data collection. It did not retrieve brightness or assign any observing time.

The [archive retry](https://github.com/nazeeh111/Second-Shadow/actions/runs/50009625751) still returned HTTP 521. The numbers of usable windows, alarms and injections remain **unknown** until both the labels and the time series pass verification. Zero field exclusions were issued. No field false-exclusion rate is identifiable.

## Independent replay

Use Python 3.14 in a clean checkout. Run the metadata controls offline, then repeat the source requests when the two services are available.

~~~sh
python3 -m unittest dips.nights.test_labels dips.nights.test_registry dips.nights.test_match dips.nights.test_screen -v
python3 -m dips.nights.match
python3 -m dips.nights.registry --fetch
python3 -m dips.nights.labels --fetch
python3 -m dips.nights.match --rms
~~~

The last two commands require the [archive manifests](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/checksums_uranus_occs_earthbased/) and original table labels. All raw files remain in the ignored `.work/nights/` directory. No URL in a registry response is executed or automatically fetched. Only original product paths formed from the fixed site list are used.

After successful acquisition, preserve the verified label inventory as `dips/nights/labels.json` before running `python3 -m dips.nights.screen --fetch`. Confirm the exact source digest at each stage and publish only the metadata and masks. A table must agree with the independently recorded registry digests and dimensions. Do not skip an inconvenient observation or change this study to run on a subset. The scanner needs only the time, flags, sample counts and radii. The tests include a deliberately undecodable brightness field.
