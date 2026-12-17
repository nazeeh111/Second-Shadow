# When an occultation search finds the wrong dip

[Read the four-page note](timing.pdf) · [LaTeX source](timing-source.tar.gz) · [Explore the results](https://nazeeh111.github.io/Second-Shadow/recovery.html)

A dip can be present even when the highest-ranked candidate is elsewhere. Look first at U23 and the half-light trials. Of 4,096 draws, 3,548 matched at rank one. Another 178 matched only at rank two. All 370 remaining traces raised an alarm at a different time. None was silent. A field decision would require the origin of every such alarm to be resolved independently.

The note combines three analyses with distinct error budgets.

* The [ground comparison](../nights/) used newly selected archival records. The [timing-only screen](https://github.com/nazeeh111/Second-Shadow/actions/runs/50042892962) preceded the [signal protocol](https://github.com/nazeeh111/Second-Shadow/commit/abca19afd78f58511404dcba1b143ada0caec66a). See the [first scan](https://github.com/nazeeh111/Second-Shadow/actions/runs/50044957839), [repeat](https://github.com/nazeeh111/Second-Shadow/actions/runs/50047107464) and [disclosed-data replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/50051107693).
* The [U16 weight analysis](../nights/weights.md) followed inspection of the outcome counts. At 4% total variation from equal block probabilities, even the smallest compatible worst-case miss rate exceeds 5%. This sensitivity result holds for that one record under the specified perturbation.
* The [two-body timing test](../gaps/) reused known Hubble data. The [registered procedure](https://github.com/nazeeh111/Second-Shadow/commit/c435922b0c993a4dd3b950e85bcb1bc8e9a51f7d), [first scan](https://github.com/nazeeh111/Second-Shadow/actions/runs/50019879835) and [independent score replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/50025711687) expose exactly what was tested. At 50 ms every placement admits an entire exposure between contacts, yet no setting earned more than 744 credits out of 1,024.

The light losses are synthetic. All three studies used known or otherwise disclosed noise by the time this note was written. None estimates the false exclusion rate in the field. The [Aeolia forecast](../../forecast.json) remains **ABSTAIN**.

## Reproduction

Run from the repository root with Python 3.14. The first six commands check derived data and the publication offline. The last command uses an installed TeX Live distribution and Poppler utilities.

~~~sh
python3 -m dips.nights.recount
python3 -m dips.nights.pairs
python3 -m dips.nights.weights
python3 -m dips.gaps.audit
python3 -m dips.brief.export
python3 -m dips.brief.publish
python3 -m dips.brief.publish --engine pdflatex --pdf
~~~

With the cached Tectonic bundle, use `python3 -m dips.brief.publish --engine tectonic --offline --pdf` for a byte comparison. The archive contains only `main.tex` with inline references. Both compiler paths extract and validate this source. Authors and affiliations are left to the submitting researchers.

Open [recovery.html](../../docs/recovery.html) directly with its neighboring files. The static page makes no data requests. Its counters are projections of the checked tables. Select a numbered block or use the arrow keys, Home and End. The risk slider rounds both ends outward to two decimal places and uses the full precision for the decision. The shutter bars share a denominator and can overlap.

The [browser check](../../.github/workflows/guide.yml) uses Playwright with Chrome to compare live assets and verify the displayed ground counts, all block summaries, all 501 risk settings and all 88 gap cells. For an offline check with the same tools on your machine, set `GUIDE_CHROME` to the local Chrome executable and run `node dips/brief/browse.cjs` with Playwright installed.
