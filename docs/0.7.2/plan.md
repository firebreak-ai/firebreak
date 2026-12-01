# Firebreak 0.7.2 plan

Branch: `develop/0.7.2`, cut from `main` at the 0.7.1 release (`f54ef22`). Settled with the operator in a design interview on 2026-12-01.

## Objective

Give the main workflow names that say what it is for. The build skill `fbk-testplan` becomes `fbk-build`, and its script `testplan.py` becomes `fbk.py`, the control script for the main workflow. 0.7.2 renames; it changes no behavior of the workflow apart from where a plan keeps its working files.

## The names

- **The skill** is `/fbk-build`, matching the README's "Build a change" and `docs/guide/build-a-change.md`.
- **The script** is `fbk-scripts/fbk.py`, with exactly the commands `testplan.py` has: `init`, `answer`, `park`, `plan`, `approve`, `lock`, `tasks`, `brief`, `next`, `status` and `finish`. It is the control script for the main workflow; standalone skills keep their own scripts (`cross_review.py`, `run-kit.py`). Folding other scripts into it may come later, as its own change.
- **A plan's working folder** in the project is `.fbk/build/`. When only the old `.fbk/testplan/` exists, `fbk.py` uses it and tells the operator to rename it, rather than moving the operator's files. The fallback can come out in a later release.
- **The workflow** is called "the build workflow" in place of "the test-list flow". The glossary entry defines it as Firebreak's form of spec-driven development, where the approved list of behaviors and the tests made from it are the spec. "Spec-driven development" and "SDD" appear only in the glossary; the README keeps its plain wording.

## What is renamed

- `skills/fbk-testplan/` (with its `EVAL.md`) becomes `skills/fbk-build/`.
- `fbk-scripts/testplan.py` becomes `fbk-scripts/fbk.py`, and `fbk-scripts/tests/test_testplan.py` becomes `tests/test_fbk.py`.
- `fbk-docs/testplan/` becomes `fbk-docs/build/`.
- Every working reference: the README, the guide pages, the architecture overview, the glossary, the project instruction file, the context asset authoring guide, the installer test, the decisions log's opening line, and the build-flow diagram.

## What stays

- The `fbk:planned` and `fbk:acceptance` marks in a project's tests. They do not name the old skill, and changing them would orphan every existing acceptance label.
- Records of the past: the changelog's earlier entries, earlier decisions-log entries, earlier release plans, the cleanup report `.fbk/test-cleanup/testplan.md`, and the benchmark kit's existing prompts.

## The old names

They disappear on upgrade: the installer already deletes files a release no longer ships. No stub skill points from `/fbk-testplan` to `/fbk-build`; the changelog records the rename, and the skill's description starts it from plain requests for new work.

## Benchmark kit

The kit keeps both names, following its own rule for wording changes: a new `prompts/fbk-build/` folder, a copy of `prompts/fbk-testplan/` that types `/fbk-build`, and build scripts that choose the prompts folder and the plan's state folder to match the Firebreak version they install. The old prompts stay, since earlier results name them and versions up to 0.7.1 need them.

## Evaluation

None. The rename changes no step of the build workflow, so the rule that a change to the flow ships after an evaluation does not apply. Check 5 below confirms the flow still runs end to end.

## Done means

1. Every suite passes, including the installer and lint suites.
2. A fresh install contains `skills/fbk-build/`, `fbk-scripts/fbk.py` and `fbk-docs/build/`, and no `fbk-testplan`, `testplan.py` or `fbk-docs/testplan/`.
3. Upgrading a `v0.7.1` install removes the old names and adds the new ones.
4. `fbk.py` in a project whose plan is under `.fbk/testplan/` uses it and tells the operator to rename the folder; a new plan goes in `.fbk/build/`.
5. One small build, started from a clean install by a plain request such as "let's start a new feature" rather than by typing the command, runs `/fbk-build` to the end with the suite and linter clean.
6. The benchmark kit's `setup/check-fbk-interface.sh` passes for a 0.7.1 commit and a 0.7.2 commit.
7. A search of the whole repository finds no working reference to `fbk-testplan`, `testplan.py`, `fbk-docs/testplan` or "test-list flow", apart from the records listed under "What stays".
