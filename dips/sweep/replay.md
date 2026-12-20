# Reproduce the all-arrival test

Use Python 3.14 with its standard library, a little-endian host and a C++17 compiler with 128-bit integer support. Start at the repository root. A full Git history and the GitHub CLI are needed only for the optional live provenance comparison.

## Check the published record offline

~~~sh
python3 -B -m dips.sweep.cohort
python3 -B -m dips.sweep.attest
python3 -B -m dips.sweep.score
python3 -B -m dips.sweep.audit
python3 -B -m dips.sweep.overlap
python3 -B -m dips.sweep.response
python3 -B -m dips.sweep.sharp
python3 -B -m dips.sweep.direct
python3 -B -m unittest discover -s dips/sweep -t . -v
~~~

The first three steps check membership, job records and the original computation from the returned classes. The data-only reader in [audit.py](audit.py) imports no project modules. It reconstructs all random placements by rejection sampling, checks closed interval membership and all three outcomes, and evaluates the binomial tails by a second polynomial method. It verifies file, observation and U-number summaries and the post hoc U102 omissions. Its two silent half-light cases are listed in [audit.json](audit.json).

## Typeset the note

The standalone submission archive contains only `main.tex`, including equations, tables and references. The linked inventory and programs are reproducibility aids. None is required by TeX. Supply author names and affiliations before deposit. No submission has been made.

~~~sh
python3 -B -m dips.sweep.article --pdf
python3 -B -m dips.sweep.article --engine pdflatex --pdf --render
~~~

The first command checks the archived source, recomputes the table entries and checks the retained PDF with Poppler. The second compiles the bundled source in a fresh directory, verifies its pages and embedded fonts and renders every page there. With the pinned Tectonic resources, `--engine tectonic --offline --pdf --render` also compares the rebuilt PDF bytes. The five Tectonic pages were visually checked at the recorded file digest in the repository's checksum list.

## Which revision ran?

The [original plan](https://github.com/nazeeh111/Second-Shadow/commit/7f5769ea4ba39f358536b6bb72750db7630d4532) preceded the [timing-only census](inputs.md). The [analysis revision](https://github.com/nazeeh111/Second-Shadow/commit/d7cfe347dfce33b5b4ca6f990cf0b55c112487e3) binds all optical and computation files in [binding.json](binding.json) and has the timing census as its immediate parent. It contains no interval or trial results. The following four initial runs and four separate confirmation runs used that revision. The final initial job finished at 00:50:19 UTC on December 20, 2026. The earliest confirmation began at 00:52:11 UTC.

| Group | Initial digest only | Independent rerun | Recovered file |
|---|---|---|---|
| A | [50559920727](https://github.com/nazeeh111/Second-Shadow/actions/runs/50559920727) | [50561725281](https://github.com/nazeeh111/Second-Shadow/actions/runs/50561725281) | [A](answer-a.json) |
| B | [50559948909](https://github.com/nazeeh111/Second-Shadow/actions/runs/50559948909) | [50561709135](https://github.com/nazeeh111/Second-Shadow/actions/runs/50561709135) | [B](answer-b.json) |
| C | [50560201016](https://github.com/nazeeh111/Second-Shadow/actions/runs/50560201016) | [50561714692](https://github.com/nazeeh111/Second-Shadow/actions/runs/50561714692) | [C](answer-c.json) |
| D | [50560208149](https://github.com/nazeeh111/Second-Shadow/actions/runs/50560208149) | [50561718958](https://github.com/nazeeh111/Second-Shadow/actions/runs/50561718958) | [D](answer-d.json) |

The public annotations retained the declared byte counts, SHA-256 digests and only an initial fragment of each compressed answer. We rejected partial output. A [third extraction](https://github.com/nazeeh111/Second-Shadow/actions/runs/50563798738) checked out the exact analysis revision, repeated the experiment and required each original commitment. The first [archive transfer](https://github.com/nazeeh111/Second-Shadow/actions/runs/50565895620) failed before the ref was created. A [verified export](https://github.com/nazeeh111/Second-Shadow/actions/runs/50566072889) preserved [only four new compressed derivatives](https://github.com/nazeeh111/Second-Shadow/commit/9db7ba5b407245bc1ee382828bebf02370c02c7f). Main returned to [read-only checks](https://github.com/nazeeh111/Second-Shadow/commit/8636a8cf1fcddd4a9197c7c575ed75c8c2c5cbbc).

The [attestation reader](attest.py) compares the dates, job title, study revision, input commitment, file length, file hash, compressed stream and every visible fragment. The local [receipts](receipts.json) are a durable record of those checks. They cannot attest that the external service itself is trustworthy. The following optional command reads the repository's Git objects and the public GitHub API. If external records expire, report the live check unavailable.

~~~sh
python3 -B -m dips.sweep.attest --history --fetch
~~~

## Read a challenge record

The uncompressed JSON has a control object for each fast block. All intervals are closed and in elapsed microseconds. The first list in **sets_us** is the match neighborhood of the unmodified local alarms. The second list contains three pairs of guaranteed and possible unions, in full, half and quarter order. Individual peak centers are stored in twice-microsecond units, with −1 for absence. Each original signal alarm list has a separate digest.

Base64 decoding **trial_bytes** gives one byte for each draw and fraction in that file in the declared order. From least to most significant, four base-three digits represent the local rule, one peak, two peaks and coverage status. The first three use 0 silent, 1 misplaced only and 2 matched. The final digit uses 0 impossible, 1 undecided and 2 guaranteed. The remaining bit indicates a coincident local control alarm. File-specific seeds and the label-free detector protocol are specified in [challenge.md](challenge.md).

## Start from the public time series

Use the [source commands](inputs.md) first to recheck all 46 products. Then run the following with network access. Each signal command checks the frozen inputs against recorded lengths and digests. The estimated transfer includes multiple readings of large public files. Downloaded photometry and detached XML do not belong in Git.

~~~sh
for g in a b c d; do
  python3 -Bu -m dips.sweep.experiment "$g" check --fetch
done
python3 -Bu -m dips.sweep.overlap --fetch
python3 -Bu -m dips.sweep.response --fetch
python3 -Bu -m dips.sweep.sharp --fetch
python3 -Bu -m dips.sweep.direct --fetch
~~~

The [column audit](https://github.com/nazeeh111/Second-Shadow/actions/runs/50567230026) compares all fast files. The [electronics calculation](https://github.com/nazeeh111/Second-Shadow/actions/runs/50569572635) uses the separately [recorded scope](response.md). The [individual exposure calculation](https://github.com/nazeeh111/Second-Shadow/actions/runs/50571249228) refines these sets on a 250 µs grid. A [new raw replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/50573034421) agreed on the complete summary, including interval digests, then [a direct C++ enumeration](enumerate.cpp) checked every knot and open-cell interior for both half-light delay settings. It repeated the calculation with ten substeps inside each original optical cell. The [direct reader](direct.py) derives shutter envelopes and extrema separately from the ordered cutoff implementation in [shutter.py](shutter.py).

Each row of [direct.json](direct.json) stores four lengths, four component counts, then the common either-outcome length, overall either-outcome length and unclassified length. The four sets in order are the inner and outer guarantees and inner and outer possibilities defined in [sharp.md](sharp.md). Sizes are microseconds. The two rows for a block are uncorrected and corrected. The original light curve, private station logs and any observer names are unnecessary for the offline checks.
