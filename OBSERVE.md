# Aeolia observer guide

**21 December 2026 UTC · Exploratory observations only.** Every proposed point is simulated. No access, team, instrument or weather clearance has been confirmed. A null result cannot reject the frozen family. The nominal GaiaMoons track follows the system barycentre. The frozen primary forecast assumes negligible reflex motion. Preserve it for scoring and check for an updated ephemeris before travelling.

**Before signal review** save the [offline timing checker](https://nazeeh111.github.io/Second-Shadow/frame-check.html). Select the window and load the [private frame log](field/clock/). Keep the file and its commitment private. An interrupted log cannot support a null result. The checker does not search for dips.

**Before travel** compare the [current prediction](https://gaiamoons.imcce.fr/occ.php?p=111926) with the [public page check](track/README.md#before-observing). Run `python3 -B -m track.freshness --chart` at the project root. If it fails, pause and review the new prediction. A match verifies the event page only. Check the live map, local time, source identity, instrument and access independently.

**Eastern US observers** can consult a [separate timing supplement](regional/) and [printable log](docs/us-east.pdf). The projected crossing for the specified US box occurs later than the German recording. The target fails the study’s 30° altitude screen throughout the US interval. Keep any exploratory US record separate. No US deployment is recommended.

[Print the two-page sheet and private run log](docs/field-sheet.pdf) · [Generate a private finder](field/README.md#replay-and-local-acquisition)

[Download the project](https://github.com/nazeeh111/second-shadow/archive/refs/heads/main.zip), extract it and open **observe.html** in a browser. It includes both transects, alternative sites and nominal local UTC times. Import [map.kml](map.kml) in a GIS for terrain. The [site list](sites.csv) also includes comparator locations.

| Field | Frozen prediction |
|---|---|
| Star | Gaia DR3 3378935816413954176, G 13.8 |
| ICRF | 06h 39m 06.4170s, +21° 31′ 03.839″ |
| German transects | Rehearse by 00:16, record from **00:36:00 to 00:40:01 UTC** |
| Nominal local crossing | Around 00:37:46 UTC, depending on site |
| Geocentric closest approach | 00:38:16.2 UTC |

**Geocentric check, December 17 UTC.** [JPL Horizons still reported JPL79](track/README.md). Across the track, the formal orbit ellipse alone projects to a 1.44 km semi-width. The DR3 and probable DR4 star fits give closest approaches 3.85 km apart under linear extrapolation. No fit clears an observing site. Keep the full UTC recording interval. Do not apply any of these numbers as a station correction.

**Stellar identification warning.** The regional DR4 check found a flagged candidate about 0.42″ from the probable match at catalog epoch. A separate optical source is listed near 2.59″. Verify the field, sky orientation and relative flux with fresh images and multiple apertures. An ambiguous step cannot be counted as a negative. [Inspect the catalog evidence and limitations](field/README.md).

1. Recheck [GaiaMoons](https://gaiamoons.imcce.fr/occ.php?p=111926), the star field, the [IOTA planning feed](https://occultations.org/observing/software/ow/) and actual ground access. Recalculate for any site change or prediction update. B is an alternate for A at the same nominal offset. Clouds can affect both.
2. Test tracked video in the actual field. Target at least 40 Hz, 20–25 ms exposures, ≥90% duty per pair of adjacent frames, S/N ≥10 per frame and verified UTC mid-exposures accurate to 5 ms or better. At exactly 40 Hz, expose for 22.5–25 ms. A 20 ms exposure requires at least 45 Hz. Allow margin above 40 Hz when timestamps have variable error. Verify actual shutter duty and check latency before and after. Run a [private full-window rehearsal](dips/disc/README.md#private-camera-rehearsal) and [check continuous arrival coverage](dips/sweep/camera.md) on the same quiet clip. These are screening targets. Measure recovery on actual recordings.
3. Save original frames, timing logs, finder image, calibration data and every interruption. Preserve ambiguous dips for independent review. Never convert cloud, missing frames or an unresolved blend into a clean negative.
4. Make a private copy of [coverage.csv](coverage.csv). Follow the [return contract](RUN.md#observer-returns) and run `python3 planner.py returns.csv`. No data are uploaded. The family verdict remains **ABSTAIN**.

After independent reduction, [score the primary midpoint privately](field/primary.md). Keep all contacts, station details and logs private. The separate observer return is still required to evaluate actual coverage.

[Check the frame log offline](field/frames.md) before opening the target photometry. Save the time codes and commitment privately, then compare them with the return after independent reduction.

Set quality and recording criteria before looking for dips. Preserve the quality mask and all flagged frames. If a station was discarded because of its signal, or the reason for a loss is unclear, abstain and request independent review. Any candidate or ambiguity vetoes a null. The [aggregate return check](RUN.md#quality-mask-and-attrition) suppresses individual coordinates and gives no conditional credit by default.
