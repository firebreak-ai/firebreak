# Firebreak 0.7.1 plan

Branch: `develop/0.7.1`, cut from `main` at the 0.7.0 release (`470efc1`). Settled with the operator in a design interview on 2026-11-30.

## Objective

Remove everything left over from the 0.6.0 workflow that is not in use. 0.7.1 adds no feature and changes no behavior of what stays; it removes pieces and moves or rewords what the remaining pieces point to. Anything worth having back is added or adapted on purpose in a later release, with its own evaluation.

## What stays

A piece stays when it works without the 0.6.0 runtime and there is reason to believe it helps: the operator uses it, or an evaluation showed an effect.

- **`fbk-testplan`**, the test-list build flow, with `testplan.py` and its guides.
- **`fbk-refactor`** and **`fbk-test-cleanup`**, with the scoring kit and `run-kit.py`.
- **`fbk-cross-model-review`.** Its code, `fbk/cross_review.py`, becomes a standalone script beside `testplan.py`.
- **`fbk-grilling`** and **`fbk-context-asset-authoring`.**
- **`session_logs.py`**, which the plan retrospective uses.
- **The guides the remaining skills read**, moved out of the old workflow's folders: the refactor guide (`fbk-docs/refactor.md`) and the test-integrity guide (`fbk-docs/test-integrity.md`). Cross-model review had pointed at two review-criteria files and part of the guide on running an outside reviewer; that part depended on the removed check commands, and its reference guide already states the criteria in plain language, so it now reads only its own guide.

## What goes

- **The five phase skills and spec review.**
- **Code review, fresh eyes, quality scan, test review, doc reconcile, council and improve.**
- **The 0.6.0 runtime:** every hook in `assets/settings.json`, `fbk.py`, the rest of the `fbk/` package, and their tests and complexity backlog entries.
- **The three agent files.**
- **The old workflow's guides:** `fbk-docs/workflow/`, `fbk-docs/review/`, `fbk-docs/fbk-review-lenses/` and `state-driven-workflow.md`, apart from the guides above. The context asset authoring guide's agent page pointed to the old reviewer role files as its examples; that subsection goes.
- **`docs/0.6.0/`**, and the parts of the architecture overview, decisions log and glossary that describe removed machinery.

Superseded workflows live in git history; the `v0.7.0` tag holds all of it.

## To adapt in a later release

Each is new work that needs its own plan and evaluation:

- **Design, as an architecture skill.** The test-list flow follows the patterns it sees and is weak at isolating what should be a separate module.
- **Code review.**
- **Improve**, reading the plan retrospectives that `fbk-testplan` keeps.

## Upgrades

The installer already deletes files a release no longer ships and removes its own hooks from `settings.json`. It leaves a project's `.fbk/` folder alone. No 0.6.0 work is open and there are no other known users, so the changelog says what was removed and that `FIREBREAK_GITHUB_BRANCH=v0.7.0` installs the old version.

The benchmark kit installs 0.6.0 from a pinned commit through `git archive`, so it keeps working.

## Out of scope

The debt carried in from 0.7.0 goes to the next release: `testplan.py` functions above the complexity limit, the installer copying local cache folders, no test check on the per-test and final refactors, and the Go complexity measure.

## Done means

1. Every suite passes, including the installer and lint suites.
2. A fresh install contains exactly the six skills, their scripts and guides, and no hooks.
3. Upgrading a `v0.7.0` install removes the old files and hooks and leaves `.fbk/` alone.
4. One small build in one-session mode completes from a clean install, with the suite and linter clean.
5. Cross-model review runs once on a document.
6. A search of the whole repository, shell and installer tests included, finds no working reference to a removed skill, command or path: nothing that tells a reader or a script to use one. Records that name removed pieces on purpose stay: the changelog, release plans, the decisions log, tests that check the pieces are gone, and the benchmark kit's pinned 0.6.0 builds.
7. The README, architecture overview, changelog, glossary, decisions log, project instruction file and benchmark kit README describe what remains, and say once where the removed workflow went.

## Status

2026-11-30: all seven are done. The full test runner passes. An install of `v0.7.0` upgraded to this branch removed 109 files and every hook, kept exactly the six skills, and left a project's `.fbk/` folder alone. A one-session build of a small Python change from a clean install finished in 2.5 minutes for $0.88 with the suite and linter clean. Cross-model review, run through its skill from a clean install, reviewed this plan with `gpt-6-astra`; two of its candidate findings led to the clearer wording of the objective and of the search check above.
