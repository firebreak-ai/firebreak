# Firebreak

[![CI](https://github.com/firebreak-ai/firebreak/actions/workflows/ci.yml/badge.svg)](https://github.com/firebreak-ai/firebreak/actions/workflows/ci.yml)

Firebreak is my personal workflow for building software with AI coding agents. I use it with Claude Code, and it also runs on other agents that support skills. You describe what you want, it interviews you so that you align with the agent on the desired behavior, and you approve a plain-language list of acceptance criteria. These are turned into behavioral acceptance tests - tests that prove the required functionality. The code is then written to pass the tests, and then refactored for maintainability.

We all know the core problems of AI-generated code. This is an attempt to mitigate the maintenance challenges. Code written using Firebreak should be correct, but correct is not enough. It should also be simpler, easier to understand, cheaper to change in the future, and have behavioral acceptance tests that define clearly what the code is *supposed* to do, and prove that it does that.

My evaluations focus on Python, Golang and Rust, but the framework is specifically language-agnostic.

## Install

Requires Python 3.11+ and an AI coding agent that supports skills.

| Agent | Status |
|---|---|
| [Claude Code](https://docs.anthropic.com/en/docs/claude-code) | Primary: everything is built and evaluated on it |
| [Codex](https://github.com/openai/codex) | Tested |
| GitHub Copilot CLI, Devin, opencode | Expected to work, not tested |

Problems on any agent: please open a [GitHub issue](https://github.com/firebreak-ai/firebreak/issues).

### Claude Code

On Claude Code 2.1.275 or later, install it in one step from inside a session:

```
/plugin install firebreak --marketplace firebreak-ai/firebreak
```

Or, from the shell, add its marketplace, then install it:

```bash
claude plugin marketplace add firebreak-ai/firebreak
claude plugin install firebreak@firebreak-ai
```

This installs it for you in every project. To install it for one project only, add `--scope project`; that records it in the project's `.claude/settings.json`, so teammates who trust the project are offered it too. Run `/reload-plugins` or restart Claude Code afterwards.

Skills appear as `/fbk-build`, `/fbk-refactor` and so on; the full names such as `/firebreak:fbk-build` also work. If Claude starts a Firebreak skill on its own, Claude Code asks once before running it; typing the skill's name skips that.

Update with `claude plugin update firebreak@firebreak-ai`. Remove it with `claude plugin uninstall firebreak@firebreak-ai`.

**Upgrading from 0.7.2 or earlier,** which used `install.sh`: delete the copied files before installing the plugin. They are `skills/fbk-*`, `fbk-docs/`, `fbk-scripts/` and `.firebreak-manifest.json` in `~/.claude`, or in the project's `.claude`. Cross-model review now reads `.claude/automation/config.json` in place of `config.yml`: copy the same settings across as JSON.

### Codex

```bash
codex plugin marketplace add firebreak-ai/firebreak
codex plugin add firebreak@firebreak-ai
```

Start a skill with `$fbk-build`, `$fbk-refactor` and so on.

### GitHub Copilot CLI

```bash
copilot plugin marketplace add firebreak-ai/firebreak
copilot plugin install firebreak@firebreak-ai
```

Start a skill with `/fbk-build` and so on.

### Devin

```bash
devin plugins install firebreak-ai/firebreak#assets
```

Start a skill with `/fbk-build` in Devin's CLI or desktop app, or `@skills:fbk-build` in a cloud session.

### Other agents, and manual install

Clone this repository and have your agent load skills from the clone's `assets/skills` folder itself; for opencode, add that path to `skills` in `opencode.json`. Skills find their guides and scripts by paths relative to their own folder, so a copy or link of a single skill folder won't work. Update with `git pull`.

**Subagents.** `fbk-test-cleanup`, `fbk-refactor` and `fbk-build` in subagent mode start subagents, so they need an agent that can: not Devin's cloud sessions.

## Build a change

Start `fbk-build` (`/fbk-build` in Claude Code) and say what you want. The diagram shows what happens next, and who does it.

<p align="center"><img src="docs/images/build-flow.svg" alt="You say what you want, answer interview questions and approve a list of behaviors, each shown by examples. After the approval Firebreak builds one test at a time with a refactor after each, refactors the whole change and reports." width="760"></p>

You start it, answer questions, and approve once. Everything after the approval runs without you, unless a test turns out to contradict your request or you decide to change the plan.

A list entry looks like this:

> **Cancelling a policy refunds the unused months**
> - Given a 12-month policy at 10 a month, when it is cancelled in month 3, then the refund is 90.
> - When it is cancelled in month 12, then the refund is 0.
> - When it is cancelled before it starts, then the refund is 120.

Each entry becomes a test, and the build takes them one at a time:

<p align="center"><img src="docs/images/build-loop.svg" alt="Four tests for an insurance policy, one per behavior, start out skipped. For each in turn, Firebreak removes its skip and sees it fail, makes it pass, refactors the code that step touched, and closes the step when the whole suite and the linter pass. Beneath the tests, a picture of the code grows as each test passes and gets simpler at each refactor. When all four pass, a fresh agent refactors the whole change and merges a requirement that had been written in two places." width="760"></p>

[Building a change](docs/guide/build-a-change.md) walks through every step in more depth: the interview, the list, the build loop, changing the plan mid-build, and the retrospective Firebreak keeps.

### Getting good results

- **Keep each run to one change.** Ask for something you would be willing to review in one sitting: a small first version, one layer such as the database, or one feature. Small steps work better than everything at once, as they do without AI.
- **Pause when you cannot answer yet.** The interview will raise things you had not thought about, and some of them you will not be able to settle on the spot. That is the interview doing its job. Stop there and work with Claude directly to find out: read the code together, build a rough version to look at, or run a small experiment. Then return to the interview with what you learned. A guess you approve becomes a tested requirement, so an honest "I do not know yet" is the better answer.
- **Read the list before you approve it.** Firebreak builds what the list says. A detail that is missing from the list will be missing from the result. Nobody can ask about something neither of you thought of, so expect to find a few of those later and fix them with another small change.
- **One change at a time per worktree.** Firebreak keeps one plan per project folder and will ask before dropping an unfinished one. To work on a second change at the same time, use a separate git worktree.
- **Say "no preference" when you have none.** Whatever you have no opinion on is left untested, which keeps the tests from locking in arbitrary choices.

I often run into a problem that requires an experiment. I usually just ask the agent to help me write up the needed experiment to evaluate the best direction for the feature requirements. The result of the experiment becomes the answer to the interview question, and we move on. Depending on the size of the feature or experiment, this could be done in the same session or across separate sessions; the safest method is to just tell the agent to pause the interview with a markdown file to pick up later, then clear context and run the experiment. When you have your answer, resume from the markdown file in another fresh session and carry on. I find that running a quick experiment is often better than making a guess.

### Behavioral acceptance tests

A behavioral acceptance test is a test that works as an oracle of correctness: it says whether the program does what it is supposed to do, without caring how the code does it. Each one checks one behavior, using examples of its requirement, through the code's real entry point, the same way the rest of the program or a user would call it. The list entry above becomes one of these: a single test that checks all three refunds.

A good one passes for any correct implementation and fails for a plausible wrong one. That is what makes refactoring safe: the code underneath can be restructured as much as it needs, and the tests only fail when the behavior actually deviates from your intent. Tests that check *how* the code is written - which internal function got called, the exact wording of a message nothing depends on - do the opposite. They break on every correct rewrite, and the usual response is to edit the test until it passes, at which point it proves nothing.

Firebreak works to keep the tests in the first group. Details you have no preference about are left untested, so the tests don't lock in arbitrary choices. When a build finishes, each test keeps a label with its requirement and examples, so the suite reads as a plain description of what the program does - documentation that can't go stale, because it runs. `/fbk-refactor` and `/fbk-test-cleanup` check an existing suite against deliberately broken versions and correct rewrites of the code, to find tests that miss real mistakes or that pin the implementation.

Behavioral acceptance tests only validate behavior. Security, performance, scalability, etc are all different forms of tests, and each needs its own checks; Firebreak doesn't replace any of them. Behavioral acceptance tests answer one question: does the code do what it is supposed to do? In the future I plan to experiment with test-creation skills for other test domains; my priority right now is making the code behaviorally correct and safe to change.

### Why the refactor is a separate step

Telling an AI to write maintainable code while it is also working out how to make the code work appears to give it too much to manage at once. Adding planning phases and reviews in front of that step did not fix it, and in my evaluations actually made the code larger and more complex. The old review phases in particular always added - minutiae and nitpicks and corner cases became scope creep and decisions the human operator never asked for. The review material for a single change became overwhelming and development speed slowed.

Firebreak now splits the job. The key concern is getting a spec that lets us write *clear behavioral acceptance tests.* Code is first written only to pass them. Making that code easy to read and change is then a separate job, done with the tests as a safety net. The idea comes primarily from [EXACT Coding](https://github.com/marcoemrich/agentic_coding_lab), though other sources in retrospect have been pointing to this all along.

### Where it falls short: architecture

The biggest weakness of the current flow is that it doesn't think about architecture as its own step. It follows the patterns it already sees in the code. Sometimes that's the right answer anyway, but it isn't good at noticing when new behavior should be its own module rather than another piece of an existing one. I plan to look at this in an upcoming release.

### When to skip Firebreak

Prompting with no method is faster and cheaper, but it is highly dependent on the specificity of the prompt. Use plain prompting for small changes, and anything that is unlikely to become a maintenance problem. Critically, ensure that you add/update any behavioral acceptance tests required by your change so that there is still a codified definition of correct. Firebreak earns its cost on code you expect to keep changing. You can always run the refactor skill independently on code you've changed with direct prompting.

My evaluations do not measure a short prompt typed by a person. The closest thing they measure is a model handed a complete written specification and no method, described below: fast, cheap, correct, and the most tangled code of any approach.

## Architecture utility

[Scan Python and GDScript dependencies or compare two Git revisions](assets/fbk-docs/architecture.md) with the standalone architecture analyzer. It reports cycles, forbidden dependencies and the files a change could affect.

## Standalone skills

These run on their own, outside a build, each as its own piece of work.

Two are for code you already have. [Working on existing code](docs/guide/existing-code.md) explains how they check your tests first, and what they found on a real Go project.

- `/fbk-refactor` restructures one module without changing what it does. It first checks that the module's tests would catch a mistake.
- `/fbk-test-cleanup` replaces a cluttered or weak test suite with fewer, plainer tests, and scores the new suite against deliberately broken versions of the code, so the tests check behavior rather than one way of writing it.

If you make a change without `/fbk-build`, these two give you behavioral acceptance tests and a maintainability refactor after the fact.

[Other tools](docs/guide/other-tools.md) says what the rest do.

- `/fbk-cross-model-review`: a second opinion from a different AI model. It runs OpenAI's [Codex CLI](https://github.com/openai/codex) without an interactive session, so it needs Codex installed and logged in.
- `/fbk-grilling`: questions that resolve open decisions one at a time.
- `/fbk-context-asset-authoring`: guidance for writing skills, rules and agents, which I use to work on Firebreak itself.

## How I evaluate it

I built a benchmark from two public projects: [SlopCodeBench](https://github.com/SprocketLab/scb-problems), which supplies a program specification and a test suite, and EXACT Coding's evaluation method.

Each approach builds the same program by adding the same three features in turn, and each is handed the same complete written specification for every feature. So none of them has to work out what is wanted. The first row is that specification with nothing else: no skills, no method, one instruction to implement it. The result is then scored two ways. Correctness is the number of failures on a suite of 566 tests that the AI never sees during the build. Maintainability is measured on the code left behind: how large it is, and how much of its complexity sits in complex functions (those above complexity 10, weighted by their size). Every evaluation ran on Claude Code; results on other agents are not measured.

Each row is the average of three builds. Costs are estimates calculated from API token prices, averaged over the builds in this evaluation; they are not what a subscription costs, and other projects will cost more or less.

| Approach | Unseen tests failed, of 566 | Lines of code | Share of complexity in complex functions | Time | Cost |
| --- | --- | --- | --- | --- | --- |
| Specification only, no skills or method | 2 | 4,076 | 72% | 19 min | $5.41 |
| Firebreak 0.6.0, five phases of documents and reviews | 3 | 3,669 | 65% | 188 min | $34.94 |
| EXACT Coding | 5 | 3,529 | 62% | 65 min | $18.76 |
| Firebreak 0.7.0, one session | 4 | 3,433 | 60% | 59 min | $15.72 |

**Rust.** The same three features, added to a Rust version of the program. Each row is the average of three builds.

| Approach | Unseen tests failed, of 566 | Lines of code | Share of complexity in complex functions | Time | Cost |
| --- | --- | --- | --- | --- | --- |
| Specification only, no skills or method | 1 | 4,538 | 60% | 24 min | $6.08 |
| Firebreak 0.7.5, one session | 1 | 4,135 | 39% | 54 min | $14.90 |

The one failure was already in the starting program, so neither approach broke anything or missed a requirement the tests check. Compare the two rows with each other, not with the Python table: languages need different amounts of branching for the same logic.

The other way to build, with separate subagents writing, reviewing and building against locked tests, was only measured on an earlier version of these skills. There it failed slightly fewer unseen tests and left about the same code, at roughly twice the time and cost. That margin is why one session is the suggested default. This might change based on the scope of the change or the size of the codebase.

What I take from this:

- **The earlier Firebreak workflow beat the specification-only builds on code quality, and EXACT beat it on code quality, time and cost.** Firebreak was better than plain prompting, but behind EXACT and cost a lot of time and money.
- **The heaviest parts of the earlier workflow were the parts doing harm.** I ran Firebreak 0.6.0 again with its extra design phase and group reviews switched on. Those builds took about five to six and a half hours, one of the three hit the limit I had set before it finished, and they produced more code, more duplication and more complex functions than the same workflow without them. They also added behavior nobody asked for, and made about a dozen choices that went against the request. The machinery that made the workflow feel like too much ceremony was also where the complexity and the scope crept in.
- **The current flow keeps what worked and drops the rest.** Its code is as simple as EXACT's or simpler, in about the same time and at slightly lower cost.
- **Given a complete specification, a model with no method was as correct as any method, or slightly more so,** in a third of the time EXACT or the current flow took. Much of that correctness is the specification's: every rule the unseen tests check was written down for it. The case for Firebreak is the cost of later changes, not first-time correctness. And of course, getting to such a highly-detailed specification in the first place is part of the problem.

The benchmark kit and its method are in [`benchmark/maintainability`](benchmark/maintainability/README.md). It also measures how much effort later changes took on each build, which is the most direct measure of maintainability and needs more explanation than fits here.

## Retired skills

Up to 0.7.0, Firebreak also installed the 0.6.0 workflow: five phase skills (intent, design, spec, breakdown and implementation), spec review, and seven on-request skills (code review, fresh eyes, quality scan, test review, doc reconcile, council and improve), all driven by hook scripts. It cost more time and money than its results justified, as the evaluation above shows, and it added complexity and scope creep. 0.7.1 removes it, leaving one way to build and the standalone skills above. Cross-model review, grilling and context asset authoring are the pieces of the old set that stay.

Some of what was removed may come back, reworked and evaluated first: design, as a skill for architecture; code review; and improve, reading the retrospectives `/fbk-build` keeps. To use the last release with the old workflow, check out `v0.7.0` and run its `installer/install.sh`.

## Documentation and feedback

- [Changelog](CHANGELOG.md)
- [Architecture overview](docs/architecture-overview.md)
- [Glossary](GLOSSARY.md)
- [Report an issue](https://github.com/firebreak-ai/firebreak/issues)

MIT — see [LICENSE](LICENSE).
