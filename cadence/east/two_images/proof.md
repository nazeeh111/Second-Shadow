# Why the two-image certificate works

[Results and reproduction](README.md) · [Initial design](plan.md) · [Additional examples](followup.md) · [Array rules](array-plan.md)

## The measurement problem

Let $p=900$ s be the shorter lead, $q$ the longer lead and $\omega=2\pi/P$ the orbital angular speed. Write $e(t)=(\cos\omega t,\sin\omega t)$. At time $-t$ the displacement in the fixed transverse direction is

$$
y(-t)=r\cdot e(t),\qquad \|r\|\le R.
$$

This disk is exact for a circular orbit of radius $R$ with arbitrary phase and pole. The two coefficients divided by $R$ are the first two entries in one row of an orthogonal matrix. Append a third entry completing its length to one, then extend the row to an orthonormal basis. The projected circular motion of the first two columns has the required coefficients. All smaller radii give subsets of the same disk. Use the maximal $R$ within each label and keep the allowed period independent of radius as registered.

For the readings $z_p,z_q$, add the same bias of magnitude at most $c=1/4$ km and separate errors of magnitude at most $E$ km. Every orbit and error is shared across stations. By central symmetry an affine constant adds its absolute value to the worst error. We may set it to zero. For the estimator $u z_p-v z_q$ the worst absolute error for each fixed period is exactly

$$
R\|e(0)-u e(p)+v e(q)\|+c|u-v|+E(|u|+|v|).
$$

The first term follows by pointing the coefficient vector at the residual. The other two follow by choosing compatible signs on the box. This calculation allows deterministic, correlated failures within the bounds. It is an application of bounded-error estimation, a topic treated more generally by [Ettehad and Foucart](https://arxiv.org/abs/2004.00192). No optimality theorem for a convex orbit family is assumed.

## Reduce the continuous problem

One allowed member in either family has radius 104.78 km and period 14.27 h. Write the target error as $W\le4$ km.

* If $v\le0$, projection on $(\sin\omega p,-\cos\omega p)$ gives a residual of at least $\sin\omega p$ before multiplying by the radius. That exceeds the target after multiplication.
* If $u\le v$, projection on $e((p+q)/2)$ gives at least $\cos(\omega(p+q)/2)$ since the two projected unit vectors have the same positive coefficient. This also rules out the target.

Hence $u>v>0$. For these weights there is no search over period. One half of the derivative of the squared norm with respect to $\omega$, divided by $\sin(\omega q)$, is

$$
up\frac{\sin(\omega p)}{\sin(\omega q)}
-vq+uv(q-p)\frac{\sin(\omega(q-p))}{\sin(\omega q)}.
$$

Both ratios increase throughout each allowed range because $x\cot x$ decreases on $(0,\pi)$, and $\omega q<\pi$ for every label. Indeed $(x\cot x)'=(\sin x\cos x-x)/\sin^2 x<0$. The derivative of the squared norm can change sign only from negative to positive. Its maximum on a period interval is therefore at an endpoint. The same endpoint test works for the two fixed comparators, whose coefficients satisfy $u>v>0$ on this menu. Distinct catalogue rows are never averaged.

For a single reading, take $v=0$ and $E=0$. At a fixed endpoint with $\theta=\omega p$, minimization over $u$ gives

$$
u=\cos\theta-\frac{c\sin\theta}{\sqrt{R^2-c^2}},\qquad
\epsilon_{\min}=c\cos\theta+\sin\theta\sqrt{R^2-c^2}.
$$

The maximum of the endpoint minima gives a lower bound. Testing a rounded weight from its active endpoint at every endpoint gives the matching upper enclosure. A common bias is included even in this comparison.

## Certify the best allowable separate error

Normalize by $\lambda=1/(u+v)$ and $d=(u-v)/(u+v)$. Write

$$
v_i(\lambda,d)=\lambda e(0)-\tfrac{1+d}{2}e(p)+\tfrac{1-d}{2}e(q),
\qquad
G(\lambda,d)=W\lambda-cd-\max_i R_i\|v_i(\lambda,d)\|.
$$

The index $i$ includes both ends of every period interval. Each $e$ uses that endpoint's frequency. The largest permissible error for the chosen weights is $G$ when nonnegative. A negative value flags a failed inequality with no permissible error. All potentially feasible points lie in $[0,2]\times[0,1]$. For $\lambda\ge2$ the norm is at least $\lambda-1$ by the triangle inequality, so the 104.78 km member alone defeats either target. Including the boundary in the upper proof can only enlarge the set.

[The search](search.py) proposes one point and up to three upper planes per row. The residual norm gives a direction for cutting off a portion of a convex polygon. The floating computation has no authority to award a pass. Replaying the proof requires only these checks.

1. Evaluate the proposed point using exact multiples of $10^{-15}$. Bound all norm terms outward. The computed lower endpoint is attainable by that estimator if nonnegative.
2. Each stored vector $h_i$ has integer components in units of $10^{-12}$ km. Check $\|h_i\|^2\le R_i^2$ by exact comparison, including both DR4 size conventions. By Cauchy–Schwarz,

$$
G(\lambda,d)\le W\lambda-cd-h_i\cdot v_i(\lambda,d).
$$

3. Suppose $G$ were at least the proposed upper limit. Every plane on the right would have to reach it at the same $\lambda,d$. The [independent proof](check.py) rounds these necessary inequalities outward. It combines every lower bound on $\lambda$ with every upper bound to eliminate $\lambda$. It then combines the lower and upper bounds on $d$. A negative constant on the left of a required nonnegative inequality proves the intersection empty. This is Fourier–Motzkin elimination, independent of the polygon search.
4. The certificate uses $10^8$ ticks per km. The upper limit is two ticks above the lower limit, or 0.02 mm. A slot wins only if its lower bound strictly exceeds every other upper bound. The maximum of the 151 interval upper bounds and the best proved lower bound bracket the menu optimum. No optimality is asserted between minutes.

The proof brackets $\pi$ with Machin's identity and alternating arctangents. It truncates the angle to integer units of $10^{-18}$ radian, floors 18 signed Taylor terms separately, and allows one additional unit for the alternating tail. A bound of 24 units per trigonometric value includes these errors. Integer square roots enclose norms. The two fixed estimators have respective $(u,v)$ values $(q,p)/(q-p)$ and $(\sin\omega_0 q,\sin\omega_0 p)/\sin(\omega_0(q-p))$ with $2\pi/\omega_0=14.5$ h. Their normalized weights use separate outward bounds. Timing budgets use $2\pi R/P$ as the maximum transverse speed and round the total reserve for one second upward to whole metres. No random sampling supports these inequalities.

For [the coefficient file](planes.json), rows are $[q,L,\lambda_{15},d_{15},\mathrm{cuts}]$. The budget bracket is $[L,L+2]$ ticks. Divide both weight coordinates by $10^{15}$. Each cut is $[i,h_x,h_y]$ with $i$ starting at zero. The physical vector in the dot product is $(h_x,h_y)/10^{12}$, in the same cosine and positive-sine basis used for $e(t)$. For clarity, the second residual coordinate is $[-(1+d)\sin(\omega p)+(1-d)\sin(\omega q)]/2$. A separate [vertex enumeration](audit.py) evaluates the written dot product at three points, rounds the plane outward, then tests every possible vertex of the bounded intersection. It must agree on all 604 searches. Labels follow the order in [the report](report.json). Even indices select the shorter period, odd indices the longer. The [CSV](menu.csv) uses the same tick and coefficient scales. Negative bounds apply to the normalized search, whose sign restrictions have been proved sufficient to test feasibility.

## Why nonlinear inference can also fail

For GM1.2 let $R=1090.27$ km and take the fast and slow periods 44,100 and 60,588 s. For any $q$ in the indicated interval choose two identical observations $m$ at both epochs, with zero bias and errors. At each frequency use

$$
y(-t)=m\frac{\cos(\omega(t-(p+q)/2))}{\cos(\omega(q-p)/2)}.
$$

The largest required amplitude occurs at the fast endpoint and largest $q$. It is under $R$ in both rows. The noiseless event component divided by $m$ equals

$$
F(\omega,q)=\cos(\omega p)-\sin(\omega p)\tan(\omega(q-p)/2).
$$

The difference $F(\omega_{\rm slow},q)-F(\omega_{\rm fast},q)$ increases with $q$. The magnitude of the negative derivative in $q$ is $\omega\sin(\omega p)\sec^2(\omega(q-p)/2)/2$, increasing with frequency in this domain. Hence the smallest event discrepancy occurs at each left endpoint.

| Real older lead (s) | Common reading $m$ (km) | Amplitude upper bound (km) | Discrepancy lower bound (km) |
|---|---:|---:|---:|
| 1,800–2,700 | 1,080 | 1,088.941 | 8.332441 |
| 2,700–10,800 | 820 | 1,076.899 | 9.529852 |

At least one error of any single-valued estimator must be at least half the discrepancy. This is a uniform impossibility proof over **all** readings. It does not imply that every pair of observed numbers is ambiguous by this much.

## What changes once values are available?

If $X,Y$ are true same-sign components at leads $p,q$, flipping both signs reduces the problem to positive values. Exact harmonic continuation gives

$$
y(0)=A X-B Y,\qquad A=\frac{\sin(\omega q)}{\sin(\omega(q-p))},\quad B=\frac{\sin(\omega p)}{\sin(\omega(q-p))}.
$$

For the examples $q\ge2p$ and $\omega(p+q)<\pi$. The same sine ratio argument shows that $A$ decreases and $B$ does not decrease with frequency. Also $A>B>0$. Thus for positive reported readings $x,y$, the minimum occurs at the fast endpoint with $X=x-c-E$ and $Y=y-c+E$. Reverse both error signs and take the slow endpoint for the maximum. This accounts for a *shared* offset, even though the separate errors can have opposite signs.

The program bounds the entire required squared amplitude by enclosing

$$
X^2+\left(\frac{Y-X\cos(\omega(q-p))}{\sin(\omega(q-p))}\right)^2.
$$

The test uses a superset of the possible errors for this amplitude check only. If the bound fits, the continuous period and error box maps to a connected interval of realizable displacements. The signed reader declines to prune a label when the test is inconclusive. At $q=2p$ we have $B=1$ and $A=2\cos(\omega p)$. Testing the two band edges at consecutive integer millimetres brackets the allowable error in the +70 km example. The period and component bounds use a kinematic family with no probabilities.

## Why six stations are necessary in the restricted example

Enlarge each component interval by the common primary displacement of ±1 km. From the **inward** rounded endpoints take each translated interval's left edge, midpoint and right edge. All six numbers are more than 2 km apart pairwise. They need six different stations even if arbitrary real positions were available. The selected integer layout covers both **outward** rounded intervals. This proves equality without using mean probabilities.

For the secondary comparisons, [one program](array.py) integrates by positive-part quadratics, then enumerates all useful choices and constructs regular and half-step arrays by pitch. The [other program](audit.py) integrates the density by trapezoids on all breakpoints and constructs permitted progressions from their endpoints. Maximin and uniform maximin compare the smaller mode hit probability, the mean hit probability and the mean probability of two hits, in that order. Detection first, uniform mean and the staggered adaptation maximize mean hit, mean double hit and then the smaller mode score. Ties can have many layouts. Only the objective values matter. The staggered class includes regular rows and two progressions with equal pitch, sizes differing by at most one and a half-pitch relative shift. This uses the [existing comparison to the Arrokoth campaign](../../../comparison/).

The placement proof depends on stipulated sensitivity and full coverage of every credited core. It must never be used to deny that a real satellite exists.
