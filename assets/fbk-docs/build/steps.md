Build a task's behaviour one test at a time. Apply [Domain Concepts and Responsibilities](../domain-concepts.md) from the first example through implementation and review. `fbk.py brief <task>` lists the task's tests in order, the commands that run the suite and the linter, and which owner holds each requirement in this change.

`fbk.py next <task>` names the task's next test. Remove that test's skip, then for each test:

1. Make it pass with the smallest change that keeps every other test passing. A hard-coded value or a narrow condition is fine until a later test needs more. A test that passes as soon as its skip is removed needs no code.
2. Review the code this step touched against the refactor guide, and make each change it calls for, one at a time.
3. Run `fbk.py next <task> --review "<each unit you reviewed, the split you tried or why its code belongs together, and what you changed>"`. This command is the check for the step: it runs the whole suite and the linter, shows what failed, and only then records the step and names the next test. Run a single test yourself while working on it; leave the wider runs to this command.

When the brief names a lint command, each step ends with no more lint findings than the plan started with, and the tool refuses the next step otherwise. Remove a finding your work added by restructuring the code; the rule and its settings stay as they are.

Write the code for each requirement in the function or module the plan chose for it; the brief lists them. Before adding a helper, check whether one already does the job, starting there.

The plan is fixed: the marks stay as approved, and the tool refuses the next step when they differ. When the test bodies are locked, removing a skip is the only change a test file takes. When a test contradicts the request in `.fbk/build/request.md`, stop and report the test, the request's words, and the contradiction.
