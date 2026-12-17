# Paired candidate transfer on six unscored ground recordings

## Commit before scoring

This completes the [selection plan](plan.md). The [time and quality masks](masks.json) were made public [before opening the signal field for this experiment](https://github.com/nazeeh111/Second-Shadow/commit/287f893a32b416b4c03effb095c5f8dcd5417cce). The timing job acquired all tables and decoded columns 1, 7, 8, 14 and 15 only. Timing, quality, geometry and the earlier detector studies are known. Those include the [spacecraft pair test](../gaps/plan.md). The new brightness series have not been inspected in this study. Archive authors and other readers can know them. Nothing here revises the issued occultation forecast.

**Question.** Does a second nonoverlapping peak recover injections displaced by the strongest feature in a 241 s window, and what review burden does it add? The comparison uses one executable on the very same traces. It can move a report from the wrong time to a candidate at the injection time. By construction it cannot recover a trace with no returned peak.

## Population and shutter

Keep all 87 passing blocks in the [fixed 11-table census](labels.json), including unaltered controls from every block. There are six eligible tables from six different events. The other five have no estimate. All survivors have a maximum time step at most 25 ms. Keep the exact sample midpoints in integer microseconds relative to the first sample. Retain any extra tail inside a passing block. Use a centered rectangular exposure of one **nominal** table interval for each sample. In these blocks every step is at least that interval. This is a transfer assumption. Durations, dead time, absolute epochs and target stability remain unverified.

Use column 4, Normalized Signal, divided by its block median. Keep fluctuations, off-center alarms and negative individual values. No smoothing, detrending, outlier rejection, station pooling, interpolation or resampling. If any eligible block has an invalid or missing signal, a special value, a nonpositive median or a normalized magnitude above the detector input limit, record the offending block and withhold both rates for that whole table. Retain the original placement schedule and error allocation for the other tables. No replacement is allowed. A bad checksum, changed mask or failed algorithm check invalidates the run.

For each injected trace subtract a synthetic deficit. Use the fixed [circular disk model](../disc/README.md) with projected speed 14.5 km/s, distance 2.2023 au, moon diameter 4.30 km and impact 1 km. Use the fine finite-star profile averaged at 550 and 700 nm with its integral truncated outside two seconds on either side. Average over each nominal exposure. Multiply by $q(1-10^{-0.4(1.3)})$ for $q=1$ and $q=1/2$. In the latter case only one of two equal-light components disappears. One dip is injected. There is no simultaneous injected primary. These optical waveforms are placed on 2,200 nm ground noise. They do not predict the sky at those observatories or reproduce shot-noise changes.

## Fixed sampling and blinded scan

Use Python 3.14 Random(3962026121711). Traverse the eligible tables in lexicographic key order. Within each, first append the controls in ascending block order. Then, independently with replacement for each of 4,096 draws, choose a block uniformly from that table's ordered eligible blocks and an integer center uniformly in [3,000,000,238,000,000) microseconds. Append the two injections at the same block and time, first full then half light. Shuffle a list of all serial indices once with the same generator. This gives 49,152 injected traces and 87 controls over 3,080,875 eligible recorded samples. These are randomized placements on six recordings, not independent nights.

Use the unchanged [isolated scanner](../gaps/boxes.c) and [reference reader](../gaps/peaks.py) from [the earlier registration](https://github.com/nazeeh111/Second-Shadow/commit/c435922b0c993a4dd3b950e85bcb1bc8e9a51f7d). Only relative sample times and normalized flux go down the pipe. The scanner sees neither the trial number nor labels. The seeds and methods are public. Blinding is algorithmic. Preserve the original widths, thresholds and tie handling. After finding a strongest box, scan for a disjoint second box at least 300 ms away in center time. No quiet sample is required for this **single-dip** localization test. Validate both candidates against the Python scans for all controls and both fractions on every zero-based draw divisible by 64. This gives 855 checks if all six tables normalize.

## Scoring and limits

A peak matches if its center is within 100 ms inclusive of the injected midpoint. At most one candidate can match. Compute distances as integers on the doubled microsecond scale. For each table and fraction, separately count no returned candidate, off-time candidates only, a first match and a match only at the second candidate. Keep an indicator of whether **either** peak on the unmodified paired block also matches the time. Suppress credit for localization in that case irrespective of which injected peak matches. Report both raw and credited counts. On controls tally the number of first alarms, second candidates and total candidates a reader would inspect. An alarm on an unaltered observation has unknown physical origin.

Use one family of 60 one-sided Clopper–Pearson limits at simultaneous confidence at least 95%, Bonferroni over 6 tables, 2 fractions and 5 targets. For each 4,096-trial cell report

- a lower limit on credited first matches,
- a lower limit on credited matches at either rank,
- a lower limit on credited rescues at the second rank,
- an upper limit on no candidate, and
- an upper limit on an alarm with neither center matching.

Invert the binomial tail with exact integer comparisons. Round lower endpoints down and upper endpoints up to parts per million. The shared placements allow arbitrary dependence between targets. Coverage concerns the specified randomization on the fixed recordings alone. A rescue can be a coincidence despite the control veto. Do not interpret any bound as unconditional field power.

Treating every silent window as a rejection would falsely exclude a synthetic dip once per no-candidate trial. Treating every localization miss as a rejection would additionally count misplaced alarms. Report both counterfactual errors. The actual policy **abstains throughout** on these data. There is no measured field false-exclusion rate.

## Checks before disclosure

Verify [the six XML field declarations per product](https://github.com/nazeeh111/Second-Shadow/actions/runs/50044428466) again before processing. Stop on unhandled validity bounds or scaling. The [two time readers](https://github.com/nazeeh111/Second-Shadow/actions/runs/50042892962) must agree on every table. Hash the sequence of dispatched serial indices as unsigned 32-bit little-endian integers, omitting withheld records. Reconstruct and compare the complete sequence digest after re-creating the draw schedule.

The first public signal job prints a commitment only. It is the SHA-256 of the ASCII tag six-tables-v1, a zero byte, canonical run metadata, another zero byte and the canonical summary. The metadata include the dispatch digest and the SHA-256 of every decoded center in order. Repeat on a separate, clean runner using the same committed revision. Print relative centers and counts only if that commitment matches. A later replay must also compare the decoded positions and every reported count with the published files.

## What to retain

Keep the earliest complete valid result, all failure reports and the hashes of every input. Publish only the mask, the two relative candidate centers for each trace, late normalization status, settings and counts. Do not publish raw time series. The disclosure uses two signed little-endian 32-bit integers per serial index containing twice the peak centers relative to block start in microseconds. A missing candidate is −1. A withheld table uses the pair (−2,−2) for every scheduled record. Compress once with zlib and encode with base64. A second implementation must reconstruct the schedule, match dispositions, control vetoes and confidence limits. Compare decoded bytes when repeating the photometry experiment on a clean runner. If the replays differ, withhold the results until resolved.
