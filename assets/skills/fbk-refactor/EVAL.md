# How `fbk-refactor` is evaluated

This note is for people maintaining the skill. The skill does not load it.

## What the skill should change

The target module should come out simpler, with fewer and smaller complex functions, and behave exactly as before.

## The comparison

Before and after one unattended run of the skill on a finished build from the maintainability benchmark (`benchmark/maintainability`, script `build/refactor-run.sh`). Every run has the same target module. The builds come from several approaches, including builds made with no method, so the skill is tried on careful and careless code.

Each run is scored on:

- **Behavior:** whether any test in a suite the session never sees starts failing.
- **Complexity:** functions above complexity 10 in the module and in the whole program, and the worst single score.
- **Size** of the module.
- **Lint findings** before and after.
- **Time and cost** of the run.

A follow-up stage asks a plain session to make the same small change to a build before and after the refactor, and compares the size of the functions it had to edit with its time, cost and files read.

## Limits of the method

- One program, one target module, one language, one model at a time.
- Simpler code is measured directly. Cheaper later change is inferred from it: effort on a small follow-up change may not register the difference.
- A single run per build does not show how much results vary. Repeat a run on the same build to see the spread.

## When to rerun

Rerun on at least one careful build and one no-method build when the refactor guide or the skill changes, and when the model changes. With no operator present, tell the session to run its helpers in the foreground, or the run ends with them unfinished.
