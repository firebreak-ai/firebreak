Turn the operator's request into a list of requirements, and ask the operator to approve it. Then write one planned test for each requirement. The operator reads the list, not the code.

## Start

When `fbk.py status` shows a plan that is open but not yet approved, an earlier session started this request and stopped before approval. Skip the rest of this section, run `fbk.py plan` to see the answers recorded so far, and continue the list from there.

Ask the operator which way to build, and suggest one session. If the request already says which way, use that and don't ask.

- **One session:** this session writes each test and then its code, and a fresh subagent does the final refactor. Flags: `--session one --tidy agent`.
- **Separate subagents:** one subagent writes the tests, a second reviews them, and a fresh subagent builds each task. No flags.

Save the request word for word in a file, then run `fbk.py init --request <file> --check "<the command that runs the project's whole test suite>"` with the flags of the way the operator chose. When the project configures a linter, add `--lint "<its command over the production code, in a format that prints path:line:col: RULE message>"`: the build then leaves no more lint findings than the code has now.

## Survey the code first

Read the code and tests the request touches before proposing any test. For each requirement in the request, find:

- **Its owner:** the function or module that already does this job. Search by what the code does as well as by its name, and read the likely candidates before choosing. The code for the requirement then goes into that owner, by adding to it or changing it. Write new code to own a requirement only when no existing owner fits, and give the reason in the plan.
- **The tests that describe the behaviour today.** When the change will make one of these tests wrong, plan to change or remove that test, not to add a second test beside it.
- **Existing behaviour the change could break,** in the code it changes. Where no test covers that behaviour, add a protective test to the plan.

When the request starts a new program, or a new part of one with no code to survey yet, make the first test one end-to-end example that runs through the program's real entry point, and mark it `skeleton: true`. Building that test first sets up the files, the main interfaces and the path data takes through the program, before any requirement depends on them.

## Agree the requirements

Find out what the operator wants, then write the list: one requirement for each behaviour, in the operator's words, with examples in given/when/then form. Each requirement will become one behavioural acceptance test. Give every example concrete values. Choose examples at the edges of the requirement, where the result changes, plus a typical case or two. Don't test details the operator has no preference about. "I don't know yet" is a valid answer: record it, leave that behaviour off the list, and ask the operator whether to wait for their answer or go ahead without that behaviour.

The list also names what the survey found: each existing test the change alters or removes, and each protective test it adds.

Record each answer as soon as it is given, with `fbk.py answer "<question>" "<answer>"`. Write the question as you asked it, with any recommendation you made. Write the answer as the full decision it settles, including everything the operator agreed to by saying yes. When you find behaviour worth having that the request does not ask for, set it aside for later with `fbk.py park "<title>"`. Show the operator the whole list and revise it until they approve it, then record their approval as an answer too. This is a critical approval that the operator gives before the build proceeds further.

## Write the list as planned tests

Write one planned test for each approved requirement, checking all of its examples, in the project's own language and test framework. Above each test, put a plan mark: a block of comment lines, in the language's own comment style, that starts with `fbk:planned` and has one field on each line. The tool reads these marks as plain text.

```
# fbk:planned
# test: test_cancelling_refunds_unused_months
# requirement: Cancelling a policy refunds the unused months
# example: Given a 12-month policy at 10 a month, when it is cancelled in month 3, then the refund is 90.
# example: When it is cancelled in month 12, then the refund is 0.
# example: When it is cancelled before it starts, then the refund is 120.
# source: request: a cancelled policy refunds every full month not yet used
# owner: policy.cancel
```

- `test`: the test's name as the test runner reports it.
- `requirement`: what the software must do, in the operator's terms. Each requirement has one test.
- `example`: an example with its concrete values, readable without the code. Give each example its own `example` line.
- `source`: `request: <exact words from the request>` or `answer: <number>`. When a requirement was not in the request and was added while agreeing the list, give the number of the answer that records the operator's approval.
- `owner`: the function or module the test goes through. Add `new_owner: <why no existing owner fits>` when the owner does not exist yet.
- `action`: `add` (the default) for a new test, written now with its mark and no body.
- `action: change`: put the mark above the existing test, set `example` to what it will say, add `was: <what it says today>` and `reason`. Leave its body as it is.
- `action: remove`: put the mark above the existing test with `reason`. Leave the test as it is.
- `action: protect`: a test guarding existing behaviour. It takes `requirement` and `owner` and no `source`.

A test from an earlier change carries an `fbk:acceptance` label: leave that label as it is, and put a `fbk:planned` mark directly above it only when this change alters or removes the test.

Skip every `add` and `change` test, using the project's test framework's own way of skipping a test, so the suite still passes until the build reaches that test.

The tests cover every example on the approved list, and exclude anything not on the list. Within each file, order the new tests from simplest to most complex: the build works through them in that order, grouped by owner.

## Check the plan against the list

`fbk.py plan` prints the plan from the marks and names anything that keeps it from approval. Compare the printout with the list the operator approved. When the printout has every requirement and example from the approved list, and no additions the operator did not approve, run `fbk.py approve --reason "<the operator's words approving the list>"`. That command also checks that the suite passes with the planned tests skipped. If the printout and the list still differ after you correct the marks, take the difference to the operator.

Then run `fbk.py status`. When it says one session does the work, read `build-one-context.md` beside this file; otherwise read `build.md`.
