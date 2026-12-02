# Firebreak 0.7.4 plan

Branch: `develop/0.7.4`, cut from `main` at the 0.7.3 release (`699eaa6`). Settled with the operator in a design interview on 2026-12-02.

## Objective

Make Firebreak run on AI coding agents other than Claude Code, so more people can try it. Claude Code stays the primary agent: everything is built and evaluated on it. 0.7.4 removes Firebreak's hard dependency on Claude Code-only features in skill text and documents how to install on other agents; it changes no workflow step.

The approach follows Superpowers, which ships one plugin to many agents: skills are plain text any agent can read, and each skill reaches its plugin's other files by paths relative to its own folder. Spec Kit and GSD instead render files per agent with an installer, which would bring back the copy installer 0.7.3 removed.

## Support levels

- **Claude Code: primary.** Everything is tested and evaluated on it.
- **Codex: tested.** One small build runs end to end in Codex before release.
- **GitHub Copilot CLI, Devin, opencode: expected to work, not tested.** None is installed in the development sandbox; their install steps come from their docs.
- Problems on any agent are reported as GitHub issues.

## Installing

- **One manifest set.** The existing `.claude-plugin/marketplace.json` and `assets/.claude-plugin/plugin.json` serve every agent that installs plugins. Codex reads them (tested 2026-12-01: `codex plugin marketplace add firebreak-ai/firebreak` and `codex plugin add firebreak@firebreak-ai` installed 0.7.3). Copilot CLI documents reading both; Devin documents falling back to `.claude-plugin/plugin.json` and installs from `firebreak-ai/firebreak#assets`. No `.codex-plugin/` or `.devin-plugin/` manifests: each would be another version to keep in step, with no tested benefit. One is added when a GitHub issue shows an agent needs it.
- **Manual install as the last resort,** for opencode and any agent not listed: clone the repository and have the agent load skills from the clone's `assets/skills` folder itself (for opencode, the `skills` list in `opencode.json`). A copy or link of a single skill folder breaks its relative paths. Update with `git pull`.

## Skill text

- **Paths are relative to the skill's own folder.** Each skill that uses Firebreak's guides or scripts says once that its paths are relative to its own folder, and that commands run from the project root; it then writes them as `../../fbk-docs/...` and `python3 ../../fbk-scripts/<script>.py`. This replaces `${CLAUDE_PLUGIN_ROOT}`, which only Claude Code fills in. Tested 2026-12-02 with a plugin shaped like Firebreak: Codex 0.172.0, installed into its plugin cache, and Claude Code, loaded with `--plugin-dir`, both read a guide at `../../fbk-docs/` and ran a script at `../../fbk-scripts/` with no prompts.
- **The `allowed-tools` lines stay** with `${CLAUDE_PLUGIN_ROOT}`: Claude Code honours them even when the skill's text uses relative paths, and other agents ignore the field.
- **`$ARGUMENTS` goes.** The four skills that use it (`fbk-cross-model-review`, `fbk-grilling`, `fbk-refactor`, `fbk-test-cleanup`) say instead that the request is the text the user gave with the skill. Claude Code appends that text when a skill has no placeholder; other agents pass it as plain text.
- **Subagent wording stays as it is.** Agents that have subagents map "start a fresh subagent" to their own tool. The README says which skills need an agent with subagents.
- **The context asset authoring guide** gains one sentence in its routing table: the reference pages describe Claude Code's formats, and other agents have their own equivalents. Its principles apply on any agent.
- `fbk.py finish` already handles an agent without Claude Code's session logs: the retrospective says none were found.

## Tests

The plugin checks in `tests/plugin/` change:

1. "Every plugin-root path a skill names exists" becomes "every relative path a skill names, resolved against the skill's folder, exists".
2. "No old lookups" widens: no skill's text outside its `allowed-tools` line uses `${CLAUDE_PLUGIN_ROOT}` or `$ARGUMENTS`.
3. The cross-model review command test resolves the skill's relative path against the skill's folder and runs the command from an empty project elsewhere.

The `allowed-tools` check is unchanged.

## README

- The opening line says Firebreak is for AI coding agents, used with Claude Code and running on other agents that support skills.
- The install section opens with the requirements (Python 3.11+, an agent that supports skills) and a table of support levels, then one subsection per agent: Claude Code (unchanged), Codex (`codex plugin marketplace add` / `codex plugin add`, started with `$fbk-build`), Copilot CLI (`copilot plugin marketplace add` / `copilot plugin install`, `/fbk-build`), Devin (`devin plugins install firebreak-ai/firebreak#assets`, `/fbk-build` locally or `@skills:fbk-build` in the cloud), and manual install. It notes that `fbk-test-cleanup`, `fbk-refactor` and `fbk-build`'s subagent mode need an agent with subagents, not Devin's cloud sessions, and points problem reports to GitHub issues.
- "Build a change" says to start `fbk-build` (`/fbk-build` in Claude Code).
- "How I evaluate it" says the evaluations ran on Claude Code, so results on other agents are not measured.

## Benchmark kit

No change expected: skill names, where a plan keeps its files and what the workflow asks the operator stay the same. `setup/check-fbk-interface.sh` is run on the 0.7.4 commit to confirm.

## Evaluation

None. The build workflow's steps do not change; check 4 below confirms it still runs end to end on Claude Code.

## Done means

1. Every suite passes, including the changed plugin checks, and `claude plugin validate assets --strict` passes.
2. No skill's text outside `allowed-tools` uses `${CLAUDE_PLUGIN_ROOT}` or `$ARGUMENTS`.
3. Codex, installed from the pushed branch, runs one small build in a scratch project from interview to `finish`.
4. Claude Code, installed from the pushed branch, runs the same small build from interview to `finish`.
5. `setup/check-fbk-interface.sh` passes on the 0.7.4 commit.
6. The README, changelog, architecture overview and decisions log describe the support levels and the relative-path convention.
