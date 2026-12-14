# Which light is being occulted?

**Verify the field before taking a null seriously.** The [two-page sheet](../docs/field-sheet.pdf) lists simulated stations only. A nearby DR4 candidate has unreliable photometry and astrometry. Its presence, motion and flux in an observer's aperture require verification. Keep the original reference direction and the [frozen no-exclusion decision](../forecast.json).

## What the data establish

The two [TAP attempts](access.md) failed. We registered a [regional fallback](bulk.md) and used the public ESA file listings and checksums. The [first download](https://github.com/nazeeh111/Second-Shadow/actions/runs/49272433562) verified five files and exposed an incorrect use of the tangent-plane routine on distant objects. Filtering on the sphere first fixed that error. The [regional replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/49273314529) used all five identical objects. A [second calculation](https://github.com/nazeeh111/Second-Shadow/actions/runs/49277060808) read the three regional pair products too. It verified spherical membership, photometric ratios, linear positions and formal error propagation by separate calculations.

| Check | Regional input rows | Selected |
|---|---:|---:|
| DR3 GaiaSource | 515,894 | 279 within 180″ |
| DR4 GaiaSource | 1,653,455 | 307 within 180″ |
| DR3 to DR4 neighbourhood | 1,618,128 | 2 links to the original ID |
| DR4 multiplicity | 92,915 | 1 row |
| Resolved pair and supplement | 15,982 and 5 | 0 involving either candidate here |
| Optical pair | 6,039 | 1 involving the probable association |

This is an ID partition and can omit sources. The numbers do not establish complete cone coverage. [DR3 data](https://gaia.aip.de/metadata/gaiadr3/gaia_source/) reproduce RUWE 2.58 at forecast precision. The target has nonzero multiple-peak fraction. RUWE alone cannot identify a second star. We followed every [neighbourhood association](https://gaia.aip.de/metadata/gaiadr4/dr3_neighbourhood/) using integer IDs. Only one is marked probable. The two [DR4 main-table](https://gaia.aip.de/metadata/gaiadr4/gaia_source/) positions are separated by about **0.416″ at catalog epoch**. Both use source-environment astrometry. Formal DR4 secondary errors have documented problems. See [Harrison et al. (2026), §4](https://arxiv.org/html/2612.03779v1).

The [multiplicity list](https://gaia.aip.de/metadata/gaiadr4/nss_multiplicity/) names a different source from the close candidate. The [optical-pair table](https://gaia.aip.de/metadata/gaiadr4/optical_pair/) is for apparent alignments and links the probable match to a source about **2.588″** away. Neither result identifies a bound stellar binary. Nothing in these stellar checks places a moon on the sky. See [aggregate results](associations.json) and [the comparison rules](pair-plan.md).

The [identifier replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/49278724258) verified four further products. The multiplicity and optical tables name **the same third source**. Its GaiaSource separation differs from the optical table by 0.837 mas. We kept both values. The [source-environment table](https://gaia.aip.de/metadata/gaiadr4/gaia_source_environment/) places the two close candidates under the same parent. The [cross-match](https://gaia.aip.de/metadata/gaiadr4/all_source_match/) ties one component to the original parent. Their environment and consolidated linear positions agree at the displayed precision, as expected for estimates from the same analysis. Neither is an independent confirmation.

The [unconsolidated astrometry](https://gaia.aip.de/metadata/gaiadr4/all_source_astrometry/) for the probable source is marked unreliable. The corresponding linear projection differs from its consolidated fit by 1.493 mas in two dimensions and +0.630 km across track. The other close component has no independent solution in the selected original astrometry rows. See [all retained alternatives](environment.json). The twelve regional files contain no local, passband-specific determination of which light will disappear.

## How much could it matter?

At 2.2023 au, one mas corresponds to about 1.597 km or 0.110 s of along-track motion at 14.50 km/s. Linear propagation of the probable match gives a cross-track projection of +3.52 km relative to the rounded reference direction. The corresponding DR3 projection is −0.32 km. The calculations share observations and omit parallax, acceleration, binary motion, apparent-place corrections, observer displacement and correlated systematics. **Do not apply the difference as a correction.**

The close pair's catalog vector projects onto scales of 243 km across and 43 s along. Extrapolating the two catalog proper motions gives about 80 km and 36 s instead. These are illustrative absolute scales. The change itself illustrates why neither is a reliable position or timestamp. Do not cut, shift or add a dip search window using these values.

| Ideal radius about probable match | Additional entries | Sum of other G flux / target |
|---:|---:|---:|
| 1″ | 1 | 0.028101 |
| 3″ | 2 | 0.052439 |
| 10″ | 3 | 0.076230 |

If the nominal 1.3 mag drop represented all the stellar light in a 1″ aperture, and G ratios applied to the recording, obscuring the faint candidate alone would remove about 1.9% of the combined baseline. This is well below the detector's 18% average-depth cut in the absence of noise. The ratios have no calibration in the actual passband. Compare a fresh high-resolution image and light curves from multiple apertures. Any possible blend, double step, alternative source or unresolved timing is reason to abstain. The [blinded follow-up](../dips/red/README.md#which-star-disappeared) localized every bright-source trial and no faint-only trial at the tested apertures on previously studied noise blocks. This gives no performance guarantee for December.

## Replay and local acquisition

Use Python 3.14. The first commands are offline. The later ones require DuckDB 1.4.3 and the public ESA source objects. Use a private working copy and allow several GB of storage. Do not share raw catalogs, finding charts, private station data or completed log sheets.

```sh
python3 -m field.handout
python3 -m field.recheck
python3 -m field.check
python3 -m unittest field.test_manifest field.test_diagnostic field.test_pairs.Geometry field.test_finder field.test_check
python3 -m pip install duckdb==1.4.3
python3 -m unittest field.test_pairs field.test_regional field.test_environment
python3 -m field.regional --fetch --check
python3 -m field.pairs --fetch
python3 -m field.environment --fetch
python3 -m field.finder
```

The local finder is `.work/target/region/finder.svg`. It uses only the original five objects and can be built directly with `python3 -m field.finder --fetch`. The left view spans four arcminutes and the right ten arcseconds. Positions are catalog-epoch positions. East is left and north is up. Rings on the small field have radii 1″ and 3″. The display does not establish star identity, epoch correction, depth or camera orientation. Do not distribute it. The synthetic test uses unrelated positions.

To regenerate the two-page field sheet use `python3 -m field.handout --write` with Poppler and Tectonic or pdfLaTeX. It checks all 18 map URLs, coordinates, UTC labels and the two-page limit. PDF bytes can depend on the TeX installation. The checked-in receipt covers the delivered PDF and exact generated TeX.

**Attribution.** Derived from ESA Gaia data processed by the Gaia Data Processing and Analysis Consortium (DPAC), funded by national institutions including those in the Gaia Multilateral Agreement. [Mission credits](https://www.cosmos.esa.int/web/gaia/credits) and [CC BY-NC 3.0 IGO](https://creativecommons.org/licenses/by-nc/3.0/igo/). Derived quantities use the [declared projections and aperture sums](plan.md). The project's software license does not grant rights over third-party data.
