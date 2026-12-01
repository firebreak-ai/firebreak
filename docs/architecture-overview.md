# Architecture overview

Firebreak brings Claude Code skills, their guides and a few Python scripts to a target repository. The target application does not import Firebreak. Installation places assets in a project's or the operator's `.claude/` directory.

## The test-list flow

The documented way to build a change is the `fbk-testplan` skill. The plan for a change is its tests: real tests in the project's own language, each under a plan mark, a block of comment lines starting `fbk:planned` that states the rule, its examples, where they come from and the function or module that owns the job. The operator approves a plain-language list of those rules and examples once. The [0.7.0 plan](0.7.0/plan.md) records the scope and the evaluations behind it.

Three parts do the work:

- **The skill and its guides** (`fbk-docs/testplan/`) carry the judgement: the interview, the survey of existing code, writing the marks, and building one test at a time. The [refactor guide](../assets/fbk-docs/refactor.md) is used after every test and again over the whole change.
- **`testplan.py`** keeps the record and refuses a step that is out of order. It reads marks as text, so it works with any language. It stores a fingerprint of every mark at approval and refuses later steps when the marks differ. In subagent mode it keeps a copy of each reviewed test file and allows only the removal of a skip. Before each step closes it runs the project's own suite command, and its lint command when one is set, and requires a stated review of the refactor.
- **The record** lives in `.fbk/testplan/`, which the tool marks as ignored by git: the request, the answers, the approval and the steps. One project folder holds one plan. Beside them is the plan's retrospective: a summary and a log the session keeps, the tool's refusals, and at the finish facts read from the Claude Code session logs by `session_logs.py`. A finished plan leaves a `finished-<time>.json` record and its retrospective there, and an `fbk:acceptance` label on each test in the repository.

The tool does not read test code, judge a test body, or judge the structure of the code. Those belong to the guides, the reviewing subagent and the operator.

## Existing code

`fbk-refactor` and `fbk-test-cleanup` work on one target of existing code each, as a piece of work separate from any build. Both settle the target's rules first, then score its tests with a kit of wrong versions and correct rewrites that a separate subagent writes. `run-kit.py` runs the tests against each kit file in a disposable copy of the project. The shared procedure and kit brief are in `fbk-docs/scoring-kit/`; the refactor skill follows the refactor guide, and test cleanup reads the [test-integrity guide](../assets/fbk-docs/test-integrity.md). Each run commits on its own branch with a report under `.fbk/refactor/` or `.fbk/test-cleanup/`.

## Other skills

- **`fbk-cross-model-review`** sends a document or a diff to a different model through the Codex CLI and reports candidate findings. `cross_review.py` checks the project's opt-in, runs Codex and writes the report; it runs with the Python environment the installer creates in `fbk-scripts/.venv`, because it reads YAML.
- **`fbk-grilling`** settles open decisions one question at a time.
- **`fbk-context-asset-authoring`** is the guide for writing skills, rules, agents and other context assets, used when working on Firebreak itself.

## Installation

The installer copies `assets/` into the target and records every file in a manifest. An upgrade removes files the new release no longer ships and takes back its own unchanged settings, keeping the operator's additions. It never touches a project's `.fbk/` folder. Firebreak installs no hooks.

The 0.6.0 workflow, with its phases, runtime and hooks, was removed in 0.7.1. It is in git history, and the `v0.7.0` tag is the last release that carries it.

## Durable docs

`GLOSSARY.md` defines terms, `docs/decisions-log.md` records current decisions, the release plans under `docs/` record each release's scope and evidence, and this overview describes the current architecture. The [testing guide](testing.md) describes the test suites and their reports.
