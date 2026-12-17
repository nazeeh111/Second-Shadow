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

## Did another peak help?

**A second peak corrected 432 of 980 mistimed alarms. All 432 rescues came from U23.** Both procedures always returned at least one candidate on the 49,152 injected traces. None of these trials observed a moon. The placements are repeated tests on 87 fixed archival blocks, obtained at just six events.

[Selection before timing](https://github.com/nazeeh111/Second-Shadow/commit/a8ee36c490abac846607b36c32b32909ceb99460) · [Timing masks](https://github.com/nazeeh111/Second-Shadow/commit/287f893a32b416b4c03effb095c5f8dcd5417cce) · [Protocol and code before flux](https://github.com/nazeeh111/Second-Shadow/commit/abca19afd78f58511404dcba1b143ada0caec66a) · [First commitment](https://github.com/nazeeh111/Second-Shadow/actions/runs/50044957839) · [Clean replay before disclosure](https://github.com/nazeeh111/Second-Shadow/actions/runs/50047107464)

For each eligible recording we placed a 4.30 km disk, 1 km off center, at 4,096 randomized times. We used each draw twice, once with all the light subject to the occultation and once with half. The [fixed optical approximation](injections.md) uses the sample times as midpoints and one nominal interval as the shutter width. Full and half entries below share placements. Each is out of 4,096.

| Event | Control blocks with 1st / 2nd peak | First matches, full / half | Second only, full / half | Neither, full / half | Credited lower limit, full / half |
|---|---:|---:|---:|---:|---:|
| U12 | 0 / 0 | 4,096 / 4,096 | 0 / 0 | 0 / 0 | 99.8270% / 99.8270% |
| U16 | 2 / 2 | 4,009 / 4,009 | 0 / 0 | 87 / 87 | 97.0707% / 97.0707% |
| U23 | 9 / 6 | 3,838 / 3,548 | 254 / 178 | 4 / 370 | 99.6333% / 89.4764% |
| U25 | 0 / 0 | 4,096 / 4,096 | 0 / 0 | 0 / 0 | 99.8270% / 99.8270% |
| U103 | 0 / 0 | 4,096 / 4,096 | 0 / 0 | 0 / 0 | 99.8270% / 99.8270% |
| U9539 | 3 / 2 | 4,096 / 4,096 | 0 / 0 | 0 / 0 | 99.7208% / 99.7208% |

The first three outcome columns use the raw 100 ms match test. In U9539 the corresponding unmodified block already had a peak at two of the 4,096 random times. We withheld credit for those two draws at **both** light fractions. All other matches received credit. The last column is the simultaneous 95% one-sided lower bound on credit for either peak. The [60 registered limits](results.json) include first-only performance, rescue probability, wrong-time alarms and silence. No cell was withheld for normalization. Every limit concerns the registered placements on the retained blocks. Different events have different observing conditions and block counts.

**What would a rejection rule have done?** Rejecting whenever the detector was silent would have made zero false exclusions on the injected traces. The simultaneous upper limit is 0.1730% per cell for this conditional probability. Rejecting on every strongest-only localization miss would have made 980 false exclusions, or 548 if either peak were allowed. Each of those 548 traces had an alarm elsewhere. One cannot localize a miss to a known injection time in an unknown field observation. Inspecting both peaks on unmodified blocks raised the candidate count from 14 to 24 with the same 14 affected blocks. Their physical origin is unknown. No field rejection was issued or calibrated.

A [descriptive breakdown](blocks.json) after the registered comparison shows why averages can mislead. All 87 misses per light fraction at U16 fall in block 58. At U23 the full-light rescues are confined to blocks 9 and 10. With half light, block 9 alone missed all 181 injected times. Every raw miss in either procedure occurred in a block that already triggered without injection. We did not discard those blocks. In the saved sparse counts an absent outcome key means zero among that block's scheduled trials. A table absent from this breakdown has no eligible data.

[How much do the weights matter?](weights.md) In a separate analysis of U16, shifting 4% of the block probabilities can push the worst chance of a failed localization above 5% for every cost vector in a simultaneous confidence region. This remains true with two candidates. The bound applies to placements on these particular blocks.

## Source identifiers

All ten V1.0 observations are from R. G. French, C. A. McGhee-French and M. K. Gordon (2020), NASA Planetary Data System. CTIO records are [U11](https://doi.org/10.17189/1518768), [U12](https://doi.org/10.17189/1518633), [U23](https://doi.org/10.17189/1518610), [U25](https://doi.org/10.17189/1518640), [U36](https://doi.org/10.17189/1519116) and [U9539](https://doi.org/10.17189/1518642). Palomar records are [U16](https://doi.org/10.17189/1518643), [U25](https://doi.org/10.17189/1518635), [U103](https://doi.org/10.17189/1518627) and [U138](https://doi.org/10.17189/1518634). The original files are available through [OPUS](https://opus.pds-rings.seti.org/opus/). We publish checksums, masks and derived positions relative to the start of each selected block.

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

Use `python3 -m dips.nights.screen --fetch --opus` only with the verified labels. This reads about 2.73 GB of tables. The default without `--opus` requests the main archive. Both readers verify the same bytes. Confirm the exact source digest at each stage and keep the timing stage limited to metadata and masks. A table must agree with the independently recorded registry digests and dimensions. Do not skip an inconvenient observation or change this study to run on a subset. The scanner needs only the time, flags, sample counts and radii. The tests include a deliberately undecodable brightness field. Run `python3 -m dips.nights.maskcheck --raw` with the original cached tables to reconstruct the entire timing screen independently.

## Reproduce the signal result

The first two commands are offline checks of all disclosures. The second regenerates the draws, dispatch order and all 60 limits with a separate interval arithmetic implementation. It also requires the original seal. The other commands need the cached XML and tables from the timing step, a C compiler and an isolated checkout.

~~~sh
python3 -m dips.nights.recount
python3 -m dips.nights.pairs
python3 -m dips.nights.ranges
python3 -m dips.nights.maskcheck --raw
python3 -u -m dips.nights.blind --check
python3 -m dips.nights.recount --work
cmp .work/nights/results.json dips/nights/results.json
~~~

The [first job](https://github.com/nazeeh111/Second-Shadow/actions/runs/50044957839) committed only the digest `55810c77cbbee32f673488c96bcf1d26450a62d822d96e09d45aa658f26fabb7` for its result. The second fresh runner at the same revision reproduced the commitment before releasing [relative centers](centers.b64), [metadata](replay.json) and counts. The SHA-256 of the 393,912 decoded bytes is `c71e495215c26ec06048314ed48d0a1df8360cf00c54b3526382a03830575f0f`. The original Python reader agreed with the isolated executable in 855 registered comparisons. A clean replay uses the public `signal` stage in [nights.yml](../../.github/workflows/nights.yml).

**Limits.** An algorithmic comparison using injected signals in archival infrared recordings cannot substitute for site-specific measurements of optical sensitivity, latency, usable windows, losses and source identity. Multiple synthetic placements on a single night are not independent physical replications. The false-exclusion probability in the field is unidentified. Aeolia remains **ABSTAIN**.
