# A null on 23 December cannot exclude the stated family

[Recording sheet and map](https://nazeeh111.github.io/Second-Shadow/aeolia23.html) · [Registration](plan.md) · [Forecast](forecast.json) · [Direct check](check.py) · [Stellar diagnostics](README.md)

This forecast applies to **(396) Aeolia, GaiaMoons 111927 and Gaia DR3 3379109745411574528**. Record 07:12:45–07:18:15 UTC in the [specified north-central US box](../north.md). The clock supplement and simulated references already existed when the additional field test was registered. The 21 December event used a different star. Its [first check](../../field/after.md) supplied no data for this calculation.

**No number of stations qualifies.** An allowed secondary can remain wholly inside the primary silhouette for the entire recording. This defeats every arrangement including continuous coverage. The argument gives the same obstruction at any resource limit for uniform spacing, detection-first placement, staggered grids or optimized locations. It does not establish whether an observer will detect a dip.

[GitHub recorded the registration](https://github.com/nazeeh111/Second-Shadow/actions/runs/50705478955) at 01:08:44 UTC on December 21. The [first documented regional query](https://github.com/nazeeh111/Second-Shadow/actions/runs/50706445133) began at 01:17:11 UTC. The [second](https://github.com/nazeeh111/Second-Shadow/actions/runs/50707192659) began at 01:23:50 UTC. In a full clone, run `python3 -IB cadence/field23/history.py --history --live` using GitHub CLI to check the exact plan digest against the three revisions and compare the [retained run metadata](history.json) to GitHub. These records establish order among public runs only. They cannot rule out prior knowledge or unrecorded access.

## Conditional model

Use the [original stress family](../../protocol.md), [additional DR4 branches](../../dr4-protocol.json) and [registration](plan.md). The fresh [source comparison](https://github.com/nazeeh111/Second-Shadow/actions/runs/50703881142/job/156458790825) identified both GaiaMoons solutions. Keep the four listed windows, including duplicate estimates, and both radii conventions for DR4. No solution gets a posterior weight. The 16 nominal calculations in the forecast are diagnostics. A single failing member of the continuous family suffices.

The threshold is 5% on zero **distinct geometric secondary dips** under each covered model. Hold the orbit fixed. Consider uniform phase and worst phase separately. Use a single realization of the path error, epoch and orbital phase for every station. In the example below one primary and one circular moon shadow occult a single star in the common sky plane. Whole containment prevents any distinct geometric dip even with no noise or losses. There is no assumed detectability from diffraction residuals, shoulders, a noncircular limb or an unresolved second star. Those possibilities require a different, calibrated statistic. Any candidate is referred for independent reduction.

## A continuous obstruction

Let R and r be the two radii, a the relative orbital radius, P the period in seconds and u the absolute dot product of the orbit pole with the line of sight. Write phase θ from minimum projected separation. Then

$$
s^2=a^2(\sin^2\theta+u^2\cos^2\theta).
$$

If $s\le R-r$ throughout, every point in the secondary disk is blocked by the primary. Moving the common path does not change that inclusion. For an edge-on circular orbit the half-angle is $\alpha=\arcsin((R-r)/a)$. Two disjoint intervals of width $2\alpha$ occur per revolution. To cover a time span W, each loses angular length $2\pi W/P$. Thus the fraction of uniform phases with complete containment is

$$
p_{\rm hide}=\max\{0,2\alpha/\pi-2W/P\}.
$$

This is a **lower** bound on the chance of no distinguishable signal. Worst phase gives 100% whenever a hidden interval exists. A vanishing containment fraction gives no exclusion.

The period-14.27 h, diameter-4.30 km solution allows a from 70.23 through 139.33 km. Here $R-r=17.55$ km. We report conservative lower endpoints below. To cover either clock origin simultaneously, the calculation enlarges the span by 0.8 s, the full difference between the table and the chart. The epoch is shared. A fixed UTC window requires no such inflation if phase is anchored to a fixed absolute instant.

| Effective span | a = 72 km | a = 139.33 km |
|---|---:|---:|
| 330 s | 14.3907808% | 6.7554702% |
| 330.8 s | 14.3876662% | 6.7523557% |
| 1,200 s | 11.0037217% | 3.3684111% |
| 1,200.8 s | 11.0006071% | 3.3652966% |

The failure extends beyond exact edge-on alignment. For $|\theta|\le b$ about either minimum, $s^2\le a^2(b^2+u^2)$. For $a\le139.33$ km choose $b=0.10$ radians and $u\le0.07$. The projected disk remains contained along these arcs, giving **at least 5.0783366%** of uniform phases throughout 330.8 s. This covers the entire allowed radius interval for that branch. For the wider test use $a=72$ km, $b=0.22$ and $u\le0.10$. At 1,200.8 s the corresponding lower bound is **9.3307148%**. No phase or pole grid, weather independence or Monte Carlo sample is used.

[The first calculation](veto.py) brackets arcsine with positive rational terms and an explicit bound on the rest. [The reader](check.py) compares the proposed integer endpoints directly through alternating bounds on sine, with a separate arctangent identity for π. It tests all 72 enclosures, each no wider than one part per billion. The tilted cases use inequalities and are one-sided. The numerical precision refers to the model, not positional knowledge.

## What could change this decision?

Independent astrometry could exclude every pole with $u\le0.07$, or confine phase away from both conjunctions throughout the recording. For this branch a sharper separation alone, if still inside the quoted range, cannot do that. Removing this witness would still leave the other allowed orbits, the need for a new coverage proof and calibration on the actual recordings. The [independent check of eight stellar products](https://github.com/nazeeh111/Second-Shadow/actions/runs/50707192659/job/156469279330) reproduced a 1.34 km difference in the two formal stellar projections. Neither fit certifies a telescope position. Do not reassign sites from the catalogue difference.

## Use the timing data privately

Copy [contacts.csv](contacts.csv) to the ignored `private/` directory. This is distinct from the pre-reduction [frame log](../../docs/timing23.csv). Preserve every loss and ambiguous feature, including late records. Record one camera per row with a local pseudonym, primary state, secondary state and event number 111927. The allowed primary states are `two_edges`, `partial`, `unclear`, `no_primary`, `loss` and `missing`. Secondary states are `unassessed`, `no_candidate`, `candidate` and `ambiguous`. Leave all other columns empty unless both primary contacts are available.

For `two_edges`, supply the six UTC stamps on December 23 as ISO timestamps ending in Z, for example `2026-12-23T07:15:26.100Z`. Include independent timing, exposure and reduction uncertainty in both brackets. Enter the remaining common clock bound in integer microseconds and set `audited` to `yes` only after external verification of the target, contacts, usable interval, survey and uncertainties. Use WGS84 north latitude, east longitude, ellipsoidal height and a three-dimensional survey radius in metres. Omit all four survey fields together for an unsurveyed site.

```sh
python3 -B -m cadence.field23.veto
python3 -IB cadence/field23/check.py
python3 -B -m cadence.field23.contacts cadence/field23/contacts.csv
python3 -B -m unittest -v cadence.field23.test_clock
python3 -B -m cadence.field23.contacts private/contacts23.csv
```

The template has zero reports and no residual. The final command requires the private copy. A review or invalid file returns status 2. The default output omits identifiers, coordinates and contact times. `--private-detail` includes sensitive fields and must stay local. The reader permits a late or partial recording to time a primary if both contacts qualify. Neither a timing success nor a silent camera authorizes an exclusion.

The survey ball is enclosed by adding ±ρ/100,000° and ±ρ/70,000° to latitude and longitude, and ±ρ metres to height for radius ρ. Throughout the box, the WGS84 meridian scale exceeds 100,000 m per degree and the parallel scale exceeds 70,000 m per degree. Integrating the inverse scale bounds along a line from the camera up to the first putative exit proves containment when the whole enclosure lies inside the box. A box extending beyond a boundary leaves a chord unscored. The [interval solver](../north.py) then propagates all positions and epochs through the moving-observer crossing. A single clock shift enters the midpoint once and cancels in the duration. Subtract the whole crossing interval before assigning a sign. No fits or timing residuals are pooled as independent samples.
