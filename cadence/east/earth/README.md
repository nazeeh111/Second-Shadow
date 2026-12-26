# Can more observing time rescue a separate dip?

**No terrestrial deployment can satisfy the 5% requirement for the full family at GaiaMoons 111934.** Even with perfect cameras anywhere on the modeled Earth, at least **5.5452619%** of uniform starting phases force a miss for a 4.30 km moon over a range of near-aligned orbits. This includes the whole 70.23–139.33 km orbit-radius interval and the period stress interval of 14.11–14.43 h. The worst-phase miss is one. There is no exclusion.

This is a follow-up to the [frozen December 30 decision](../forecast.json). Use the [East Asia packet](../) only in its stated box from 15:54:45 to 16:00:15 UTC. The geometry test covers the entire ±600 s analysis interval about 15:57:13 UTC. It gives no instruction to travel, change sites, enlarge the recording window or use the other star. No observer reports are inputs.

[Plan before computation](https://github.com/nazeeh111/Second-Shadow/blob/887b83c07b5647233ddbd5e67e07ebadf49cd0e8/cadence/east/earth/plan.md) · [All 256 intervals](bounds.json) · [Calculation](solve.py) · [Independent reader](check.py) · [Moving-ray checks](controls.py)

## Standalone paper

[Five-page paper](reach.pdf) · [LaTeX for submission](reach-source.tar.gz) · [Source and PDF digests](paper.json)

The archive contains only `main.tex`. The contact diagram is drawn in LaTeX. The table has one entry per distinct set of inputs and displays percentage bounds rounded down. This anonymous preprint has no assigned authors or submission status.

The [analysis revision](https://github.com/nazeeh111/Second-Shadow/tree/3c278a006a03e773afccf29b05592a70fa363dc2/cadence/east/earth) predates the paper. The first two commands need only Python 3.14's standard library. For the third, use pdfLaTeX and Poppler. For the last, use Tectonic and the matching cached TeX files. A different engine can produce a valid PDF with different bytes.

~~~sh
python3 -B -m cadence.east.earth.article --check
python3 -B -m unittest -v cadence.east.earth.test_article
python3 -B -m cadence.east.earth.article --from-package --engine pdflatex --render
python3 -B -m cadence.east.earth.article --from-package --offline --render --exact
~~~

The compiler reads only the unpacked source in a fresh directory. The checks compare the displayed results with [the numerical record](bounds.json), check citation targets and verify page count, text and font embedding. The first offline build lacked a font used for the proof-ending symbol. The archived source draws it as a rule.

## What changes the answer?

A moon can protrude from the primary silhouette and still give **one continuous disappearance**. At the farthest allowed orbital radius and shortest stress period, requiring the satellite to lie completely inside the primary at every possible moon contact certifies a phase fraction of only 4.6585074% in the near-aligned case. Requiring the two occultation intervals to meet whenever a moon is hit brings the bound above 5%. The contact condition also covers stations that see neither disk. A moon-only dip would count as a detection.

Longer recordings alone cannot remove this obstruction within the model. The duration for which the moving moon can reach an observer is limited by Earth's size. The phase margin below uses that physical reach. It need not deduct the full analysis window. This differs from both the [331 s containment test](../decision.md) and the [earlier contact analysis](../../../overlap/) at a different star. None of the bounds estimates the posterior probability that a satellite exists.

## Geometry of a miss

Use a linear sky plane for [the December 30 prediction](https://gaiamoons.imcce.fr/occ.php?p=111934) and a point source. Let $X=V(t-t_0)e_x+Y(t)+T e_y$, with $V=14.95$ km/s. A single constant along-track translation is absorbed in $t_0$. The transverse translation $T$ is common to the array. Each projected site $Y$ has norm at most $B=6400$ km, speed at most $W=0.47$ km/s and acceleration at most $G=0.00004$ km/s². On the [WGS84 ellipsoid](https://earth-info.nga.mil/?action=wgs84&dir=wgs84) the equatorial radius is 6378.137 km. Add at most 4 km for the declared height limits. Multiplying the resulting norm bound by the model's [rotation rate](../../../regional/bounds.py) of 360.98564736629 degrees per day, in radians per second, once or twice gives the derivative bounds. Projection cannot increase a norm. This permits many more trajectories than there are actual sites.

Let $R$ and $r$ be the primary and moon radii. Write the moon-to-ray vector as $u=X-fd$ and the primary-to-ray vector as $u+d$. Here $d$ is the projected relative orbit and $0\le f\le1$ is any fixed partition of the displacement. The radius is $a$, period $P$ in seconds and angular speed $n=2\pi/P$. In either orbital sense the speed of each ray relative to its disk in the along direction is at least $v=V-W-an>0$. The two derivatives of $d$ have norms bounded by $an$ and $an^2$ respectively.

**Each disk gives at most one interval.** Two instants of coverage by a disk are separated by at most $2R/v<3$ s. Between them the magnitude of the along coordinate is at most $R$ by monotonicity. The transverse magnitude is at most $R+3(W+an)$. For either ray vector $w$ the checker verifies

$$
\frac12(\|w\|^2)''\ \ge\ v^2-[2R+3(W+an)](G+an^2)>0.
$$

Convexity between any two covered instants rules out a gap. Monotone drift limits the whole passage to a bounded interval. At a moon hit, use the complete lunar passage and its distance minimum, which lies within three seconds of that hit. The model includes three seconds beyond both analysis endpoints for this purpose. A clipped interval or a real recording gap cannot establish a separate disappearance.

At the minimum, $u\cdot\dot u=0$ and $\|u\|\le r$. It follows that $|u_x|\le r\eta$, where $\eta=(W+an)/V$. Therefore primary coverage at that instant follows from

$$
\|d\|^2+2r(\eta |d_x|+|d_y|)+r^2\le R^2.
\tag{1}
$$

This makes the two intervals meet. In the separate containment test use $\|d\|\le R-r$ at every instant of lunar coverage. Both tests are sufficient. Failure of either test gives no probability of detection.

## A time bound for every possible contact

Project a circular orbit as $a(\sin\theta,\cos i\cos\theta)$ rotated by $\beta$, measuring orientation relative to the modeled track. Write $q$ for angular distance to the nearest multiple of $\pi$ and $z=\sin q$. With $|\beta|\le b$ and $|\cos i|\le c$,

$$
|d_x|\le a(z+bc),\quad |d_y|\le a(bz+c),\quad
\|d\|^2\le a^2[c^2+(1-c^2)z^2].
$$

Use $b=c=0$ for edge-on alignment and $b=0.010$ rad, $c=0.001$ for the neighborhood. Substitution in (1) gives a quadratic, increasing on $z\ge0$. Let $z_*$ be its nonnegative limiting root, or the analogous root for containment. A failed test at zero gives zero certified fraction.

At **any** lunar coverage, including the minimum, the along coordinate gives

$$
 V|t-t_0|\le B+r+a(z+bc).
$$

The angular distance to alignment changes at most $n$ radians per second, including across phase wraps. Thus at the reference zero

$$
q(t_0)\ge F(z),\qquad
F(z)=\arcsin z-\frac nV[B+r+a(z+bc)].
$$

Because $an<V$, $F$ increases strictly. Whenever $q(t_0)\le F(z_*)$, every relevant contact satisfies $z\le z_*$. The same two phase arcs therefore work for all stations. Their total fraction is at least

$$
 p=\max\{0,2 F(z_*)/\pi\}.
 \tag{2}
$$

Rephasing to $t_0$ preserves a uniform initial phase at every fixed path displacement. The displacement may be mixed with other fixed nuisance variables if the conditional phase stays uniform and the hypotheses remain valid. Do not independently redraw phase across stations, select the offset from the phase or condition this fraction on a detected primary. A phase-dependent observation selection needs its own analysis. This is a bound on ideal geometric misses. It supplies no false-alarm model.

## Results by solution

The table gives uniform-phase lower bounds in percent for the near-aligned neighborhood. Values are rounded **down** to three decimals. Rows with two labels repeat identical inputs. The eight DR4 labels cross two ratios, two periods and the primary (P) or area-equivalent (A) diameter convention. Central uses nominal parameters. Expanded uses all declared intervals simultaneously within each row. See [GaiaMoons scenarios](../../../event.json), [DR4 definition](../../../dr4-protocol.json), [scale alternatives](../../../gaia/scales.json) and [period errors](../../targets.json).

| Label | Central joined | Expanded nested | Expanded joined | Expanded joined at 14.50 km/s |
|---|---:|---:|---:|---:|
| GM1.1 and GM3.1 | 6.608 | 1.778 | 2.476 | 2.354 |
| GM1.2 and GM3.2 | 0.000 | 0.000 | 0.000 | 0.000 |
| GM2.1 and GM4.1 | 8.560 | 4.658 | 5.545 | 5.439 |
| GM2.2 and GM4.2 | 0.000 | 0.000 | 0.000 | 0.000 |
| DR4 1 · A · 7.088 h | 7.864 | 5.876 | 7.836 | 7.624 |
| DR4 1 · P · 7.088 h | 7.864 | 5.876 | 7.836 | 7.623 |
| DR4 1 · A · 14.293 h | 11.261 | 9.204 | 11.166 | 11.058 |
| DR4 1 · P · 14.293 h | 11.260 | 9.204 | 11.166 | 11.057 |
| DR4 2 · A · 7.088 h | 0.000 | 0.000 | 0.000 | 0.000 |
| DR4 2 · P · 7.088 h | 0.000 | 0.000 | 0.000 | 0.000 |
| DR4 2 · A · 14.293 h | 0.917 | 0.000 | 0.822 | 0.706 |
| DR4 2 · P · 14.293 h | 0.911 | 0.000 | 0.816 | 0.700 |

The stress bound evaluates the largest allowed radius and shortest period, keeping each size ratio fixed. Increasing radius or decreasing period increases the speed bound and the left side of either test at a fixed $z$, so the limiting $z_*$ cannot increase. Both changes decrease $F(z)$ pointwise. The result therefore covers the continuous ranges. The central DR4 ratios retain their own physical scale in the speed and reach terms. Neither diameter choice is a new observation. The 14.50 km/s column is a sensitivity case. No uncertainty on the actual speed is inferred.

**Which measurement matters?** Solving (2) at $p=0.05$ for $B$ gives $B_*=(V/n)(\arcsin z_*-\pi/40)-r-a(z_*+bc)$. For expanded GM2.1 in the neighborhood this sufficient test stays strictly above 5% for $B<B_*$. At 14.95 km/s the critical reach lies between 7,435.180 and 7,435.181 km. At 14.50 km/s it lies between 7,208.890 and 7,208.891 km. Neither is an altitude prescription. Speed and acceleration constraints would need to be proved again for a moving platform. A relative position, pole or phase measurement could remove the hypothesized alignment. It would not certify the remaining family.

## Verification and scope

From the repository root use Python 3.14 and its standard library.

~~~sh
python3 -B -m cadence.east.earth.solve
python3 -IB cadence/east/earth/check.py
python3 -IB cadence/east/earth/controls.py
python3 -B -m unittest -v cadence.east.earth.test_earth
~~~

The producer uses integer square roots and a bounded positive arcsine series. The checker instead fixes each reported phase endpoint and encloses the fixed point of $z=\sin(\pi p/2+n[B+r+a(z+bc)]/V)$ from both ends. It checks the sign of the geometric test using outward-rounded sine terms. The iteration is monotone on the tested domain with derivative below 0.02. Each interval encloses the output of the **sufficient test** to one part per billion. The numerical enclosure gives no upper confidence limit on total misses. Zero includes cases where even the central-angle test fails. The first producer stopped on exactly that case in the expanded large-moon GM1.2 and GM3.2 rows. They now retain zero instead of assuming a positive root.

A direct numerical check places 768 synthetic grazing minima against the two alignment endpoints, both senses and both tilt signs. Re-centering the clock in 1,536 repeats checks invariance to the choice of time origin. In the closest example the primary still covers the ray with about 5.4 m of radial margin. Shifting the relative separation by ±1 m about an exact tangency changes the sign of the gap. A transverse example gives a lunar chord with no primary and refutes applying the result to arbitrary orientations. These checks do not estimate phase probabilities.

The [12 displaced-track cases](controls.py) keep the observer and both bodies on the original clock. Vary only the common along-track offset. At −85, 0 and +35 s there is simultaneous primary and satellite coverage. At +120 s the primary still covers the ray but the moon misses throughout, for each of three system-center choices. In another example with starting phase $0.0499\pi/2$, the moon extends the disappearance by 25.876 ms without a gap. The observed statistic would still be one interval. These are numerical tests under the motion limits.

The orbit is circular, the two disks opaque, and the sky plane linear. No inference here depends on a previously inferred precise moon position. The [unresolved angle convention](../direct.md) still needs a provider update. Shapes, stellar multiplicity, diffraction, a shoulder, timing anomalies and blended or ambiguous profiles require independent analysis. No cloud, failed camera, missed frame or uncalibrated negative earns any evidence. Field validation is pending.
