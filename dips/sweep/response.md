# Sensitivity to detector memory

The [original outcomes](decisions.json) and [review of repeated data](overlap.json) are known. This is a post hoc study on previously scored signals. It cannot support a new field exclusion or calibrate an actual detector. No filtered score has been examined in choosing these tests.

## Selection and predictions

[French et al. (2023)](https://doi.org/10.1016/j.icarus.2023.115474) report a 153.5 ms response estimate for the U14 CTIO 1.5 m observation (§4.8.1), a 125 ms time constant for U102A/B (§4.21), and a 30 ms double-pole model for U137 (discussion of Fig. 34). These include the file with two silent half-light injections, the two products with shared photometry, and a shorter response control. Use every fast block of those datasets. Use U102A once only after verifying both columns and all three normalized blocks match U102B. There are seven blocks in three files. Do not transfer these time constants to the other instruments.

Use three treatments on **each** file. The first is the original tabulated exposure model with no filter. In the second the synthetic signal passes through one exponential low-pass stage with time constant $\tau$. In the third it passes through two identical stages in cascade, each of time constant $\tau$. These are exact mathematical alternatives. Filter topology, aperture, timestamp convention and delay of these data streams are not established by the sampling rate. The particular two-pole convention here is a sensitivity assumption. Do not refilter or realign the archived noise itself.

Retain the 18% contrast threshold, exposure support, clock tolerance, two optical tables, lower-median normalization and all three fractions. Test the original ±100 ms localization condition and, separately, the same tolerance after subtracting exactly $p\tau$ from the alarm time for $p$ stages. This comparison gives an idealized known-delay diagnostic. The physical delay need not equal the mean of the response kernel. Compare corrected and uncorrected sets over the same closed [3,238] s of true arrival time, even at the ends. Require complete detector flanks inside the original window. Preserve all original control alarms.

* Predict that under two stages and no timing correction the half-light guarantee will have a gap in at least one U102A block. Test separately the stronger prediction that there is a nonzero interval of **impossible** localization in that file. A gap in a sufficient set alone does not meet the stronger criterion.
* Predict that subtracting twice the time constant will increase the summed half-light guaranteed length over the three U102A blocks. Score equality as a failure. Report full lengths and missing lengths for all seven blocks, with no replacement of unsuccessful cases.

## Continuous envelopes

Take a slope $s$ of the [frozen optical primitive](challenge.md), including the full-light depth. Start from zero before the first nonzero input. With knot spacing $\Delta=250$ microseconds, $h=\Delta/\tau$ and $a=\exp(-h)$, the end states are

$$
 y^+=s+a(y-s),\qquad z^+=s+a[z-s+h(y-s)].
$$

Use rational enclosures for $a$ and integer outward rounding at every step. The first state is monotone on an individual cell. For the second, if $B$ bounds absolute input then both states are bounded by $B$. The second derivative has magnitude at most $4B/\tau^2$ inside each cell. Expand the endpoint enclosure by $Bh^2/2$ to include every intermediate value. Keep the entire causal tail through the last possible flank. At an unfiltered jump include both adjacent values.

For candidate tag $t$ and true arrival $T$, partition $t-T$ into 800 closed cells of width $\Delta$ in the specified tolerance, centered as above. Bound the deficit throughout each cell expanded by 42.5 ms for all central samples and both profiles. Bound both flanks over the whole search tolerance expanded by their sampling intervals and the same ±17.5 ms exposure and clock allowance. Let $C_-,C_+$ and $R_-,R_+$ be the resulting unit-light bounds for center and pooled flank samples. For original central mean $c$, lesser flank mean $b$, median $M$ and disappearing fraction $f$, the cell is sufficient if

$$
 b>fM R_+,\qquad c-fM C_- \le 0.82(b-fM R_+).
$$

A trigger is impossible if the analogous optimistic test with $R_-$ and $C_+$ fails. Include even candidates with nonpositive original flanks when computing this outer set. Otherwise a negative optical fringe could raise a flank above zero. Use real deficits enclosed by exact fixed-point inequalities. The discrete random placements from the earlier comparison are a separate experiment.

Take both unions exactly on the true time axis. Intersect with [3,238] s and record component counts, lengths and a longest omitted interval with endpoint inclusion. No quadrature or sampling of arrival time is permitted. Check the inequalities and the union computation with alternate arithmetic, including direct controls at the edges of the domain. Give no field credit regardless of the outcome.
