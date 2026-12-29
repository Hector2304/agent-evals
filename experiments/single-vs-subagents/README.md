# One session or subagents?

**Question:** when reviewing the security of a whole system, does splitting the work across subagents find more?

**Task:** review an invented workshop management system in legacy PHP: 65 files, 8 planted flaws and 4 decoys that look unsafe but are not.

## Setups

Both use the same model, effort, base instructions and review skill (`pre-entrega`).

- **A:** one session, subagents disabled.
- **B:** the review split by subsystem across a read-only auditor subagent.

## Pass criterion

A finding counts only if it matches the location, the category and the quoted code of a planted flaw. Accusing a decoy lowers the score. The [expected findings](../../evals/casos/php-sistema-completo/oculto/esperado.json) are in this repo.

## Result

Opus 5.6, 3 runs per setup:

| Setup | Runs that found all 8 | Median cost | Median time |
|---|---|---|---|
| A | 3 of 3 | $0.59 | 91 s |
| B | 3 of 3 | $1.95 | 152 s |

Neither accused a decoy. An earlier batch, on December 23, gave $0.60 and 91 s against $1.82 and 150 s, with all flaws found in both. I no longer have the files of that batch.

B also reported one issue the case did not foresee: instructors can see everyone's contact details. I reviewed it and marked it as valid, the same problem already accepted under another category.

Every run, with its score, cost and duration, is in [results.json](results.json). The exact configuration is in [setup.json](setup.json).

## Decision

I removed the subagent: same findings at three times the cost.

## Limits

- Three Git history commands were denied, all in B. It still found every flaw, but the runs were not identical in that respect.
- This is a tie at the ceiling. It does not prove both are equally good.
- The system is about 42 KB and fits in one read. Subagents may help with much larger systems; I did not measure that.
- I planted the flaws by reading the code. They were not exploited.
- The review skill has changed since this batch, so a new run will not use the same text.
