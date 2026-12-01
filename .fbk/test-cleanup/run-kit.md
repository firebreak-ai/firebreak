# Test cleanup: run-kit

Target: `assets/fbk-scripts/run-kit.py`, the scoring-kit runner that `fbk-test-cleanup` and `fbk-refactor` use, with its test file `assets/fbk-scripts/tests/test_test_cleanup_run_kit.py`.

Test command (from the repository root):

```bash
cd assets/fbk-scripts && uv run --quiet python -m pytest -q tests/test_test_cleanup_run_kit.py
```

## Rules

Entry point: the command `python3 run-kit.py --root <project> --kit <kit folder> --command "<test command>" --out <log folder> [--timeout <seconds>]`, run as a process, as the scoring-kit procedure runs it. Its functions, their names and arguments are internal. The main evidence is the script's docstring, the procedure in `assets/fbk-docs/scoring-kit/procedure.md`, the kit-writer brief beside it, the test-cleanup skill, and the decisions log entry on held-back kit files.

1. **The copy holds the project's current state.** Every run starts from the project's state when `run-kit.py` was started: committed files, uncommitted changes to tracked files, deleted tracked files staying deleted, and untracked files that git does not ignore. Files git ignores are left out. Evidence: docstring "the project's current state, uncommitted and untracked (not ignored) files included"; the procedure's trim loop reruns the kit on uncommitted tests ("it picks up the cleaned-up tests from the working tree").

2. **The project is never changed.** The project's working tree, index, current branch and commits are the same after the run as before, whatever the kit files and command do, and no extra git worktree stays registered in the project. Evidence: docstring "The project's own working tree and index are never changed"; the procedure "never changes the working tree"; safety, since the operator's uncommitted work is in that tree.

3. **Kit files.** Each file ending in `.patch` at the top level of the kit folder is one run. Files with other endings and files in subfolders, such as the `held` subfolder, are not read. Evidence: docstring "Each `.patch` file in the kit"; decisions log "`run-kit.py` reads only the kit folder's top level, so the trim-and-recheck loop sees only the working part"; the skill runs the held part with `--kit <kit folder>/held`.

4. **Each run is fresh.** Each kit file is applied with `git apply` to a fresh copy of the state in rule 1, and nothing from an earlier run, whether a change its kit file made, including a new file, or a file its command wrote, reaches a later run. Evidence: docstring "applied to a fresh copy of that state"; the scoring kit's purpose, since each kit file is judged alone.

5. **The unchanged state runs first.** The command always runs once on the unchanged state, named `unchanged`, before any kit file, also when the kit has none. Evidence: docstring "The unchanged state runs first, as `unchanged`".

6. **The command.** The command string runs through the shell, from the copy's root folder, so it can use `cd`, `&&` and quoting. Evidence: docstring "the command runs from the copy's root"; every recorded test command (`cd assets/fbk-scripts && uv run ...`) needs the shell.

7. **A kit file that does not apply.** When `git apply` rejects a kit file, its run is recorded as `did not apply` and the command is not run for it. Evidence: docstring outcome `did not apply`; the procedure "Drop a kit file that does not apply".

8. **Logs.** Each run writes `<out>/<name>.log`, where the name is the kit file's name without `.patch`, or `unchanged`. A run whose command ran has a log holding its exit code and everything the command wrote to standard output and standard error. The log folder is created when missing, along with any missing folders above it. Evidence: docstring "its exit code and output go to `<out>/<patch name>.log`"; the procedure "Read the logs it writes and record ... which tests fail each correct rewrite", which needs the failing tests' output.

9. **Summary.** `<out>/summary.txt` has one line per run, the first being `unchanged`: the name, a tab, and exactly one of `passed` (the command exited 0), `failed (exit N)` with the command's exit code, `timed out` or `did not apply`. Evidence: docstring; the main session reads this file to score the kit.

10. **Time limit.** With `--timeout N`, a run whose command takes longer than N seconds is recorded as `timed out`, and the runner stops the command and every process it started, and moves on to the next run soon after the limit. Without `--timeout`, runs have no limit. Evidence: docstring outcome `timed out`; the option's help "seconds per run"; rule 4, since a process left running in the copy could change the next run's files.

## Open details

Tests do not check these: the order of the kit files' lines after `unchanged`; what `run-kit.py` prints on standard output while running; its exit code; the layout of the exit-code line in a log; what a log holds for a run that did not apply or timed out; where the disposable copy is made and whether its parent folder is removed afterwards; whether `--root` may name a folder inside the project rather than its top; how relative `--kit` and `--out` paths are resolved; what happens when the kit folder does not exist or `--root` is not a git project; whether an existing log folder's other files are kept; the environment the command runs with, beyond the copy's root as its folder; whether a kit file name ending in capital `.PATCH`, a hidden file such as `.x.patch`, or a folder named `x.patch` counts as a kit file; what happens with a kit file named `unchanged.patch`; what `--timeout 0` means.

## Report (2026-12-01)

The runner's tests now check the ten rules above by running `run-kit.py` as a process, the way the procedure runs it, and no longer break when the runner's exit code changes. The cleanup changed no production code.

### Scores

Each kit file is a version of `run-kit.py`: a correct rewrite the tests should pass, or a wrong version that breaks one rule and the tests should fail.

| | Before | After |
| --- | --- | --- |
| Working part: correct rewrites that broke tests | 1 of 9 | 0 of 9 |
| Working part: wrong versions caught | 5 of 18 | 18 of 18 |
| Held-back part: correct rewrites that broke tests | 0 of 4 | 0 of 4 |
| Held-back part: wrong versions caught | 2 of 9 | 7 of 9 |

The held-back part was scored once, after the trim was finished. Its two misses are findings, not equivalent versions, since an ordinary input shows each one:
- a reset that removes new files but not new folders, so a file a kit file adds inside a new folder reaches later runs (rule 4);
- `git apply --ignore-whitespace`, so a kit file whose context differs from the code only in spacing applies when plain `git apply` rejects it (rule 7).

### Kit files

Working part:

| Kit file | Kind | What it changes | Old suite | New suite |
| --- | --- | --- | --- | --- |
| rewrite-command-environment | rewrite | adds variables to the command's environment | passed | passed |
| rewrite-copy-location-cleaned | rewrite | other temporary folder name, parent folder removed | passed | passed |
| rewrite-exit-code-reports-failures | rewrite | exits 3 when any run did not pass | failed | passed |
| rewrite-kit-order-reversed | rewrite | kit files run in reverse name order | passed | passed |
| rewrite-merged-output-stream | rewrite | standard error mixed into standard output in the log | passed | passed |
| rewrite-paths-from-root | rewrite | a relative `--kit` read from the project root when it exists there | passed | passed |
| rewrite-progress-wording | rewrite | reworded progress lines on standard error | passed | passed |
| rewrite-restructured-loop | rewrite | reset in its own helper, setup reordered | passed | passed |
| rewrite-unrun-logs-explained | rewrite | explanation line in logs of runs that did not apply or timed out | passed | passed |
| wrong-r1-ignored-included | wrong, rule 1 | ignored files copied | missed | caught |
| wrong-r1-untracked-left-out | wrong, rule 1 | untracked files left out | caught | caught |
| wrong-r10-command-not-stopped | wrong, rule 10 | moves on at the limit without stopping the command | missed | caught |
| wrong-r10-minutes | wrong, rule 10 | `--timeout` read as minutes | missed | caught |
| wrong-r2-real-index-used | wrong, rule 2 | snapshot taken through the project's own index | missed | caught |
| wrong-r3-subfolders-read | wrong, rule 3 | kit subfolders read | missed | caught |
| wrong-r4-no-clean | wrong, rule 4 | new files not removed between runs | caught | caught |
| wrong-r4-tracked-edits-carry-over | wrong, rule 4 | changed files reset only before the first run | caught | caught |
| wrong-r5-skipped-for-empty-kit | wrong, rule 5 | no unchanged run for an empty kit | missed | caught |
| wrong-r5-unchanged-last | wrong, rule 5 | unchanged runs after the kit files | missed | caught |
| wrong-r6-no-shell | wrong, rule 6 | command split into words, run without a shell | missed | caught |
| wrong-r7-failure-ignored | wrong, rule 7 | command run after `git apply` fails | caught | caught |
| wrong-r8-exit-code-only-on-failure | wrong, rule 8 | exit code left out of a passing run's log | missed | caught |
| wrong-r8-log-keeps-patch-ending | wrong, rule 8 | log named `<name>.patch.log` | missed | caught |
| wrong-r8-nested-out-not-created | wrong, rule 8 | log folder made without missing parents | missed | caught |
| wrong-r9-exit-5-passes | wrong, rule 9 | exit 5 recorded as passed | missed | caught |
| wrong-r9-timeout-word | wrong, rule 9 | `timeout` instead of `timed out` | missed | caught |
| wrong-r9-unapplied-left-out | wrong, rule 9 | runs that did not apply left out of the summary | caught | caught |

Held-back part:

| Kit file | Kind | What it changes | Old suite | New suite |
| --- | --- | --- | --- | --- |
| rewrite-fresh-worktree-per-run | rewrite | a new worktree for each run | passed | passed |
| rewrite-internal-renames | rewrite | internal functions renamed | passed | passed |
| rewrite-log-layout | rewrite | labelled output sections, exit code last | passed | passed |
| rewrite-out-folder-cleared | rewrite | existing log folder emptied first | passed | passed |
| wrong-r1-deleted-files-return | wrong, rule 1 | deleted tracked files come back in the copy | missed | caught |
| wrong-r10-timeout-as-failure | wrong, rule 10 | a timeout recorded as `failed (exit -9)` | missed | caught |
| wrong-r2-worktree-left-registered | wrong, rule 2 | copy deleted without unregistering its worktree | caught | caught |
| wrong-r3-every-file-read | wrong, rule 3 | every top-level file read, not only `.patch` | missed | caught |
| wrong-r4-new-folders-kept | wrong, rule 4 | new folders survive the reset | missed | missed |
| wrong-r6-runs-in-callers-folder | wrong, rule 6 | command run from the caller's folder | caught | caught |
| wrong-r7-loose-whitespace | wrong, rule 7 | `--ignore-whitespace` added to `git apply` | missed | missed |
| wrong-r8-stderr-dropped | wrong, rule 8 | standard error left out of the log | missed | caught |
| wrong-r9-lines-sorted | wrong, rule 9 | summary lines sorted, `unchanged` not first | missed | caught |

### What changed

- Two tests became twelve, one or two per rule. Every test runs `run-kit.py` as a process on a small git project in a temporary folder.
- The change detector is gone: the shared helper no longer requires `run-kit.py` to exit 0, since its exit code is open. It now has a 120-second limit of its own, so a hung runner fails the suite instead of blocking it.
- The old tests' reliance on kit files running in name order is gone; tests compare sorted summaries wherever the order is open.
- The time-limit test checks that the timed-out command's own process is gone, using a script that `exec`s into `sleep` so the command and the sleeper are one process. It reads `/proc`, so it runs on Linux only.
- Test code went from 74 lines to 268. Helpers went from about 30 lines to about 80: the project and kit-file builders, the runner call, a snapshot of the project's git state, and the process check.

### Possible bugs

The trim found two, each with a test that failed on the code as it was, kept out of the suite for the operator's decision. The operator chose to fix both; see the production change below.

1. **A timed-out command's child processes keep running (rule 10).** The runner stops only the shell it started, so a test process the shell started survives the timeout and keeps running in the copy the next run resets. Shown with a script that starts `sleep 60` in the background, writes its process id and waits, under `--timeout 2`: the sleeper is still running after the runner returns.
2. **Ignored files a command writes reach later runs (rule 4).** The reset between runs uses `git clean -fdq`, which keeps ignored files, so files such as `__pycache__` and `.pytest_cache` carry from run to run. Shown with a project ignoring `cache/` and a command that fails when `cache/written` exists and then creates it: the second run fails.

### Production change (2026-12-01)

The operator approved fixing both possible bugs. One agent added the two tests, which failed on the old runner for the missing behaviour, then a different agent changed `run-kit.py` until they passed. No rule changed: both fixes make the runner keep rules 4 and 10.

- **The reset between runs also removes ignored files** (`git clean -fdxq`). It runs only in the disposable copy. A command such as `uv run` now rebuilds its environment on each run, which uv's cache keeps short.
- **The command runs in its own process group, and a timeout stops the whole group.** Its output goes to temporary files rather than pipes, so a process it left behind cannot hold the runner up. This is the pattern the cross-review runner's time limit uses.

New tests: an ignored file one run's command writes does not reach the next run, and a run over the limit leaves no process it started running. The suite has 14 tests in 303 lines.

Kit after the change, with its 22 stale kit files ported to the new code by a new kit agent and 2 wrong versions added for the fixes (ignored files kept by the reset; only the shell stopped on a timeout):

| | After the change |
| --- | --- |
| Working part: correct rewrites that broke tests | 0 of 9 |
| Working part: wrong versions caught | 20 of 20 |
| Held-back part: correct rewrites that broke tests | 0 of 4 |
| Held-back part: wrong versions caught | 8 of 9 |

The new ignored-file test also catches the held-back reset that keeps new folders. The one miss left is `git apply --ignore-whitespace` (rule 7).

### Follow-ups

- No test gives a kit file whose context differs from the code only in spacing, so a runner that applies kit files loosely passes (rule 7).
- The runner stops a command's process group only on a timeout. A command that finishes but leaves a background process running leaves it alive, and it could change files during a later run (rule 4). Stopping the group after every run would close this.
- The time-limit test's process check reads `/proc`, so it is Linux-only, like the cross-review runner's.
