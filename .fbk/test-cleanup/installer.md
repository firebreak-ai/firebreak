# Test cleanup: installer

Target: `installer/install.sh` and `installer/merge-settings.py`, with their tests: the seven shell suites in `tests/installer/`, their fixtures in `tests/fixtures/installer/`, and `test_install_migration.py`, `test_uninstall_confinement.py` and `test_install_skill_commands.py` in `assets/fbk-scripts/tests/`.

Test command (from the repository root):

```bash
rc=0; for s in tests/installer/*.sh; do bash "$s" || rc=1; done; (cd assets/fbk-scripts && uv run --quiet python -m pytest -q tests/test_install_migration.py tests/test_uninstall_confinement.py tests/test_install_skill_commands.py) || rc=1; exit $rc
```

## Rules

Entry point: `install.sh` with `--target`, `--source`, `--uninstall`, `--dry-run` and `--help`, and the environment variables `FIREBREAK_GITHUB_REPO` and `FIREBREAK_GITHUB_BRANCH`. `merge-settings.py` is internal: only `install.sh` calls it, so its function names, arguments and output format are open, and its rules are observed through `install.sh`.

1. **Copying.** An install copies every file under the source folder into the target at the same relative path, except: any file named `settings.json` or `CLAUDE.md`; anything inside a folder named `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `*.egg-info`, `tests`, `.claude` or `.git`; and files named `*.pyc`, `.DS_Store` or `*.deprecated-*`. A trailing slash on `--source` or `--target` changes nothing. Evidence: changelog entries on dev cruft and dev artifacts; the README's install commands; skills find their files at these paths.

2. **The manifest.** An install writes `.firebreak-manifest.json` in the target with `files`, the relative path of every file it copied, and `settings_entries`, the hook groups (`hooks_added`, by event) and environment keys with values (`env_added`) its settings merge added. `firebreak_version` is the first heading of the form `## [x.y.z...]` in the `CHANGELOG.md` beside the source folder, falling back to the one beside the installer, and `unknown` when neither has one. An upgrade keeps the earlier `installed_at`. Evidence: upgrade and uninstall read `files` and `settings_entries`; changelog entry "An install now records which release it carries".

3. **Settings merge.** When the source folder has a `settings.json`, its hooks and environment keys are merged into the target's `settings.json`, which is created when absent. A hook group is added to an event unless an identical group is already there. An environment key is added only when absent; an existing value is kept. Every other key of the target's settings stays as it was. In a project install (any target other than `$HOME/.claude`), hook commands naming `"$HOME"/.claude/` are rewritten to `"$CLAUDE_PROJECT_DIR"/.claude/`. A source with no `settings.json` leaves the target's settings untouched. Evidence: changelog "Merges settings non-destructively"; the code.

4. **Backup.** Before an install changes an existing `settings.json`, it copies it to `settings.json.pre-firebreak`, or, when that file exists, to `settings.json.pre-firebreak.<timestamp>`, leaving the earlier backup as it was. Evidence: the code; operators restore from it.

5. **Malformed settings.** When the target's `settings.json` is not valid JSON, the install stops with an error and a non-zero exit, and changes nothing in the target. Evidence: the code's pre-check message tells the operator to fix the file.

6. **Upgrade pruning.** When the target already has a manifest, the install deletes each regular file the previous manifest lists that this install does not ship, then removes the `__pycache__` folder from each folder that held a deleted file and from the folders above it, and removes each of those folders left empty. Folders still holding other files stay. A previous manifest entry that resolves outside the target is skipped. A previous manifest that cannot be read leaves old files in place and the install continues and succeeds. Evidence: changelog "Upgrading now removes files the new version no longer ships"; the 0.7.1 changelog; the code's comment "a damaged manifest must not fail the upgrade". The operator chose on 2026-12-01 that an upgrade also clears the bytecode caches the removed modules leave, after a real upgrade left the 0.6.0 package's `__pycache__` folders behind. The operator confirmed this rule on 2026-11-30 after the cleanup found the settings merge stops the install on a manifest that is not valid JSON; that is a possible bug, not a rule.

7. **Upgrade settings ownership.** On upgrade, hooks and environment keys the previous manifest recorded as added are removed before the new release's settings merge in, when they are unchanged. The operator's own hooks and environment keys stay, including an operator hook in the same group as an owned one, and an owned environment key whose value the operator changed. This holds when the new release ships no `settings.json` too: rule 3's "untouched" then covers the operator's settings, not the previous release's. The operator confirmed this on 2026-11-30; today such an upgrade leaves the previous release's settings in place with no record, a possible bug. Evidence: changelog "Upgrades remove settings the previous release owned".

8. **Uninstall.** `--uninstall --target <dir>` with no manifest in the target fails with an error and a non-zero exit. With a manifest, it first checks every listed path and refuses, with a non-zero exit and nothing removed, when `files` is not a list or any entry is absolute, contains `..`, or resolves outside the target. Otherwise it removes each listed file, the recorded hook groups and the recorded environment keys whose values are unchanged, the `fbk-scripts/.venv` folder and every `__pycache__` folder under `fbk-scripts`, every folder that leaves empty, and the manifest. Files it did not install, including other files in the same folders and operator settings, stay. Evidence: README "`--uninstall --target <installation>` to remove it"; changelog "Uninstall stays inside the installation" and "Uninstall no longer orphans `fbk-scripts/`".

9. **Python environment.** An install creates `fbk-scripts/.venv` in the target, with Python 3.11 or later and `pyyaml` installed, when the source ships `fbk-scripts`, and keeps an existing one on upgrade. Without `uv` on the path, the install stops with an error and a non-zero exit. Evidence: README requirements; the cross-model review skill runs `fbk-scripts/.venv/bin/python` and `cross_review.py` reads YAML.

10. **Dry run.** `--dry-run` reports the planned work and changes nothing in the target. Evidence: README "Add `--dry-run` to preview".

11. **Arguments and source.** An unknown argument stops with an error and a non-zero exit. `--help` prints usage and exits 0. Without `--source`, the install downloads `https://github.com/<FIREBREAK_GITHUB_REPO>/archive/<FIREBREAK_GITHUB_BRANCH>.tar.gz`, defaulting to `firebreak-ai/firebreak` and `main`. Without `--target`, it asks whether to install globally or into a project. Evidence: README install commands; the 0.7.1 changelog's `FIREBREAK_GITHUB_BRANCH=v0.7.0`.

12. **Success and confinement.** A successful install or uninstall exits 0. Neither writes or deletes anything outside the target folder, apart from its own temporary files. Evidence: changelog "Uninstall stays inside the installation"; the 0.7.1 changelog "leaves a project's `.fbk/` folder alone".

## Open details

Tests do not check these: the wording of every message; the summary lines and their counts; exit codes other than zero versus non-zero; the backup timestamp's format; the manifest's `schema_version`, `installer_version`, `install_mode`, `target`, `updated_at` and `backups` fields, their formats and the file's layout; the order of entries in `files` and in merged settings; the order of output lines; how a dry run phrases its plan; the interactive prompt's wording; what an install does when `--source` names a missing folder (today it copies nothing and exits 0, listed as a follow-up); whether skip names match regardless of capitals, and whether a file rather than a folder named like a skipped folder is skipped; symbolic links in the source or among previous manifest entries; which version is recorded when the `CHANGELOG.md` beside the source has no release heading (today `unknown`, without trying the one beside the installer); whether a version suffix such as `-rc1` is kept and whether `##[x.y.z]` without a space counts; whether identical hook groups compare regardless of key order; rewriting unquoted `$HOME/.claude/` or `~/.claude/`; a target that is a link to `$HOME/.claude`; backups when a merge changes nothing or two installs run in the same second; an empty `settings.json` or valid JSON that is not an object; owned hook groups whose matcher or order the operator changed; non-string, empty or target-itself entries in `files`; whether `uv` is needed for a dry run or uninstall; a dry run's exit code with malformed settings or no `uv`; `--target` with no value and repeated flags; an install into a folder whose parent does not exist.

## Report (2026-11-30)

The installer's tests now check the twelve rules above through `install.sh` alone, and stop breaking when the code is correctly rewritten. Production code is unchanged.

### Scores

Each kit file is a version of the installer: a correct rewrite the tests should pass, or a wrong version that breaks one rule and the tests should fail.

| | Before | After |
| --- | --- | --- |
| Working part: correct rewrites that broke tests | 5 of 9 | 0 of 9 |
| Working part: wrong versions caught | 8 of 22 | 21 of 22 |
| Held-back part: correct rewrites that broke tests | 1 of 5 | 0 of 5 |
| Held-back part: wrong versions caught | 5 of 12 | 10 of 12 |

The held-back part was scored once, after the trim was finished. The working-part miss lets the Python environment use 3.10; `uv` picks 3.11 or later on the test machine either way, so it behaves like the real installer. The two held-back misses were real gaps, and a test for each was added after the score: the release's other settings keys overwriting the operator's (rule 3), and uninstall removing empty folders above the target (rule 12). Both new tests pass on the installer and fail on those versions.

### What changed

- Six shell suites, two Python test files and six JSON fixtures were replaced by one file, `assets/fbk-scripts/tests/test_install.py`: 50 cases, grouped by rule, each running `install.sh` in a sandbox with its own home and temporary folders. The old tests that called `merge-settings.py` or its functions directly, pinned message wording, output order or open manifest fields, or slept to wait for the clock are gone; each of their checks that a rule backs lives on in a rule-level test.
- `tests/installer/test-current-assets-install.sh` still checks what this release ships: the six skills, every file the skills name, `testplan.py` starting a plan, no hooks and no 0.6.0 files. Its file loops became single checks. The checks that `pyproject.toml` and `uv.lock` carry the changelog's version were dropped at the operator's request; they check no installer rule.
- `docs/testing-report-contract.md` used a deleted suite as its example and now uses the remaining one.
- Test code went from 1,507 lines to 994.

### Possible bugs

Each gets its own test-first fix, with the operator's approval.

1. **A damaged manifest stops an upgrade** when the new release has a `settings.json` (rule 6). `merge-settings.py` reads the previous manifest and exits 1 on bad JSON. The suite's unreadable-manifest test uses releases without settings, which pass.
2. **Upgrading to a release with no `settings.json` leaves the previous release's settings behind with no record** (rule 7), so a later uninstall never removes them. 0.7.1 ships an empty `settings.json`, so it is not affected.

### Follow-ups

- `--source` naming a missing folder copies nothing and exits 0.
- The download test puts a stand-in `curl` first on the path, and the no-`uv` test builds a path without `uv`. Both work; a setting for the download location would make the first simpler.
