# Gaia DR4 evidence for (396) Aeolia

Downloaded 2026-12-12 UTC from [ESA, performance verification](https://cdn.gea.esac.esa.int/?prefix=Gaia/gdr4/Performance_verification/). Both complete Parquet files match the separate ESA MD5 listings. [scales.json](scales.json) contains the source URLs, hashes, derived scale conversions and a digest of the full extract. Download the two original Parquet files from those URLs to this directory first. From the repository root with Python and DuckDB (1.4.3 originally, rechecked on 1.5.6 and 2.0.1), run `python3 gaia/extract.py --check`. This regenerates and checks the complete extract in memory including embedded VOTable units, identifiers and every row matching MPC 396. Omit the flag to keep a local copy in the ignored `gaia/aeolia.json`. IDs remain decimal strings to avoid double precision loss. No cuts on signal quality.

The [detections](https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_detections/) have two matches out of 1,200. Wobble periods are 7.088 ± 0.030 and 14.293 ± 0.392 h, with amplitudes 0.456 ± 0.067 and 0.425 ± 0.114 mas. Do not phase-connect them. The first raw p_value is 39.74, outside [0,1]. Neither this field nor a rounded zero on the second row is used for odds.

The [physical model](https://gaia.aip.de/metadata/gaiadr4/astrometric_satellite_phys_model/) has one matching row out of 719, both tables sharing source −4284963336. Weight 1 counts merged solutions. Its ecliptic rotation pole (133°, +17°) can constrain the orbital plane **if** coplanarity holds. No event phase is supplied. The two intervals below belong to the same model. They are not one per detection window.

| Branch | Separation / primary radius | Satellite / primary radius | Conditional primary radius (km) | Satellite diameter (km) | Separation (km) |
|---|---:|---:|---:|---:|---:|
| 1 | 4.32 ± 0.63 | 0.1481 ± 0.0493 | 19.50 | 5.78 | 84.25 |
| 2 | 5.23 ± 0.80 | 0.9173 ± 0.0445 | 14.53 | 26.65 | 75.98 |

The [Gaia analysis](https://arxiv.org/html/2612.04628v1) uses a surface-equivalent diameter and assumes equal density and albedo. Taking the assumed radius 19.715 ± 0.275 km as area-equivalent gives primary radius R = 19.715/√(1+k²), satellite diameter 2kR and separation sR. If 19.715 km instead describes the primary alone, branch 2 scales to 36.17 and 103.11 km respectively. Retain the convention when modeling primary overlap. These are plug-in scales. The catalog errors supply neither joint support nor credible bounds. All min/max entries for this object are null. Neither orientation on the sky at occultation nor branch likelihoods follow from these numbers.

Data from ESA Gaia, processed by DPAC with national funding including Gaia Multilateral Agreement institutions. See [Gaia credits](https://www.cosmos.esa.int/web/gaia/credits) and [CC BY-NC 3.0 IGO](https://creativecommons.org/licenses/by-nc/3.0/igo/). The extract selects rows and adds the conditional conversions.
