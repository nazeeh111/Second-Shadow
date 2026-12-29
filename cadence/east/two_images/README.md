# Two signed images before an occultation

**The East Asia decision is still [ABSTAIN](../decision.md).** The analysis has no resolved images or verified camera locations. These calculations ask what two measurements *could* establish. Keep the [30 December recording schedule](../) separate from the hypothetical earlier image times here.

A camera would have to measure the **signed distance of the moon from the primary across the track**, in one common plane. This is one component of a resolved relative position. A range of orbital separations, a photocenter residual, and an unsigned distance all lack the required direction. Never discard the other measured component, frame, covariance or original times.

[Registered design](https://github.com/nazeeh111/Second-Shadow/commit/18d86e9f7e201ab8097d88c9bdd22838e87d6922) · [Follow-up after the first numerical search](https://github.com/nazeeh111/Second-Shadow/commit/36727c7d6a1c2745b6de49c70913c65b712b784b) · [Placement rules before optimization](https://github.com/nazeeh111/Second-Shadow/commit/222b76566a3a80d7440c99abbcba47189ebfd87b) · [Equations and bounds](proof.md)

## How accurately can two images predict that component?

The more recent image is fixed at **15:42:13 UTC**, 900 s before [event 111934](https://gaiamoons.imcce.fr/occ.php?p=111934). The older image can be 30–180 minutes before the event in one-minute increments. A common offset as large as 250 m can affect both measurements. Each also has its own bounded error, including timestamp effects. We assume no error distribution.

The **restricted simulation** allows circular orbits of radius 100–126 km, any orientation and phase, and a period of 14–15 h. Each cell gives the greatest permitted separate error per image, rounded down to metres, and the best earlier image time on 30 December 2026. Every method gets the full timing menu. A constant-velocity estimate extends the line through the two readings. A fixed-period estimate assumes a circular motion with a 14.5 h period. The optimized estimate uses a weighted difference of the two readings.

| Event error target | Constant velocity | Fixed period | Optimized affine estimate |
|---|---|---|---|
| 3 km | 388 m at 15:27:13 | 1,845 m at 13:39:13 | **1,865 m at 13:36:13** |
| 4 km | 761 m at 15:21:13 | 2,678 m at 13:17:13 | **2,703 m at 13:13:13** |

A one-second timing allowance consumes up to 16 m from those budgets. The best single-image affine estimate has a worst error over 14 km even with zero separate error. The fixed-period rule comes within 21 m and 26 m of the optimized budgets. The [integer proof](check.py) verifies 604 affine optimizations and 1,208 comparator bounds. Each optimized budget is bracketed within 0.02 mm. That resolution is numerical only. The choice of best minute is conditional on the inputs and the timing grid.

The **expanded family** keeps all 16 catalogue labels, the period alternatives and both size conventions. Even perfect signed readings can be ambiguous. For **every** older image time in the entire continuous 30–180 minute range, two permitted GM1.2 trajectories can give exactly the same readings while their event components differ by **more than 8.33 km**. No method based on just those numbers can guarantee 4 km accuracy across this family. The argument allows different physical systems at the ends of a kinematic uncertainty box. It says nothing about all possible two-dimensional orbit fits or about occurrence rates.

[All times](menu.csv) · [Best estimates](report.json) · [Proposed coefficients and proof directions](planes.json) · [Indistinguishable orbits and conditional examples](signed.json)

## Particular values can carry more information

Suppose both signed readings are +70 km at leads of 900 and 1,800 seconds. Each expanded label can produce these values. With the 250 m common offset, keeping every allowed event component in **[65, 73] km** requires a separate error at most about **443.782 m**. The verified cutoff lies between 443.781 and 443.782 m. Use the lower endpoint for a sufficient condition. At 500 m a short-period DR4 case permits 64.834 km to the displayed precision. Reflection across the track preserves the two unsigned magnitudes and reverses the conclusion about which side to cover.

A separate test uses two artificial reductions of the *same* pair of epochs, at 13:36:13 and 15:42:13 UTC. The examples use the restricted family, the 250 m common offset and a 500 m separate error. The intervals include every compatible period and phase. The last column also includes one unknown primary translation of up to 1 km for the entire array.

| Alternative | Recent reading (km) | Earlier reading (km) | Event component (km) | Center to cover (km) |
|---|---:|---:|---:|---:|
| Negative | −87.467394 | −44.947303 | [−89.298921, −86.971216] | [−90.298921, −85.971216] |
| Positive | 68.582389 | 35.242771 | [68.011784, 70.200843] | [67.011784, 71.200843] |

These readings come from two synthetic trajectories with event coordinates −88 and +69 km. They are alternatives a design must cover together. A single moon does not occupy both positions.

## How many simulated stations?

**Six suffice and five cannot.** With a credited radius of one kilometre per station, each translated interval contains three attainable points more than two kilometres apart. Even an arbitrary choice of real coordinates needs three stations in each band. The following integer layout realizes that lower bound, giving a zero station gap.

| Cross-track offsets (km) | First replacements on the original grid |
|---|---|
| −90, −88, −86 | No distinct single replacement for any of the three |
| +68, +69, +71 | Replace +68 by +67 or +69 by +70. No distinct single replacement for +71 |

Each single loss opens a gap and moves the conservative miss bound from **4% to 100%** until full coverage is restored. To survive any one arbitrary loss with distinct positions on the integer grid, predeploy all **13** offsets from −91 through −85 and +67 through +72. In each open unit segment only its two endpoint stations can help. Both must be present before a failure.

Mean scores below use uniform displacements inside the rounded component bands, equal weights between bands and an independent uniform shared translation. They measure geometric coverage. The upper miss bound instead tests **every** allowed position. Fully covered arrays inherit the [stipulated loss budget](../../../protocol.md) of 1% shared model failure, 2% regional outage and 1% conditional signal loss. No measured loss rate entered the calculation.

| Matched design | 5 positions, mean hit | 6 positions, mean hit | 6 positions, two hits | 6 positions, upper miss bound |
|---|---:|---:|---:|---:|
| Maximize the worse band | 99.7697% | 100% | 16.9961% | 4% |
| Detection first | 99.7697% | 100% | 16.9961% | 4% |
| Uniform, worse band first | 36.6691% | 50% | 50% | 100% |
| Uniform, mean first | 50% | 50% | 50% | 100% |
| [Arrokoth-style stagger](../../../comparison/) | 99.7652% | 100% | 0% | 4% |

The stagger is an adaptation of a published strategy. It ties the minimum station count. All five-position designs have miss upper bound 100%. At exactly six positions the allowed uniform arrays concentrate in one band. The regular-spacing constraint need not preserve the five-position solution when adding a sixth. [Exact rational scores and gap cells](array.json) are included for all methods.

## Reproduce without sending data

Run from the repository root with Python 3.12 or later. The two isolated readers need only the standard library. The optimizer uses floating point to propose candidates. The proof uses integer and rational inequalities. A fresh numerical search may choose different supporting planes within the certified brackets.

```sh
python3 -IB cadence/east/two_images/check.py
python3 -IB cadence/east/two_images/audit.py
p=cadence.east.two_images
python3 -B -m "$p.search"
python3 -B -m "$p.signed"
python3 -B -m "$p.array" --drop 68
python3 -B -m unittest -v "$p.test_design"
```

For the equal-time-spacing test only, a local reader accepts two signed components in integer millimetres. The numbers below are synthetic. Supply total hard bounds for the common and separate errors. The epoch and frame declaration identifies event 111934 at the two prescribed leads. Use a private local file with input redirection for any real values. Do not publish the input or its output.

```sh
printf '%s\n' '{"frame":"111934_signed_normal_at_900s_and_1800s","recent_mm":70000000,"earlier_mm":70000000,"common_mm":250000,"separate_mm":500000}' | python3 -B -m cadence.east.two_images.signed --stdin
```

The reader requires an unambiguous common sign. It retains every label and marks compatibility unresolved if it cannot certify a physically attainable component interval. It does not verify an observer, an instrument or a sky projection. Only use bounds that already include the unknown true epoch, exposure duration, time standard, distance, center definition, frame rotation and projection effects. Stop if a signed center or a hard uncertainty bound is unavailable.

**No field transfer.** All offsets here are abstract. The original nine-position proof still holds on its original domain. Neither array establishes actual geographical access, a calibrated signal response, separation from the primary, movement across a chord, a resolved star, or usable coverage. Even a resolved measurement would still require a fresh joint path and visibility calculation. The real [forecast](../forecast.json) has zero exclusions.
