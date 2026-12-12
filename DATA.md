# Sources and reuse

The [MIT license](LICENSE) covers original Second Shadow software. Third-party catalogs, measurements, publications and charts retain their own terms. Cite the source data separately when publishing an analysis. No endorsement by any source is implied.

| Material | Origin and processing | Reuse and replay |
|---|---|---|
| Aeolia forecast | [GaiaMoons event 111926](https://gaiamoons.imcce.fr/occ.php?p=111926), JPL79. Numerical inputs in [event.json](event.json) transcribed from the event and its chart. | Use the source for the current prediction and original chart. Positions in the KML and CSV are simulations calculated here. |
| Gaia observations | [Gaia DR4](gaia/README.md), ESA and the Gaia Data Processing and Analysis Consortium, with national funding including the Gaia Multilateral Agreement institutions. [Derived scales](gaia/scales.json) give conditional conversions and checksums. The complete catalog matches are regenerated locally and excluded from Git. | [Gaia credits](https://www.cosmos.esa.int/web/gaia/credits) and [CC BY-NC 3.0 IGO](https://creativecommons.org/licenses/by-nc/3.0/igo/). The original tables remain with ESA. |
| Kalliope–Linus contacts and archival counts | Herald et al. (2024), [Asteroid Occultations V4.0](https://doi.org/10.26033/ehqs-jp27), NASA PDS. Projected endpoints, fits and counts computed by [archive.py](archive.py). | Download the original archive from [PDS](https://sbn.psi.edu/pds/resource/occ.html) for full replay. This repository omits the original archive, observer names and raw station reports. |
| Photometry | G. Margoti et al., [Quaoar occultation data v1](https://zenodo.org/records/21185812) and [paper](https://doi.org/10.3847/1538-4357/ae907e). | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The two 20230824 text files are unchanged. The additional [baseline clips](dips/transfer/clips.json) are selected, time-shifted and median-normalized. [Processing and tests](dips/README.md). |

For a reproducible citation, include the commit ID, event ID, the [frozen protocol](protocol.md), and the versions of the data products actually used. Independent observers retain control of their own recordings. Do not post personal coordinates, names, timing logs or unpublished video in a public issue.
