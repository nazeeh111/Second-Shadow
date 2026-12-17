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

The [archive retry](https://github.com/nazeeh111/Second-Shadow/actions/runs/50009625751) still returned HTTP 521. The [OPUS interface](https://rms-opus.readthedocs.io/en/latest/api_guide_calls.html) reported a separate distribution of the same holdings. An [initial XML check](https://github.com/nazeeh111/Second-Shadow/actions/runs/50026561325) rejected duplicate file stems shared by the browse and data collections. The [corrected check](https://github.com/nazeeh111/Second-Shadow/actions/runs/50027753921) identifies a product by its full data/global path and retains the duplicate check within that collection. All ten manifests and all eleven detached XML labels now match the [registry identifiers](registry.json), product checksums, lengths and file versions. The [frozen labels](labels.json) specify 12,858,324 records. No signal has been read in this step. Zero field exclusions were issued. No field false-exclusion rate is identifiable.

## Which recordings qualify for a detector test?

The [timing job](https://github.com/nazeeh111/Second-Shadow/actions/runs/50030985825) used [these frozen product identities](https://github.com/nazeeh111/Second-Shadow/commit/f32871433ac9614282c9a82bdfa454a21bde4bb2). Of 434 disjoint complete blocks, 87 pass all registered tests, representing 3,080,875 rows in six recordings at six events. All 87 meet the fast sampling rule. We retain every incomplete tail in the accounting. At U25 only the Palomar table contributes. A timing pass says nothing about contrast, duty cycle, time accuracy or the origin of a signal.

| Telescope | Event | Complete | Eligible | Step range in eligible blocks (ms) |
|---|---|---:|---:|---:|
| CTIO | U11 | 29 | 0 | — |
| CTIO | U12 | 54 | 1 | 20 |
| CTIO | U23 | 69 | 25 | 5 |
| CTIO | U25 ingress | 3 | 0 | — |
| CTIO | U25 egress | 3 | 0 | — |
| CTIO | U36 | 113 | 0 | — |
| CTIO | U9539 | 30 | 5 | 10 |
| Palomar | U16 | 79 | 48 | 10–10.1 |
| Palomar | U25 | 29 | 7 | 3–3.1 |
| Palomar | U103 | 16 | 1 | 10–10.1 |
| Palomar | U138 | 9 | 0 | — |

The [mask](masks.json) lists every eligible block, SHA-256 of every table and counts for each reason to reject a block. Failure counts overlap. For example all 113 full blocks of U36 fail the ring radius criterion, including 43 also failing the flag test. The columns for brightness are excluded from both the first pass and an [independent reader](maskcheck.py) that identifies the five fields by name and finds the lower median using an interval histogram.

## Independent replay

Use Python 3.14 in a clean checkout. Run the metadata controls offline, then repeat the source requests when the two services are available.

~~~sh
python3 -m unittest dips.nights.test_labels dips.nights.test_registry dips.nights.test_match dips.nights.test_screen -v
python3 -m dips.nights.match
python3 -m dips.nights.maskcheck
python3 -m dips.nights.registry --fetch
python3 -m dips.nights.labels --fetch --opus
python3 -m dips.nights.match --rms
~~~

The last two commands require the [archive manifests](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/checksums_uranus_occs_earthbased/) and original table labels. All raw files remain in the ignored `.work/nights/` directory. No URL in a registry response is executed or automatically fetched. Only original product paths formed from the fixed site list are used.

Use `python3 -m dips.nights.screen --fetch --opus` only with the verified labels. This reads about 2.73 GB of tables. The default without `--opus` requests the main archive. Both readers verify the same bytes. Confirm the exact source digest at each stage and publish only the metadata and masks. A table must agree with the independently recorded registry digests and dimensions. Do not skip an inconvenient observation or change this study to run on a subset. The scanner needs only the time, flags, sample counts and radii. The tests include a deliberately undecodable brightness field. Run `python3 -m dips.nights.maskcheck --raw` with the original cached tables to reconstruct the entire timing screen independently.
