# Which light enters the aperture on December 23?

[Registered comparison](plan.md) · [GaiaMoons 111927](https://gaiamoons.imcce.fr/occ.php?p=111927) · [First retrieval](https://github.com/nazeeh111/Second-Shadow/actions/runs/50706445133/job/156466924763) · [Numerical record](stellar.json) · [Clock and map](../north.md)

The northern US recording targets **Gaia DR3 3379109745411574528**. This is a different star from the 21 December target. A local connection to ESA failed before any source row could be read. The project’s public runner verified all eight previously identified regional products against their inventories and digests before reading the new field. It found one probable DR4 association. Neither release had another source within ten arcseconds in the selected regional data. The nearest other entries were about 21 arcseconds away. No blend is cleared. Inspect the actual field and preserve comparison-star and sky measurements, especially with the nearly full Moon 19.3° away.

| Diagnostic | DR3 | DR4 probable association |
|---|---:|---:|
| Regional source rows | 515,894 | 1,653,455 |
| Inside 180″ of the published direction | 284 | 311 |
| Nearest other field entry at catalogue epoch | 20.98663″ | 20.99201″ |
| RUWE | 1.216 | 0.972 |
| Linear cross-track scale relative to the published ICRF direction | −0.62330 km | −1.96685 km |
| Formal projected standard deviation | 0.45783 km | 0.06293 km |

The difference of the two rounded projections is **1.34355 km**. The calculations share an epoch, chart orientation, distance and overlapping Gaia data. Use the discrepancy to assess sensitivity. Do not adopt it as a site shift, combine the formal errors as independent measurements or use it to assign a position to the moon. The projected star fits omit annual parallax, unresolved orbital motion and frame systematics. The field `cross_relative_to_chart_km` uses the table’s proper-motion-adjusted ICRF direction as its origin. The apparent chart direction is for the Earth projection.

In each release the ideal 1″, 2″, 3″, 5″ and 10″ apertures contained no additional identified source. Entries outside the regional ID partition, missing sources and unresolved stars remain possible. The [neighbourhood](https://gaia.aip.de/metadata/gaiadr4/dr3_neighbourhood/) partition contained 1,618,128 links. We searched both roles in 15,982 resolved-pair, 5 supplementary and 6,039 optical-pair records. None involved the linked target. The multiplicity partition contained 92,915 rows and no entry for this association. Those counts describe these exact files. A missing association or a reassuring fit statistic cannot establish singleness or sensitivity.

## Replay

```sh
python3 -IB cadence/field23/verify.py
python3 -B -m unittest -v cadence.field23.test_stellar.Scalar
```

For source replay, use Python 3.14 with DuckDB and an empty or already verified project cache. The [manual regional job](../../.github/workflows/region.yml) uses `followup=true`. The first command below can download about 760 MB. It never sends observer data. The second reads the retained local objects with a wider initial declination cut, a different spherical distance and a separate projection and covariance calculation. It checks for pairs in both roles.

```sh
python3 -B -m cadence.field23.stellar --fetch
python3 -IB cadence/field23/verify.py --inputs .work/target/region
python3 -B -m unittest -v cadence.field23.test_stellar
```

### Replaying both software versions

The original [retrieval](https://github.com/nazeeh111/Second-Shadow/actions/runs/50706445133/job/156466924763) and [verification](https://github.com/nazeeh111/Second-Shadow/actions/runs/50707192659/job/156469279330) used a reader specific to event 111927. After the return check we parameterized that reader for a second star. The previous Git history test then compared both original files to the changed source and failed.

The [first repeat](https://github.com/nazeeh111/Second-Shadow/actions/runs/51592645735/job/159461555073) and [clean repeat](https://github.com/nazeeh111/Second-Shadow/actions/runs/51606490010/job/159507796731) used the shared code for 111927. All four jobs report the same [eight file identities and numerical result](checksums.json). Only the nine checksum lines per job are preserved, in sorted order. Their 763,066,165 input bytes are counted once. The second reader, the aggregate, the observation templates and the frozen forecast remain unchanged.

From a full clone, `python3 -IB cadence/field23/history.py --history` checks the two original revisions against their original code digest, the two later revisions and current source against the shared code digest, and the common result against both. While GitHub retains the records, add `--live` to compare workflow identities, times and the specific successful steps. The public checksum lines can be compared to the linked job logs. These post-event software tests add no field evidence. The [dated intake](after.json) uses the earlier record alone.

Use of these products follows the [Gaia data credits and source terms](../../gaia/README.md). Only derived diagnostics and file identities are included here. The underlying data are from the European Space Agency Gaia mission and the Gaia Data Processing and Analysis Consortium.
