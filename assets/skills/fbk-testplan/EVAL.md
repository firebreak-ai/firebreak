# How `fbk-testplan` is evaluated

This note is for people maintaining the skill. The skill does not load it.

## What the skill should change

Code built through the skill should be as correct as code built from a complete specification with no skills or method, and cheaper to change later: smaller, with less of it in complex functions, and with tests that survive a correct rewrite.

## The comparison

The maintainability benchmark in `benchmark/maintainability` builds one program by adding the same three features in turn, once per approach, at least three builds each. The approaches compared are a complete specification with no skills or method, EXACT Coding, the five-phase workflow from 0.6.0, and this skill in each of its two modes.

Each finished build is scored on:

- **Correctness:** failures on a suite of tests the building session never sees.
- **Size:** lines of production code.
- **Complexity:** the share of code that sits in functions above complexity 10.
- **Test strength:** how many planted bugs the build's own tests catch.
- **Time and cost** of the build.

The interview is measured separately. A simulated operator holds the full specification and answers only what the session asks. A plan-only run stops at the approval, and a judge counts how many of the withheld rules reached the approved list.

A further stage builds more changes on top of finished builds, to see whether complexity, correctness or suite run time drift as the code keeps changing.

## Limits of the method

- One program, three features, one model at a time. Most builds are Python; a few are Go.
- With three builds per approach, a difference between two approaches is a lead, not a finding. Trace it to a stage and rerun that stage alone before drawing a conclusion.
- The interview counts come from a model judge.
- A simulated operator never hesitates or says "I don't know." Whether a person can answer the interview and review the list needs a person.

## When to rerun

Rerun the three-feature builds for the changed mode when the plan guide, the build guides or `testplan.py` change behavior, and when the model changes. For a change to the interview or the list, run the plan-only stage first: it takes a few minutes a run and isolates that stage.

The kit's README describes the commands.
