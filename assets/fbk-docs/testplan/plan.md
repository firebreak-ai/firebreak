Turn the operator's request into a list of requirements the operator approves, then into the planned tests that carry it. The operator reads the list, not the code.

## Start

When `testplan.py status` shows a plan that is open and not approved, it is this request continued: skip the steps of this section, run `testplan.py plan` to see the answers recorded so far, and carry on from where the list stands.

Ask the operator which way to build, and suggest one session. A request that already names the way is the answer.

- **One session:** this session writes each test and then its code, and a fresh subagent does the final refactor. Flags: `--session one --tidy agent`.
- **Separate subagents:** one subagent writes the tests, a second reviews them, and a fresh subagent builds each task. No flags.

Save the request word for word in a file, then run `testplan.py init --request <file> --check "<the command that runs the project's whole test suite>"` with the flags of the way the operator chose. When the project configures a linter, add `--lint "<its command over the production code, in a format that prints path:line:col: RULE message>"`: the build then leaves no more lint findings than the code has now.

## Survey the code first

Read the code and tests the request touches before proposing any test. For each rule in the request, find:

- **Its owner:** the function or module that already does this job. Search by responsibility as well as by name, and read the plausible alternatives before choosing. The rule then extends that owner or changes it. A rule gets a new owner only when no existing one fits, and the plan states why.
- **The tests that describe the behaviour today.** A test the change makes wrong is changed or removed in the plan; the change does not add a second test beside it.
- **Existing behaviour the change puts at risk** in an owner it alters. Where no test covers that behaviour, the plan adds a protective test.

When the request starts a new program or a new area with no code to survey, the first test is one end-to-end example through the real entry point, marked `skeleton=True`. Building it makes the layout, top-level interfaces and data flow exist before any rule depends on them.

## Agree the requirements

Find out what the operator wants, then write the requirements as behavioural acceptance tests: one for each behaviour, named by its rule in the operator's words, with examples in given/when/then form. Give every example concrete values, and choose examples that show the rule's boundaries plus a typical case or two. Leave untested what the operator has no preference about. "I do not know yet" is an answer: record it, leave that behaviour out of the list, and tell the operator the list waits on it or goes ahead without it, as they choose.

The list also names what the survey found: each existing test the change alters or removes, and each protective test it adds.

Record each answer as it comes, `testplan.py answer "<question>" "<answer>"`, and park behaviour worth having that the request does not ask for, `testplan.py park "<title>"`. Show the operator the whole list and revise it until they approve it, then record their approval as an answer too. This is the operator's one approval.

## Write the list as planned tests

Each approved behaviour becomes one planned test that checks all of its examples, written in the project's own language and test framework. Above each one goes a plan mark: a block of comment lines, in the language's own comment style, that starts `fbk:planned` and gives one field a line. The tool reads these marks as text.

```
# fbk:planned
# test: test_cancelling_refunds_unused_months
# rule: Cancelling a policy refunds the unused months
# example: Given a 12-month policy at 10 a month, when it is cancelled in month 3, then the refund is 90.
# example: When it is cancelled in month 12, then the refund is 0.
# example: When it is cancelled before it starts, then the refund is 120.
# source: request: a cancelled policy refunds every full month not yet used
# owner: policy.cancel
```

- `test`: the test's name as the test runner reports it.
- `rule`: the behaviour's rule in the operator's terms. Each rule has one test.
- `example`: an example with its concrete values, readable without the code. Give each example its own `example` line.
- `source`: `request: <exact words from the request>` or `answer: <number>`. A rule that first appeared in the approved list names the answer that records the approval.
- `owner`: the function or module the test goes through. Add `new_owner: <why no existing owner fits>` when the owner does not exist yet.
- `action`: `add` (the default) for a new test, written now with its mark and no body.
- `action: change`: put the mark above the existing test, set `example` to what it will say, add `was: <what it says today>` and `reason`. Leave its body as it is.
- `action: remove`: put the mark above the existing test with `reason`. Leave the test as it is.
- `action: protect`: a test guarding existing behaviour. It takes `rule` and `owner` and no `source`.

A test from an earlier change carries an `fbk:acceptance` label: leave that label as it is, and put a `fbk:planned` mark directly above it only when this change alters or removes the test.

Hold every `add` and `change` test back with the test framework's own way of skipping a test, so the suite passes until each test's turn comes.

The tests carry every example of the approved list and nothing the list lacks. Order a file's new tests from simplest to most complex: tests are built in that order, grouped by owner.

## Check the plan against the list

`testplan.py plan` prints the plan from the marks and names anything that keeps it from approval. Compare the printout with the list the operator approved. When it carries every rule and example of the list and nothing more, run `testplan.py approve --reason "<the operator's words approving the list>"`; it also confirms the suite passes with the planned tests skipped. A difference that correcting the marks does not remove goes back to the operator.

Then run `testplan.py status`. When it says one session does the work, read `build-one-context.md` beside this file; otherwise read `build.md`.
