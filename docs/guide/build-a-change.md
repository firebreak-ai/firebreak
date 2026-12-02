# Building a change

`/fbk-build` builds one change to your project. You describe what you want, answer some questions, and approve a list of behaviors. Each behavior becomes a test, and the code is written to pass those tests one at a time, then refactored. This page goes through it in more detail than the [README](../../README.md).

## Before you start

You need a command that runs your whole test suite. Firebreak runs it at the end of every step, so no step can leave the suite broken. If your project has a linter, give Firebreak that command too, and each step has to leave no more lint findings than there were when the plan started.

Any language and test framework works. Firebreak keeps its plan in comments in your test files, so it never has to understand the test code itself.

## Starting

Type `/fbk-build` and say what you want, in your own words. Firebreak keeps your request word for word and checks the plan against it later.

It then asks how to build:

- **One session** (the suggested default). The session that interviewed you writes each test and then the code for it, and a fresh agent does the final refactor. It's faster and cheaper, and what you worked out in the interview carries straight into the code.
- **Separate subagents.** One agent writes the tests, another reviews them, and then they're locked so they can't be bent to fit the code. A fresh agent builds each group of tests. It takes longer and costs more.

## The interview

Before asking you anything, Firebreak reads the code and tests your change will touch. It looks for code that already does the job, so the change extends it instead of building a second copy next to it. It looks for existing tests your change will make wrong, so they get changed or removed rather than left contradicting the new ones. And where your change touches code no test covers, it adds a test to protect the current behavior first.

Then it asks about what it can't work out from the code. Three answers are worth knowing about:

- **"No preference."** Anything you don't care about is left untested, so the tests don't lock in an arbitrary choice.
- **"I don't know yet."** That behavior stays out of the list until you have an answer. Often the best move is to pause, find out, and come back - [Getting good results](../../README.md#getting-good-results) in the README describes how I do that.
- **"Not now."** Something worth having that this change doesn't need gets written down and left out.

## The list you approve

Each entry is a rule in plain words, shown with a few examples that use real values: the edges of the rule and a typical case or two.

> **Cancelling a policy refunds the unused months**
> - Given a 12-month policy at 10 a month, when it is cancelled in month 3, then the refund is 90.
> - When it is cancelled in month 12, then the refund is 0.
> - When it is cancelled before it starts, then the refund is 120.

The list also shows what Firebreak found when it read your code: which existing tests change or go and why, the tests it added to protect current behavior, and your recorded answers. Read it carefully. Firebreak builds exactly what the list says, and anything missing from the list will be missing from the result.

Approving the list is the only approval you give. Firebreak then writes each entry as one real test that checks all of its examples, with a comment block above it called a plan mark:

```
# fbk:planned
# test: test_cancelling_refunds_unused_months
# rule: Cancelling a policy refunds the unused months
# example: Given a 12-month policy at 10 a month, when it is cancelled in month 3, then the refund is 90.
# example: When it is cancelled in month 12, then the refund is 0.
# example: When it is cancelled before it starts, then the refund is 120.
# source: request: refunds the unused months
# owner: policy.cancel
```

There's no separate plan document; the marks are the plan. Firebreak prints the plan from them, and once you've approved it, it won't carry on if a mark changes without your approval.

## The build

Every planned test starts out skipped, using your test framework's normal way of skipping. Then the build takes them one at a time:

1. Remove the skip and watch the test fail.
2. Make it pass with the smallest change that keeps every other test passing.
3. Refactor the code that step touched.
4. Close the step. Firebreak runs the whole suite and the linter, and won't name the next test until both are clean.

Some tests pass as soon as the skip comes off, because an earlier step already built what they check. That's fine.

In separate-subagents mode, the agents doing the build can't edit the tests beyond removing the skip. In either mode, if a test turns out to contradict your request, the build stops and asks you rather than quietly changing the test.

## Changing the plan mid-build

Sometimes the build shows the plan was wrong - a choice you made breaks tests nobody expected it to touch, for example. You can change the plan without starting over. Firebreak shows you what changed since your last approval, and you approve again. Tests that have already been built stay as you approved them, so a change can only add tests or change ones the build hasn't reached yet.

## The final refactor

Once every test has had its turn, a fresh agent looks over all the code the change touched. It's looking for what no single step could see: the same knowledge written in two places, or functions that ended up making more than one decision. The whole suite is its safety net. The README explains [why the refactor is a separate step](../../README.md#why-the-refactor-is-a-separate-step).

## Finishing

Firebreak checks that every planned test passes, deletes any tests the plan said to remove, and turns each plan mark into a permanent label: `fbk:planned` becomes `fbk:acceptance`, and the rule and examples stay. That way your test files read as a description of what the program is supposed to do. Later plans leave these tests alone unless they set out to change one.

You get a report of what was built, which tests were added, changed or removed, and what was set aside for later.

## The retrospective

Each plan keeps a running log of what helped and what got in the way: when you corrected the agent, errors it hit, instructions that were unclear, and each change to the plan. At the end, Firebreak adds facts from the Claude Code session logs, when the build ran in Claude Code, such as how long the work took and how many tokens it used. It's the evidence for deciding what to improve in Firebreak next.

## Where things live

Everything for a plan - your request, your answers, the retrospective - lives in `.fbk/build/` in your project, and Firebreak tells git to ignore that folder. What stays in your code is the `fbk:acceptance` labels in your test files.

One project folder holds one plan at a time. If you ask for something new while a plan is open, Firebreak tells you what the open plan is and asks whether to continue it, drop it, or build the new request in a separate git worktree.
