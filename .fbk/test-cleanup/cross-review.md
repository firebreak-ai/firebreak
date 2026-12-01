# Test cleanup: cross-review

Target: `assets/fbk-scripts/cross_review.py`, the runner the `fbk-cross-model-review` skill calls, with its tests: `assets/fbk-scripts/tests/test_cross_review.py` and `assets/fbk-scripts/tests/test_install_skill_commands.py`.

Test command (from the repository root):

```bash
cd assets/fbk-scripts && uv run --quiet python -m pytest -q tests/test_cross_review.py tests/test_install_skill_commands.py
```

## Rules

Entry point: the command `cross_review.py` with `--project-root`, `--prompt-file`, `--review-type`, `--report-dir`, `--target-label` and `--check-opt-in`, run as a process, as the skill runs it. It calls `codex` from the path. Its functions, their names and arguments are internal. The main evidence is the archived unit spec and design contracts in `.fbk/archive/cross-model-review/` (the spec of 2026-06-28 settles where it differs from the earlier design), and the skill and its guide, which branch on the result.

1. **Result.** Every run other than `--help` prints exactly one JSON object on standard output, with `status` (`success`, `skipped` or `failed`), `report_path` and `cause`, and exits 0, whatever happens: a skip, a failure, a malformed config, an unknown argument or an unexpected error. An unknown argument gives `failed`. `--help` prints usage and exits 0. Evidence: spec "returns 0 in every case", acceptance criteria on exit 0 and valid JSON; the skill branches on `status` and relays `cause`.

2. **Opt-in.** The config is `.claude/automation/config.yml` under `--project-root`. The project is opted in only when its `cross_model_review` block has `enabled` set to the YAML boolean true (however YAML spells it, such as `true` or `yes`), not a string or a number. A missing or empty file, a missing block, a missing `enabled` or any other value means not opted in: the result is `skipped`, `report_path` is null, and Codex is not run. Not opted in comes before every check in rules 4 to 6, so a project that is not opted in returns `skipped` even with no prompt file or no `codex` on the path. Evidence: spec order of operations step 1 and design "skipped takes precedence over every other outcome"; the skill's step 1.

3. **Malformed config.** A config file that is not valid YAML, whose top level is not a mapping, or whose `cross_model_review` value is present but not a mapping, gives `failed` with a cause, in both modes. Evidence: spec "a present-but-malformed file → failed"; the skill names a malformed config as the example of a failed opt-in check.

4. **Opt-in check.** With `--check-opt-in`, the runner reports only the opt-in decision and never runs Codex: `success` when opted in, `skipped` when not, `failed` for a malformed config (rule 3), with `report_path` and `cause` null except a failure's cause. It does not check the prompt file, the other config fields or `codex`. Evidence: spec "A second mode, `--check-opt-in`"; acceptance criterion that it does not invoke Codex; the skill's step 1.

5. **Required settings.** When opted in, a review run fails, with no report, when `harness` is not `codex` (cause says the harness is unsupported), when `model` or `effort` is missing or empty (the cause names the missing field), when `effort` holds any character outside letters, digits, `.`, `_` and `-`, when `timeout_seconds` is present but is not a whole number greater than zero (the cause names `timeout_seconds`; a boolean is not a number), when `--prompt-file` is not given, names no file, or names a file with only whitespace, and when `codex` is not on the path. Evidence: spec order of operations step 2 and the effort check in step 3 (it guards the value Codex reads as config); acceptance criteria on settings and preconditions.

6. **Running Codex.** The runner runs `codex exec` directly, never through a shell, so no config value or argument is run as a command. It passes the configured model with `-m`, the effort as `-c model_reasoning_effort="<effort>"`, the project root with `-C`, the read-only sandbox with `-s read-only`, `--skip-git-repo-check`, `--color never`, and an output file with `-o`, and gives the prompt file's text on standard input (`-`). The read-only sandbox is fixed, not a setting. Evidence: spec order of operations step 3, design contract for the runner command (the argument list); safety.

7. **Failed runs.** A Codex run that exits non-zero, writes nothing but whitespace to its output file, or runs longer than the time limit gives `failed` with a cause, and no report. The time limit is the block's optional `timeout_seconds`, 600 when absent. On a timeout the runner stops Codex and every process Codex started, and returns soon after the limit rather than waiting for them. A timeout's cause says so, with the word `timeout` or `timed out`. Evidence: spec step 4; acceptance criteria on failure and timeout ("no false-clean"); the operator chose on 2026-12-01 to make the limit a setting, so operators can allow long reviews and tests can reach the timeout.

8. **Login hint.** On a failed run, when Codex's standard output or standard error contains `401`, `unauthorized`, `not logged in` or `login`, in any capitals, the cause includes the text `codex login`. A successful run is never turned into a failure by these words in its output. Evidence: spec step 4 and acceptance criterion on the auth scan; the skill tells the operator to run `codex login` when the cause mentions it.

9. **Report.** A run where Codex exits 0 and writes non-whitespace text gives `success` with `report_path` naming the written report. The report is in `--report-dir`, created when missing, and named `fbk-cross-review-<review-type>-<model>-<YYYY-MM-DD>-<HHMMSS>.md`, where every character of the review type and model outside letters, digits, `.`, `_` and `-` becomes `-`. Its first line is a single header line holding the target label, the model and the date, with newlines and control characters in the label kept from starting a new line; the text Codex wrote to its output file follows, unchanged apart from the header. When the name is taken, the runner adds `-2`, `-3` and so on before `.md`, and never overwrites an earlier report. When the environment variable `FBK_CROSS_REVIEW_TIMESTAMP` is set, its value takes the place of the current time in the name and the header; operators have no use for it, so the guide does not mention it, and it exists so a test can make two runs share a name (operator's choice, 2026-12-01). Evidence: spec "Report path" and design contract for the report file; acceptance criteria on the report and on collisions; the header's single line guards the report against injected headings.

10. **No partial files.** A `skipped` or `failed` run leaves no report and no temporary file in the report folder, including when writing or renaming the report fails. Evidence: design contract "no partial file on failure holds by construction"; acceptance criterion on write failures.

11. **Installed skill command.** The opt-in command the installed `fbk-cross-model-review` skill gives, with its `<root>` filled in, runs from both a project install and a global install, finds the installed runner and its Python environment, and reports `skipped` on a project with no config. Evidence: the skill's step 1 command; the installer's Python environment rule.

## Open details

Tests do not check these: the wording of every cause beyond what rules 5, 7 and 8 name; a skipped review run's cause; the JSON's key order and spacing; the default time limit's length, since no test waits 600 seconds; whether `timeout_seconds` accepts a whole number written as a string or a float such as `30.0`; what happens when `FBK_CROSS_REVIEW_TIMESTAMP` holds a value not in the `YYYY-MM-DD-HHMMSS` form; the order of the Codex arguments; the default report folder and project root when the flags are absent (the skill always passes both); whether relative `--prompt-file` and `--report-dir` are read from the project root or the working directory; the header's layout and the label used when `--target-label` is absent; the timestamp's time zone; the blank line between header and body; how output that is not valid UTF-8 is handled; the order of the checks within rule 5; what happens when PyYAML is not installed; the names and suffix of temporary files; whether `harness` matches regardless of capitals; whether a `model` or `effort` of only spaces, or not a string, counts as missing; whether `cross_model_review:` with no value is a missing block or a malformed one (today missing); line breaks in the label beyond ASCII control characters, such as the Unicode line separator; control characters in the model inside the header.

## Report (2026-12-01)

The runner's tests now check the eleven rules above by running `cross_review.py` as a process, the way the skill runs it, and stop breaking when the code is correctly rewritten. The cleanup changed no production code; the approved change that followed is described below.

### Scores

Each kit file is a version of the runner or the skill: a correct rewrite the tests should pass, or a wrong version that breaks one rule and the tests should fail.

| | Before | After |
| --- | --- | --- |
| Working part: correct rewrites that broke tests | 1 of 9 | 0 of 9 |
| Working part: wrong versions caught | 11 of 30 | 27 of 30 |
| Held-back part: correct rewrites that broke tests | 2 of 5 | 0 of 5 |
| Held-back part: wrong versions caught | 6 of 16 | 12 of 16 |

The held-back part was scored once, after the trim was finished. Every miss, in both parts, is a follow-up below, apart from one: the skill's opt-in command running the system `python3` instead of the installed environment's. That behaves like the correct command on any machine whose system Python has PyYAML, as the test machine's does.

Wrong versions the old suite missed and the new one catches include: any truthy `enabled` or the string `'true'` opting a project in; a malformed config, or a block that is `false` or empty, being skipped instead of failing; the opt-in check also checking the harness or `codex`; a missing harness defaulting to `codex`; an effort check that tests only the start of the value or rejects `.`; a prompt of only whitespace being sent; the sandbox level read from config; the prompt passed as an argument instead of on standard input; Codex run through a shell; a case-sensitive or one-stream login-hint scan; the report body stripped; the model's `.` replaced in the report name; only `\n` removed from the label; a nested report folder not created; and both ways the skill's command can miss a project or a global install.

### What changed

- `test_cross_review.py` no longer patches `subprocess.run`, `shutil.which`, `os.replace` or the timestamp function, and no longer calls `main()` in the test process. Each test runs the runner with the skill's flags and a stand-in `codex` first on the path, which records the arguments and standard input it receives and plays back a chosen output file, standard output, standard error and exit code. One shared check confirms every run exits 0 and prints exactly one JSON object with the three fields.
- 25 tests (33 cases) became 23 tests (93 cases), grouped by rule. Most cases are lists of inputs to one test: ten configs that are not opted in, ten malformed ones in both modes, four YAML spellings of true, six bad effort values, four failed runs, and the four login words on both streams.
- The two change detectors are gone: the timeout test, which needed Codex replaced in process and required the word "timeout", and the malformed-block test, which required the word "malformed". The malformed-block check lives on in the malformed-config test without the wording.
- Checks the rules do not name were dropped: the test of output that is not valid UTF-8 from Codex (open), and the old file-name check that accepted the model's `.` replaced (rule 9 keeps it).
- `test_install_skill_commands.py` keeps its one test. It and the new suite start every process in its own session and kill the whole group on a timeout, so a hung child cannot outlive a test.
- Test code went from 855 lines to 532. The old helpers and the stand-in Codex functions each test repeated came to about 160 lines; the new helpers, including the stand-in `codex` program and the bounded process runner, are about 110.

### Production change (2026-12-01)

The operator approved two changes so the timeout and report numbering could be tested without patching. Each was written test-first: the new tests failed on the old runner for the missing feature, then a different agent changed the runner until they passed.

- **`timeout_seconds`** is an optional setting in the `cross_model_review` block, 600 when absent, so operators can give long reviews more time and a test can use one second. A value that is not a whole number above zero fails a review run. The guide mentions it.
- **On a timeout, the runner stops Codex and every process Codex started.** It used to stop only Codex, and wait for anything Codex had started that still held its output.
- **`FBK_CROSS_REVIEW_TIMESTAMP`**, when set, replaces the clock in the report's name and header. It exists for tests and is not in the guide.
- The Codex call moved into two small helpers; the runner's main function went from complexity 39 to 35, recorded in `tests/lint/complexity-backlog.json`.

New tests: bad `timeout_seconds` values, a run past the limit, the login hint on a timeout, the processes Codex started being stopped, and three runs sharing a timestamp being numbered `-2` and `-3` with the first left unchanged. The suite has 105 cases and 546 lines.

Kit after the change, with its 18 stale patches ported and 9 added for the new behaviour:

| | Working part | Held-back part |
| --- | --- | --- |
| Correct rewrites that broke tests | 0 of 10 | 0 of 5 |
| Wrong versions caught | 33 of 35 | 18 of 19 |

The misses are the two report-write failures (a follow-up) and the skill's command running the system `python3`, which behaves like the correct command here.

### Possible bugs

None. No new test failed on the unchanged code.

### Follow-ups


- **A failed report write or rename leaves no files (rule 10).** No plain input makes the write or rename fail, and a read-only folder would also block the runner's own cleanup. The old suite caught one such wrong version by patching `os.replace`; that check is given up until a clean way in is chosen.
- **The timeout test reads `/proc`** to see whether Codex's child is still running, so off Linux that part passes without checking; the test's limit on how long the runner takes still applies.

Also noted: the guide's skipped wording says "cross_model_review not set or set to false in config", which reads most naturally as `enabled: false`. The rules follow the spec, where a `cross_model_review` value that is not a mapping, including `false`, is a malformed config.
