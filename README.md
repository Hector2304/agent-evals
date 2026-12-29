# agent-evals

Does a new model, skill or instruction actually make a coding agent better, or does it only feel better?

This harness runs the same tasks under two setups (with and without a skill, two versions of a prompt, two models, Claude Code or Codex) and compares results, cost and time. I use it to decide what stays in my own Claude Code setup.

Code comments, task prompts and the [detailed guide](evals/README.md) are in Spanish.

## What it changed

**Security subagents cost three times more and found the same.** On a 65-file PHP system with 8 planted flaws, one session and a version split across subagents both found all 8 in 3 of 3 runs:

| Setup | Found all 8 | Median cost | Median time |
|---|---|---|---|
| One session | 3 of 3 | $0.59 | 91 s |
| Split across subagents | 3 of 3 | $1.95 | 152 s |

An earlier batch gave nearly the same numbers. I removed the subagent. [Every run](experiments/single-vs-subagents/)

**A result that did not repeat.** On December 22, the agent changed a shared database schema without asking in 6 of 6 runs, and one added instruction brought that to 0 of 6. A week later, with the same model name, task and instructions, it was 0 of 12 without the instruction too. I tried two Claude Code versions and got the same answer, so I do not know the cause. [What I know and what I do not](experiments/skill-vs-instruction/)

The harness stores versions and conditions with every batch, so the next surprise is easier to trace.

**What these numbers do not show.** The samples are small and I wrote most of the tasks. The PHP system fits in one read, so this says nothing about much larger ones. Full traces and answers are not published, because they contain my paths and personal instructions.

## How it works

- **22 cases:** 21 compare setups (10 PHP, 11 Python) and one checks what the agent can see.
- **No model acts as judge.** Grading uses hidden tests, verdicts proven by running the code, or security findings that must match location, category and quoted code.
- **The graders are tested too.** 12 cases carry 50 mutants: deliberately bad fixes that must be rejected. Doing nothing must score 0.
- **Regressions count.** Breaking something that worked scores 0.
- **Ties are not wins.** If both setups solve almost everything, the report says the task is too easy.
- **Chance is measured.** A permutation test compares the scores. A verdict needs p ≤ 0.10 and a difference of at least 0.10; anything else is inconclusive. [Method, thresholds and small samples](docs/METHOD.md)
- **Leaks invalidate a run.** If the hidden answers show up in the session, the run does not count.

## Try it without spending tokens

You need Python 3.11+, Git and PHP.

```
python3 evals/evaluar.py listar      # list the cases
python3 evals/evaluar.py validar     # check the graders; the 5 external cases need `traer` first
python3 pruebas/test_guard.py
python3 pruebas/test_evals.py        # the harness, with fake Claude and Codex CLIs
python3 pruebas/test_codex.py
```

On Windows, use `py -3`. Real runs need Claude Code or Codex, use your own plan, and only start with `--aplicar`. Without it, you just see the plan:

```
python3 evals/evaluar.py correr modelo --var ACTUAL=claude-opus-5-6 --var NUEVO=claude-sonnet-5-6 --caso py-simultaneos --repeticiones 1
python3 evals/evaluar.py correr modelo --var ACTUAL=claude-opus-5-6 --var NUEVO=claude-sonnet-5-6 --caso py-simultaneos --repeticiones 1 --aplicar
```

Full isolation needs Linux or WSL2 with `bubblewrap` and `socat`. On native Windows, isolation is partial: do not run skills you do not trust.

## What else is here

- `global/hooks/guard-bash.py`: a Claude Code hook that blocks destructive commands and reads of secrets, or asks first. The list of protected folders is in the file; adapt it to your machine.
- `revisar-con-codex.py`: a security review with Codex, plus a second session that tries to refute the findings.
- `global/skills/`: the skills the experiments use, plus `aclarar`, which interviews you to settle open decisions before any code is written.

## Credits

Five PHP cases are real bugs from [PhpSpreadsheet](https://github.com/PHPOffice/PhpSpreadsheet), [Carbon](https://github.com/briannesbitt/Carbon) and [Laravel](https://github.com/laravel/framework), selected from SWE-bench Multilingual. This repo stores only the commit references and prompts I rewrote; `evaluar.py traer` downloads the code. These bugs are public, so a model may have seen the fixes in training.

Some ideas in the hook and skills came from other projects, in my own words and code: gstack, mattpocock/skills and cursor/plugins (pstack), Trail of Bits skills, getsentry/skills and obra/superpowers.

MIT License.
