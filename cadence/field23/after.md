# (396) Aeolia on 23 December 2026

**ABSTAIN.** As of **24 December 2026 at 12:42:03 UTC**, this project had received no recording, contact measurement or coverage report for this event. The outcome is unknown. An empty intake carries no evidence against a moon. Field validation is pending.

The [December 23 forecast](forecast.json) covers Gaia DR3 3379109745411574528. The region, camera limits and 07:12:45–07:18:15 UTC interval apply to the [central US guide](../north.md). All 14 positions were simulated. No monitored telescope or confirmed field station is implied. The [December 21 check](../../field/after.md) concerns another star. Both expired intervals retained zero submitted rows on this check.

## Evidence and decision

The [plan](plan.md) preceded the [regional checks](history.json). The [forecast commit](https://github.com/nazeeh111/Second-Shadow/commit/dbbc3616bf6aeeeb4bb823ca6e506e44e5cbddd1) triggered a [successful public replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/50711252757) at 02:00:47 UTC on December 21. The [subsequent guide update](https://github.com/nazeeh111/Second-Shadow/commit/deb24898470ed887d69b2602ebd93ba67b9784f0) embedded the styling. The forecast, time and contact templates agree byte for byte at both revisions. The [new receipt](after.json) preserves their hashes, the [workflow fields](published.json) and the re-evaluated decisions.

| Test on the supplied files | Result |
|---|---|
| Verified usable recordings | 0 |
| Independently audited two-contact records | 0 |
| Primary midpoint residual | Undefined |
| Observing duty and sensitivity | Unknown |
| Upper probability of zero detections with no usable observations | 100% |
| Exclusions, including combinations with December 21 | None |

The timing template fails the start, end, minimum length and integrated duty checks when empty. Its reported digest is for this public blank template only. We have no basis for estimating the frequency of false exclusions or testing whether a dip occurred. The independent [geometric bound](decision.md) still prevents a family-wide exclusion even for perfect coverage.

The [inspected revision](https://github.com/nazeeh111/Second-Shadow/tree/deb24898470ed887d69b2602ebd93ba67b9784f0) had no additional supplied files or private return folder. The project had no issues and only the two merged changes from December 14. This describes the project's available data. A public listing cannot establish the local observing interval, sensitivity, detector response or clock. Reports held elsewhere or submitted later remain possible.

## Separate catalogue check

On 24 December at about 12:45–12:49 UTC the public [SODIS](https://sodis.iota-es.de/) table displayed 16,324 entries. The name search for Aeolia showed one match dated September 17. Text searches for 2026-12-21 and 2026-12-23 returned 13 and two entries respectively. Neither set showed the target. These live filters cannot rule out a late, unlisted or differently named observation. [IOTA Hub](https://iota-hub.com/) presented a sign-in page. The [campaign notice](https://iotaoccultations.groups.io/g/main/topic/122638101) also points observers to [OccultationPortal](https://opop.obspm.fr/). We have no access to private reports. No submission or contact was made.

## Replay and late evidence

From a checkout with Python 3.11 or later, run

```sh
python3 -B -m cadence.field23.after
python3 -B -m unittest -v cadence.field23.test_after
python3 -B -m field.after
```

Use `python3 -B -m cadence.field23.after --history --live` from a full clone with GitHub CLI access for a separate history and online comparison. The offline check does not independently attest a server timestamp or monitor private intake.

Keep any late reports and exact locations private. Preserve the original recording, dropped frames and clock evidence. Make a separate dated check with the [timing log](../north.md) and the [December 23 contact reader](decision.md#use-the-timing-data-privately). Refer all candidates and ambiguous features for independent reduction. Do not convert non-receipt, cloud, unverified clocks or an isolated primary into evidence against a satellite. Keep the first receipt unchanged.
