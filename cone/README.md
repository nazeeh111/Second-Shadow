# What would an orbital-plane constraint buy?

The [actual Aeolia forecast](../forecast.json) remains **ABSTAIN**. This study asks whether learning a plane could substitute for learning the orbital phase. The answer depends on the number of telescopes available. For the [specified experiment](plan.md) a geometric network can cover every phase. It takes exactly **114 simulated telescopes** or **228** for a fixed loss. The smaller [11-site experiment](../transit/) assumes much stronger information about displacement. Neither experiment can use the rotation pole as an observed orbital pole.

Use the [solver](solve.py), [certificate](certificate.json), [simulated coordinates](simulated.csv), [interval models](model.py), [standalone checker](check.py) and [full bounds](proof.json). The dates and coordinates reproduce mathematics. These are not field directions.

## Why an orbital plane changes the problem

Use the catalog decimals and both size conventions in the plan. The direction to the star is $l$ and the normal to the motion in the sky plane is $n$. For unit pole $h$ and unit vector $u$, the smallest dot product with $u$ in the 10° cone around $h$ is

$$
 c(u)=(u\cdot h)\cos 10^\circ-\sqrt{1-(u\cdot h)^2}\sin 10^\circ .
$$

Both dots stay positive here. Negating the pole reverses the sign without changing the plane. The minor projected relative radius is at least $sR\,c(l)$, and $c(l)>0.66565$. Subtract both radii. The minimum remaining separation exceeds 13.8 km in every branch. The assumption that forces the original no-exclusion result, an allowed edge-on example, is therefore absent from this restricted family. Neither the ten-degree bound nor the other error limits are measured.

Equal-density spheres give a moon fraction $1/(1+k^3)$ of the relative radius and a primary fraction $k^3/(1+k^3)$ in the opposite direction. Write $B=sR/(1+k^3)$ and $A=B\sqrt{1-c(n)^2}$. For all models $B<98.856$ km and $A<98.168$ km. The second size alternative has $B<72.402$ km even though some of its **relative** separations are larger. Every orbital phase remains possible. The reference point is the estimated system barycentre.

## Upper bound from moving crossings

Write $X_i,Y_i$ for the coordinates of a station relative to that reference, $p,q$ for the moon's orbital displacement and $(a,b)$ for the same constant translation across the array. At the actual alignment with station errors $e_i,f_i$,

$$
 X_i(t_i)+e_i=p(t_i)+a,\qquad d_i=Y_i(t_i)+f_i-q(t_i)-b.
$$

Only $|d_i|\le1$ receives credit, in km. On the whole continuous domain the checker brackets every crossing between $-42$ and $-18$ seconds from closest approach and bounds $14.76<X'_i<14.84$, $|Y'_i|<W=0.022$, $|p'|,|q'|<V=0.0245$ in km/s. Global monotonicity follows from the Earth's rotation speed and the track speed. Define $\tau_i$ by $X_i(\tau_i)=0$ and $z_i=Y_i(\tau_i)$. The shift $u_i=t_i-\tau_i$ has magnitude below $U=7.4$ s. The proof encloses $z_i$ from the printed latitude and time.

At each end of a row allow $0.05$ km of normal error and the following symmetric envelope for the displacement relative to $z_i$. Put $c=W/14.76$, $\bar A=98.168$ and $\bar B=98.856$.

$$
 E=10+\bar A+c\left(10.05+\sqrt{\bar B^2-\bar A^2}\right).
$$

Indeed $|u_i|\le(|p(t_i)|+10.05)/14.76$ and $p^2+q^2\le\bar B^2$. The function $x+c\sqrt{\bar B^2-x^2}$ is increasing for $0\le x\le\bar A$. The end requirements are $z_1+E\le0.95$ and $z_N-E\ge-0.95$.

For neighbors on the same meridian put $\Delta=|\tau_j-\tau_i|$. Let $D_x,D_y$ bound the ground velocity differences at times $\tau_i+v,\tau_j+v$ for $|v|\le U$. Each rotational velocity component is an independent latitude radius times an angular factor common to this meridian at the same time. Bound its difference by the radius difference times the largest angular factor plus the acceleration bound times $\Delta$. Subtract the two alignment equations, integrate each velocity for the common part of the shift and bound the rest. Then

$$
 |u_j-u_i|\le H=\frac{0.10+V\Delta+D_x U}{14.76-V},\qquad
 |d_j-d_i-(z_j-z_i)|\le 0.10+D_yU+WH+V(\Delta+H).
$$

Both rows have strictly positive steps below 2 km. The minimum remaining margin on the maximum step is 0.702 m after the stated errors. Hence neither row can jump over the target interval. Every credited event contains at least 200 ms inside the geometric shadow, since the squared distance up to 100 ms each way is bounded by $[(14.84+V)/10]^2+[1+(W+V)/10]^2<1.91^2$ and all moon radii exceed 1.91 km. A central 165 ms for logged midpoints leaves 12.5 ms for each half-exposure and 5 ms for each timing error. A log spanning this interval at gaps of at most 26 ms has at least six full exposures there. This says nothing about a detection threshold or the actual star.

## Lower bound without a latitude or phase grid

Take the first branch with $J=R=19.99$, $k=0.0988$, $s=4.95$ and $P=14.293$ hours. Fix the pole attaining $c(n)$ and one direction of rotation. The resulting normal amplitude $A$ exceeds 98.16 km. Put $t_*=-30$ s. For each height $y$ in the certificate, clamp $y$ to $[-98.16,98.16]$ to get $q_0$ and set $b=y-q_0$, $a=0$. Choose the phase giving

$$
 q(t)=q_0\cos(\omega(t-t_*))+w\sin(\omega(t-t_*)),\qquad
 w=\sqrt{A^2-q_0^2},\qquad \omega=2\pi/P.
$$

This fixes a full circular orbit, including the along component. In the orbital plane the initial vector has coordinates $B(q_0,-w)/A$ in an orthonormal basis starting with the projected normal. At a common time the Euclidean distance between two such vectors is constant and at most $B(|\Delta q_0|+|\Delta w|)/A$. Use zero station error along track for this lower bound. At any one possible site the two crossing times differ by at most this distance divided by $14.76-B\omega$.

For each site set $F=y+q(t_i)-q_0-Y_i(t_i)$. Two adjacent heights retain a separation of at least

$$
 \Delta y-\frac{(12\omega)^2}{2}|\Delta q_0|-12\omega|\Delta w|
 -\frac{W+B\omega}{14.76-B\omega}\frac BA (|\Delta q_0|+|\Delta w|).
$$

The first terms compare the two projected positions at a common time at most 12 s from $t_*$. The last term allows the unequal alignment times. The code proves this signed difference exceeds 1.90 km by at least 3.129 m for all 113 pairs. Thus any station can robustly serve only one witness. Each witness must have a station with $|F|\le0.95$ or the independent normal errors can force every station to fail simultaneously. This proves 114 are needed everywhere in the allowed continuous site domain. Requiring one arbitrary fixed loss doubles that lower bound.

Inside a complete row the station to witness assignment is a bijection by counting. The opposite monotone orders of $F$ in witness height and station latitude force the first station to serve the first witness, and so on. Removing any one primary station therefore destroys the certificate. Both complete rows withstand every single deletion or loss of one complete meridian. Losing both members at the same index breaks coverage. No claim is made that combining pieces of different rows suffices.

The witnesses are deliberately extreme. The two-body density $3\pi s^3/(G P^2(1+k^3))$ is about 6.46 g/cm³ at the [nominal CODATA value of G](https://physics.nist.gov/cuu/pdf/all.pdf). This stress rectangle supplies no mass estimate or population likelihood. A physically tighter joint range could reduce the cost.

## Interpretation and checks

For every realized geometry and surviving mask, select a credited camera using coverage alone before inspecting the signals. Its conditional probability of missing the signal must be at most 1%, including when it is the only usable hit. An average over other geometries or cameras cannot supply this guarantee. Apply the common loss and tail allowances under the same mask. Under these three conditional allowances an intact row gives a miss probability at most $0.01+0.02+0.01=0.04$ for each fixed model, so averaging over phase cannot increase that upper bound. An empty required slot restores the trivial bound 1. Neither number measures the performance of any actual camera. The root packet has no such orbital constraint, calibration, or observer returns.

From the project root run the following. The solver uses floating point to propose positions. The checker uses exact fractions, outward-rounded alternating series and integer square roots on the printed table. It imports no placement code.

~~~sh
python3 -m cone.solve
python3 -m cone.check
python3 -m unittest cone.test_cone -v
~~~
