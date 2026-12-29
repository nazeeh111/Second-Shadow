# How much does the allowed grid affect a uniform array?

This is a retrospective sensitivity analysis. The original equal-pitch baselines and the two signed alternatives were already known. During the station loss review, a reader suggested a progression that uses [intermediate locations excluded from the 28-site list](../../../certificate.json). The interval-width argument and likely direction of the effect were understood before this comparison. There is no new field evidence.

Use the same two [restricted signed alternatives](../two_images/array.json), common ±1 km shift, closed 1 km cores, 5% worst-position limit, 4% stipulated complete-coverage bound and 100% bound if any gap remains. Count every telescope even if placed between the alternatives. Test five and six **distinct** equally spaced stations, optimizing the first position and spacing jointly. Retain the [earlier ranking objectives](../two_images/array.py) for the worse-band and mean-first cases. For a tie in the continuous problem give an attaining layout without selecting a preferred arrangement. Compare the original freely spaced, detection-first and staggered layouts against each relaxed optimum.

Use three placement domains.

1. The 28-point candidate list used for the earlier results.
2. All integer offsets between the smallest and largest of those candidates, inclusive.
3. Arbitrary real offsets. Include an exact upper bound independent of the numerical precision of a search. Where possible prove that a witness for this relaxation also lies between the extremes of the original list.

The [reserve counts](reserves.json) permit unequal spacing. They answer a separate question. For the uniform baseline ask how many stations are needed to cover both bands before any loss. Exhibit placements and prove minimality or report the gap on each domain. As a sensitivity test, also give the minimum for an equally spaced array to survive the loss of any single station without warning. Do not treat thirteen useful locations as a limit on the number of stations in the contiguous or continuous relaxations.

Check all claims independently. Mean scores use the pre-existing uniform component and translation assumptions and equal weights for the two alternatives. They never override a coverage gap. Keep the [field decision](../decision.md) at ABSTAIN. The alternative ranges are hypothetical. Resolving a planning comparison does not establish an accessible array, a detected moon, a measured path, observing conditions or negative evidence.
