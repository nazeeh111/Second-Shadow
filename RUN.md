# Independent replay

Use a fresh copy of this directory with Python 3.14 (tested on macOS). The core needs only the standard library. Open [observe.html](observe.html) locally, with the data folder next to it. Import map.kml in a GIS for terrain. In a terminal here, verify the freeze before and after reconstruction.

```sh
shasum -a 256 -c SHA256SUMS
python3 replay_event.py
python3 -m track.compare
python3 -m track.independent
python3 -m unittest track.test_source track.test_compare -v
python3 catalog/test_scope.py -v
python3 checker.py
python3 attrition.py
python3 -m comparison.matched
python3 -m comparison.check
python3 -m comparison.export --check
python3 planner.py
python3 equator.py
python3 packet.py
python3 audit_packet.py
python3 tests.py
python3 check_recovery.py
python3 dips/forty/audit.py
python3 dips/forty/test_audit.py -v
python3 dips/palomar/check.py
python3 dips/palomar/test_transfer.py -v
python3 dips/red/check.py
python3 dips/red/conditional.py
python3 dips/red/centers.py
python3 planner.py coverage.csv
shasum -a 256 -c SHA256SUMS
```

### One-command source audit

Run the following from a clean checkout using Python 3.14. The second command uses the interpreter created by the first. Existing local archives are always checked first. The audit stops on a digest mismatch. It uses private temporary storage for missing files, rebuilds the three PDS products there, verifies the Gaia DR4 extraction and rechecks the known event, station loss and empty observer return. No raw source file is written into the publication tree.

```sh
python3 -m venv .work/data-reader
.work/data-reader/bin/python -m pip install --only-binary=:all: duckdb==1.4.3
.work/data-reader/bin/python verify_sources.py --fetch
```

Omit `--fetch` when the files below are already present. If one archive is unreachable or the Gaia reader is unavailable, run `python3 verify_sources.py --dataset pds` or `.work/data-reader/bin/python verify_sources.py --dataset gaia` separately. Either accepts `--fetch`. An [earlier transfer](https://github.com/nazeeh111/Second-Shadow/actions/runs/49983843837) received HTTP 403. A [later transfer](https://github.com/nazeeh111/Second-Shadow/actions/runs/50066425261) returned the registered PDS digest and exposed a numerical difference in the fitted development parameters. See the [cross-platform replay](archive.md#cross-platform-replay). Gaia runs check both DuckDB 1.4.3 and 2.0.1. Each scalar query consumes its complete result before opening the next relation. The ordinary offline replay above needs no DuckDB or archive download. To inspect the underlying steps, follow the individual commands below in a disposable copy.

For the optional Kalliope reconstruction, download [the PDS bundle](https://sbnarchive.psi.edu/pds4/non_mission/smallbodiesoccultations_V4_0.zip) to `data/pds.zip` and run `python3 archive.py`. The script checks its SHA-256 before parsing. For optional raw Gaia extraction, follow [the Gaia instructions](gaia/README.md) to obtain the two tables and DuckDB 1.5.6. Run `python3 gaia/extract.py --check` with it installed. [Gaia](gaia/README.md), [PDS](archive.md) and [photometry](dips/README.md) give acquisition details. Platform math and random library differences can affect byte hashes. Investigate differences without overwriting the original. The manifest covers the frozen science inputs and outputs. Git history separately records the public release. The local freeze predates publication.

For independent source checks, use the [additional light-curve catalog replay](catalog/README.md), [40 Hz FITS replay](dips/forty/README.md), [ground cadence comparison](dips/palomar/README.md) and [100 Hz control peaks](dips/red/README.md). Their offline tests verify the committed statistics without requiring third-party raw files.

## Scope of the software

planner.py is specific to the frozen event and protocols. It computes the orbit witness, the minimum interval cover and matched comparisons. The finite comparison grid contains 28 distinct offsets with duplicate reserve locations. Only one per offset enters a nominal team. Six and nine are exact budgets with identical instruments and observing intervals. The grid was expanded after review to allow compact uniform arrays. Every feasible regular start and step and balanced equal-pitch half-stagger is searched. Unconstrained selectors enumerate useful subsets. Sites with zero mass can be omitted by monotonicity. Secondary tie breakers are mean and then two-hit mass for minimax, two-hit and then weaker-mode mass for detection first. The independent checker reads the frozen data and certificate, tests both strict witnesses, recomputes the integration by a different formula and verifies the lower bound and covering layout. An independent dynamic program integrates integer trapezoid masses on the finite grid. It retains the largest double-hit mass for each count, previous selection and two mode masses. A separate endpoint-pair search reconstructs all regular and staggered options. The verifier checks the optimum objective for each method, without assuming a unique layout. None of this certifies external feasibility.

geometry.py uses the WGS84 fundamental plane and a linear geocentric track. The supplied PA rotates the tangent axes. UTC approximates UT1 and the nominal projection neglects nutation, light-time corrections, acceleration and surveyed terrain. The chart is a coarse cross-check only. A milliarcsecond here spans about 1.60 km. A ±1 km absolute path would need roughly 0.63 mas combined precision, already comparable with the published star errors. The catalog RUWE of 2.58 warrants a blend check. It cannot diagnose a double by itself.

The common 241 s capture bracket covers nominal local times, ±1,091 km of along-track search (about 75 s at 14.5 km/s) and baseline. It cannot bound ephemeris tails. For the hypothetical narrow model the ±136 km along allowance is about 9.4 s. Over roughly 42 s from closest approach a 126 km, 14 h orbit can move 0.66 km. The ±1 km credited core would need to survive this, the station's changing projection, finite chord, star size and dilution. At 550 nm the Fresnel length is about 0.30 km. A 4.3 km central geometric chord lasts about 0.30 s. Exposure smearing, gaps and grazing can erase it. Field requirements are screening targets only. Validate actual response with timestamp-level injections spanning those effects and the full search window. Use independent calibration runs to bound false alarms and non-detections. For example, even 256/256 successes cannot support 99% simultaneous recovery over 40 cells. A one-sided 95% Bonferroni design needs at least 666 independent successes per cell with zero failures, before accounting for transfer.

## Primary timing

The [timing protocol](field/primary-plan.md) implements the [frozen primary residual](forecast.json) at the surveyed station. See the [private operator instructions](field/primary.md) before entering any contact or location. Only an audited pair of primary contacts can be timed. A late pair entirely after a cloud gap can qualify, even if the recording cannot support a secondary null. The primary check never gives negative evidence. Preserve every candidate for independent reduction.

```sh
python3 -B -m field.primary field/primary.csv
python3 -B -m unittest -v field.test_primary
```

The header-only form must report zero scored and no timing summary. Run the independent return analysis below even if no primary was timed.

## Separate December 23 field test

Use the [registered follow-up](cadence/field23/plan.md) and the [private contact instructions](cadence/field23/decision.md#use-the-timing-data-privately) with the December 23 forms only.

```sh
python3 -B -m cadence.field23.veto
python3 -IB cadence/field23/check.py
python3 -IB cadence/field23/verify.py
python3 -IB cadence/field23/history.py
python3 -B -m cadence.field23.contacts cadence/field23/contacts.csv
python3 -B -m unittest -v cadence.field23.test_clock
```

The blank file reports zero contacts. For a full source clone, add `--history` to the history check. For the three recorded GitHub runs, add `--live`. Neither option is needed for the independent phase proof.

## First check after the windows

Run `python3 -B -m field.after` to verify the [dated receipt](field/after.md) against both exact public templates. This verifies a historical check with zero supplied reports. For a later recording, work privately with copies as described below. Preserve the first receipt.

## Observer returns

For an optional frame-level audit, [seal a private time and shutter log](field/frames.md) before inspecting the target. Its checks can only remove unsupported nulls. Replay 202,461 synthetic frames with `python3 -m field.replay_frames`.

Copy coverage.csv to a new path in an ignored private/ directory. Preserve the exact column order. Extra or duplicated headers and surplus fields are invalid. The default output reports counts only. Use `python3 planner.py --private-detail private/returns.csv` to see projected coordinates, veto IDs and gap bounds locally. Never publish this output. Supply a single line per station. Retain the unmodified video, location, timing residuals, gap list, weather and blinded recovery report separately. Record timestamps relative to 2026-12-21 00:38:16.2 UTC. Use WGS84 decimal latitude and longitude and ellipsoidal height in metres. Run `python3 planner.py returns.csv`. No upload is performed.

* Use a listed ID. Mark lost, missing or cloud for unusable recordings. Mark candidate or ambiguous if anything remains unresolved. Use null only after independent inspection. Partial valid intervals are conservatively discarded by this version. Flag any unresolved dip before recording other losses.
* For a null, require continuous data spanning the full −136.2 to +104.8 s interval, maximum frame interval ≤0.025 s, absolute clock error ≤0.005 s and S/N ≥10. Supply yes only for audited continuous coverage, matched injection sensitivity, cleared blends and timing. An ambiguous candidate or unresolved blend vetoes inference. This code trusts attestations. It cannot audit video from a CSV.
* Replay projects actual sites, rejects deviations over 50 m from their assigned cross coordinate, erodes both edges by 50 m for residual local error and recomputes the union. Detailed gaps are in km. This margin itself needs survey validation. A backup counts only when it recorded. No gap bridging, imputed weather or product of independent station probabilities is allowed.
* The conditional bound concerns the hypothetical narrowed model only. The field decision remains ABSTAIN even if the conditional coverage is complete. Any updated ephemeris, measured orbit or different statistic requires a new protocol, validated uncertainty envelope and separate forecast. Preserve the original when reporting independent outcomes.

The start and end are conservative UTC limits on usable data relative to the frozen geocentric time. Include clock uncertainty when reporting both limits. The earlier whole-second cutoffs of −136 and +104 s would admit just 240 s. Both readers now take the exact 241 s bracket from [the original forecast](forecast.json). The position model retains its documented geometric limitations.

### Rehearse the return check offline

Start with the header-only fixture. This invocation reads the packet without
regenerating the simulations or changing a report.

```sh
python3 planner.py coverage.csv
```

Expect `usable_count: 0`, `gap_count: 2` and `field: ABSTAIN`.
For a separate private copy, inspect the count-only result first.
If a null did not qualify, run the second command **only on a private terminal**.

```sh
python3 planner.py private/returns.csv
python3 planner.py --private-detail private/returns.csv
```

Read `station_checks` by ID. A **credited** row contributes to the
hypothetical union. A **discarded** row gives a reason such as a timing
shortfall. A **veto** requires independent reduction. A discarded row never
cancels a veto elsewhere. Keep the file and the detailed output private.
The offset and projection arrays share the same order as the credited rows,
including two distinct station IDs for the same assigned offset.

The [CSV reader](https://docs.python.org/3.14/library/csv.html#csv.DictReader)
accepts a UTF-8 byte-order mark. Invalid rows exit with code 2 and identify
the affected field or line where available, without echoing cell contents.
Write numbers without underscores. Both readers reject a cell such as `1__0`
or `1_0` before decimal conversion. Check the original record before
correcting a flagged field. Ordinary signed decimals and scientific notation
are accepted.
The checker compares the [reported decimal values](https://docs.python.org/3.14/library/decimal.html)
directly with the original limits. In the synthetic fixture, exactly
0.025 s meets the frame criterion. A value of 0.025000000000000001 s
does not. The projection retains the existing floating-point geometry
and its documented limitations. Extra decimal places give no assurance of instrumental precision.
Neither reader licenses a field exclusion.

## Private rehearsal

Use the [full-window rehearsal](dips/disc/README.md#private-camera-rehearsal) before the event. Its sampling checker withholds clouds, gaps and timing uncertainty that permits overlap, slow cadence or insufficient duty. Keep the default zero shared offset unless an independent calibration bounds both the constant and variable components. Its optional blind injection run uses the recorded exposure times. Keep its input, output and original video private. A rehearsal supplies no automatic negative evidence.

## Stellar field and print packet

Run `python3 -m field.handout` to verify the source and [printable checklist](docs/field-sheet.pdf). Use `python3 -m field.check` to verify the stellar identity relationships and nominal dilution from the aggregate records. See [the catalog replay](field/README.md) for twelve public source objects, a local-only finder and limits of the astrometry. Run `python3 dips/red/blends.py` to check every archived center and conditional recovery bound. The `--fetch` option on this last command downloads the CTIO source and repeats both detectors. Keep a completed log and chart private.

## Phase bound portability

The first Linux replay agreed on the decision but differed at the last bit of two reported fractions. For the archived decimal inputs the planner now sums the first 14 nonnegative terms of the inverse sine series in rational arithmetic. For `x ≤ 1/4` the omitted tail is at most `x^29/(1−x²)`, since each coefficient is at most one. The calculation uses 3.141592653589793239 as an upper bound on π and rounds each nonnegative phase fraction down to 14 decimal places. The checker independently bounds the sine of each positive endpoint from above through degree 13. The original forecast, independent 10% witness and site decisions are unchanged.

## Moving projection under hypothetical improved astrometry

Run the [moving crossing comparison](transit/README.md) separately. It tests the station error allowances at the actual alignment and checks all single losses under fixed masks. It never reads real observer returns or changes the packet.

~~~sh
python3 -m transit.layout
python3 -m transit.check
python3 -m unittest transit.test_transit transit.test_risk -v
python3 -m transit.risk
node transit/test-risk.cjs
~~~

## Audit the candidate times

The [detector note](dips/brief/) compares the strongest candidate with a second peak and checks a return to baseline between two simulated bodies. Inspect the results offline by opening `docs/recovery.html`. Run the following checks on the published relative timings. They need no private recordings.

~~~sh
python3 -m dips.nights.recount
python3 -m dips.nights.pairs
python3 -m dips.nights.weights
python3 -m dips.gaps.audit
python3 -m dips.brief.export
python3 -m dips.brief.publish
~~~

The [ground comparison](dips/nights/) and [two-body test](dips/gaps/) document separate raw-data replays. To compile the detector paper from its own source package, run `python3 -m dips.brief.publish --engine pdflatex --pdf` with TeX Live and Poppler.

## Rebuild the note

Run `python3 paper/build.py` from this directory with Tectonic or pdfLaTeX available. The script builds a stable gzip tar archive containing just `main.tex`, checks the archived source and compiles that extracted copy. Use `--engine tectonic --offline` if the required TeX files are cached. The manuscript deliberately leaves author attribution blank for the submitting researchers.

## Interactive comparison

Open `docs/chords.html` directly in a browser with both JavaScript files in the same folder. It works offline without requesting locations or credentials. The always-available [numeric tables](comparison/README.md) need no scripts. With Node 20+ use `node comparison/view-test.cjs` to exercise the counts for all 3,456 station subsets across twelve control settings. A worst-case value of 100% indicates that certification fails.

## Quality mask and attrition

Before inspecting the target signal, record which data are usable and why. Treat the legacy planner's 4% conditional output as a scenario with externally established bounds for the specific surviving stations. A post-hoc selection can invalidate it. The follow-up [loss analysis](comparison/README.md#can-the-missing-instrument-depend-on-the-outcome) quantifies the issue under the hypothetical model.

```sh
python3 -m comparison.selective
python3 -m comparison.selective --coverage coverage.csv
python3 -m unittest comparison.test_selection -v
```

Use a private file in place of the blank coverage form. The second command prints aggregate counts, review status and a vacuous 100% bound by default, even for a complete geometric cover. The optional `--mask-audited` attests external verification of the tail, regional and camera bounds conditional on the fixed usable mask. Never infer this from a quiet light curve. Any candidate, unresolved blend or other ambiguity requires independent review. No output changes the field decision.

## Independent paper check

`python3 paper/check.py` checks the single-file LaTeX archive and every citation key. With pdfLaTeX and Poppler, use `python3 paper/check.py --texlive` to compile the extracted file in an isolated folder and inspect its fonts and pagination. It leaves the published rendering intact. The 40 Hz spacecraft test in the revised paper used the [published protocol](dips/forty/plan.md) and [Linux replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/48971486941).


## Two predicted nights

The [joint geometry](epochs/) has its own source pins and never edits the frozen prediction. Both commands below replay bounds using only the standard library. The last command checks malformed claims, adverse phase propagation and alternate poles.

```sh
python3 -m epochs.geometry --check
python3 -m epochs.check
python3 -m unittest epochs.test_joint -v
```

The independent reading packet `20c3c865d6e9b83486465bca170494f6d17f1ecfc97b2735b92c7989b4727081` flagged ambiguity about depth ordering and sensitivity beyond the timing assumption. The revision `f91048ed46b75ea5eeb89c5efd96e8b2c9286bd6ca22fecebd3981067358cad9` clarifies projected overlap and tests a 530 s perturbation. The local packet identifiers describe review history. The public replays take only files in this checkout. Empirical propagation errors are unknown.

### Rebuild the three regional sheets offline

A populated Tectonic cache may still cause a network check of the default bundle. For a disconnected build use a local Tectonic bundle archive or directory, including its `SHA256SUM`. Set `SECOND_SHADOW_TEX_BUNDLE` to the actual bundle path before invoking the commands. Do not point it at the surrounding cache. A nonexistent override stops the build. The checkers write generated files into fresh scratch directories and compare to the released products. The separate pdfLaTeX check requires no Tectonic bundle.

```sh
python3 -B -m unittest -v field.test_typeset
python3 -B -m regional.guide --engine tectonic --offline
python3 -B -m cadence.north_page --engine tectonic
python3 -B -m cadence.east.booklet --engine tectonic
python3 -B -m cadence.east.note.build --from-package --offline --render --exact
```

For TeX builds with an existing local Tectonic resource bundle, set `SECOND_SHADOW_TEX_BUNDLE` to its absolute path and run `python3 paper/build.py --engine tectonic --offline`.

## Test an earlier separation measurement for December 30

Use the [geometry study](cadence/east/resolution/) to test a proposed hard lower bound on the separation in the event plane. For example, the second command asks what a bound of 70 km would imply for a 1.6 km clearance. Times from this calculation apply to a hypothetical earlier image, never to an occultation recording. No case supplies a measured orbit or exclusion credit.

```sh
python3 -B -m cadence.east.resolution.solve
python3 -B -m cadence.east.resolution.solve --lower-km 70 --gap-m 1600
python3 -IB cadence/east/resolution/check.py
python3 -B -m cadence.east.resolution.threshold
python3 -B -m cadence.east.resolution.certify
python3 -B -m unittest discover -v -s cadence/east/resolution -t .
python3 -B -m cadence.east.resolution.article --check
```

To inspect a fresh build from the [archived source](cadence/east/resolution/separation-source.tar.gz), run `python3 -B -m cadence.east.resolution.article --from-package --engine pdflatex --render` with TeX Live and Poppler. To reproduce the published PDF bytes with Tectonic and the cached TeX inputs, use `python3 -B -m cadence.east.resolution.article --from-package --offline --render --exact`.

## Reproduce the conditional two-image study

[Two resolved images](cadence/east/two_images/) concerns signed components in a fixed event plane. Both inputs and stations in the example are synthetic. The first two readers work separately from the search. The last command removes one simulated station and lists any distinct replacement offsets.

```sh
python3 -IB cadence/east/two_images/check.py
python3 -IB cadence/east/two_images/audit.py
python3 -B -m cadence.east.two_images.search
python3 -B -m cadence.east.two_images.signed
python3 -B -m cadence.east.two_images.array
python3 -B -m unittest -v cadence.east.two_images.test_design cadence.east.two_images.test_article
python3 -B -m cadence.east.two_images.article --check
python3 -B -m cadence.east.two_images.array --drop 68
```

Expect a minimum of six abstract positions, loss of complete coverage after removing +68 km, and +67 km as a distinct substitute. Retain **ABSTAIN** for every field record. The [input-only calculation](cadence/east/two_images/#reproduce-without-sending-data) accepts no site identifiers.

To compile the [anonymous seven-page note](cadence/east/two_images/positions.pdf) from the [archived source](cadence/east/two_images/positions-source.tar.gz), run `python3 -B -m cadence.east.two_images.article --from-package --engine pdflatex --render` with TeX Live and Poppler. With the same Tectonic inputs as the issued PDF, use `--from-package --offline --render --exact` to compare bytes. The source contains all equations, picture coordinates and references.

## Additional December events

[Compare the four predictions](cadence/README.md). This addition has no station list and never changes the field decision. Run `python3 -m cadence.compare --check` and `python3 -m cadence.check` for the continuous period analysis. Use `python3 -m unittest cadence.test_schedule -v` to check boundary and corrupted-evidence cases.

Open [the interactive calendar](docs/calendar.html) directly in a browser. The assets work offline. Run `python3 -m cadence.export --check` and `node cadence/view-test.cjs` to check the browser data against the proof and exercise all 2,896 combinations of integer shifts and schedule settings.

## Supplemental simulations with uncertain phase

Run these from the repository root. The pole and density restrictions are separate conditional studies. Their camera IDs must never appear in an actual return.

~~~sh
python3 -m cone.solve
python3 -m cone.check
python3 -m cone.gaps
python3 -m cone.mixed
python3 -m cone.masks
python3 -m cone.masks --missing CA057 CB058
python3 -m cone.density.place
python3 -m cone.density.check
python3 -m cone.density.numerical
python3 -m unittest cone.test_cone cone.test_mixed cone.density.test_density -v
node cone/test-rows.cjs
~~~

The first pair checks 114 and 228 under the plane restriction. The missing-camera example returns only the trivial bound. The density test adds a physical prior and checks 111 and 222 separately. All three studies must report ABSTAIN for field use.

### Interchangeable backups

The [stronger requirement](cone/slots/) tests every possible choice of one surviving camera per position on **new** coordinates. Use the exact two-meridian assumptions in its plan. It gives no field authority.

~~~sh
python3 -m cone.slots.propose
python3 -m cone.slots.check
python3 -m cone.slots.crosscheck
python3 -m cone.slots.uniform
python3 -m cone.slots.returns
python3 -m unittest cone.slots.test_slots -v
python3 -m cone.slots.returns --family full --missing KA057 KB058
python3 -m cone.slots.returns --family full --missing KA057 KB057
~~~

Check the 116-pair and 112-pair bounds. Both count gaps must be zero. The unshifted uniform inequality misses one step. The independent row-origin adjustment succeeds. Only the second deletion above loses the guarantee. Both field results must remain ABSTAIN.
