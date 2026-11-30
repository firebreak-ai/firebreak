# Other tools

These skills run when you ask for them. None has had its own evaluation yet, so treat what they tell you as advice rather than verdicts.

## `/fbk-cross-model-review`

A second opinion from a different AI model, which reads a document or a code change cold and reports what it thinks was missed.

- **Use it on:** a document, or with no argument, the current code change.
- **Setup:** it runs the other model through the Codex CLI, and a project opts in with a `cross_model_review` section in `.claude/automation/config.yml`. Without that it stops and says so.
- **You get:** candidate findings, sorted by severity. They're one model's opinion, not checked facts.

## `/fbk-grilling`

Works through open decisions one question at a time. For each it explains what's being decided, recommends an answer with its reasons, and waits for yours.

- **Use it on:** any plan, design or open question.
- **You get:** your decisions, settled and confirmed. It stops after about ten questions and summarizes what's left.

## `/fbk-context-asset-authoring`

Guidance for writing the files that shape what Claude does: skills, rules, agents, hooks and project instructions. I use it to work on Firebreak itself.

- **Use it on:** a skill or instruction file you're writing or reviewing.
- **You get:** the asset written or checked against Firebreak's authoring principles.

## Removed in 0.7.1

The other review skills, council and improve came from the 0.6.0 workflow and were removed with it. They're in git history, and the `v0.7.0` tag still has them. Design (as a way to think about architecture), code review and improve are the first candidates to come back, reworked and evaluated.
