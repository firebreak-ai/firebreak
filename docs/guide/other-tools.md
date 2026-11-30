# Other tools

These skills run when you ask for them. They come from earlier versions of Firebreak and still work, but none has had its own evaluation yet, so treat what they tell you as advice rather than verdicts. A few were built around the 0.6.0 workflow, and each section says whether it needs that.

## Reviews

### `/fbk-code-review`

An independent review of code against what it was supposed to do. Reviewers look for behavior that differs from the intent, the failure modes AI-written code is prone to, and security problems, and a second pass challenges each finding before it is reported.

- **Use it on:** a path, a change, or a whole module. It works on its own.
- **You get:** a report of verified findings. With your go-ahead it can also fix them.

### `/fbk-test-review`

Judges whether tests would catch real mistakes: whether they have the power to fail on a wrong implementation, whether they cover the requirements, and whether they test behavior rather than how the code happens to be written.

- **Use it on:** a test path. It also reviews the tests of a 0.6.0 unit.
- **You get:** findings on weak, missing or brittle tests.

### `/fbk-quality-scan`

A quick look at a change for the few quality problems that matter most.

- **Use it on:** a diff or change set. It works on its own.
- **You get:** at most five ranked findings. It changes nothing; you decide what to act on.

### `/fbk-fresh-eyes`

An independent read of a document by a reviewer that has none of the author's context and assumes the author missed things.

- **Use it on:** any document: a design, a plan, a README.
- **You get:** what the author missed, sorted by severity. The reviewer changes nothing; fixes stay with the author.

### `/fbk-cross-model-review`

A second opinion from a different AI model, which reads the document or change cold and reports what it thinks was missed.

- **Use it on:** a document, or with no argument, the current code change.
- **Setup:** it runs the other model through the Codex CLI, and a project opts in with a `cross_model_review` section in `.claude/automation/config.yml`. Without that it stops and says so.
- **You get:** candidate findings, triaged by severity. They are one model's opinion, not checked facts.

### `/fbk-doc-reconcile`

Compares code against the project's lasting documentation, such as an architecture overview, a glossary or a decisions log, and flags every place they disagree.

- **Use it on:** a module or feature after it ships. If no lasting docs mention it, it says so and stops.
- **You get:** a list of mismatches. You decide for each whether to update the doc, accept the difference, or mark it as historical.

## Decisions

### `/fbk-grilling`

Works through open decisions one question at a time. For each it explains what is being decided, recommends an answer with its reasons, and waits for yours.

- **Use it on:** any plan, design or open question. It works on its own.
- **You get:** your decisions, settled and confirmed. It stops after about ten questions and summarizes what is left.

### `/fbk-council`

A discussion among several reviewer personas, such as a builder, an architect and a security engineer, each arguing from their own concerns.

- **Use it on:** an open question, which works on its own. It can also review a 0.6.0 unit's intent, design, spec or breakdown.
- **You get:** a recommendation for you to decide on, the points the members agreed on, and each disagreement with the reasons on each side.

## Improving Firebreak itself

### `/fbk-improve`

Investigates recorded problems with the workflow and proposes targeted changes to Firebreak's own instructions, then checks whether adopted changes helped.

- **Use it on:** a 0.6.0 unit. It does not yet read the retrospectives that `/fbk-testplan` keeps.
- **You get:** proposed changes with the evidence behind them.
