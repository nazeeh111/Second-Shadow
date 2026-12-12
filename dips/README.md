# Blinded injections into recorded photometry

**Development evidence only.** Rerun `python3 trial.py` here (stdlib, tested with Python 3.14). Per-trial scores (generated locally in `scores.csv`) and [cell results, inputs and hashes](report.json) cover 10,240 synthetic dips and 13 uninjected 20-second controls. Zero alarms on those controls cannot establish a field false-alarm rate. A wrong-time detection counts as a miss.

| Diameter (km) | SOAR central | Silla central | Silla at 0.9 radius | Silla central, half light |
|---:|---:|---:|---:|---:|
|4.30|0|231|15|3|
|4.80|0|246|29|4|
|5.78|2|242|64|8|
|26.66|256|256|239|255|
|38|256|256|256|256|

Each entry is recoveries out of 256. Full target light unless specified. The 5.78 and 26.66 km trials were added with a separate seed after the initial three sizes. The detector remained fixed.

The [circular diffraction audit](disc/README.md) uses paired draws on these same recordings, checks an independent area integral and provides a private camera rehearsal. It leaves the original experiment unchanged.

## Provenance and selection

The two unmodified `.txt` files are from G. Margoti et al., [Quaoar occultation light curves v1](https://zenodo.org/records/21185812), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), 24 August 2023. See the [observing paper](https://doi.org/10.3847/1538-4357/ae907e). To re-extract, run `python3 extract.py /path/to/Quaoar_paper.zip 20230824_SOAR.txt 20230824_Silla.txt` and compare SHA-256 with report.json. Complete member sizes and CRCs checked during download. Full 572.5 MB ZIP subsequently verified against Zenodo MD5 420a1e9435d569a600c195d39d87dce8. Both members also match byte for byte. These particular files contain three comma-separated columns. Use time differences in seconds and target photometry, excluding the ghost column. Their time zero is local to each series, unsuitable for absolute UTC claims.

Selected for cadence contrast and accessible off-primary baseline. Drop ±45 s around each original event and split each side into complete 20 s blocks. Require at least 18 samples and no gap above 1.2× median cadence. All retained blocks enter the blank test once. SOAR contributes four blocks at 1.000 s cadence and Silla nine at 0.101 s. Condition on these fixed segments, preserving trends and noise by adding deficits to median-normalized measurements. No independent skies, new weather, photon resampling or actual Aeolia observations.

## Experiment and limits

Each injection draws a block uniformly with replacement and center uniformly from 3–17 s. Speed 14.5 km/s, distance 2.2023 au, drop 1.3 mag. Half light means only one equal stellar component occulted. The [SORA modeling discussion](https://sora.readthedocs.io/latest/guidelines/lightcurve.html) informs our independent 1D opaque-strip approximation. Integrate Fresnel amplitudes across the chord via Babinet, average intensities at 550 and 700 nm and blur by a three-point projected source of 0.10 km extent. Assume exposure equals median cadence. Halving both numerical steps changed sampled exposure-integrated unit-depth deficits by at most 0.00326 in the diagnostic grid. This comparison gives no rigorous bound on the profile or recovery rate. Curved limbs, response bands, tails beyond 12 Fresnel units, edge-on grazing diffraction, stellar sizes and actual shutter behavior can change results.

The shuffled challenge enters a separate isolated Python process as timestamp and flux arrays only. Its box search picks one maximum above six robust nominal noise units and 18% depth, minimum two frames. Nominal scores ignore autocorrelation. Match the peak within the maximum of one cadence, 0.1 s and 20% chord duration. This is algorithmic blinding. Seeds are public for replay. Simultaneous one-sided 95% Clopper–Pearson lower limits use Bonferroni over all 40 cells and cover only random placement on these fixed recordings under IID sampling. They do not certify a future telescope. Use actual instrument baselines, masked outages, measured latency, primary and double-star alternatives, complete search windows and independent evaluation before assigning any field sensitivity.

## Transfer to different nights

The [transfer protocol](transfer/protocol.txt) froze detector and injection code before additional scoring. Some filenames and early samples had been seen in format checks. Run `python3 transfer.py` here to re-evaluate the saved segments or append the official ZIP path for re-extraction. The complete ZIP supersedes a preliminary partial inventory. The extraction uses every matching five-column tab-separated member under the single-underscore naming rule. The saved derivative [clips](transfer/clips.json) retain the first qualifying baseline normalized to its median, with source member digests. No tuning from this exercise.

Of 45 input files, 11 series from seven other dates qualified for this stress test. In [the replay](transfer/results.json) only 17/1,408 small and 388/1,408 large injected signals were matched. One of 11 controls triggered. The contaminated series alone accounts for 13 small matches, so accidental coincidences can inflate recovery. A naive rejection on every miss would falsely reject 1,391 and 1,020 injected cases respectively. Repeated clips and possibly related stations preclude treating the counts as independent sky trials. The analysis gate abstains throughout since no series establishes coverage of an Aeolia layout. These data test detector portability only.
