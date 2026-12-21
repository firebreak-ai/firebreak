"""Tests for cross_review.py, the cross-model review runner.

Every test runs the runner as a process, the way the skill runs it, with a
stand-in `codex` program first on PATH. The stand-in records the arguments and
standard input it received, writes a chosen text to its `-o` output file,
prints chosen standard output and error, and exits with a chosen code.
"""

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest


RUNNER = Path(__file__).resolve().parents[1] / "cross_review.py"

OPTED_IN = {
    "enabled": True,
    "harness": "codex",
    "model": "gpt-5.5",
    "effort": "high",
}

FAKE_CODEX = """\
import json, os, sys, time
args = sys.argv[1:]
with open(os.environ["FAKE_CODEX_LOG"], "w") as log:
    json.dump({"args": args, "stdin": sys.stdin.read()}, log)
output = os.environ.get("FAKE_CODEX_OUTPUT")
if output is not None and "-o" in args:
    with open(args[args.index("-o") + 1], "w") as out:
        out.write(output)
sys.stdout.write(os.environ.get("FAKE_CODEX_STDOUT", ""))
sys.stderr.write(os.environ.get("FAKE_CODEX_STDERR", ""))
sys.stdout.flush()
sys.stderr.flush()
pidfile = os.environ.get("FAKE_CODEX_CHILD_PIDFILE")
if pidfile:
    # A long-lived child that shares codex's output pipes.
    import subprocess
    subprocess.Popen([sys.executable, "-c",
        "import os, sys, time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(30)",
        pidfile])
    while not os.path.exists(pidfile) or not open(pidfile).read():
        time.sleep(0.01)
time.sleep(float(os.environ.get("FAKE_CODEX_SLEEP", "0")))
sys.exit(int(os.environ.get("FAKE_CODEX_EXIT", "0")))
"""


def run_bounded(argv, timeout=60, **kwargs):
    """Run a process in its own session; on timeout kill its whole group."""
    proc = subprocess.Popen(
        argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True, **kwargs,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise
    return subprocess.CompletedProcess(argv, proc.returncode, stdout, stderr)


class Project:
    """A project folder with a config, a prompt file, a report folder and a stand-in codex."""

    def __init__(self, root: Path):
        self.root = root / "project"
        self.root.mkdir()
        self.reports = root / "reports"
        self.prompt = self.root / "prompt.md"
        self.prompt.write_text("Review this change.\n")
        self.bin = root / "bin"
        self.bin.mkdir()
        self.empty_bin = root / "empty-bin"
        self.empty_bin.mkdir()
        self.codex_log = root / "codex-log.json"
        codex = self.bin / "codex"
        codex.write_text(f"#!{sys.executable}\n{FAKE_CODEX}")
        codex.chmod(0o755)

    def config(self, block=None, *, raw=None):
        """Write the config: `block` as the cross_model_review value, or `raw` text."""
        path = self.root / ".claude" / "automation" / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw if raw is not None else json.dumps({"cross_model_review": block}))

    def run(self, *args, codex_on_path=True, output="# Review\n\nLooks fine.\n",
            exit_code=0, stdout="", stderr="", review=True, review_type="spec",
            label="the spec", sleep=0, env_extra=None):
        """Run the runner; return its parsed result after checking the result contract."""
        argv = [sys.executable, str(RUNNER), "--project-root", str(self.root)]
        if review:
            argv += ["--prompt-file", str(self.prompt), "--report-dir", str(self.reports),
                     "--review-type", review_type, "--target-label", label]
        argv += list(args)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("FAKE_CODEX", "FBK_CROSS_REVIEW"))}
        env["PATH"] = str(self.bin if codex_on_path else self.empty_bin)
        env["FAKE_CODEX_LOG"] = str(self.codex_log)
        env["FAKE_CODEX_EXIT"] = str(exit_code)
        env["FAKE_CODEX_STDOUT"] = stdout
        env["FAKE_CODEX_STDERR"] = stderr
        env["FAKE_CODEX_SLEEP"] = str(sleep)
        if output is not None:
            env["FAKE_CODEX_OUTPUT"] = output
        env.update(env_extra or {})
        proc = run_bounded(argv, env=env)
        return check_result(proc)

    def codex_call(self):
        """The arguments and standard input codex received, or None when it never ran."""
        if not self.codex_log.exists():
            return None
        return json.loads(self.codex_log.read_text())

    def report_folder_files(self):
        return sorted(self.reports.iterdir()) if self.reports.exists() else []


def check_result(proc):
    """Exit 0 and exactly one JSON object with status, report_path and cause."""
    assert proc.returncode == 0, f"exit {proc.returncode}\n{proc.stdout}\n{proc.stderr}"
    result = json.loads(proc.stdout)
    assert isinstance(result, dict), proc.stdout
    assert {"status", "report_path", "cause"} <= result.keys(), result
    assert result["status"] in ("success", "skipped", "failed"), result
    return result


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)


def assert_failed_without_trace(project, result):
    """A failure with a cause, no report, nothing left in the report folder."""
    assert result["status"] == "failed", result
    assert result["cause"], result
    assert result["report_path"] is None, result
    assert project.report_folder_files() == []


# ---------------------------------------------------------------------------
# The result
# ---------------------------------------------------------------------------

def test_help_prints_usage_and_exits_0(project):
    proc = run_bounded([sys.executable, str(RUNNER), "--help"])
    assert proc.returncode == 0
    assert "usage" in proc.stdout.lower()


def test_unknown_argument_gives_failed(project):
    project.config(OPTED_IN)
    result = project.run("--no-such-flag")
    assert result["status"] == "failed", result
    assert project.codex_call() is None


def test_unexpected_error_still_gives_one_json_result(project):
    # A prompt file that is not valid UTF-8 is not handled by any named check.
    project.config(OPTED_IN)
    project.prompt.write_bytes(b"\xff\xfe review \x80\n")
    project.run()


# ---------------------------------------------------------------------------
# Opt-in
# ---------------------------------------------------------------------------

NOT_OPTED_IN = {
    "no config file": None,
    "empty config file": "",
    "empty object": "{}",
    "no enabled field": '{"cross_model_review": {"harness": "codex", "model": "m", "effort": "high"}}',
    "enabled false": '{"cross_model_review": {"enabled": false}}',
    "enabled the string true": '{"cross_model_review": {"enabled": "true"}}',
    "enabled the number 1": '{"cross_model_review": {"enabled": 1}}',
    "enabled null": '{"cross_model_review": {"enabled": null}}',
}


def write_raw_config(project, raw):
    if raw is not None:
        project.config(raw=raw)


# fbk:acceptance
# test: test_not_opted_in_review_is_skipped_without_running_codex
# requirement: A review in a project not opted in through config.json is skipped without running Codex
# example: With no file, an empty file, {}, no enabled field, "enabled": false, "enabled": "true", "enabled": 1 or "enabled": null in .claude/automation/config.json, a review is skipped and Codex does not run.
@pytest.mark.parametrize("raw", NOT_OPTED_IN.values(), ids=NOT_OPTED_IN.keys())
def test_not_opted_in_review_is_skipped_without_running_codex(project, raw):
    write_raw_config(project, raw)
    result = project.run()
    assert result["status"] == "skipped", result
    assert result["report_path"] is None
    assert project.codex_call() is None
    assert project.report_folder_files() == []


# fbk:acceptance
# test: test_not_opted_in_check_is_skipped_with_no_cause
# requirement: The opt-in check in a project not opted in through config.json is skipped with no cause
# example: With no file, an empty file, {}, no enabled field, "enabled": false, "enabled": "true", "enabled": 1 or "enabled": null in .claude/automation/config.json, --check-opt-in gives skipped with cause null.
@pytest.mark.parametrize("raw", NOT_OPTED_IN.values(), ids=NOT_OPTED_IN.keys())
def test_not_opted_in_check_is_skipped_with_no_cause(project, raw):
    write_raw_config(project, raw)
    result = project.run("--check-opt-in", review=False)
    assert result == {**result, "status": "skipped", "report_path": None, "cause": None}
    assert project.codex_call() is None


def test_not_opted_in_is_skipped_before_checking_prompt_harness_or_codex(project):
    project.config({"enabled": False, "harness": "other"})
    result = project.run(review=False, codex_on_path=False)
    assert result["status"] == "skipped", result
    assert result["report_path"] is None


# ---------------------------------------------------------------------------
# Malformed config
# ---------------------------------------------------------------------------

MALFORMED = {
    "invalid JSON": '{"cross_model_review": {"enabled": [',
    "top level a list": '["cross_model_review"]',
    "top level true": "true",
    "block true": '{"cross_model_review": true}',
    "block a list": '{"cross_model_review": ["enabled"]}',
    "block a string": '{"cross_model_review": "enabled"}',
    "block false": '{"cross_model_review": false}',
    "block zero": '{"cross_model_review": 0}',
    "block an empty list": '{"cross_model_review": []}',
    "block an empty string": '{"cross_model_review": ""}',
}


# fbk:acceptance
# test: test_malformed_config_fails_with_a_cause
# requirement: Malformed config.json fails with a cause in both modes
# example: Invalid JSON {"cross_model_review": {"enabled": [ fails with a cause, in review mode and in opt-in-check mode, with no traceback and no Codex run.
# example: A top level that is a list or true fails the same way.
# example: A cross_model_review value that is true, a list, a string, false, 0, [] or "" fails the same way.
@pytest.mark.parametrize("mode", ["review", "check-opt-in"])
@pytest.mark.parametrize("raw", MALFORMED.values(), ids=MALFORMED.keys())
def test_malformed_config_fails_with_a_cause(project, raw, mode):
    project.config(raw=raw)
    if mode == "review":
        result = project.run()
    else:
        result = project.run("--check-opt-in", review=False)
    assert_failed_without_trace(project, result)
    assert project.codex_call() is None


# fbk:acceptance
# test: test_an_old_config_yml_is_named_not_ignored
# requirement: An old config.yml on its own is named, not ignored
# example: With only .claude/automation/config.yml present, a review and the opt-in check both fail, with a cause naming config.yml and saying to move its settings to config.json.
# example: With both config.yml and config.json present, config.json is used and config.yml is ignored.
def test_an_old_config_yml_is_named_not_ignored(project):
    old = project.root / ".claude" / "automation" / "config.yml"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text("cross_model_review:\n  enabled: true\n")
    for result in (project.run(), project.run("--check-opt-in", review=False)):
        assert_failed_without_trace(project, result)
        assert "config.yml" in result["cause"] and "config.json" in result["cause"], result
    assert project.codex_call() is None

    project.config(OPTED_IN)
    result = project.run("--check-opt-in", review=False)
    assert result["status"] == "success", result


# ---------------------------------------------------------------------------
# Opt-in check
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("codex_on_path", [True, False], ids=["codex", "no codex"])
def test_opt_in_check_reports_success_without_checking_anything_else(project, codex_on_path):
    # Opted in, but every review setting is wrong and there is no prompt file.
    project.config({"enabled": True, "harness": "other", "effort": "bad value",
                    "timeout_seconds": "abc"})
    result = project.run("--check-opt-in", review=False, codex_on_path=codex_on_path)
    assert result == {**result, "status": "success", "report_path": None, "cause": None}
    assert project.codex_call() is None


# ---------------------------------------------------------------------------
# Required settings
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("harness", ["claude", None], ids=["other harness", "no harness"])
def test_harness_other_than_codex_fails(project, harness):
    block = {**OPTED_IN, "harness": harness}
    project.config(block)
    result = project.run()
    assert_failed_without_trace(project, result)
    assert "harness" in result["cause"].lower()
    assert project.codex_call() is None


@pytest.mark.parametrize("field", ["model", "effort"])
@pytest.mark.parametrize("value", ["absent", ""], ids=["missing", "empty"])
def test_missing_model_or_effort_fails_naming_the_field(project, field, value):
    block = dict(OPTED_IN)
    if value == "absent":
        del block[field]
    else:
        block[field] = value
    project.config(block)
    result = project.run()
    assert_failed_without_trace(project, result)
    assert field in result["cause"].lower()
    assert project.codex_call() is None


@pytest.mark.parametrize("effort", ['high"', "high x", "high;id", "hi$(id)", "high\n", "h,i"])
def test_effort_outside_the_allowed_characters_fails(project, effort):
    project.config({**OPTED_IN, "effort": effort})
    result = project.run()
    assert_failed_without_trace(project, result)
    assert project.codex_call() is None


@pytest.mark.parametrize("timeout", [0, -5, 1.5, "abc", True, False],
                         ids=["zero", "negative", "fraction", "string", "true", "false"])
def test_timeout_seconds_not_a_whole_number_above_zero_fails(project, timeout):
    project.config({**OPTED_IN, "timeout_seconds": timeout})
    result = project.run()
    assert_failed_without_trace(project, result)
    assert "timeout_seconds" in result["cause"]
    assert project.codex_call() is None


def test_missing_prompt_file_argument_fails(project):
    project.config(OPTED_IN)
    result = project.run("--report-dir", str(project.reports), review=False)
    assert_failed_without_trace(project, result)
    assert project.codex_call() is None


@pytest.mark.parametrize("prompt", [None, "", "  \n\t\n"], ids=["no file", "empty", "whitespace"])
def test_prompt_file_missing_or_blank_fails(project, prompt):
    project.config(OPTED_IN)
    if prompt is None:
        project.prompt.unlink()
    else:
        project.prompt.write_text(prompt)
    result = project.run()
    assert_failed_without_trace(project, result)
    assert project.codex_call() is None


def test_codex_not_on_path_fails(project):
    project.config(OPTED_IN)
    result = project.run(codex_on_path=False)
    assert_failed_without_trace(project, result)


# ---------------------------------------------------------------------------
# Running Codex
# ---------------------------------------------------------------------------

def test_codex_receives_the_settings_read_only_sandbox_and_prompt(project):
    # `sandbox` is not a setting; the read-only sandbox is fixed.
    project.config({**OPTED_IN, "effort": "x.Y_9-z", "sandbox": "danger-full-access",
                    "timeout_seconds": 30})
    project.prompt.write_text("Review this.\nSecond line.\n")
    result = project.run()
    assert result["status"] == "success", result
    call = project.codex_call()
    args = call["args"]

    def value_after(flag):
        return args[args.index(flag) + 1]

    assert args[0] == "exec"
    assert value_after("-m") == "gpt-5.5"
    assert value_after("-c") == 'model_reasoning_effort="x.Y_9-z"'
    assert value_after("-C") == str(project.root)
    assert value_after("-s") == "read-only"
    assert "danger-full-access" not in args
    assert "--skip-git-repo-check" in args
    assert value_after("--color") == "never"
    assert value_after("-o")
    assert "-" in args
    assert call["stdin"] == "Review this.\nSecond line.\n"


def test_codex_runs_without_a_shell(project):
    marker = project.root / "shell-ran"
    model = f"m $(touch {marker}); touch {marker} `touch {marker}`"
    project.config({**OPTED_IN, "model": model})
    project.run()
    args = project.codex_call()["args"]
    assert args[args.index("-m") + 1] == model
    assert not marker.exists()


# ---------------------------------------------------------------------------
# Failed runs and the login hint
# ---------------------------------------------------------------------------

FAILED_RUNS = {
    "non-zero exit": {"exit_code": 1},
    "non-zero exit with output": {"exit_code": 2, "output": "# Review\n\nPartial.\n"},
    "whitespace output": {"output": "  \n\t\n"},
    "no output file": {"output": None},
}


@pytest.mark.parametrize("run", FAILED_RUNS.values(), ids=FAILED_RUNS.keys())
def test_failed_codex_run_gives_failed_and_no_report(project, run):
    project.config(OPTED_IN)
    result = project.run(**run)
    assert_failed_without_trace(project, result)


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
@pytest.mark.parametrize("marker", ["HTTP 401", "Unauthorized", "NOT LOGGED IN", "Please Login"])
@pytest.mark.parametrize("run", [{"exit_code": 1}, {"output": " \n"}], ids=["exit 1", "blank output"])
def test_failed_run_with_auth_words_suggests_codex_login(project, stream, marker, run):
    project.config(OPTED_IN)
    result = project.run(**run, **{stream: f"error: {marker}\n"})
    assert_failed_without_trace(project, result)
    assert "codex login" in result["cause"]


def test_codex_run_past_the_time_limit_fails(project):
    # Codex writes a full report, then runs past the 1-second limit.
    project.config({**OPTED_IN, "timeout_seconds": 1})
    result = project.run(sleep=3)
    assert_failed_without_trace(project, result)
    assert re.search(r"timeout|timed out", result["cause"].lower()), result


def process_is_running(pid):
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return False
    return state != "Z"


def test_timeout_stops_codex_and_the_processes_it_started(project, tmp_path):
    project.config({**OPTED_IN, "timeout_seconds": 1})
    pidfile = tmp_path / "child.pid"
    child = None
    try:
        started = time.monotonic()
        result = project.run(sleep=30, env_extra={"FAKE_CODEX_CHILD_PIDFILE": str(pidfile)})
        elapsed = time.monotonic() - started
        child = int(pidfile.read_text())
        assert_failed_without_trace(project, result)
        assert re.search(r"timeout|timed out", result["cause"].lower()), result
        assert elapsed < 10, f"runner returned {elapsed:.1f}s after start; limit was 1s"
        deadline = time.monotonic() + 3
        while process_is_running(child) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not process_is_running(child), "a process Codex started is still running"
    finally:
        if child is None and pidfile.exists() and pidfile.read_text():
            child = int(pidfile.read_text())
        if child is not None and process_is_running(child):
            os.kill(child, signal.SIGKILL)


def test_timed_out_run_with_auth_words_suggests_codex_login(project):
    project.config({**OPTED_IN, "timeout_seconds": 1})
    result = project.run(sleep=3, output=None, stderr="error: not logged in\n")
    assert_failed_without_trace(project, result)
    assert re.search(r"timeout|timed out", result["cause"].lower()), result
    assert "codex login" in result["cause"]


def test_auth_words_do_not_fail_a_successful_run(project):
    project.config(OPTED_IN)
    result = project.run(output="401 unauthorized: not logged in, login\n",
                         stdout="401 Unauthorized\n", stderr="not logged in; login\n")
    assert result["status"] == "success", result
    assert Path(result["report_path"]).is_file()


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------

def split_report(path):
    """Return (header line, everything after the header and the blank lines that follow it)."""
    text = Path(path).read_text()
    header, _, rest = text.partition("\n")
    return header, rest.lstrip("\n")


def test_success_writes_the_report_in_a_new_report_folder(project):
    project.reports = project.reports / "nested" / "reports"
    project.config(OPTED_IN)
    body = "Findings:\n- one  \n\n  indented\ntrailing   \n\n"
    result = project.run(output=body, stdout="not the report\n")
    assert result["status"] == "success", result
    report = Path(result["report_path"])
    assert report.parent.resolve() == project.reports.resolve()
    assert project.report_folder_files() == [report]
    match = re.fullmatch(
        r"fbk-cross-review-spec-gpt-5\.5-(\d{4}-\d{2}-\d{2})-\d{6}\.md", report.name)
    assert match, report.name
    header, rest = split_report(report)
    assert "the spec" in header
    assert "gpt-5.5" in header
    assert match.group(1) in header
    assert rest == body


def test_report_name_replaces_unsafe_characters_in_review_type_and_model(project):
    project.config({**OPTED_IN, "model": "gpt 5:5/x"})
    result = project.run(review_type="../spec round#2")
    assert result["status"] == "success", result
    report = Path(result["report_path"])
    assert report.parent.resolve() == project.reports.resolve()
    assert re.fullmatch(
        r"fbk-cross-review-\.\.-spec-round-2-gpt-5-5-x-\d{4}-\d{2}-\d{2}-\d{6}\.md",
        report.name), report.name


def test_report_header_keeps_the_label_on_one_line(project):
    project.config(OPTED_IN)
    body = "# Review\n\nNone.\n"
    label = "ok\n## INJECTED\r\n# AGAIN\x0b\x0c\x1c\x1d\x1etail"
    result = project.run(label=label, output=body)
    assert result["status"] == "success", result
    header, rest = split_report(result["report_path"])
    assert "ok" in header and "INJECTED" in header and "AGAIN" in header and "tail" in header
    assert not re.search(r"[\r\x0b\x0c\x1c\x1d\x1e]", header), repr(header)
    assert rest == body


def test_reports_sharing_a_timestamp_are_numbered_and_kept(project):
    project.config(OPTED_IN)
    ts = "2026-01-02-030405"
    reports = []
    for n in (1, 2, 3):
        result = project.run(output=f"Review {n}\n",
                             env_extra={"FBK_CROSS_REVIEW_TIMESTAMP": ts})
        assert result["status"] == "success", result
        reports.append(Path(result["report_path"]))
        if n == 1:
            first_report = reports[0].read_text()
    assert [r.name for r in reports] == [
        f"fbk-cross-review-spec-gpt-5.5-{ts}.md",
        f"fbk-cross-review-spec-gpt-5.5-{ts}-2.md",
        f"fbk-cross-review-spec-gpt-5.5-{ts}-3.md",
    ]
    assert project.report_folder_files() == sorted(reports)
    assert reports[0].read_text() == first_report
    for n, report in enumerate(reports, start=1):
        header, rest = split_report(report)
        assert "2026-01-02" in header
        assert rest == f"Review {n}\n"
