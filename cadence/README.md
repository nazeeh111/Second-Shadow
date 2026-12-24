# Which follow-up has the most useful geometry?

**Of the three additional predictions, December 23 is the only one that overcomes a specific geometric blind spot by itself at every listed nominal period.** That result assumes each period is known exactly. A permitted alternative in a wider timing model hides the entire satellite on both dates for over 13% of initial phases. No number of telescopes on December 21 justifies a family exclusion.

[Pre-analysis plan](plan.md) · [Inputs](targets.json) · [Derivation](proof.md) · [All cases](results.json) · [Separate verifier](check.py)

**Update from the published chart.** The table and chart differ by 0.8 s on December 23. The greatest integer half-width certified for both is **744 s**. The [replay and visibility calculation](sky.md) also shows why the German geometry cannot be reused for that follow-up. See the [1,139 intersections](meridians.csv).

**30 December East Asia** · [Map, finder and private log](east/) · [Forecast and proof](east/decision.md). For GaiaMoons 111934 and DR3 3376075917951396096 use **15:54:45–16:00:15 UTC** within 23–25° N, 112–122° E and −100 to 4,000 m WGS84 ellipsoidal height. All 14 points are simulated. No array qualifies. One allowed branch has a geometric miss floor above 5% across its full radius range when the absolute line-of-sight pole cosine is at most 0.07. A null requires abstention. Keep the later India star and its clock separate.

**Two different stars on December 30** · The [same-day comparison](east/two.md) uses the published India chart midpoint for geometry alone. For every allowed circular orbit, some part of the companion must protrude throughout at least one whole window. The greatest common integer half-width is 1,221 s for nominal periods or 442 s for expanded periods. The favorable event can depend on the orbit. Even at the two central instants, strict separation of the disks can fail. No pair of null results qualifies by this calculation.

**23 December recording packet · [Closed without reports at the first check](field23/after.md)** · [Map and times](north.md) · [Separate field forecast](field23/plan.md). Within 43–45° N, 95–105° W and −100 to 2,500 m ellipsoidal height, the second star used 07:12:45–07:18:15 UTC. Keep the first [21 December check](../field/after.md) separate. No observer is confirmed.

## The four predictions

| Key | UTC reference in December 2026 | Star | Source |
|---|---|---|---|
| 0 | 21st, 00:38:16.2 | DR3 3378935816413954176 | [GaiaMoons 111926](https://gaiamoons.imcce.fr/occ.php?p=111926) |
| 1 | 23rd, 07:15:29 table, 07:15:29.8 chart | DR3 3379109745411574528 | [GaiaMoons 111927](https://gaiamoons.imcce.fr/occ.php?p=111927) |
| 2 | 30th, 15:57:13 | DR3 3376075917951396096 | [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934) |
| 3 | 30th, 20:37:30 | TYC 1340-02064-1 | [IOTA India chart midpoint](../epochs/chart.json) |

The first three events appear in the [GaiaMoons calendar](https://gaiamoons.imcce.fr/mainevent) checked December 14. The last is the separate [India prediction](https://iota-india.in/predictions/2026/december/2026-12-30-396-aeolia-tyc-1340-02064-1/) used in the earlier [two-night calculation](../epochs/). Event 1 has G=12.9, a predicted 1.9 magnitude drop and a 99% illuminated Moon only 19.3 degrees away. A brighter target does not guarantee usable photometry. These are geocentric times or an explicit midpoint convention. Use the [original field packet](../OBSERVE.md) for the first event. A [separate central US supplement](north.md) covers the second event and its different star. Its [map](../docs/aeolia23.html) and [printable log](../docs/aeolia23.pdf) show simulated references only.

## The result depends on the question

For each orbit we ask whether there must be **at least one event** during whose entire window some part of the satellite silhouette projects beyond the primary. The event may depend on the orbit. This is necessary for the stated geometric guarantee. A sliver outside the primary might still evade every usable recording.

* **Frozen family.** With the nominal periods and the complete radius intervals, events 0 and 1 guarantee an excess over the nesting threshold of at least 12.47 km in one window. This holds with the ±600 s analysis span enlarged by 180 s independently at each event. No other single addition suffices. A large companion example allows overlap at all four events, so wholly disjoint disks are a different question.
* **Period stress test.** Let each period vary continuously over its reported value plus or minus its quoted error. Keep that same period and initial orbit across all events. At 15.60985 h the first small GaiaMoons branch at 56.82 km admits a fully hidden initial phase interval of at least 13.58% across 0 and 1, even with the enlarged windows. These stress cases have no posterior weights or assigned confidence.
* **How many events?** Under that expanded period model all four are necessary among the listed schedules at ±600 s. At the original table time the refined proof establishes sufficiency up to a half-width of 745 s. At the chart time a new counterexample breaks that last second. An orbit at 12.49951 h supplies a nested instant at each of the four events with half-width 746 s. Thus at ±780 s even this weaker geometric goal cannot be guaranteed. This last example says nothing about the duration of nesting. The cutoff concerns fixed mathematical inputs. The [5 ms requirement](../OBSERVE.md) is a separate camera check.

For the independent check, a fresh reader recomputed the period intervals and independently located a second obstruction between 745 and 746 seconds. That is a computational review. No independent field data have arrived. All times and frequencies use a common elapsed-time convention. Real differential light time, evolving orbital elements, star binarity or ephemeris revisions require new bounds.

## Reproduction

From the root, run the search and then the independent checker. The latter works directly in period, using a different trigonometric calculation. The sixteen entries preserve duplicate catalog rows and both radius conventions. None are treated as additional observations.

```sh
python3 -m cadence.compare --check
python3 -m cadence.check
python3 -m cadence.precision
python3 -m cadence.visibility
python3 -m unittest cadence.test_schedule cadence.test_precision -v
```

In the machine record, angular separations in degrees, phase fractions, orbital projections divided by separation and possible period endpoints in hours use the integer scale of 10¹². Sample phases for the nominal counterexamples are explicit fractions of a half turn. Excess lengths are floored in millimetres to make reproduction exact. The printed inputs do not have millimetre accuracy. The outer period lists are necessary-condition intervals. Only explicit inner phase witnesses certify a miss-probability floor, and a missing witness carries no positive credit.
