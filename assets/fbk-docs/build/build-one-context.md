Build the approved plan yourself, in this session. What you learned in the survey carries into the code, so nothing is read twice.

Read `steps.md` and `steps-own-tests.md` beside this file, plus `../domain-concepts.md` and `../refactor.md`.

## Tasks

`fbk.py tasks` lists the tasks: the planned tests grouped by owner. Work through them in order, each to completion before the next, following `steps.md`. A test that contradicts the request goes to the operator. When the operator changes the plan, edit the marks, show them `fbk.py plan`, which lists what changed since the last approval, and run `approve` again; tests the build has already reached keep their marks.

Run the full test suite only before handoff to the final refactor. Fix any failures before handoff so that refactoring starts from a known-good state.

## Final refactor

When every task is complete, all the production code this change touched, as `git diff` names it, is reviewed against `../refactor.md`. The review looks for what no single task could show: the same knowledge written in two places, and new functions that handle more than one requirement.

`fbk.py status` says who does it. When it says this session, do the review yourself. When it says a fresh subagent, launch a fresh subagent, one that has seen none of this conversation: give it `../refactor.md`, `../domain-concepts.md`, the diff's file list, the focused test commands and the lint command, and have it make the changes. A reader who did not write the code sees its shape as the next maintainer will. `fbk.py finish` refuses while the code has more lint findings than the plan started with.

## Finish

Run the focused tests for the affected modules, then run `fbk.py finish`. When it lists tests the plan marks for removal, delete exactly those tests and run it again. On success it turns each `fbk:planned` mark into the lasting `fbk:acceptance` label. Check first that no planned test is still skipped. Then tell the operator what was built, which tests were added, changed and removed, and what is parked.
