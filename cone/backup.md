# When does a replacement leave a gap?

**Two rows with 114 simulated cameras each. No recorded stations.** The [conditional orbital-plane study](README.md) uses CA001 to CA114 on one meridian and CB001 to CB114 on the other. We call positions with the same index a slot. During roughly 1.2 seconds between meridians, the moon can move enough to matter.

A set of returned recordings covers every allowed state **if and only if every pair of consecutive slots shares at least one working meridian**. Equivalently, never lose both CA$i$ and CB$j$ when $|i-j|\le1$. In this document a loss includes any missing, obscured or unqualified recording. A surviving recording has to meet all preceding assumptions, including independent review of the quality mask. Applying this rule to the real family is forbidden by its geometry.

* Losing CA057 and CB058 leaves 226 cameras and one hole in the guarantee. So does losing both cameras at slot 057.
* Losing CA057 and CB059 leaves 226 cameras and no such hole. Both rows still have a recording at the intervening slot.
* Of the 25,878 ways to lose two cameras, 340 break the guarantee. Losing **any one** from the full array preserves it. Starting with only row A and replacing one failed camera with the corresponding B camera fails in all 114 cases. This is a different geometry from the [11-pair simulation](../transit/).

## Check a hypothetical deployment

From the project root use only the printed simulation IDs. Pass the cameras that will **not** be available. The command has no network access or observer input.

~~~sh
python3 -m cone.masks --missing CA057 CB058
python3 -m cone.masks --missing CA057 CB059
python3 -m cone.masks --missing CA057 CB056 CB057 CB058
~~~

The output lists gaps, a smallest set of missing cameras to restore and a matching lower bound made of disjoint unprotected pairs. For the third example one reinstatement suffices. Restoring CA057 resolves all three gaps. These are options before observing. A lost recording cannot be restored by naming a substitute after the event. Every result reports field **ABSTAIN**.

## Why the rule works

[Protocol before searching](returns-plan.md) · [Numerical proposals](gaps.csv) · [Rational checker](mixed.py) · [Gap bounds](mixed.json) · [Mask counts](masks.json)

Both full rows cover by the original proof. Write $d_{Ai}$ and $d_{Bi}$ for the residuals at the same index. For a common state the absolute difference of the two residuals is at most
$$
 |z_{Ai}-z_{Bi}|+0.10+2 W U+V\left(|\tau_{Ai}-\tau_{Bi}|+2U\right)
 \le 0.819\ \mathrm{km}.
$$
This is less than the smallest within-row step of 1.797 km. Plot the surviving cameras as two rows, joining consecutive cameras on the same row and the two members of an intact slot. If successive slots always share a camera row, these edges form a connected path from the first slot to the last. Every step changes the residual by at most 2 km, so it cannot skip the closed unit interval about zero. This suffices without choosing a phase.

For necessity, an empty slot loses the [corresponding witness](README.md#lower-bound-without-a-latitude-or-phase-grid). The remaining obstruction is an adjacent change between opposite singletons. For each direction of every such break we give a circular orbit and a path offset that defeat even a network with every other site available.

Use the pole and radii from the earlier lower bound. In the along, normal and line-of-sight basis write the tilted unit pole as $(fu,h,fv)$, with $h=c(n)$, $f=\sqrt{1-h^2}$ and $u^2+v^2=1$. The normalized along and line-of-sight components $(u,v)$ are unchanged when tilting away from the normal. The two projected circular components at angle $\theta$ are
$$
 p=B(-hu\cos\theta-v\sin\theta),\qquad q=Bf\cos\theta.
$$
In [the table](gaps.csv), the lower and upper IDs are the only **surviving** cameras in those two slots. At the given anchor, measured in microseconds from closest approach, set $\cos\theta=q_0/(Bf)$. The sine is negative for lower A and positive for lower B. Advance with the positive angular speed for the listed hours. Both the anchor normal position and the path shift are in millimetres. The path shift along track and all along-track station errors are zero. The remaining independent station errors are $-50$ m for the lower camera and $+50$ m for the upper camera. All others may be zero.

The checker brackets the unique alignment by the full derivative interval, tightening it with successive midpoint evaluations. It verifies a residual below $-1$ km at the lower camera and above $+1$ km at the upper camera. Earlier and later slots cannot help, even on the other row, because the slot difference is less than a row step. All 226 breaks have witnesses at **each** period, with no search retries. The smallest retained distances beyond the credit boundary exceed 1.914 m at 7.058 hours and 0.558 m at 14.685 hours. Both are mathematical stress tests. Their densities are approximately 26.50 and 6.12 g/cm³. The longer period alone is sufficient for all of the mixed gaps. A hole in the geometric guarantee need not be a physically missed dip outside that core.

## What the geometric result implies for loss rates

View the 340 pairs as edges between the two rows. A list of unavailable cameras breaks the guarantee precisely when it contains both ends of an edge. For any fixed geometry and site errors, the cameras that can see the signal in the core must therefore include both ends of an edge. Otherwise removing all those hits would leave a sufficient array with no hit. Conversely, each edge has a witness for which only those two cameras can be hits. They must both hit, because either full row suffices. For an edge within a slot, set the independent errors simultaneously to defeat all other cameras as in the original lower bound. For a diagonal edge use the associated break in the table.

For one dropout law common to all fixed states, the sharp worst probability of losing all geometric hits is the largest **joint** loss probability over these 340 pairs. This also gives an upper bound if the same joint limits hold conditionally in every state. With the stipulated conditional signal failure $b=0.04$ after any surviving hit, the fixed-state miss bound is $b+(1-b)Q$. The 5% target requires $Q\le1/96$. At 5% independent loss per camera this gives 4.24%. The loss correlation must be bounded on the diagonal pairs too. For example, force CA057 and CB058 to fail together with probability 5% and keep all other losses independent with that same marginal. Every same-slot pair is independent, yet a diagonal witness permits 8.8% miss under the stipulated allowance. No camera statistics have been measured.

The probability of having at least one uncovered state after all the returns answers a different question. Count sufficient patterns by the number of missing cameras, with $x$ marking a loss. Start with $(a_0,b_0)=(0,1)$. A pattern ending with only A missing has generating polynomial $a_i$, the same as the count ending with only B missing by symmetry. The polynomial for ending with no missing camera is $b_i$. One more slot gives
$$
 (a_{i+1},b_{i+1})=\bigl(x(a_i+b_i),\,2a_i+b_i\bigr).
$$
If $c_j$ is the coefficient of $x^j$ in $2a_{114}+b_{114}$, the probability of incomplete coverage at independent marginal $p$ is
$$
 1-\sum_j c_j p^j(1-p)^{228-j}.
$$
At 5% this gives **54.06%**. Only two sufficient sets use exactly 114 sites. To repair an incomplete set in advance, find a vertex cover on its uncovered edges. The checker verifies that the proposed restorations cover every edge and that an equally large family of disjoint edges needs at least that many cameras.

~~~sh
python3 -m cone.gaps
python3 -m cone.mixed
python3 -m cone.masks
python3 -m unittest cone.test_mixed -v
~~~
