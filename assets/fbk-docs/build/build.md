Build the approved plan. The lead coordinates: each piece of work below runs in its own fresh subagent, one that has seen none of this conversation, one at a time, and the lead's part is launching them, reading what they return, and running `fbk.py`. Ask each subagent to return, with its result, any errors, retries or instructions it found unclear, for the retrospective.

`fbk.py status` shows who writes the test bodies. When it is the implementer, start at "Tasks".

## Test bodies

Launch one subagent to write the bodies. Give it `test-author.md` beside this file, `../domain-concepts.md`, the path `.fbk/build/request.md`, and the output of `fbk.py plan`.

Then launch a fresh subagent to review them, with `test-review.md` beside this file and the same two inputs. There is one review pass: have the author correct what the reviewer reports, then run `fbk.py lock`.

A report that the plan itself is wrong, from the author, the reviewer or an implementer, goes to the operator, since the plan is what the operator approved. A changed plan needs `fbk.py plan`, which lists what changed since the last approval, and `approve` again. Tests the build has already reached keep their marks; added and changed tests get bodies, a review and a new lock as above.

## Tasks

`fbk.py tasks` lists the tasks: the planned tests grouped by owner. Run them in order, each to completion before the next starts, so each implementer sees the code the last one left.

Give each implementer the output of `fbk.py brief <task>`, `steps.md` beside this file, `../domain-concepts.md` and `../refactor.md`. Ask it to return what it built, the tool's last message, and anything it noticed outside its task. When the implementer writes the test bodies, also give it `steps-own-tests.md` beside this file.

An implementer that reports a test contradicting the request has stopped on purpose. Take the report to the operator.

Run the full test suite only before handoff to the final refactor. Fix any failures before handoff so that refactoring starts from a known-good state.

## Final refactor

When every task is complete, launch one subagent with `../refactor.md` and `../domain-concepts.md` to review all the production code this change touched, as `git diff` names it. It looks for what no single task could show: the same knowledge written in two places. Give it the focused test commands and any configured lint command: `fbk.py finish` refuses while the code has more lint findings than the plan started with.

## Finish

Run the focused tests for the affected modules, then run `fbk.py finish`. When it lists tests the plan marks for removal, delete exactly those tests and run it again. On success it turns each `fbk:planned` mark into the lasting `fbk:acceptance` label. Check first that no planned test is still skipped. Then tell the operator what was built, which tests were added, changed and removed, and what is parked.
