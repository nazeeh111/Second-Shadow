# Which public windows can test the detector?

**Seventy-two fast blocks in 15 files meet the sampling and geometry screen.** Of the 23 U identifiers in the fixed selection, eight previously unused and three previously inventoried identifiers supply fast blocks. The fast blocks comprise 4,808,023 time tags. This is a selection result obtained before parsing the brightness column. It gives no credit for a clean negative on Aeolia.

[Selection before data](https://github.com/nazeeh111/Second-Shadow/commit/7f5769ea4ba39f358536b6bb72750db7630d4532) · [List of 52 entries and split](frame.json) · [Registry](registry.json) · [XML inventory](labels.json) · [Census](cohort.json)

## Acquisition trail

The [NASA PDS archive index](https://pds-rings.seti.org/pds4/bundles/uranus_occs_earthbased/) identified the Earth-based Uranus series. The [NASA PDS API](https://nasa-pds.github.io/pds-api/guides/search/endpoints.html) supplied logical and version identifiers, byte lengths and published checksums. The registered 32 observations have 46 global time series with 49,953,973 rows and 10,590,254,420 bytes. The observations include both sides of some occultations in separate files. Forty-three files are at 2,200 nm and three at 2,220 nm. The optical deficit template will be a transfer assumption.

The [initial request](https://github.com/nazeeh111/Second-Shadow/actions/runs/50551184561) stopped on a registry locator for [U144 at Calar Alto](https://doi.org/10.17189/1518630). The [diagnostic](https://github.com/nazeeh111/Second-Shadow/actions/runs/50551613368) showed a missing slash between the directory ending in 123cm and the word data. The registry preserves that discrepancy on both files and both labels. No registry locator serves as a download address. The reader builds each global address from the independently published manifest after checking the entire list of stems, types and checksums.

The [first full inventory](https://github.com/nazeeh111/Second-Shadow/actions/runs/50551847873) produced a SHA-256 digest. Its annotation was truncated at 4,096 characters. A [repeat](https://github.com/nazeeh111/Second-Shadow/actions/runs/50552378865) with smaller messages had to agree with that digest. The [separate label check](https://github.com/nazeeh111/Second-Shadow/actions/runs/50553002384) confirmed the manifest and detached XML for every table, including the two disputed paths, via [OPUS](https://rms-opus.readthedocs.io/en/latest/api_guide_calls.html). Each descriptor matches the logical product, version, length, checksum, table shape and six named fields. The later timing readers checked the tabular bytes. No source table, original XML, personal station information or photometry is bundled.

## Before signal access

The [timing revision](https://github.com/nazeeh111/Second-Shadow/commit/4aeb57ca0869f8178088a38e7fb2ce7f79e66911) balanced four download groups by table length. Each table is read twice. One reader sorts differences and uses decimal fields from numbered XML columns. The other locates fields by name, counts intervals and uses their histogram for the lower median. They must agree on every digest, eligible index, extremal gap, span, tail and rejection tally. The separate fault counts overlap. Only elapsed time, sky-plane distance, ring-plane radius, samples per bin and note flags enter selection.

| File stratum | Files | Whole blocks | Fast | Slow | Rejected | Rows in incomplete tails |
|---|---:|---:|---:|---:|---:|---:|
| New U identifiers | 22 | 475 | 29 | 23 | 423 | 731,228 |
| Other instruments on earlier events | 24 | 436 | 43 | 8 | 385 | 487,415 |
| Total | 46 | 911 | 72 | 31 | 808 | 1,218,643 |

For example, both Calar Alto files have a 109.2 ms nominal interval and no fast block. The same event at SAAO produced five fast blocks. Do not infer a synchronized pair or an absent satellite from this contrast. No exposure duration or absolute clock accuracy has been verified.

| Group | Files | Fast | Slow | Replay | Records |
|---|---:|---:|---:|---|---|
| A | 12 | 15 | 8 | [50553832960](https://github.com/nazeeh111/Second-Shadow/actions/runs/50553832960) | [A](times-a.json) |
| B | 11 | 23 | 4 | [50554012149](https://github.com/nazeeh111/Second-Shadow/actions/runs/50554012149) | [B](times-b.json) |
| C | 12 | 12 | 19 | [50555036947](https://github.com/nazeeh111/Second-Shadow/actions/runs/50555036947) | [C](times-c.json) |
| D | 11 | 22 | 0 | [50555042757](https://github.com/nazeeh111/Second-Shadow/actions/runs/50555042757) | [D](times-d.json) |

## Recheck

Start with Python 3.14 in a clean project. The first two commands use the committed summaries and fixtures. The remaining steps read the original public products, about 10.6 GB in total, plus metadata. The code prefers existing verified input files. Keep all downloads and working copies out of Git.

~~~sh
python3 -B -m dips.sweep.cohort
python3 -B -m unittest -v dips.sweep.test_source dips.sweep.test_labels dips.sweep.test_timegate
python3 -Bu -m dips.sweep.source --fetch
python3 -Bu -m dips.sweep.labels --fetch
for group in a b c d; do
  python3 -Bu -m dips.sweep.timegate "$group" --fetch
done
~~~

A complete block spans at least 241 s. A fast block has no adjacent step above 25 ms. A slow block passes the other criteria with at least one step above 25 ms but none above 100 ms. The distribution of time steps is not a shutter model. The windows carry no physical timing, sensitivity or exclusion guarantee.
