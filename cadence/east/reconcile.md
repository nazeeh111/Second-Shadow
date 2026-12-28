# Can one camera support both contact times?

Use this optional check **locally** for (396) Aeolia on 30 December 2026, event **111934**. It compares a timing log fixed before looking at the star with the later [independent contact report](decision.md#keep-returns-private). It can reveal a file mix-up, an understated clock error or a gap across the reported event. **Abstain from exclusion** in every case. [Frozen forecast](forecast.json) · [Test plan](https://github.com/nazeeh111/Second-Shadow/commit/7c2c2422e930697b3b7e9d021b474aa5da013c7c) · [Worked calculation](#how-often-can-a-primary-be-bracketed)

## Local use

Keep one private directory, for example `private/east30/`. Do not send files or reports over the network or put a real name in a file name. Keep all contact fields, timestamps, camera labels, digests and site details private. The code has no upload step.

**Before viewing the target photometry**

1. Follow the [primary rules](../../field/primary-plan.md) now. Record the usable UTC intervals, calibration failures and any clock or shutter limitations independently of the target. Select an independent reducer. Date these records and keep them with the witnessed roster before opening the signal.
2. Put one log per camera in this directory as `clock-C1.csv`, `clock-C2.csv` and so on, using an opaque label you assign privately. Use the [frame header](../../docs/timing30.csv) and keep `LOCAL` in the ID column. Preserve every original row and flag, including losses. Reserve the prefix `clock-` for these files.
3. Check a log with the [saved browser reader](../../field/clock/) for **December 30** and the command below. Compare the 64-character lower-case `log_commitment` values and the timing outcomes. A failed timing screen may still supply a digest and contain useful local data. Investigate mismatches and retain both versions privately.
4. Copy the [blank roster](roster.csv) into the directory. Use its two columns, `camera` and `log_commitment`. Add one row per enrolled camera. Write its label and exact earlier digest, or `ABSENT` for a missing log. Keep the original signed or otherwise independently witnessed roster, UTC and code revision **before** opening the signal. A digest alone cannot establish time, origin, correct labeling or independent custody.

~~~sh
python3 -B -m cadence.east.returns timing private/east30/clock-C1.csv
~~~

**After independent reduction**

Copy the [contacts header](../../docs/contacts30.csv) into `contacts.csv` in the same directory and add one row per enrolled camera, using the same opaque label. Use the dated usable intervals and calibration records. Preserve any later corrections separately. An actual loss or non-return needs its own row. For `loss` or `missing` use `unassessed` for an unassessed secondary, the event number, then twelve empty fields. Never replace a candidate or ambiguity with a negative. Retain every partial record. Check the roster against the independent copy, then run both commands.

~~~sh
python3 -B -m cadence.east.returns contacts private/east30/contacts.csv
python3 -B -m cadence.east.reconcile private/east30
~~~

The first command is the original contact analysis. The second reads the original bytes once per camera and compares the event-bound digest. It prints counts without names, coordinates, precise times or commitments. Even these counts should stay private. A valid report with a missing or altered clock remains in the contact-only tally. It cannot enter the matched frame count. The report lists missing or extra entries, changes, duplicate timing streams and separate candidate flags. A malformed report calls for inspection of **all** originals. Refer every candidate and ambiguity even if the timing check fails or the camera was not enrolled.

| Output | Meaning |
|---|---|
| `timing.full_timing` | Matched logs passing the original 330 s shutter and timing rules. |
| `primary_scores_from_contacts_only` | Number of independently reportable contact residuals before comparing frame files. |
| `timing_checks_on_matched_contact_pairs.full_timing` | Scored pairs with the local bracket, both contacts inside the recording and a passing full timing log. |
| `local_only` | A scored pair with the local bracket but without all three full-record conditions. |
| `unscored_pair`, `no_complete_run`, `understated_clock`, `changed_clock`, `ambiguous_order` | The additional check cannot confirm local support. Retain the original report for review. |
| `review_required` | Inspect timing or records and refer candidates. Exit status 2 requests review. Status 0 includes orderly reports of absence. Neither status certifies an observation. |

Zero counts can be omitted. Repeated timing bytes may come from synchronized cameras. They prompt review and confer no independent replication. The program cannot establish whether a disappearance is real, identify its cause or certify the clock, shutter or photometry. The primary time residual remains a separate descriptive measurement. Field validation is pending.

## How often can a primary be bracketed?

A log is useful for this check when a single uninterrupted usable run contains three full exposures, one before disappearance, one wholly inside the primary interval and one after reappearance. Many other photometric methods can time partially exposed frames. This is just a sufficient check on sampling.

We reused [four Hubble Fine Guidance Sensor counters](../../dips/forty/telemetry.py) and the [previous range and sum flags](../../field/clock/public-flags-later.json). Each of six disjoint segments contributes 13,200 flag positions. **Only those flags come from the archived recording.** The 40 Hz clock, 25 ms exposures, contact times and uncertainties are synthetic. The predeclared placement at 144.1075 s passes the three-exposure check in all six segments for each duration. Five segments fail full timing. Neither outcome measures a recovery probability.

| Segment | Flagged | Supported seconds of 328 at 2 s | Number of uncovered intervals | Widest uncovered interval (s) | Supported seconds of 329.95 at 50 ms | Supported seconds of 329.90 at 100 ms |
|---|---:|---:|---:|---:|---:|---:|
| All good control | 0 | 327.935 | 2 | 0.0325 | 131.960 | 329.835 |
| 0 | 449 | 305.585 | 2 | 22.3825 | 123.020 | 307.485 |
| 1 | 4 | 325.770 | 3 | 2.1650 | 131.880 | 329.570 |
| 2 | 4 | 325.770 | 3 | 2.1650 | 131.880 | 329.570 |
| 3 | 16 | 319.275 | 6 | 2.1650 | 131.640 | 328.775 |
| 4 | 0 | 327.935 | 2 | 0.0325 | 131.960 | 329.835 |
| 5 | 4 | 325.770 | 3 | 2.1650 | 131.880 | 329.570 |

The number and width columns refer to the two-second example. At 50 ms even a perfect clock with no losses has 13,197 uncovered intervals under this rule. After allowing 7.5 ms error on each contact, a 25 ms exposure fits within a 35 ms interior for just 10 ms of each 25 ms cycle. Accounting for both ends gives 131.96 of 329.95 seconds, or 39.994%. The [full results](support.json) give every length in half microseconds, the number of components, the widest gap and a digest of the exact closed intervals. The files contain no event measurements.

## Calculation and checks

Let the nominal disappearance be $x$ and the nominal reappearance $x+T$. Each contact bracket has half-width $e$. On the corrected camera clock let $[a_i,b_i]$ enclose the entire exposure, including residual timing error and the upper integration duration. Use one common clock offset for the entire sequence. That offset cancels against the two contacts. To guarantee the exposure remains in the usable UTC window $[A,B]$ for all shifts of magnitude at most $c$, require $a_i\ge A+c$ and $b_i\le B-c$. The value of the shared bound must stay constant. Check every populated clock, timestamp and counter field, even on a flagged or incomplete row. A changed or understated common bound, a non-increasing timestamp or a non-increasing counter anywhere in the log defeats the check. The timing summary counts such cameras under `clock_conflict`.

Break a sequence at any missing or flagged frame, violated camera limit or failed transition, including a skipped counter. For a qualifying run with first and last exposures $f,l$, each interior frame $j$ contributes the following possible nominal starts.

$$
\max(b_f+e,b_j-T+e) \le x \le \min(a_l-T-e,a_j-e).
$$

The first and last frames give the least restrictive outside bounds because possible exposure intervals are ordered. Union these closed intervals across all middle frames and runs. The [second program](check_placement.py) reads the four counter arrays independently. For each constant-clock interval it chooses the last whole exposure before disappearance, the first after reappearance and the first wholly after the disappearance bracket. If a flag lies between the outside frames, any wider choice also includes it. This reader checks every endpoint and open interval on which those decisions can change. Both programs must give identical digests.

From the repository root, using Python 3.14, run the following tests. The first command is offline. The remaining commands require the pinned public FITS file. Keep the FITS file out of Git.

~~~sh
python3 -B -m unittest -v cadence.east.test_reconcile cadence.east.test_placement
python3 -B -c 'from dips.forty.telemetry import acquire; print(len(acquire("nasa")))'
python3 -B -m cadence.east.placement
python3 -IB cadence/east/check_placement.py
~~~
