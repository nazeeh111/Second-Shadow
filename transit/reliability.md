# How much does a backup help?

This is a post-forecast sensitivity test on the 22 [simulated positions](simulated.csv) after the [moving-projection calculation](README.md). The assumed orbit measurement does not exist, and no dropout rate below is estimated from a campaign. Nothing here changes **ABSTAIN**.

## Before the event

Hold the orbit, common displacement and independent station offsets fixed. Add a binary failure to supply a recording at each deployed telescope. The marginal probability $p$ is common. Within each A/B pair the two indicator variables have correlation $0\le \rho\le1$ for $0<p<1$. These laws must hold conditional on every fixed state. Between different pairs allow arbitrary dependence. The two endpoint cases use deterministic loss or survival. These are additional recording failures, separate from the previously budgeted residual regional and other errors. The masks must be independent of the readout decision.

For this calculation assume only that whenever at least one qualifying geometric hit survives, the conditional chance of missing its signal is at most $b=0.04$ for that state and mask. This is a relaxed failure allowance after any dropout. It has not been earned. With no hit, allow a miss with probability one. Require the worst per-state upper bound to be at most 5%.

Let $n_j$ be the deployed count in pair $j$ and set
\[
 u_0=1,\qquad u_1=p,\qquad u_2=p^2+\rho p(1-p),\qquad
 Q=\max_j u_{n_j}.
\]
The worst-case probability of losing all geometric hits for one fixed state, maximized over the states, is exactly $Q$. For any state, some pair has **both** members within the core. Otherwise choosing a non-hit from each pair would produce one of the 2,048 complete assignments with no hit, which the geometric proof rules out. For the reverse bound take the circular witness for an index attaining $Q$, with no station errors. Only that pair can earn credit. These arguments allow perfect dependence across pairs.

The miss bound $b+(1-b)Q$ is sharp for this allowance model. Conditional on a surviving hit, a shared miss of probability $b$ attains it. The largest tolerable $Q$ is $1/96$. Thus 11 suffice when $p\le1/96$. Otherwise all 22 are necessary on this roster, and sufficient only if $u_2\le1/96$. Adding copies to a subset of the pairs cannot improve the worst bound while a singleton remains. This minimum is conditional on this camera model, roster and unverified miss allowance.

At $p=0.05$, independent losses **within** a pair give $Q=0.0025$ with 22 instruments, for a per-state miss bound of 4.24%. At the same marginal, the exact boundary is $\rho=1/6$. Perfectly correlated paired losses give 8.8%, just as a single instrument per pair does. At $p=0.10$ even $\rho>1/216$ breaks this certificate.

## After the event

The chance of being unable to cover **all** states from the surviving mask need not equal $Q$. It is the probability that at least one pair has no recording. Given only the pair laws its sharp limits are
\[
 Q\le P(\hbox{at least one uncovered witness})\le\min(1,\sum_j u_{n_j}).
\]
Nesting the pair-loss events gives the lower limit. Place intervals of these lengths consecutively on a unit circle for the upper limit. In either construction sample each remaining pair outcome conditionally on its loss indicator. This maintains both marginal rates and the within-pair correlation. If different pairs were mutually independent the probability would be $1-\prod_j(1-u_{n_j})$. At 5% and zero within-pair correlation with all 22 active, the range is 0.25–2.75%. Mutual independence gives about 2.72%.

When the mask is known, discard every unqualified return. Check whether each of the eleven pairs has at least one recording. Only a complete mask recovers the conditional 4% bound on the entire invented family. An uncovered witness leaves an upper bound of 100% for that family. Do not substitute a pre-event average for this check. If quality selection depends on the outcome or the allowance does not hold at a particular mask, withhold the conditional result too. The [actual camera audit](../field/frames.md) stays separate.
