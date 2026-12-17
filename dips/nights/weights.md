# When the worst block is rare

**One of the 48 U16 blocks missed every assigned injection.** Both candidate centers were outside the 100 ms tolerance in all 87 placements on block 58, at both light fractions. At the other 47 blocks every placement matched. No procedure was silent. Equal-weight randomization gave just 87 misses per 4,096 injections per fraction. What happens if the same blocks are used with different probabilities?

This question came **after** the registered [six-recording test](injections.md). The analysis below keeps every window. Both light fractions share placements. The two U16 results agree and give no independent replication. There is no estimate of the frequency of a similar block on a future night.

## Scope of the calculation

Let $p_i$ be the chance of failing to obtain a credited match at either rank when the injected center is uniformly distributed within recorded block $i$. A matching peak on the paired blank cancels credit. There was no such cancellation on U16. Define the worst miss rate over alternative weights, for a table containing $n$ blocks,

$$
W(t;p)=\max_{q_i\ge0,\ \sum q_i=1,\ \frac12\sum|q_i-1/n|\le t}
               \sum_i q_ip_i .
$$

Here $t$ is the total probability available to move among blocks. A 4% budget means shifting at most four percentage points of probability. The timing law **within** each block, detector, optical template and shutter model are fixed. This exercise says nothing about an observation outside the recorded support.

For each of the 87 blocks and six eligible recordings, at both light fractions, compute two one-sided Clopper–Pearson limits. Each tail gets $0.05/372$. Round out to parts per million and verify both adjacent grid points by independent interval arithmetic. The pooled binomial law uses the original 4,096 independent choices of block and center. Each block calculation conditions on its allocation count. Its unconditional error probability is therefore also bounded. A union bound covers all 372 tails with confidence at least 95% without a between-cell independence assumption. This is a new, separate family. No joint confidence level with past analyses is asserted.

Write the resulting region as $L_i\le p_i\le U_i$ with a pooled constraint $a\le\sum p_i/n\le b$. At any fixed $p$, transfer mass from the lowest costs in order to a highest one. An exchange of two out-of-order donors never decreases the cost. Stop once either the budget or all possible mass is exhausted. For $s=\min(t,1-1/n)$ and $z=ns/(n-1)$, valid outer bounds are

$$
\max\{a,W(t;L),(1-z)a+z\max L_i\}\ \le W(t;p)
 \le\min\{W(t;U),b+s(\max U_i-\min L_i)\}.
$$

The third lower bound mixes uniform weights with a point mass at a largest lower endpoint. Use $z=0$ if there is only one block. These bounds sometimes leave slack. The [exact data](weights.json) include both fractions and all six recordings. Numbers written as pairs are numerator and denominator. The grid uses total variation in parts per million followed by the two bounds.

## Exact extrema for U16 on the interval from zero to 5%

In this case $a=0.013972$, $b=0.030695$, $L_{58}=0.902607$ and all other lower endpoints are zero. Putting each cost at its lower endpoint satisfies the pooled interval. It attains the lower bound. For the upper endpoint set $p_{58}=1$, allocate the remaining sum $48b-1$ among other blocks without exceeding their upper endpoints, and leave at least three blocks at zero. The [witnesses](weights.json) satisfy all bounds. Since three blocks have probability $3/48>0.05$, one can transfer the full budget from zero to one. Thus for every $0\le t\le 0.05$,

$$
\min_p W(t;p)=0.902607(1/48+t),\qquad
\max_p W(t;p)=0.030695+t .
$$

These are sharp for the **rounded confidence region**. They do not identify the true $p$. Their derivation holds for the continuum of budgets, including budgets selected after looking at the plot.

| Probability moved | Lowest possible worst miss | Highest possible worst miss |
|---:|---:|---:|
| 0% | 1.8804% | 3.0695% |
| 1% | 2.7830% | 4.0695% |
| 2% | 3.6856% | 5.0695% |
| 3% | 4.5882% | 6.0695% |
| 4% | 5.4908% | 7.0695% |
| 5% | 6.3934% | 8.0695% |

For display the lower column rounds down. Compare to **5% as an illustrative localization threshold**. Every risk vector in this region gives $W\le0.05$ through $t=3861/200000$ (1.9305%). Every vector gives $W>0.05$ above $t=166377/4813904$ (about 3.45618%). Between the two the decision can depend on the unknown block costs. This is a worst case over weights on archived noise. No physical occultation has been excluded. In particular, a mistimed alarm requires review in an unknown light curve.

~~~sh
python3 -m unittest dips.nights.test_weights -v
python3 -m dips.nights.weights
~~~

[Reconstruct from relative centers](pairs.py) · [Independent mass bounds](weights.py) · [Source and selection](README.md)
