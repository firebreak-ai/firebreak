# Firebreak 0.7.3 plan

Branch: `develop/0.7.3`, cut from `main` at the 0.7.2 release (`d5f7147`). Settled with the operator in a design interview on 2026-12-01.

## Objective

Install Firebreak as a native Claude Code plugin in place of the `install.sh` copy installer. A plugin is a folder Claude Code installs, updates and removes itself, listed in a marketplace: a catalog file in a git repository. 0.7.3 changes how Firebreak is installed and how its skills find their files; it changes no step of any workflow.

## The plugin

- **The plugin folder is `assets/`,** with its manifest at `assets/.claude-plugin/plugin.json`. Claude Code copies the whole plugin folder on install, so the repo root, with `benchmark/`, `docs/` and `tests/`, stays out of it. `assets/` keeps its name, so existing path references hold.
- **The plugin is named `firebreak`.** Skills appear as `/firebreak:fbk-build` and also answer to the plain `/fbk-build`. The `fbk-` prefix stays: bare names such as `/build` would collide with other plugins and with users' own skills.
- **The marketplace is this repo,** with its catalog at `.claude-plugin/marketplace.json`, named `firebreak-ai` after the GitHub organization, as other publishers name theirs. Its one entry points at `./assets`. Users install with `claude plugin marketplace add firebreak-ai/firebreak` then `claude plugin install firebreak@firebreak-ai`. The catalog serves `main`, which moves only on a release.
- **The version is set in `plugin.json`.** It is what `/plugin` shows, and Claude Code updates a user only when it changes. A test holds `plugin.json`, `fbk-scripts/pyproject.toml` and the top numbered `CHANGELOG.md` heading to the same version.
- **The empty `assets/settings.json` and `assets/rules/` are deleted.** A plugin cannot contribute settings or always-loaded rules, and Firebreak ships neither.
- **Everything tracked under `assets/` ships,** `fbk-scripts/tests/` included. Plugins cannot exclude files, and Anthropic's and Trail of Bits' plugins ship their tests the same way.

## How skills find their files

Claude Code replaces `${CLAUDE_PLUGIN_ROOT}` in a skill's text with the plugin's installed folder before Claude reads it. This was verified with `claude --plugin-dir` on Claude Code 2.1.334, including that a plugin skill answers to its plain name. The variable is not set in commands Claude runs through Bash, so the path has to be in the skill's text.

- **Skills name paths through `${CLAUDE_PLUGIN_ROOT}`,** for example `python3 ${CLAUDE_PLUGIN_ROOT}/fbk-scripts/fbk.py status`. The "resolve `firebreak_dir`" step in `fbk-build`, `fbk-refactor`, `fbk-test-cleanup` and `fbk-cross-model-review` goes, and `fbk-context-asset-authoring` stops naming `.claude/fbk-docs/`.
- **Docs link to each other by paths relative to themselves,** as the build guides already do. `fbk-docs/fbk-context-assets.md` changes its routing table and opening line from `.claude/fbk-docs/fbk-context-assets/<file>` to `fbk-context-assets/<file>`.
- **The cross-model review reference stops repeating the skill's shell commands** and points to the skill. The variable is filled in only in the skill file itself, and the commands then live in one place.

## Python

Plugins install no Python dependencies. Firebreak's only one is PyYAML, used by `cross_review.py` to read the cross-model review opt-in file. 0.7.3 removes it:

- **The opt-in file becomes `.claude/automation/config.json`,** read with the standard library, with the same keys as the old `config.yml`. When only `config.yml` is present, the script says so by name rather than treating review as switched off.
- **Every script runs with plain `python3`** (3.11 or later). There is no `.venv`, no uv requirement at install time, and no session-start hook. `pyyaml` leaves `pyproject.toml` and `uv.lock`; pytest stays as a development dependency.

## What is removed

- `installer/install.sh` and `installer/merge-settings.py`.
- The installer tests: `fbk-scripts/tests/test_install.py`, `tests/installer/`, the `installer` suite in `tests/run-tests.py` and its CI job. The lint check drops `merge-settings.py` from its scope.
- Users who installed with the old script delete the copied files by hand, as the README describes. The operator is the only known user of the old installer.

## Tests

A `plugin` suite in plain Python replaces the `installer` suite and its CI job. It needs no Claude Code and no login. It checks that:

1. `plugin.json` and `marketplace.json` parse, the plugin is named `firebreak`, and the catalog is named `firebreak-ai` and points at `./assets`.
2. `plugin.json`, `pyproject.toml` and the top numbered changelog heading carry the same version.
3. Every `${CLAUDE_PLUGIN_ROOT}/...` path a skill names exists under `assets/`.
4. No skill or doc names `firebreak_dir` or a `.claude/fbk-` path.
5. The cross-model review skill's opt-in check command, taken from the skill with `${CLAUDE_PLUGIN_ROOT}` filled in with `assets/`, runs. This replaces `test_install_skill_commands.py`.

`claude plugin validate assets --strict` runs in CI if Claude Code installs there without a login; otherwise it is a local step before pushing. `docs/testing.md` changes to match.

## Benchmark kit

The kit installs each Firebreak version it compares with the current `install.sh`, which 0.7.3 removes.

- **A version with `assets/.claude-plugin/plugin.json` loads with `claude --plugin-dir`.** Nothing is copied into the test project. A local folder (an absolute path in `FBK_ASSETS` or `FBK_SOURCE`) is copied to the kit's scratch area at the start of a run and that copy is loaded, so edits during a run do not reach it. A commit is already a fixed export.
- **An older version uses its own installer,** unpacked from the same commit beside its `assets/`.
- `fbk-drive.sh` reads plan status from `$A/fbk-scripts/fbk.py` for a plugin version, in place of the installed `.claude/fbk-scripts/fbk.py`.
- `setup/check-fbk-interface.sh` checks for `plugin.json` in a plugin version and for the installer options only in an older one.
- The kit's runs pass `--setting-sources project,local`; `--plugin-dir` must still load the plugin alongside it. This is checked, not assumed.
- The README's "When Firebreak changes" section describes both routes; committing before a run stays the way a result names its version.

## README

The install section becomes the plugin commands: marketplace add, install at user scope by default or `--scope project` for one project, update and uninstall. It notes that skills answer to `/fbk-build` and `/firebreak:fbk-build`. An upgrade note lists the old installer's files to delete and the move from `config.yml` to `config.json`. The 0.6.0 workflow pointer becomes "check out `v0.7.0` and run its `installer/install.sh`", replacing `FIREBREAK_GITHUB_BRANCH`.

## Evaluation

None. The build workflow's steps do not change, so the rule that a change to the flow ships after an evaluation does not apply. Check 5 below confirms the flow still runs end to end from a plugin install.

## Done means

1. Every suite passes, including the new `plugin` suite and the lint suite, and `claude plugin validate assets --strict` reports no errors.
2. `claude plugin marketplace add` of this repo followed by `claude plugin install firebreak@firebreak-ai` gives a session where `/fbk-build`, `/fbk-refactor`, `/fbk-test-cleanup`, `/fbk-cross-model-review`, `/fbk-grilling` and `/fbk-context-asset-authoring` each start and find their files.
3. Cross-model review's opt-in check reads `config.json`, and names `config.yml` when only the old file is present.
4. Installing at project scope records the plugin in the project's `.claude/settings.json`.
5. One small build, started from a plugin install by a plain request such as "let's start a new feature", runs `/fbk-build` to the end with the suite and linter clean.
6. The benchmark kit's `setup/check-fbk-interface.sh` passes for a 0.7.2 commit and a 0.7.3 commit, and one checkpoint (`CPS="6 6"`) runs on a 0.7.3 local folder.
7. A search of the whole repository finds no working reference to `install.sh`, `merge-settings.py`, `firebreak_dir`, `.claude/fbk-` paths or PyYAML, apart from records of the past (earlier changelog entries, decisions-log entries and release plans) and the kit's route for older versions.
