# First return check for (396) Aeolia in East Asia

**No exclusion. The outcome is unknown.** At 16:56:12 UTC on 30 December 2026, the project had received no recording for the 15:54:45–16:00:15 UTC window. The project intake directory was absent. The public contact, frame and roster files were blank forms. A separate check of the project's GitHub issues and pull requests at 16:56 UTC found only two closed pull requests from 14 December, both without comments. This is a dated account of intake here. Observations elsewhere and late submissions remain possible.

[Machine-readable check](after.json) · [Frozen forecast](https://github.com/nazeeh111/Second-Shadow/commit/eafda3bf10d66ea8a1431b6cabec4f92be541cbc) · [First successful replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/51595799638) · [Forecast packet](../../docs/aeolia30.zip)

| Quantity | At this check |
|---|---|
| Event and star | [GaiaMoons 111934](https://gaiamoons.imcce.fr/occ.php?p=111934), Gaia DR3 3376075917951396096 |
| Confirmed camera roster | None supplied |
| Admitted recordings and credited seconds | 0 and 0 |
| Primary timing residual | Undefined |
| Secondary dip | Unknown |
| Upper bound on missing a secondary with the credited data | 100% |
| Models excluded | None |
| False exclusion rate | Undefined |
| Independent field validation | Pending |

## Why the upper bound is 100%

No exposures entered this decision. Detection in the credited set was impossible for every model. Neither a clean interval nor an observed absence of a secondary can be inferred. The 330 seconds in the timing check are the **requested** duration. The empty timing form fails start, end, duration and integrated duty tests. Its digest identifies a template. The empty roster fails reconciliation. A count of zero reports does not establish how many observers attempted the event.

The [pre-event decision](decision.md) had a separate reason to abstain. Even ideal observations could merge two dips for more than 5% of allowed phases in a retained geometry. That lower bound on missed detections and this check's 100% upper bound with no credited observations answer different questions.

## Replay the intake calculation

The [recorded GitHub history](history.json) places the forecast on 24 December. The original successful run ended at 13:36:31 UTC that day. The checker verifies the forecast, original forms, [revision at intake](https://github.com/nazeeh111/Second-Shadow/commit/a21853f9064f152ca1681257a3341b33e0680acc), dates and public calculations. These records cannot establish the contents of another observer's files or prove a global absence of observations.

From the project root with Python 3.12 or newer run

~~~sh
python3 -B -m cadence.east.after
python3 -B -m unittest -v cadence.east.test_after
~~~

Add `--history` to the first command in a full Git checkout. Add `--live` with authenticated GitHub CLI access to compare the nine public runs. Neither mode scans personal folders.

## If a return arrives later

Keep the original timestamped frames and logs private. Identify the star and event first. Preserve survey, timebase, integration, dead time, exposure quality and sensitivity evidence. [Match each report to its clock](reconcile.md) using a separately dated roster and explicit missing cameras. Never replace this snapshot or count cloud, gaps or unsupported nondetections. Refer any candidate, ambiguity or clock conflict for independent reduction. A primary chord can inform a timing comparison even when a secondary exclusion remains impossible.
