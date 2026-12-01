# Other tools

These skills run when you ask for them, on their own or in the middle of other work.

## `/fbk-cross-model-review`

A second opinion from a different AI model, which reads a document or a code change cold and reports what it thinks was missed.

- **Use it on:** a document, or with no argument, the current code change.
- **Setup:** it runs OpenAI's [Codex CLI](https://github.com/openai/codex) without an interactive session, so Codex must be installed and logged in. A project opts in with a `cross_model_review` object in `.claude/automation/config.json`, such as `{"cross_model_review": {"enabled": true, "harness": "codex", "model": "gpt-5.5", "effort": "high"}}`; without it, the skill stops and says so.
- **You get:** findings sorted by severity, for you to weigh and act on.

## `/fbk-grilling`

Works through open decisions one question at a time. For each it explains what's being decided, recommends an answer with its reasons, and waits for yours.

- **Use it on:** any plan, design or open question.
- **You get:** your decisions, settled and confirmed. It stops after about ten questions and summarizes what's left.

## `/fbk-context-asset-authoring`

Guidance for writing the files that shape what Claude does: skills, rules, agents, hooks and project instructions. I use it to work on Firebreak itself.

- **Use it on:** a skill or instruction file you're writing or reviewing.
- **You get:** the asset written or checked against Firebreak's authoring principles.
