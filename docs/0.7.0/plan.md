# Firebreak 0.7.0 plan

Branch: `develop/0.7.0`, cut from `develop/0.6.0` at `8b03738`. Settled with the operator in a design interview on 2026-11-18. Written 2026-11-19. Nothing in this plan is built yet.

## Objective

Make the test-list flow the documented way to build with Firebreak. In that flow the test files are the plan: the operator approves a list of behavioral acceptance tests, and the code is built one test at a time.

The maintainability benchmark showed this flow produces code that is cheaper to change than the five-phase workflow does, in less time. The benchmark kit is in `benchmark/maintainability`; its README describes the method.

## Approach: make it work, then refactor

0.7.0 ships the path the evaluations showed works, unchanged. The release after it refactors Firebreak itself and makes every keep-or-deprecate decision.

One rule governs additions: the flow ships exactly as tested. Any addition, including a mechanical check, waits for an evaluation that shows a positive effect.

0.6.0 served as a long evaluation version and has no release tag.

## The build flow

The plan step asks at the start of every build which mode to use, and suggests one session. It turns the operator's request into behavioral acceptance tests, and the operator approves the plan the tool prints.

| Mode | Who does what |
| --- | --- |
| One session | One session writes each test body before its code, with a review per step. A fresh agent does the final refactor. |
| Separate subagents | A test author writes the tests, a reviewer reads them in one pass, and the tests are locked. A fresh agent builds each task. A fresh agent does the final refactor. |

The refactor and test cleanup skills are offered for existing code and for periodic debt work. Each such run is its own unit of work, separate from a build.

## What stays as it is

- **The five phase skills and the spec review skill.** They stay installed, working, and shipped by the installer, described as superseded, so evaluations can still run them after the release.
- **The old runtime.** It stays frozen. Its machinery is decided skill by skill, as each skill is kept or dropped. Its hooks act only in a project that has `.fbk/config.json`.
- **The eight on-request skills:** code review, quality scan, fresh eyes, cross-model review, council, test review, doc reconcile, and improve. Each awaits its own evaluation.
- **The names** `fbk-testplan` and `testplan.py`.
- **The tool's two other settings**, which stay unadvertised.

## Done means

1. The plan guide asks the mode question.
2. Every existing suite passes, including the installer and lint suites.
3. From a clean install, each mode completes one small build.
4. One small build passes in a project where the old runtime's hooks are active.
5. The interview baseline below is measured.
6. The operator runs one real request through the flow. This is the gate for the release tag.
7. The flow completes one small build in a project that is not Python. Firebreak works for any language; a flow that only reads pytest tests does not ship.
8. The README, architecture overview, changelog, glossary, project instruction file and benchmark kit README are updated.

Status, 2026-11-30: all eight are done. The operator's builds on a golang chatbot and graph-RAG project were real requests, in Go, with the 0.6.0 runtime's pieces active, and the new flow worked. They cover the real request, the build in a language other than Python, and the build with the old hooks active.

The clean-install builds ran on 2026-11-30 from a fresh install of `433eeb8`, with no user skills or settings, on a small Python stock-keeping project asked for a low-stock report. No operator was present; each session recorded its own answers. Both finished with the suite and the linter clean:

| | One session | Separate subagents |
| --- | --- | --- |
| Time | 3.5 min | 6 min |
| Cost | $1.16 | $1.89 |
| New tests | 9 | 4 |
| Lines added | 206 | 103 |

- **The subagents build changed behavior no test guards.** Setting a reorder level for an item not held now puts the item in stock at 0, so removing it says "not enough stock" instead of naming an unknown item. The session recorded this in its retrospective and left it. The one-session build kept a test that the old error stays.
- **Both retrospectives report the same unclear instruction.** The guide asks to see each new test fail on its assertion, but a test of a function that does not exist yet fails with a different error first; both sessions added empty placeholders.

The operator decides after implementation whether the release is public or private.

## The interview baseline

The evaluations gave the plan step a full specification each time, so the step from a short request to agreed rules was never measured. The operator's framing: the interview works like a goal-setting skill, producing an oracle of done and correct that a build loop can run against. Firebreak develops its own interview, taking EXACT's as inspiration only.

### What is measured

Three conditions on the same three benchmark checkpoints, in one-session mode, three runs each:

| Condition | What the session gets |
| --- | --- |
| Ceiling | The full specification. Already measured. |
| Interview | A short request, and a simulated operator who answers only what is asked. |
| Floor | A short request and no operator. |

The score is how far the interview lifts the floor toward the ceiling on the hidden tests, set against the number of questions asked. If the plan step as written scores acceptably, it ships. If it scores poorly, the interview is developed before the tag.

A simulated operator never hesitates or says "I don't know". Whether a person can answer the questions stays with the operator's real build. The operator also plans one interview with a person answering.

### Setup

Each session gets a short paragraph request and an interface sheet: command lines, field names, error and warning type names, and fixed message wording. The rules are withheld. The session asks through a command, and a simulated operator holding the full specification answers each question in a fresh session. It answers a broad question in general terms and says "no preference" where the specification is silent. Every question and answer is logged.

Each checkpoint starts from one finished full-specification build at the checkpoint before, so the three checkpoints are independent. The kit scripts are `build/interview-batch.sh` and `build/operator-server.py`.

### Status

One dry run is done, on the first checkpoint in the interview condition. It passed every hidden case, asked five questions, and took about ten minutes. The session stated its own proposed rules and asked for correction; five of its proposals were wrong and were corrected.

The other 17 full builds were not run. The measurement moved to the plan step alone: a run stops at the approval, and a model judge counts how many of the withheld rules reached the approved list. That takes a few minutes a run and isolates the interview from the build. The kit scripts are `build/intake-batch.sh` and `build/intake-judge.py`.

Nine runs each, three per checkpoint, same simulated operator:

| | Withheld rules correct in the list, of 20 | Wrong | Missing | Questions asked | Time | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| The plan guide's interview | 19.2 | 0.4 | 0.3 | 39 | 3.4 min | $1.00 |
| A session with the same request and operator, no skill | 18.9 | 0.6 | 0.6 | 40 | 2.4 min | $0.70 |

The plan step as written recovers nearly every withheld rule, so it ships as it is. The session with no skill does about as well, so these runs do not show the interview guidance adding anything with an operator who always knows the answer. The floor condition, a short request with nobody to ask, was not measured.

## Observations to collect in real use

- Whether the interview asks enough.
- Whether a person can review the printed plan.
- Where the reasons behind decisions are recorded.
- Where requirements that are not behavior go.

### Collected

**2026-11-22: `fbk-refactor` and `fbk-test-cleanup` on two modules of a real Go project.** Scores are from golangci-lint over production code, before and after.

| | Harder module, before | after | Easier module, before | after |
| --- | --- | --- | --- | --- |
| Worst function, cognitive complexity | 58 | 11 | 20 | 20 |
| Functions over cognitive 15 | 3 | 0 | 1 | 1 |
| Total cognitive complexity | 156 | 134 | 110 | 102 |
| Functions / production lines | 28 / 787 | 47 / 933 | not reported | not reported |

- **The test check sent the harder module to test cleanup first.** Its tests caught 46 of 86 deliberately wrong versions and failed 5 of 29 correct rewrites. After cleanup they caught 84 of 86 and passed all 29; the held-back third of the kit caught 26 of 28.
- **On the easier module the tests caught 105 of 109 and passed 20 of 20.** The operator went ahead over the four gaps, which were away from the change and were checked by hand in the diff. The work board carries a proposal to offer that choice openly.
- **The refactor left the easier module's worst function alone,** judging it one rule, so it was not split to move a score.
- **The harder module grew:** 19 more functions and about 19% more lines for a 14% drop in total complexity. The worst function fell from 58 to 11.
- **Settling the rules found a real bug** and eight places where documents and code disagreed.
- **Operator's account of the friction:** low and well aimed; the questions asked were ones only the operator could answer.
- **One collision with the 0.6.0 runtime:** test cleanup could not run on the easier module because an open 0.6.0 unit had its test files locked.
- Not measured: whether the next change to either module is cheaper.

**2026-11-24: `fbk-refactor` on a third, larger package of the same project** (20 production files, none added; the diff touches 14). Same linter.

| | Before | After |
| --- | --- | --- |
| Worst function, cognitive complexity | 52 | 15 |
| Functions over cognitive 15 | 10 | 0 |
| Total cognitive complexity | 510 | 440 |
| Production lines | 4,671 | 4,731 |

- **The 16 functions the report lists fell from 314 to 115 in total, and the package fell by 70.** So about a third of the complexity taken out of them was removed and two thirds moved into functions that are new or grew. The two worst functions afterwards, at 15, were not in the list before.
- **The package grew by 60 lines, about 1%,** against 19% on the harder module above.
- **Functions with logic went from 120 to 165.** 49 were pulled out of large bodies or added as shared helpers; exported functions stayed at 30. The longest body fell from 161 lines to 56, the mean from 21 to 15, and the median went from 10 to 11.
- **65 repeated methods became 5.** Fourteen event types each carried the same five header methods; one shared header replaced them. This removal is why the package grew only 1% despite the splitting.
- **The test check caught 364 of 370 wrong versions and passed 62 of 62 correct rewrites.** The six misses were in four behaviours no test guards, checked by hand.
- **The test check scores the tests against the code before the refactor.** The 49 new functions and the reshaped control flow were never tried with wrong versions, and the old wrong versions no longer apply to the new code. The refactored code passed the full suite, the end-to-end run and the live tests.
- Not measured: whether the next change is cheaper.

## Experiment list

Each of these is a candidate addition that needs its own evaluation before it joins the flow:

- A preparatory refactor after the plan is approved and before the build starts, informed by the plan: make the change easy, then make the change. Tried 2026-11-21 as a plan-guide section that ran the refactor skill on the existing code the change lands in, when the session judged that code hard to change. Across ten features, on Firebreak-built code, a specification-only build and the kit's deliberately tangled program, sessions attempted it once (the refactor skill's test check stopped it) and never carried it out; builds with and without it matched on hidden tests, size of change, time and cost. Sessions restructured during the build instead, in the refactor after each test. Removed from 0.7.0. Preparing unconditionally was then tried on the same change, on the tangled program and a specification-only build (four builds): the refactor skill's test check stopped it in two and limited it in a third, the code left behind matched the unprepared builds, and each build took 10 to 20 minutes and $2 to $3 more. Untested: whether preparing first makes the next change cheaper. Side finding: the refactor after each test and the final refactor have no test check of their own, so on code with weak tests they restructure with less protection than the refactor skill would accept.
- A fresh-agent refactor after every task.
- A limit on how long the test suite may take to run.
- Mechanical checks on test bodies.
- A second refactor pass, and refactoring every module of a build made with no method.
- A plain maintainer session and continued change on one-session builds.
- A smaller model as maintainer.
- One session without its per-step review.
- A real operator approving a plan made from a vague request.
- How often to run refactoring as its own unit of work.
- EXACT's interview extras: fixed question types, a summary before the tests, and a check that splits oversized tests.
- Each of the eight on-request skills.

## Changed after the evaluations

Three changes went in without a benchmark run of their own, by the operator's choice:

- **Amending an approved plan mid-build.** A trial on a real project needed it: the guide told the session to approve again, and the tool refused once the build had started.
- **A retrospective for each plan.** It records, and changes nothing the build does.
- **One test per behaviour, checked through several examples.** The flow had written one test per example, and in that trial 14 of 28 steps needed no code because an earlier example's code already passed them. Test cleanup already writes tests this way, and its results on a real project are the evidence for it.

## Known debt carried in

`testplan.py` has functions above the lint check's complexity limit. They are recorded in the complexity backlog and belong to the refactor release that follows 0.7.0.

Found during the 0.7.0 checks and left for a later release:

- The installer copies a local virtual environment and cache folders out of `assets/fbk-scripts` when it installs from a local folder. An install from GitHub is not affected.
- The refactor after each test and the final refactor have no test check of their own.
- The flow keeps a retrospective for each plan, but `fbk-improve` does not read it yet; it reads only 0.6.0 units.
- The complexity measure used for Go results is not yet part of the benchmark kit.
