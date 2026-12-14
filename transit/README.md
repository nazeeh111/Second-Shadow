# A moving shadow after a hypothetical orbit measurement

**The actual Aeolia forecast still requires abstention.** Under the [separate assumptions](plan.md), 11 simulated telescopes suffice and 10 cannot. Surviving one arbitrary fixed deletion requires 22. The test uses a single projected orbit and a single path shift for the entire network. It allows 50 m of station error on each projected axis. It has no actual recordings, confirmed locations, weather probabilities or calibrated instrument efficiencies.

[Locked scope](https://github.com/nazeeh111/Second-Shadow/commit/b58fc8f608a25dc64e4e7a17c97f4e7077730b6c) · [Simulated sites](simulated.csv) · [Assignment](certificate.json) · [Bounds and every deletion](proof.json) · [Unchanged actual packet](../OBSERVE.md)

The earlier nine-site experiment assumes a full 1 km core in reference coordinates after all motion. Here a station earns credit only if its normal separation is at most 1 km at the time of matching the moving moon along track. Both experiments are conditional on new measurements that remove the original obstruction. No change of precision can transform the listed orbital separations alone into the two assumed bands.

## How to repeat it

From the project root use Python 3.14 and the standard library.

~~~sh
python3 -m transit.layout
python3 -m transit.check
python3 -m unittest transit.test_transit -v
~~~

The first command regenerates both simulated transects. The second uses a different implementation of the rotating plane and reads the printed decimal coordinates directly. It encloses the trigonometric functions with alternating rational series and the ellipsoidal radius with integer square roots. The solver's binary floating point and unrounded coordinates confer no credit. The coordinates and times have extra digits for replay only. An observer should never use this file to select a site.

## Joint upper bound

Use km and seconds. Let $(X_i(t),Y_i(t))$ be the [nominal station](../geometry.py) relative to the predicted primary. Let $(p(t),q(t))$ describe one circular relative orbit on the sky. The primary displacement is $(a,b)$ and the station error is $(e_i,f_i)$. Let $\tau_i$ solve $X_i(\tau_i)=0$ and write $z_i=Y_i(\tau_i)$. At an actual along-track crossing $t_i=\tau_i+u_i$ define
\[
 X_i(t_i)+e_i=p(t_i)+a,\qquad
 d_i=Y_i(t_i)+f_i-q(t_i)-b.
\]
Credit requires $|d_i|\le1$. The ground speed bounds from [the separate reader](earth.py) over $[-42,-18]$ s are $14.79<X'_i<14.81$ and $0.0182<Y'_i<0.0199$. Global rotation contributes less than 0.47 km/s. The maximum orbital speed $V=126\omega$ is below 0.016, where $\omega=2\pi/(14\times3600)$. The relative along-track motion is strictly increasing.

An initial normal band $[l,h]$ implies $|q(t)|\ge\min(|l|,|h|)-42V$ between $-42$ and zero. The radius and tangent are perpendicular. Consequently $p^2\le126^2-q^2$ and $(q'/\omega)^2\le126^2-q^2$. Upper bounds $P$ on the square root are 94 km south and 109 km north. Set $m=P\omega$. Taking $U$ slightly larger than $(P+10.05)/14.79$ brackets the crossing strictly between $\tau_i-U$ and $\tau_i+U$. These brackets lie inside the derivative domain.

To cover a band it suffices to have $d_1\le1$, $d_n\ge-1$ and $d_{i+1}-d_i\le2$ throughout the support. Otherwise a sequence with no hit must jump from below $-1$ to above $1$ in a single step. No ordering of realized residuals is assumed. For the endpoint tests use the following envelope for $q(t_i)+b-[Y_i(t_i)-z_i]$, with $w_i$ the upper bound on $Y'_i$,
\[
 [l-1-m|\tau_i|-(w_i-m)U,\ h+1+m|\tau_i|+(w_i+m)U].
\]
This uses $t_i<0$ and $Y'_i>m$. Allow $|f_i|\le0.05$ on both ends.

For successive points $i,j$, let $\Delta=|\tau_i-\tau_j|$ and $D_x,D_y$ bound the differences in their respective velocity components, allowing different evaluation times. Subtract the two crossing equations. The common translation drops out. The mean value theorem gives
\[
 |u_j-u_i|\le H=\frac{0.10+V\Delta+D_x U}{\min(X'_i,X'_j)-V},
\quad
 d_j-d_i\le z_j-z_i+0.10+D_yU+w_iH+m(\Delta+H).
\]
Here the denominator uses lower derivative bounds. This calculation keeps the change in normal displacement between sites small without assuming identical crossing times. It does not draw an independent orbit at every station.

The planner spaces centers in each band to share the available slack between endpoints and interior half-gaps. The verifier tests every actual pair of neighboring choices on meridians A and B. The smallest end and step slacks are at least 41.796 and 77.524 m south, 16.505 and 24.192 m north, after the location allowances. These numbers belong to the stipulated geometry. They say nothing about the accuracy of the ephemeris.

## Why eleven are necessary

Use apparent initial normal coordinates −92, −90, −88, −86, −84, 64, 66, 68, 70, 72 and 74 km. Clamp each to its unshifted band to get $q_0$, with the remainder a permitted common offset $b$. Set $a=e_i=0$. Each witness is a circular orbit
\[
 (100\sin\omega t,\ q_0\cos\omega t,\ \sqrt{100^2-q_0^2}\cos\omega t).
\]
The along coordinate is identical for all witnesses, so a telescope has the same crossing instant in every case. Over the recording window the consecutive shifted normal coordinates remain more than 1.90 km apart, by $\cos x\ge1-x^2/2$. Independent normal errors require at least one robust telescope within 0.95 km for each witness. If none is robust, choose an adverse allowed error at each site simultaneously. One telescope cannot be robust for two witnesses. With a fixed single deletion, each witness needs two such telescopes. This proves the two lower bounds over continuous placement, including any sites between the generated latitudes on the permitted meridians.

## Loss and exposure audit

The [verifier](check.py) checks all 2,048 choices of one of A or B at every position. All 22 fixed single deletions from the full array pass. Losing either entire meridian also leaves a complete array. In each 11-site primary deletion, a specific circular witness loses its only robust station. Its partner repairs that gap only if the partner actually records. This argument does not give a probability to clouds or treat the meridians as independent.

For a covered crossing, throughout the central 250 ms the squared point-source distance in km is at most
\[
 [(14.81+V)/8]^2+[1+(0.0199+V)/8]^2<2.15^2.
\]
The primary is far outside that chord. With exposure no longer than 25 ms and 5 ms bounded center errors, the middle 215 ms of logged centers keeps exposures entirely inside. A continuous log with gaps at most 26 ms gives at least eight such exposures. The crossing brackets here are all within 00:37:37.2–00:37:55.2 UTC on December 21, well inside the full 00:36:00–00:40:01 recording. This geometric calculation cannot certify optical sensitivity.

For a fixed surviving assignment the assumed common model tail, residual regional outage and conditional per-hit miss give $0.01+0.02+0.01=0.04$ by a union bound. All three allowances would need independent support for that assignment. If a witness is uncovered only 1 is certified as an upper bound. Outcome-dependent deletions need a [different analysis](../comparison/README.md). Do not apply these probabilities to the field data.
