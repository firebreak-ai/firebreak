# Test cleanup: testplan

Target: `assets/fbk-scripts/testplan.py` and `assets/fbk-scripts/session_logs.py`, with their test file `assets/fbk-scripts/tests/test_testplan.py`.

Test command (from the repository root):

```bash
cd assets/fbk-scripts && uv run --quiet python -m pytest -q tests/test_testplan.py
```

## Rules

Entry point: the `testplan.py` command line, run as `python3 testplan.py [--root <folder>] <command> ...` with the commands `init`, `answer`, `park`, `plan`, `approve`, `lock`, `tasks`, `brief`, `next`, `status` and `finish`; the files it reads and writes in the project; and the environment variable `CLAUDE_CONFIG_DIR`. `session_logs.py` is internal: only `testplan.py` calls it, so its rules are observed through `finish`. The tool's internal function names, its state file `plan.json` and that file's layout are open.

Wherever a rule says the tool *shows* or *names* something, the output must carry that information; its wording, layout and order are open unless the rule says otherwise. A *refusal* means the command exits non-zero, prints a message saying why on standard error, changes no recorded state apart from what rule 15 says of tests marked `remove`, and, while a plan is open, adds one line naming the command and the refusal's first line to the retrospective's log.

1. **Plan marks.** A plan mark is a line whose only text, apart from comment punctuation, is `fbk:planned`, followed by consecutive lines each holding one field `name: value` in the same comment style. The mark ends at the first line that is not a field. The fields are `test`, `action`, `rule`, `example`, `source`, `owner`, `new_owner`, `was`, `reason` and `skeleton`. Any comment style works: `#`, `//`, `--`, ` * `, `/* ... */`, `<!-- ... -->`, and indented forms. Several `example` lines are kept as several cases, in order. A mark without `action` is `add`. A test is named by its file's path from the project root and its `test` field. An `fbk:acceptance` label is read the same way but is never part of a plan. Evidence: plan guide "Write the list as planned tests"; glossary "plan mark"; the tool's docstring.

2. **Where marks are read.** Marks are read from the files matching the `--tests` globs given at `init`; without them, from every file git tracks or would track; outside a git repository, from every file. Files inside `.git`, `.fbk`, `.claude`, `node_modules`, `.venv`, `venv` and `__pycache__` are never read, and files that are not text are passed over. A `--tests` glob may name files that do not exist yet when `init` runs, since the session writes new test files after `init`. Evidence: `init --help`; the 0.7.0 plan "works with any language"; plan guide, which runs `init` before the marks are written.

3. **What a plan needs.** `plan` and `approve` refuse, naming the test and what is missing or wrong, when a mark: has an action other than `add`, `change`, `remove` or `protect`; lacks `test`, `rule` or `example`; lacks `owner`, unless it is `remove`; lacks `reason` for `change` or `remove`; lacks `was` for `change`; has a `source` on a `protect` mark; or, for any other action, lacks a `source` of the form `request: <words>` whose words, ignoring spacing and capitals, appear in the saved request, or `answer: <n>` naming a recorded answer. Two marks naming the same test are refused too. `approve` refuses a plan with no marks. Evidence: plan guide field list; `needed_fields` messages tell the session what to add.

4. **Starting a plan.** `init --request <file> --check <command>` saves the request word for word in `.fbk/testplan/request.md`, writes `.fbk/testplan/.gitignore` containing `*`, and creates `.fbk/testplan/retrospective.md` with a `## Summary` and a `## Log` section when none exists. `init` refuses when a plan is already open, and refuses `--session one` with `--bodies author`. The defaults: `--session agents`; test bodies by a separate author with `--session agents`, by the implementer with `--session one`; the final refactor by a fresh subagent with `--session agents`, by this session with `--session one`; `--tidy` overrides the final-refactor choice. With `--lint`, the lint command's findings are counted when the plan starts. Commands other than `init` refuse when no plan is open. Evidence: skill "`init` creates it"; plan guide; build guides.

5. **Answers and parked items.** `answer "<question>" "<answer>"` records the answer and names its number, counting from 1; `park "<title>"` records the item. Both appear in `plan`. Evidence: plan guide.

6. **The printed plan.** `plan` shows each rule once with its tests, apart from `protect` tests, which appear in their own part. For each test it shows: its kind (new, change, remove, protect); every example; for `change`, what the test says today (`was`) and why (`reason`); for `remove`, why; for every kind but `remove`, the owner, and the `new_owner` reason when given; its source, as the request's quoted words or the answer's number; and its name. It also shows the count of rules and of tests of each kind, every recorded answer with its question, and every parked item. After an approval it also lists the tests added, changed and dropped since that approval, or says nothing has changed. A plan with problems is printed and then refused, naming every problem. Evidence: plan guide "Check the plan against the list"; build guides "lists what changed since the last approval".

7. **Approval.** `approve --reason <words>` refuses unless the plan reads cleanly (rule 3) and the check command passes; on success it records the approval and names what comes next. With bodies by a separate author, the next step is writing and reviewing the bodies, then `lock`; otherwise `tasks`. Evidence: plan guide "it also confirms the suite passes with the planned tests skipped".

8. **The approved plan is fixed.** After approval, `lock`, `brief`, `next` and `finish` refuse when any mark has been added, dropped or changed in any field, until the plan is approved again. Before any approval they refuse too. Evidence: steps guide "the tool refuses the next step when they differ"; test-author guide.

9. **Amending mid-build.** A new `approve` after some tests have had their turn refuses when a mark of a test that has had its turn was changed or dropped, and otherwise records the new approval, says task numbers may have moved, and, with bodies by a separate author, requires a new `lock` before the next step. Evidence: build guides "Tests that have already had their turn keep their marks; added and changed tests get bodies, a review and a new lock".

10. **The lock.** With bodies by a separate author, `lock` refuses unless the approved plan is unchanged and the check passes, and records each file holding a mark. After that, `next` and `finish` refuse when a locked file is missing or differs from its locked text by anything other than text removed, naming the file. Before a lock, `next` refuses. With bodies by the implementer, `lock` refuses and says there is no lock. Evidence: steps guide "removing a skip is the only change a test file takes"; build guide.

11. **Tasks.** The tests to build are the `add` and `change` marks. They form tasks by owner, numbered from 1 in the order each owner first appears in file then line order; tests marked `skeleton: true` (or `yes`) form task 1 together, ahead of every owner. Within a task, tests keep file then line order. `tasks` shows each task's number, owner and tests, and which tests have had their turn. `remove` and `protect` marks form no task. Evidence: build guides; plan guide "tests are built in that order, grouped by owner".

12. **The brief.** `brief <task>` shows the task's tests in order with each rule and every example, the check command, the lint command when there is one with the starting count of findings, who writes the bodies, and each owner in the plan with its rules. An unknown task number is refused. Evidence: steps guide.

13. **Steps.** `next <task>` names the task's next test that has not had its turn and records that its turn has come. When a test of the task has had its turn and has no review yet, `next` first closes that step: it refuses without a non-blank `--review`, refuses when the check command fails, showing the command's output, and refuses when the lint command reports more findings in total than when the plan started, showing the findings in the files whose count rose. Only then does it record the review and name the next test. Without an open step, it still refuses when the check fails. When every test of the task has had its turn and its review, it says the task is complete. Evidence: steps guide "This command is the check for the step: it runs the whole suite and the linter, shows what failed".

14. **Status.** `status` shows who does the work (a subagent for each piece, or one session), who does the final refactor, who writes the bodies, the number of tests and problems, whether the plan is approved and locked, how many tests have had their turn, and how many steps were reviewed. Evidence: skill, plan guide and build guides branch on what `status` says.

15. **Finishing.** `finish` refuses while: the plan has problems; nothing was approved; a test to build has not had its turn and its review; a locked file changed beyond removed text; the lint command reports more findings than at the start; or the check fails. While tests marked `remove` are still present it refuses, naming them, and from then on the lock no longer stops their deletion. Once they are gone, it refuses when the remaining marks differ from the approved plan in anything but the removed tests. On success, each `fbk:planned` mark becomes an `fbk:acceptance` label that keeps only its `test`, `rule` and every `example` line, in the file's own comment style, with the rest of the file unchanged. A planned mark directly above an existing `fbk:acceptance` label replaces that label. Evidence: build guides "On success it turns each `fbk:planned` mark into the lasting `fbk:acceptance` label"; the 0.7.0 plan.

16. **Abandoning.** `finish --abandon` ends an open plan without the checks above and leaves the test files as they are. Evidence: skill "Abandon it".

17. **The finished record.** A finish or abandon leaves in `.fbk/testplan/` exactly `.gitignore`, a `finished-<time>.json` record holding the request word for word, and `finished-<time>-retrospective.md`; the request file and everything else of the plan are gone, so `init` can start a new plan. Files of earlier finished plans stay. Evidence: architecture overview "A finished plan leaves a `finished-<time>.json` record and its retrospective there"; skill.

18. **The retrospective.** The session's own text in `.fbk/testplan/retrospective.md` is kept through the finish. The tool adds a log line for each refusal while a plan is open. At the finish it adds a `## Session facts` section and keeps the file as `finished-<time>-retrospective.md`. A new plan starts a fresh retrospective. Evidence: skill paragraph on the retrospective.

19. **Session facts.** The facts come from Claude Code's session logs for this project: the `.jsonl` files in `<config>/projects/<project path with every character other than a letter or digit replaced by ->/`, and the subagent logs in `<session>/subagents/` below it, where `<config>` is `CLAUDE_CONFIG_DIR` or else `~/.claude`. Only records timestamped from the plan's start to its finish count. The facts are: the time span of activity; the number of sessions and of subagents with activity in the window; input tokens (including cache reads and cache creation) and output tokens by model, counting a reply that spans several records once; compactions; operator interruptions; tool calls the operator rejected; and each failed tool call with its tool's name and the first line of its error, with the count of lines that could not be read. When no log folder exists the facts say so. Reading the logs never makes the finish fail. Evidence: `session_logs.py` docstring; skill; architecture overview "facts read from the Claude Code session logs".

20. **Success.** A command that is not refused exits 0. Evidence: the skill and guides run the commands and treat a refusal as the signal to act.

## Open details

Tests do not check these: the wording, layout and order of every message and printout, apart from the field names and `fbk:` words in test files; the exact non-zero exit code; the state file's name and layout and the locked copies' folder; the timestamp format inside `finished-<time>` names; how many lines of check output or lint findings a refusal shows; how many failed tool calls the facts list before saying how many more there are; the exact text the `.gitignore` and a new retrospective hold beyond what the rules name; whether a field's name matches regardless of capitals; field lines whose comment style differs from the mark's; a value that itself contains `*/` or `-->`; marks in files that are not UTF-8 text; what `answer`, `park`, `tasks` and `status` do after approval or mid-build beyond the rules; the order of tasks with equal owners across files; symbolic links among test files; `--root` naming a folder that does not exist; a lint command that fails or prints nothing; whether session logs written before the plan started but inside the folder are opened; facts when records carry no timestamp or a malformed one; a mark whose field has an empty value, such as `action:` with nothing after it; whether the lint command's findings are read from standard error as well as standard output; how a mark with no `rule` is grouped in a printout; whether a change only to the spacing around a field's value counts as a change; whether removed text is judged by character or by line; whether `skeleton` values match regardless of capitals; a planned mark directly above an acceptance label of a different test; a subagent log whose session has no records in the window; whether the window's end includes the finish's own second.

## Report (2026-11-30)

The build-flow tool's tests now check the twenty rules above through the `testplan.py` command line, and no longer break when the tool's messages, exit code or file layouts are correctly reworded. Production code is unchanged.

### Scores

Each kit file is a version of the tool: a correct rewrite the tests should pass, or a wrong version that breaks one rule and the tests should fail.

| | Before | After |
| --- | --- | --- |
| Working part: correct rewrites that broke tests | 4 of 9 | 0 of 9 |
| Working part: wrong versions caught | 16 of 36 | 35 of 36 |
| Held-back part: correct rewrites that broke tests | 1 of 5 | 0 of 5 |
| Held-back part: wrong versions caught | 7 of 18 | 15 of 18 |

The working-part miss lets `next` go ahead when a locked file is deleted; every locked file holds a mark, so deleting one also changes the plan and the tool refuses anyway. It cannot be told apart from the correct tool through the command line.

The held-back part was scored once, after the trim; the figures above are that score. Its three misses were real gaps, and a test for each was added afterwards at the operator's request:

- **Rule 1:** a mark that carries on past a line holding only comment punctuation, such as a bare `#`.
- **Rule 5:** `park` replacing the earlier parked items rather than adding to them.
- **Rule 10:** the lock comparison ignoring added blank lines or changed indentation in a locked file.

With those three tests the held-back part catches 18 of 18 and the working part is unchanged.

### Is every test worth keeping?

The kit's logs show which tests fail on each of its 50 wrong versions. 29 tests are the only test catching at least one wrong version. 26 catch wrong versions alongside other tests; each guards a different part of a rule, such as the suite check at approval, the lock, a step and the finish, which one shared mistake breaks together and a mistake in one command breaks alone. Five caught none: four are the only test of their rule (approval of an empty plan, one session with a separate author, the retrospective keeping the session's text, unreadable logs never stopping the finish) and stay; the fifth, `init` saving the request and starting the retrospective, repeated checks other tests make and was merged into them. The no-plan-open refusal went from eleven cases, one per command, to four, since every command reaches it through the same code.

### What changed

- `assets/fbk-scripts/tests/test_testplan.py` went from 21 tests (33 cases) in 433 lines to 59 tests (108 cases) in 974 lines. Seventeen of the old tests pinned message wording, the refusal exit code 1, the layout of `status`, `tasks` and the session facts, or the exact text of `.gitignore` and a new retrospective; each is rewritten to check what the rules name, or merged into another test.
- One shared check covers every refusal: a non-zero exit, a reason on standard error, no project file changed, and one retrospective log line naming the command and the reason.
- Printouts are checked for the information a rule names: test names, examples, owners, quoted request words and counts. Where a rule says a setting must show, as in `status` and `brief`, a test compares the output of two plans that differ only in that setting.
- New tests cover rules the old suite did not reach: where marks are read (outside git, inside git with untracked and ignored files, `--tests` patterns naming files not yet written, files that are not text), where a mark ends, the defaults for who does what, the order of tasks across files, `skeleton: yes`, each separate `finish` refusal, the label keeping the file's comment style, and the session facts' folder, counts and failure handling.
- Test helpers sit inside the test file: a `Project` class driving the tool in a temporary folder, a mark builder and two small text helpers.

### Possible bugs

Each gets its own test-first fix, with the operator's approval.

1. **The lock stops guarding after the first removal refusal** (rule 15). Once `finish` refuses over tests marked `remove`, any edit to a locked file passes `finish`, not only the deletion of those tests.
2. **Two plans finished in the same second overwrite one record** (rule 17). `finished-<time>` names go down to the second, so the second finish replaces the first plan's record and retrospective.

### Follow-ups

- The printout's counts by kind and the separate part for `protect` tests cannot be checked without fixing the printout's wording; a numbers-swapped count line passes.
- The activity time span in the session facts cannot be checked without fixing a date format.
- A missing locked file, and `finish` with a plan that has problems, are refused through the changed-plan check, so neither has a test of its own.
- `testplan.py` names its state file `plan.json` with a comment about the 0.6.0 runtime reading `state.json` files; that runtime is gone, so the comment is stale.
- `tests/installer/test-current-assets-install.sh` checks the exact wording of `status` lines, which this cleanup calls open.
