# How `fbk-test-cleanup` is evaluated

This note is for people maintaining the skill. The skill does not load it.

## What the skill should change

The target's tests should catch more real mistakes and stop failing on correct rewrites of the code. Production code is left alone unless the operator approves a change.

## The comparison

Before and after one run of the skill on one target. Three measures, from most to least independent:

- **Planted bugs from outside the skill:** the benchmark's own set of planted bugs, which the skill never sees. This is the measure to trust.
- **The skill's held-back wrong versions:** the part of its scoring kit that it sets aside and scores once at the end.
- **Correct rewrites:** versions of the code that behave the same but are built differently. A good suite passes all of them.

Test count, suite run time, and the time and cost of the run are recorded as costs.

On the maintainability benchmark the run is `SKILL=fbk-test-cleanup build/refactor-run.sh` in `benchmark/maintainability`, on builds made with no method, whose tests have the most to gain. A refactor run before and after the cleanup shows whether the cleaned tests allow a deeper or safer refactor.

## Limits of the method

- The skill's own count is scored against wrong versions it wrote. Treat it as a progress signal, and report the outside measure as the result.
- A run with no held-back part gives a fitted score.
- Outside a benchmark there is no outside set of planted bugs, so a run on a real project has only the skill's own kit.
- Whether the cleaned suite makes later changes cheaper is not measured.

## When to rerun

Rerun on a no-method benchmark build, scored with the outside planted bugs, when the skill, the trim brief or the scoring-kit procedure changes, and when the model changes.
