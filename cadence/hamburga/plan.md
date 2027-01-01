# Screening the January Hamburga candidates

This is a prospective **screen for geometry only**. Keep all December decisions and outcomes unchanged. No star identifiers, station visibility, field reports or validated timing are available here for the January events. Do not promote a calendar minute to a station prediction. Make no contact or travel recommendation from this test.

## Inputs known before computation

Use the [GaiaMoons general calendar](https://gaiamoons.imcce.fr/), the two [Gaia DR4 tables](../../gaia/) with the same file hashes as the December work, and the [Gaia satellite analysis](https://arxiv.org/html/2612.04628v1). Prior checks included the listed dates and row values, an exploratory one-date estimate and the sizes and schema of both tables. The selection is deliberate. These are neither untouched outcome tests nor a complete event inventory.

The following five UTC marks are the date and minute inputs for (449) Hamburga in January 2027. They are a selected subset with magnitude at most 13.1, starting January 6. Freeze them before any ephemeris or pair search. For sensitivity, use every instant within four minutes of the printed minute. This consists of a nominal three-minute half-window plus a one-minute allowance. Neither interval is an independently established error limit.

| Label | January day | UTC | Listed region | G |
|---|---:|---|---|---:|
| A | 6 | 00:07 | East Asia | 11.9 |
| B | 6 | 05:40 | Europe and North Africa | 12.4 |
| C | 6 | 23:09 | Europe and North Africa | 12.1 |
| D | 10 | 23:08 | East Asia | 13.1 |
| E | 26 | 13:48 | North America | 10.2 |

Read both reported pole-conditioned scale branches, including errors, and every detection from the local verified files. Use the area-equivalent radius with the same density and albedo interpretation as before. Tabulate physical scales but work in ratios. Let s denote circular orbital radius divided by primary radius and k the ratio of satellite to primary radii. A printed separation supplies a test scale only. It never fixes a sky position.

## Families and tests

* For Hamburga keep both mean pairs (s, k), then expand each pair to its independent plus or minus one reported error box, with nonnegative k at most one. Test a constant mutual period shared between dates at the printed wobble period, plus or minus one reported error, and plus or minus the full printed confidence-interval field separately. The latter is a deliberately wide stress test. Use the precision in the input files. These rectangular scenarios are conditional hypotheses. They carry no fitted probabilities.
* Keep the rotation pole as a distinct coplanar interpretation. Also allow any constant orbital plane as a sensitivity family using the same scales. A free pole relaxes the physical-model assumption. Do not assign the catalogue's weight to that relaxation.
* A single epoch first faces a necessary test. With one uniform initial phase on a circular orbit and an allowed edge-on alignment, bound the probability that the entire satellite disk is inside the primary projection throughout the interval. Use the geometric disk model only. Report the loss with a fixed ray and when the rays are within 0.2 degrees of a common axis throughout. A probability strictly above 5% rules out a separate-dip exclusion for that model within that interval. A small bound does not certify a campaign. Keep the worst phase separate.
* For any two dates and **every** phase and pole, calculate the greatest allowable angle between sightlines that still guarantees a full interval of disjoint disks on at least one date. Minimize over both full windows and every common period continuously. Use strict separation, so equality fails the guarantee. Rank all ten pairs by this angular allowance for the two error boxes together under the widest period interval. Report the best margin and compare with a 5-degree hypothetical cap. Repeat for a 30-degree cap. Also report the whole-interval separation of the two brightest dates. Keep degeneracies or ties.
* If available, compare geocentric astrometric directions from a single [Horizons observer request](https://ssd-api.jpl.nasa.gov/doc/horizons.html) to the pair thresholds and the coplanar test. Include a 0.2-degree direction budget per epoch in these comparisons. Withhold those comparisons if retrieval or identity checks fail. The geocentric asteroid direction alone establishes neither a star identifier nor an event path. No signed satellite offsets are inferred.
* For a transfer test, join the two performance-verification tables by minor planet number and source ID. Apply the same **single-date necessary test** at nominal values and the fixed 240-second half-width and 0.2-degree allowance to every finite, detached, positive (s, k) mean pair for every matched signal. Keep a count of every unsupported branch. Separate object, row and combination counts. Do not reinterpret extrema as paired solutions. Neither frequencies nor derived class counts are population estimates.

Use deterministic error enclosures and an independent calculation. Check unit and sign conventions, missing branches, wraparound of the undirected axis, interior half-turn aliases and removal of an epoch. Keep explicit abstentions for missing source data, unresolved blends, sampling, loss and sensitivity. A single-date geometric lower bound concerns only the interval and hypotheses tested. The two-date result addresses overlap alone, with no implication of usable coverage, a second dip or a 5% field certificate.
