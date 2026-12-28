# Would one resolved image settle the overlap question?

**No single lower bound on projected separation can guarantee disjoint disks while leaving all 16 labels compatible.** This statement concerns one number measured at one epoch, without a direction or an upper limit. A time series or a full orbit solution gives different information. No image was received. Keep the [December 30 forecast](../forecast.json), [regional recording window](../) and **ABSTAIN** decision.

[Timing plan](https://github.com/nazeeh111/Second-Shadow/commit/247b50d68a03694729c55a771578194389b67f5f) · [First 640 cases](times.json) · [Continuous follow-up plan](https://github.com/nazeeh111/Second-Shadow/commit/5ce67490bc3ec7d9565922f7bda664cf4e80ba8f) · [Sharp limits](limits.json)

## What to obtain

For a real follow-up request **resolved relative astrometry at multiple epochs**. Preserve both components, their joint uncertainty, instrument calibration, center definition, UTC exposure spans, frame, distances and light-time convention. Propagate every admissible orbit and the direction of the sight line to the event. Keep competing solutions. A position angle can be essential for choosing a transect. A distance alone cannot identify a station.

The question below deliberately keeps only a certified lower bound $D$ in kilometres on the projected center-to-center distance at **one** earlier instant. Projection is onto the event's fixed sky plane. The one-second allowance covers uncertainty in the epoch. All other errors, including frame transport, must already be accounted for in $D$. A photocenter, a catalogue separation range or a nominal value with a formal standard error does not supply this guarantee.

## How large a bound would suffice?

Consider every earlier epoch from 15 minutes to 36 hours before 15:57:13 UTC on December 30. For each row, some epoch works exactly when the lower bound **strictly exceeds** the cutoff and does not exceed the largest compatible orbit. The geometric guarantee applies to every compatible label at all times within 600 seconds of the event. Model filtering is part of this hypothetical calculation. There is no evidence to filter the real family.

| Input ranges | Extra gap | Cutoff bracket in km | One sufficient image epoch, Dec 30 UTC | Compatible labels just above cutoff |
|---|---:|---:|---|---:|
| Central | 0 | 79.659099–79.659100 | 08:41:01 | 14 |
| Central | 1.6 km | 81.246939–81.246940 | 08:41:01 | 14 |
| Expanded | 0 | 269.060465–269.060466 | 15:42:13 | 4 |
| Expanded | 1.6 km | 270.611706–270.611707 | 15:42:13 | 4 |

Each bracket is one millimetre wide to expose numerical uncertainty. The actual orbit is much less certain. The maximum admissible bound is 570.96 km for the central inputs and 1,090.27 km for the expanded inputs. A larger value contradicts the whole panel and earns no credit. In the expanded panel the four remaining labels are the two large GaiaMoons alternatives and their duplicate rows. Even the lowest of the four cutoffs exceeds the approximately 75.984 km orbit of the second area-equivalent DR4 branch. The [test at 76 km](test_threshold.py) shows the same obstruction even if the measurement epoch were exact. It is impossible to meet any of these cutoffs and keep every label.

The added 1.6 km is a geometric margin. At a time when the observer is inside one disk it is more than 1.6 km from the other. Under the [fixed motion bounds](../earth/) each center moves relative to the observer by less than $14.95+0.47+2\pi a/P<16$ km/s. Here $a$ is the relative circular radius in km and $P$ the period in seconds. For **a single observer**, any contact with one disk must therefore be more than 0.1 s from any contact with the other disk if both occur inside the test interval. Two observers may have simultaneous contacts. A grazing chord at one disk can still be arbitrarily short. This cannot certify a ray through the moon, a good exposure, the depth of a dip, a point star, absence of blending or an actual detection probability. The margin does not include diffraction, shape, atmosphere or recording losses. The comparison says nothing about a site outside the specified region.

## Why the useful times can move

The following example assumes $D=70$ km, the extra 1.6 km gap, both senses and every pole. At this distance all 16 labels remain compatible. These are hypothetical times for a *separate measurement*, never occultation start times. The latest permitted measurement is 15:42:13 UTC. There is no visibility or access calculation for a telescope taking that measurement.

| Group | Central windows | Expanded windows | Latest expanded window on December 30 UTC |
|---|---:|---:|---|
| GM2.1 alone | 6 | 6 | 15:19:06–15:42:13 |
| All four small GaiaMoons labels | 6 | 1 | 15:38:27–15:42:13 |
| Eight DR4 labels | 5 | 3 | 08:39:53–09:04:11 |
| All sixteen | 0 | 0 | None |

The other expanded DR4 intervals are 18:32:56–18:35:12 on December 29 and 01:36:25–01:55:45 on December 30. Near a half-period recurrence the projected vector may reverse sign while its length stays the same. Additional uncertainty in the period accumulates each time the orbit turns. In the broadest GaiaMoons case an image close to the event has a smaller guaranteed phase drift than any later recurrence in lead time.

## Derivation

Fix one circular orbit of radius $a$ and let its relative position advance by an angle with distance $x$ to the nearest multiple of $\pi$, so $0\le x\le\pi/2$. A measurement with projected norm $d\ge D$ fixes at least one sky component of size $d$ along its own projection. An orthogonal radius vector has component at most $\sqrt{a^2-d^2}$ along that axis by orthonormality. The smallest possible projected length at the event is therefore

$$
\max\{0,D\cos x-\sqrt{a^2-D^2}\sin x\}.
$$

For the positive branch put the orbit edge-on with initial position $(D,0,\sqrt{a^2-D^2})$ and choose the orthogonal vector's sign to make the projection decrease. For the zero branch start at projected distance $a\sin x\ge D$ and reach conjunction. Either construction needs only one orbit and one phase for the counterexample. The expression decreases with radius, so the upper radius $A$ gives the worst case. When $D>A$ the label is incompatible.

Write $H$ for the two disk radii added together plus the requested margin. For $H<D\le A$ strict separation requires

$$
x/\pi<\delta=\big[\arcsin(D/A)-\arcsin(H/A)\big]/\pi .
$$

For observation lead $L$ in seconds, let $p\le P\le q$ and $C=601$ s. The continuous set of elapsed half turns is

$$
[2(L-C)/q,\ 2(L+C)/p].
$$

It must lie inside one open interval $(n-\delta,n+\delta)$. A quarter-turn in the interior fails even if both period endpoints pass. The first solver converts the open lead interval
$((n-\delta)q/2+C,(n+\delta)p/2-C)$ to inclusive integer seconds. For $n=0$ the lower inequality is automatic on this domain. No independent phases are assigned to stations. Labels have no weights.

**Sharp continuous cutoff.** For the widest label, GM1.2 or the duplicate GM3.2, minimize the larger endpoint distance to $n$. For $n=0$ the minimum occurs at the shortest lead, 900 s, and equals $2(900+C)/p$. For $n\ge1$ the two affine distances balance at $L=[npq-C(q-p)]/(p+q)$, giving $[n(q-p)+4C]/(p+q)$. Restricting the domain can only raise this value. The smallest such lower bound is at $n=1$. If no single half-turn interval contains the elapsed range, its worst offset is a quarter orbit. The minimizing offsets here are smaller.

For the central calculation choose the half-turn lead of 26,172 s. For the expanded calculation choose 900 s. If $s$ is the resulting offset measured in half turns, the exact threshold is

$$
D_* = H\cos(\pi s)+\sqrt{A^2-H^2}\sin(\pi s).
$$

The widest label remains compatible for any feasible lower bound in its panel. It fails for $D\le D_*$. At the exhibited time, each other compatible label already passes at the **lower** end of the numerical bracket, apart from the exact duplicate. This remains true as $D$ increases until a label becomes incompatible. The witness therefore proves sufficiency for the full remaining group. No operational feasibility of imaging at that time is assumed.

## Reproduce offline

Use Python 3.14 at the repository root. Change the lower bound, select a single label or add --central to see the nominal comparison. In the [time record](times.json) a null value means incompatible. An empty list means compatible but without a guaranteed window. Keep private observations out of the public record.

~~~sh
python3 -B -m cadence.east.resolution.solve --lower-km 70 --gap-m 1600
python3 -B -m cadence.east.resolution.solve --central --lower-km 90 --gap-m 0 --label GM2.1
python3 -IB cadence/east/resolution/check.py
python3 -B -m cadence.east.resolution.threshold
python3 -B -m cadence.east.resolution.certify
python3 -B -m unittest discover -v -s cadence/east/resolution -t .
~~~

The [producer](solve.py) uses rational half-angle arctangents with alternating-series bounds and checks that rounding outward gives identical integer endpoints. The [second reader](check.py) uses the projected length directly. It isolates each minimum of the two affine endpoint distances and searches independently on both sides. It encloses the sine and cosine with signed integer Taylor terms and uses a sweep to intersect the sets. These methods cover 640 individual cases and 160 group comparisons. The [continuous solver](threshold.py) and [certificate](certify.py) prove the lower obstruction over real lead times and exhibit a whole-second witness. The tests include an interior quarter-turn, sharp integer ties, changed results and explicit edge-on counterexamples.

The original [5% rule](../decision.md) still requires actual coverage, independent sensitivity checks, calibrated timing and a joint miss bound for every retained model. A geometric timing window alone satisfies none of those requirements.
