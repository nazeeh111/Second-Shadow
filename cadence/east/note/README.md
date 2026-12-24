# Can two occultations expose a hidden satellite?

[Six-page paper](two-stars.pdf) · [LaTeX bundle](two-stars-source.tar.gz) · [Release manifest](publication.json) · [Signed bounds and witnesses](../two.json)

The two predicted views of (396) Aeolia on 30 December 2026 use different stars. The largest common integer half-width guaranteeing protrusion at one event is 1,221 seconds using the nominal periods and 442 seconds over the quoted period ranges. In both cases the disks can overlap at both centres. A separate drop requires additional geometry and usable observations. No exclusion follows.

See [the observing packet](../) only for the earlier star in the specified East Asia region. The India chart midpoint is an analysis convention. This note keeps both clocks and the [23 December return status](../../field23/after.md) distinct. The period measurement threshold on page six is a sensitivity calculation after the [registered comparison](../plan.md).

## Reproduce

The [analysis revision](https://github.com/nazeeh111/Second-Shadow/tree/69fab6af754f9333ba29e0cd85357d98b96712c9/cadence/east) pins the inputs. From a checkout containing the paper, run the following with Python 3.11 or later. The first four commands require only the standard library.

~~~sh
python3 -IB cadence/east/check_two.py
python3 -IB cadence/east/vectors.py
python3 -B -m cadence.east.note.build --check
python3 -B -m unittest -v cadence.east.test_two cadence.east.note.test_build
python3 -B -m cadence.east.note.build --from-package --engine pdflatex --render
~~~

The last command uses TeX Live and Poppler. It recompiles the exact three members in a fresh directory with shell escape disabled, checks fonts and page flow and renders all six pages. With the original Tectonic engine, TeX cache and Poppler, use `python3 -B -m cadence.east.note.build --from-package --offline --render --exact` for a bitwise PDF check. Different TeX engines can emit different PDF bytes.

The unbranded source archive contains `main.tex`, generated `limits.tex` and the vector figure `sensitivity.pdf`. Compile `main.tex` with pdfLaTeX until the references settle. The standalone manuscript needs no Python, online data or external figures. The figure samples the analytic expression every five seconds for display. All signs and integer thresholds use the continuous proof. The [checker](../check_two.py) verifies rational enclosures. The [3D propagation](../vectors.py) is a separate numerical test.

The source is anonymous. Supply author and affiliation metadata before deposit. Nothing has been submitted.
