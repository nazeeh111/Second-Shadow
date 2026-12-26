# Do the catalogue positions reproduce the printed event?

**They reproduce the angular separation. Neither position gives the published 1.08° bearing at 15:57:13 UTC under the specified proper-motion model.** Keep the [observing packet](README.md), the 15:54:45–16:00:15 UTC window for its stated region and **ABSTAIN**. Before travel obtain a local update with the provider's unrounded reference time, frame, angle definition and bracketing positions. No adjustment to a site or clock follows from the numbers here.

[Predeclared comparisons](https://github.com/nazeeh111/Second-Shadow/blob/8f3e6d3f213ac6f2db7cf09cd19750b785cff76a/cadence/east/direct-plan.md) · [Input reader](https://github.com/nazeeh111/Second-Shadow/commit/ea6070982fa65854c07a703c7c83cf10fc40e227) · [Numerical results](direct.json) · [Independent checker](check_direct.py)

A [later paired reduction](frame/) transforms both rays in the same system. It reproduces all eight coordinate bins for each stellar fit under one convention. It leaves the bearing unresolved at the printed time. The absolute discrepancy reported below still applies to the mixed-source comparison.

## Test of the illustrative position

We used the same asteroid, star, absolute second and printed bins as the [initial bearing test](bearing.md). The public [GaiaMoons page](https://gaiamoons.imcce.fr/occ.php?p=111934) and all four coordinates matched the earlier digest in both follow-up jobs. At that second the new central ICRF asteroid ray differs from [the preceding 15 s interpolation](horizons.json) by only 0.000752 milliarcseconds (mas). These evaluations share JPL79 and DE441.

| Astrometric star | Bearing using 15 s samples | Bearing using 1 s samples | Separation using 1 s (mas) | Time to interpolated minimum using 1 s (ms) |
|---|---:|---:|---:|---:|
| Printed position | 0.872532° | 0.872443° | 151.293939 | 41.825 |
| Constructed example | 1.081690° | 1.081601° | 151.603412 | 100.725 |
| Gaia DR3 fit | 0.760437° | 0.760349° | 151.648041 | 10.392 |
| Probable DR4 match | 0.802688° | 0.802600° | 151.685266 | 22.283 |

Only the constructed example keeps both directions, bearing and separation strictly inside the astrometric display bins. Its time to the minimum remains in the earlier conditional interval of 99.318–105.823 ms. That example was chosen for compatibility with rounded data. The actual catalogue rows supply different offsets. The display-bin test fixes the sampling epoch and makes no claim that a separate printed time has a given rounding convention.

The [catalogue replay](https://github.com/nazeeh111/Second-Shadow/actions/runs/51948013772/job/160613292906) checked the nine files and the previous regional summaries. For each release we projected its own position onto the east and north axes of the chart star, divided by the radial component and added elapsed Julian years times the reported proper motion. The RA component already includes the declination factor. We inverted that projection for the new directions. See the [DR3 fields](https://gea.esac.esa.int/archive/documentation/GDR3/Gaia_archive/chap_datamodel/sec_dm_main_source_catalogue/ssec_dm_gaia_source.html), [DR4 fields](https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_main_source_catalogue/ssec_dm_gaia_source.html) and [match definition](https://gea.esac.esa.int/archive/documentation/GDR4/Catalogue_consolidation/chap_cu9dr3xm/sec_cu9dr3xm_table_generation/).

| [Derived offsets](direct-catalogue.json) | Epoch | East (mas) | North (mas) | Projection on chart normal (km) |
|---|---:|---:|---:|---:|
| DR3 | 2016.0 | +0.291264 | −0.358288 | −0.56039 |
| DR4 association | 2017.5 | +0.178924 | −0.393984 | −0.62046 |

The last column independently recovers the earlier projections. We never recovered a missing component from those scalars. The catalogue fits share observations. A probable match may be wrong. This propagation omits parallax, radial velocity and binary motion. A mismatch of the central values cannot exclude a star or a companion. These fits have no independent votes.

## Separate frames

The [one-second Horizons job](https://github.com/nazeeh111/Second-Shadow/actions/runs/51948042909/job/160613380210) returned three [geocentric samples](direct-rays.json) from 15:57:12 through 15:57:14. We used observer quantities 1, 2 and 20. See the [Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html) and [input definitions](https://ssd-api.jpl.nasa.gov/doc/horizons.html). For an Earth-based observer the second quantity uses the true equator and equinox of date with the Horizons light deflection, stellar aberration and Earth orientation conventions. We requested airless coordinates. We used each sample in its own frame with that frame's printed star.

| Horizons minus published asteroid at the printed second | RA time (µs) | Declination (mas) | First segment normal | Second segment normal |
|---|---:|---:|---:|---:|
| Astrometric | −34.88 | +0.2764 | 0.723144° | 0.723402° |
| Apparent | −3,375.04 | +0.2856 | 0.876721° | 0.876722° |

The display half widths are 50 µs and 0.5 mas. Allowing another 0.12 µs and 0.0018 mas for the new rays does not change the classification. The apparent RA difference corresponds to −47.093 mas east at this declination. **The apparent RA fails this comparison.** Do not interpret the difference as a measured shadow shift. No calculation here transforms the star and asteroid together under a verified provider convention.

For a fixed star the sum of the two half-unit angular errors bounds the source-ray error by 0.0036 mas. We use 0.004 mas for separation. The orthographic vector has length at least the sine of 150 mas in these comparisons. The bearing therefore changes by less than 0.0016°. Even allowing this error, both catalogue bearings stay outside the printed interval while the constructed example stays inside.

For each of the four velocity normals, let $p_0,p_1$ be the 3D positions in km, $\epsilon$ the maximum error at one endpoint from its printed range and angles, and $\rho$ the sum of the star's coordinate half widths in radians. The displacement error projected onto a star basis is at most

$$
2\epsilon + \rho \lVert p_1-p_0\rVert .
$$

Only one basis change acts on the entire displacement. Its operator norm is bounded by the sum of the two axis rotation angles. Divide the displayed bound by the nominal projected displacement to bound the sine of the direction change. Each result is below the sine of 0.045°. The apparent transformation in Horizons does not bring either segment normal inside 1.075–1.085°. These print bounds omit orbit uncertainty, physical interpolation error and catalogue covariance. No software choice has been inferred from a matching number.

## Reproduction

The first two commands require the repository and Python 3.14. The second reconstructs Cartesian directions with 54-digit arithmetic, checks the same star through each trajectory and verifies the numerical margins. The remaining offline command includes negative controls for mixed sources, changed epochs, lost precision and accidental field credit.

```sh
python3 -B -m cadence.east.direct
python3 -B -m cadence.east.check_direct
python3 -B -m unittest -v cadence.east.test_bearing cadence.east.test_direct_inputs cadence.east.test_direct
```

To check external data again use the [ephemeris workflow](../../.github/workflows/ephemeris.yml) with `scope=rays` and [regional workflow](../../.github/workflows/region.yml) with `east=true`. These are manual, read-only checks. The regional job reads 967,194,504 bytes of catalogue products into a temporary workspace. Only the two derived offsets and check statistics are published. The Horizons reader allows a different response digest from a new request time but requires identical numerical rows and metadata. No observing location is sent.
