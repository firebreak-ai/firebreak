---
name: fbk-build
description: >-
  Firebreak's workflow for building a change: interview the operator, agree a
  plain-language list of behaviours, turn each into a behavioural acceptance
  test the operator approves, then build against the tests one at a time. Use
  when the human wants to start work that changes what the code does, such as
  a new feature or a change to existing behaviour: for example "let's start a
  new feature", "help me change how this works", "help me modify this
  behavior" or "let's kick off a new Firebreak workflow", or invokes
  /fbk-build.
argument-hint: "[request, or path to a file holding it]"
# Source: the interview and test list are adapted from EXACT Coding's example-mapping and test-list skills (MIT) — https://github.com/marcoemrich/agentic_coding_lab — which build on Matt Wynne's Example Mapping.
allowed-tools: Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/fbk-scripts/fbk.py *)
---

Paths starting `../../` are relative to this skill's own folder: resolve each against that folder, and run commands from the project root.

Every `fbk.py` command below means `python3 ../../fbk-scripts/fbk.py <command>`.

The plan for a change is its behavioural acceptance tests: real tests in the project's own language and test framework, each under an `fbk:planned` comment mark while the change is under way and an `fbk:acceptance` label once it is finished. The operator approves a plain-language list of requirements, each behaviour in it becomes one of those tests, and the tests are the only planning record kept.

Run `fbk.py status`.

- When it reports no plan, or a plan that is not approved, read `../../fbk-docs/build/plan.md`.
- When it reports an approved plan done by one session, read `../../fbk-docs/build/build-one-context.md`.
- When it reports an approved plan done by a subagent for each piece, read `../../fbk-docs/build/build.md`.

Keep the plan's retrospective, `.fbk/build/retrospective.md`, from the interview to the finish; `init` creates it. Its log takes a timestamped entry for each thing worth learning from: the operator correcting you or changing direction, a subagent reporting an error, a retry or an unclear instruction, your own wrong assumptions and rework, and each change to the approved plan with its reason. Routine progress stays out of it. Rewrite its summary, a few lines on where the plan stands, what has worked and the main friction so far, after the approval, after each task and before `finish`. The tool logs its own refusals, and `finish` adds facts read from the session logs and keeps the file beside the finished record.

A project folder holds one plan at a time. When a plan is open and the operator asks for something other than the request saved in `.fbk/build/request.md`, the open plan is not theirs to lose by accident: tell them what it was for and how far it has got, and ask which they want.

- **Continue it.** Follow the routing above and take up the new request afterwards.
- **Abandon it.** Remove each `fbk:planned` mark together with the test it added, and restore each test it changed. Ask whether code already built for it stays. Run `fbk.py finish --abandon`, then start the new request.
- **Keep both.** The new request is built in a separate git worktree, which has its own plan.
