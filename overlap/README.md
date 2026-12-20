# When two silhouettes give only one disappearance

**Aeolia remains ABSTAIN.** For the [frozen](../forecast.json) 21 December occultation, there are phases in which the moon protrudes and every station has at most one continuous disappearance. A station may miss both bodies. Take a 4.30 km moon on the [72 km sensitivity orbit](../RESEARCH.md#why-more-stations-cannot-fix-it). For edge-on motion along the track, the lower bound on the fraction of starting phases without a separate moon interval rises from **11.0037% by containment to 12.7752% by contact**. The new figure is for a specific geometric statistic. A distorted duration, unresolved shoulder or shifted contact still merits investigation.

[Five-page paper](contact.pdf) · [LaTeX archive](contact-source.tar.gz) · [Move the two disks](https://nazeeh111.github.io/Second-Shadow/contact.html) · [Prior specification](plan.md) · [All 492 bounds](bounds.json) · [Floating-point producer](solve.py) · [Rational checker](check.py) · [Contact replay](contacts.py)

## Two passing disks

Imagine a point star and a straight line of sight through the projected disks at fixed normal offset $b$. Put the primary center at zero and the other at distance $d$ along the track. Let their radii be $R>r$. With zero relative motion, a station hitting the moon has $|b|\le r$ and sees a positive gap exactly when

$$
d>\sqrt{R^2-b^2}+\sqrt{r^2-b^2}.
$$

The right side decreases with $|b|$. Thus **no ray gives a second interval** if $d\le\sqrt{R^2-r^2}$. Conversely if the inequality is strict in the other direction, some $|b|<r$ sufficiently close to $r$ gives two nonzero intervals. This is sharp for the translating idealization. Full containment would require $d\le R-r$.

At $R=19.7$, $r=2.15$, $b=2$ km and 14.50 km/s, both sample pairs overlap in projection and both moons protrude. The [contact replay](contacts.py) locates each root by bisection on the squared distance, then checks the signed gap against the formula. Times in seconds are relative to the primary midpoint. The primary ends at +1.351601 s.

| Along separation | Moon disappears | Moon reappears | Result |
|---:|---:|---:|---|
| 19.0 km | +1.255932 | +1.364758 | 95.669 ms of overlap |
| 21.5 km | +1.428346 | +1.537171 | 76.745 ms of light |

The first ray is dark a little longer than for the primary alone. The second has a gap. Neither example predicts a physical position, a resolvable brightness change or a camera response.

## Moving disks

Use the linear sky plane of the [public JPL79 chart](https://gaiamoons.imcce.fr/occ.php?p=111926) and the [rotation model](../transit/earth.py). Let $X$ be a fixed site's coordinate in the moving system frame, with $\dot X=V e_x+g$, $V=14.50$ km/s, $|g|\le W=0.47$ km/s and $|\dot g|\le 0.00004$ km/s². A constant translation changes none of these bounds. Let $d$ now be the projected primary-to-moon vector, from a circular relative orbit with radius $a$, angular speed $n=2\pi/P$ and period $P$ in seconds. Then $|\dot d|\le an$ and $|\ddot d|\le an^2$. Allow a fixed fraction $0\le f\le1$ of the displacement on the moon's side of the system reference. The vectors from the two centers to the projected ray are $u=X-fd$ and $u+d$.

**There is at most one interval per disk.** For each tested model the along speed relative to either disk is at least $v=V-W-an>0$. For a disk of radius at most $R$, any two contacts are separated by at most $2R/v<3$ s. Between contacts the absolute along coordinate is bounded by $R$ and the normal coordinate by $R+3(W+an)$. For either relative vector $q$,

$$
\tfrac12(|q|^2)''\ge v^2-[2R+3(W+an)](0.00004+an^2)>0.
$$

The checker verifies both inequalities for every case. A contact interval is bounded because the along coordinate increases. Strict convexity between any two contacts rules out internal gaps. The minimum of the moon distance on a passage lies within three seconds of every moon contact, including a tangent. Evaluate the complete passage, extending the model through the three-second margins. A window can clip an interval, or missing frames can interrupt it. Neither proves a second disappearance.

**At that minimum** $u\cdot\dot u=0$. Hence $|u_x|\le r\eta$ with $\eta=(W+an)/V$. Since $|u_y|\le r$, simultaneous primary contact is guaranteed if

$$
|d|^2+2r(\eta |d_x|+|d_y|)\le R^2-r^2. \tag{1}
$$

Both intervals then meet. If the station misses the moon entirely, it also gives no separate moon interval. This argument is simultaneous for all trajectories under the velocity bounds and any one constant common path shift. It uses no factorization of detection probabilities.

## From a diameter to a fraction of phase

Write the relative vector as a rotation through $\beta$ of $a(\sin\theta,\cos i\cos\theta)$. The edge-on example has $\beta=0$ and $\cos i=0$. The neighborhood covers $|\beta|\le b=0.010$ rad and $|\cos i|\le c=0.001$. Either sense of motion works. The limits refer to orientation relative to the track. They supply no measured orbital pole. Negating both coordinates has no effect.

At the midpoint of a time span of half-width $H$, take two arcs, centered at $\theta=0,\pi$ with half-width $\pi p/2$ apiece. Together they have uniform phase fraction $p$. Include the three-second passage allowance $L=3$. Put

$$
z=\sin\big(\min(\pi/2,\pi p/2+n(H+L))\big).
$$

Through that enlarged span $|\sin\theta|\le z$, $|d_x|\le a(z+bc)$, $|d_y|\le a(bz+c)$, and $|d|^2\le a^2[c^2+(1-c^2)z^2]$. Substitution in (1) gives the **joined** test. For **nested**, use the last bound alone with $|d|^2\le (R-r)^2$ and $L=0$. Each test becomes more demanding as $p$ increases. Zero in the table means even the central phase failed the sufficient test. It gives no evidence for a detectable event.

| Case and time span | Nested, edge | Joined, edge | Joined, neighborhood |
|---|---:|---:|---:|
| 72 km, full analysis | 11.0037% | 12.7752% | 12.7481% |
| 104.78 km, full analysis | 6.0416% | 7.2287% | 7.2082% |
| DR4 small, 7.088 h, central, full analysis | 3.2313% | 5.1761% | 5.1439% |
| DR4 large, 14.293 h, central, German | 0.0699% | 3.5356% | 3.2844% |
| DR4 large, 14.293 h, stress, German | 0.8914% | 5.6645% | 5.4316% |
| Same stress case, both regions | 0 | 4.0942% | 3.8613% |
| Same stress case, full analysis | 0 | 1.9370% | 1.7040% |

The German span is 00:36:00–00:40:01 UTC on 21 December. Both regions use the enclosing 645 s interval through 00:46:45. The full span is 1,200 s around 00:38:16.2. Each row uses its own time midpoint. These are different windows of **one orbit**, with no independent phase redraw. Each positive entry proves a worst-phase miss of one for the stated statistic. Each entry above 5% also precludes a 5% uniform-phase guarantee for the indicated case and span.

**Interpretation.** DR4 rows above use the area-equivalent convention. In the additional large stress case the moon-to-primary radius ratio is 0.8728 and the relative radius is 4.43 primary radii, the two lower endpoints of the [sensitivity rectangle](../cone/plan.md). These are assumed together. Under the other radius convention the neighborhood result for the German span is 5.4295%. Neither central large case reaches 5% by this test. Extending the observing interval also weakens the obstruction. No entry is a posterior probability. The large stress case implies 2.785–2.786 g/cm³ for [equal-density spheres](../cone/density/plan.md). The short-period small central example implies over 17 g/cm³ and is a kinematic stress test. All densities remain in the results, including implausible ones.

## Why a result cannot be transferred between windows

[Two counterexamples](limits.py) use the same 14.50 km/s reference speed with $g=0$, an admissible idealization, zero tilt and equal densities. Each example has one fixed translation of its own. For the large area-equivalent DR4 stress case, place the ray 1 m inside a grazing chord at $t=420$ s relative to geocentric closest approach. Use phase $0.054316\pi/2$ at the German midpoint $t=-15.7$ s. This phase is inside the certified German arc. The rational tests prove primary-only occultation at 419.50 s, unobscured light at 419.96 s and moon-only occultation at 420 s, all in the exploratory eastern interval. The same phase therefore cannot simply be counted again for a combined guarantee.

For the central large area-equivalent model take $0.049999\pi/2$ at the German midpoint and move the synthetic grazing alignment to $t=100$ s. The same three signs now occur at 99.50, 99.96 and 100 s in the German window. This rules out extending that particular symmetric arc to the central model. The calculation does not rule out other hidden phases. The constant translations are unrestricted here. No prediction places an observer at either crossing.

## How long can this argument rule out a 5% guarantee?

Set the phase fraction to 0.05 in the contact inequality and vary the total span. For the tilted, long-period large stress example the inequality holds strictly at 352.049 s and fails at 352.050 s with the area-equivalent radius. With the primary radius convention these values are 351.507 s and 351.508 s. The [paper checker](article.py) verifies signs at both ends with exact fractions. These are cutoffs for this inequality. No recommendation to change the campaign follows. Keep the [forecast](../forecast.json) and the simulated nine-point test separate. Revisiting the full family would require independent phase-resolving astrometry, calibrated station coverage and a new decision protocol.

## Independent checks

From the root, using a standard Python 3.12 or newer installation, run

~~~sh
python3 -B overlap/solve.py
python3 -B overlap/check.py
python3 -B overlap/contacts.py
python3 -B -m overlap.limits
python3 -B -m overlap.export
node overlap/static.cjs
python3 -B -m unittest -v overlap.test_overlap
~~~

The checker verifies the [plan revision](https://github.com/nazeeh111/Second-Shadow/commit/feb4f28c81978bb564d7bcb613f00252035bee41) and frozen input digests. It rebuilds 41 rows including GaiaMoons aliases, every size, both period choices and both radius conventions for DR4. It uses Machin's identity, alternating series bounds and integer square roots. For every nonzero entry $m$ it proves feasibility at $m/10^6$ and failure of the same inequality at $(m+1)/10^6$. Thus the downward rounding of the sufficient arc fraction is below one part per million. There is no phase sampling error. This does not bound the conservatism of (1), uncertainty in the physical inputs or misses outside those arcs.

The direct replay is a separate numerical check on the rounded lengths. For each positive joined bound it tests both edges around zero and both around π, both grazing sides and senses, and all four sign combinations of the tilt limits for the neighborhood. It uses the equal-density motion split. All 7,312 examples have exposed moon area and overlapping intervals. These are deliberate boundary cases, with repeated rows and no independent observations.

The offline [diagram](../docs/contact.html) separates the straight-path example from the moving-orbit study. Use the four presets or the two sliders. The [interface test](static.cjs) checks all 201,051 slider pairs against a separate integer discriminant. The first test caught a floating-point gap of about $2.2\times10^{-16}$ s at exact external tangency. The displayed interval count was correct. The reader now also sets the gap to zero.

## Compile the paper

The [source bundle](contact-source.tar.gz) contains a single file, `main.tex`. The diagram uses LaTeX primitives. No external images, author identifiers or build scripts are needed by the typesetter. The [paper record](paper.json) binds the source, compiled PDF, reference targets, analysis inputs and threshold brackets. For a source-only check or to compile the archive using Tectonic and Poppler, run

~~~sh
python3 -B -m overlap.article --check
python3 -B -m overlap.article --from-package --render
~~~

Add `--offline --exact` with a preloaded matching Tectonic cache for a byte comparison. Use `--engine pdflatex` to check TeX Live independently. The author list and submission choices require the authors' approval. All five pages were checked visually from a fresh archive extraction. The first text check did not recognize an ffi ligature. The page check now normalizes equivalent Unicode characters, and the first-page timing ticks were aligned before the final rebuild.

[Gaia DR4 tables, credits and conventions](../gaia/README.md) · [Kalliope–Linus development replay](../archive.md) · [Actual field decision](../OBSERVE.md). Withhold any exclusion on missing, uncalibrated or clouded records. Preserve every possible secondary or anomalous primary for independent reduction.
