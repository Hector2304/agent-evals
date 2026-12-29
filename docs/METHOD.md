# How a comparison is decided

The code is in [`evals/evaluar.py`](../evals/evaluar.py): `permutacion` and `comparar`.

## Score of one run

- A case has checks. The score is the weighted share of required checks that passed.
- If something that already worked breaks, the score is 0.
- In security cases, each false accusation of a decoy subtracts from the score.
- A run is **solved** when every critical check and every regression check passes.
- Invalid runs are not scored. Examples: a session failure, a different model answering, or the hidden answers showing up in the session.

## Difference and p-value

- **Difference:** for each case, the mean score of B minus the mean score of A. Then the average across cases, so every case weighs the same.
- **Test:** a two-sided permutation test. The A and B labels are shuffled 10,000 times inside each case, never across cases, with a fixed seed.
- **p:** `(shuffles at least as extreme + 1) / (10,000 + 1)`.

I use this test because scores are bounded, often all 0 or all 1, and there are few runs. It does not assume a normal distribution.

## Thresholds

The first rule that applies decides:

| Verdict | Rule |
|---|---|
| Incomplete | A planned valid run is missing |
| Needs review | There are security findings the case did not foresee |
| Ceiling | Both setups average 0.95 or more on every case |
| Better / worse | p ≤ 0.10 **and** a difference of at least 0.10 |
| Inconclusive | Anything else |

**Inconclusive does not mean equal**, and neither does ceiling. Ceiling means these tasks are too easy to tell the setups apart.

I accept p ≤ 0.10, not 0.05, because these are cheap, reversible decisions about my own setup. It lets more false positives through.

## Small samples

With one case, this is the smallest p possible, reached only when one setup always passes and the other always fails:

| Runs per setup | Smallest p |
|---|---|
| 2 | 0.33 |
| 3 | 0.10 |
| 4 | 0.029 |
| 5 | 0.008 |
| 6 | 0.002 |

- **Two runs can never give a verdict.**
- **Three runs are borderline.** The exact value is 0.10, right on the threshold, and the shuffles add noise around it. A 3-of-3 against 0-of-3 result is a hint to run more, not a conclusion.
- Decisions that matter should use at least 5 or 6 runs per setup.

## Limits

- There is no correction for multiple comparisons. An experiment with three setups makes two comparisons.
- Cost and time are medians without a test. Read them as descriptions.
- Cost is the list price Claude Code reports, not what I paid.
- Results hold for these cases. A p-value says nothing about other tasks.
- The model's randomness cannot be fixed, so repeating a batch gives similar results, not identical ones.
