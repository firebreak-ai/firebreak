"""The test cleanup kit runner: each kit change runs in a disposable copy, never the project.

Every test runs `run-kit.py` as a process, the way the scoring-kit procedure runs it.
"""

import os
from pathlib import Path
import signal
import subprocess
import sys
import time


RUN_KIT = Path(__file__).resolve().parents[1] / "run-kit.py"


def sh(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


def make_project(tmp_path: Path, files: dict[str, str]) -> Path:
    """A git project on branch `main` with `files` committed."""
    project = tmp_path / "project"
    project.mkdir()
    sh("git", "init", "-q", "-b", "main", cwd=project)
    sh("git", "config", "user.email", "t@example.com", cwd=project)
    sh("git", "config", "user.name", "t", cwd=project)
    for name, content in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(content)
    sh("git", "add", "-A", cwd=project)
    sh("git", "commit", "-qm", "start", cwd=project)
    return project


def make_kit(tmp_path: Path) -> Path:
    kit = tmp_path / "kit"
    kit.mkdir()
    return kit


def change_patch(project: Path, kit: Path, name: str, path: str, new_content: str) -> None:
    """Write `<kit>/<name>.patch` changing a committed file, then restore the file."""
    (project / path).write_text(new_content)
    (kit / f"{name}.patch").write_text(sh("git", "diff", "--", path, cwd=project))
    sh("git", "checkout", "--", path, cwd=project)


def new_file_patch(kit: Path, name: str, path: str) -> None:
    """Write `<kit>/<name>.patch` adding a one-line file."""
    (kit / f"{name}.patch").write_text(
        f"diff --git a/{path} b/{path}\nnew file mode 100644\n"
        f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+x\n")


def stale_patch(kit: Path, name: str) -> None:
    """Write `<kit>/<name>.patch` changing a file no project has, so it never applies."""
    (kit / f"{name}.patch").write_text(
        "--- a/missing.txt\n+++ b/missing.txt\n@@ -1 +1 @@\n-x\n+y\n")


def run_kit(project: Path, kit: Path, out: Path, command: str, *extra: str) -> list[tuple[str, str]]:
    """Run run-kit.py and return the summary as (name, outcome) pairs, in file order."""
    subprocess.run([sys.executable, str(RUN_KIT), "--root", str(project), "--kit", str(kit),
                    "--command", command, "--out", str(out), *extra], capture_output=True, timeout=120)
    lines = (out / "summary.txt").read_text().splitlines()
    return [tuple(line.split("\t")) for line in lines]


def project_state(project: Path) -> dict[str, str]:
    """Everything about the project a run must leave alone."""
    return {
        "status": sh("git", "status", "--porcelain", "-uall", cwd=project),
        "unstaged": sh("git", "diff", cwd=project),
        "staged": sh("git", "diff", "--cached", cwd=project),
        "branch": sh("git", "symbolic-ref", "HEAD", cwd=project),
        "commits": sh("git", "log", "--format=%H", "--all", cwd=project),
        "worktrees": sh("git", "worktree", "list", "--porcelain", cwd=project),
        "untracked file": (project / "untracked.txt").read_text(),
    }


def test_the_copy_holds_the_projects_current_state_without_ignored_files(tmp_path):
    project = make_project(tmp_path, {
        "committed.txt": "committed\n", "modified.txt": "old\n", "staged.txt": "old\n",
        "deleted.txt": "deleted\n", ".gitignore": "ignored.txt\n"})
    (project / "modified.txt").write_text("unstaged change\n")
    (project / "staged.txt").write_text("staged change\n")
    sh("git", "add", "staged.txt", cwd=project)
    (project / "deleted.txt").unlink()
    (project / "untracked.txt").write_text("untracked\n")
    (project / "ignored.txt").write_text("ignored\n")
    out = tmp_path / "out"

    run_kit(project, make_kit(tmp_path), out, "cat committed.txt modified.txt staged.txt; ls")

    log = (out / "unchanged.log").read_text()
    for present in ["committed", "unstaged change", "staged change", "untracked.txt"]:
        assert present in log, log
    for absent in ["deleted.txt", "ignored.txt"]:
        assert absent not in log, log


def test_the_project_is_never_changed(tmp_path):
    project = make_project(tmp_path, {"value.txt": "1\n", "staged.txt": "old\n"})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "changes-value", "value.txt", "2\n")
    new_file_patch(kit, "adds-file", "added.txt")
    stale_patch(kit, "stale")
    (project / "staged.txt").write_text("staged change\n")
    sh("git", "add", "staged.txt", cwd=project)
    (project / "staged.txt").write_text("staged change, then edited\n")
    (project / "value.txt").write_text("unstaged change\n")
    (project / "untracked.txt").write_text("untracked\n")
    before = project_state(project)

    run_kit(project, kit, tmp_path / "out",
            "echo junk > untracked.txt; echo junk > staged.txt; rm -f value.txt; git add -A")

    assert project_state(project) == before


def test_only_top_level_patch_files_in_the_kit_are_runs(tmp_path):
    project = make_project(tmp_path, {"value.txt": "1\n"})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "top", "value.txt", "2\n")
    (kit / "notes.txt").write_text((kit / "top.patch").read_text())
    (kit / "held").mkdir()
    change_patch(project, kit / "held", "held-back", "value.txt", "3\n")

    summary = run_kit(project, kit, tmp_path / "out", "true")

    assert sorted(name for name, _ in summary) == ["top", "unchanged"]


def test_nothing_from_one_run_reaches_a_later_run(tmp_path):
    # Whatever order the kit files run in, a later run sees no file an earlier kit file
    # added and no file an earlier command wrote or changed, and both value.txt changes,
    # made against the committed state, still apply.
    project = make_project(tmp_path, {"value.txt": "1\n", "check.sh": (
        "test \"$(ls added-*.txt 2>/dev/null | wc -l)\" -le 1 || exit 11\n"
        "test ! -e written.txt || exit 12\n"
        "touch written.txt\n"
        "echo edited-by-command > check.sh\n")})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "two", "value.txt", "2\n")
    change_patch(project, kit, "three", "value.txt", "3\n")
    new_file_patch(kit, "adds-a", "added-a.txt")
    new_file_patch(kit, "adds-b", "added-b.txt")

    summary = run_kit(project, kit, tmp_path / "out", "sh check.sh")

    assert sorted(summary) == [("adds-a", "passed"), ("adds-b", "passed"), ("three", "passed"),
                               ("two", "passed"), ("unchanged", "passed")]


def test_an_ignored_file_a_command_wrote_does_not_reach_a_later_run(tmp_path):
    # The command fails when it finds the ignored file and then writes it, so whichever
    # run comes second fails if the first run's file reaches it.
    project = make_project(tmp_path, {".gitignore": "cache/\n", "value.txt": "1\n"})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "change", "value.txt", "2\n")

    summary = run_kit(project, kit, tmp_path / "out",
                      "test ! -e cache/written && mkdir -p cache && touch cache/written")

    assert sorted(summary) == [("change", "passed"), ("unchanged", "passed")]


def test_the_unchanged_state_runs_first(tmp_path):
    project = make_project(tmp_path, {"value.txt": "unchanged\n"})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "a-change", "value.txt", "a-change\n")
    change_patch(project, kit, "b-change", "value.txt", "b-change\n")
    order = tmp_path / "order.txt"

    summary = run_kit(project, kit, tmp_path / "out", f"cat value.txt >> '{order}'")

    assert summary[0] == ("unchanged", "passed")
    assert order.read_text().splitlines()[0] == "unchanged"


def test_the_unchanged_state_runs_when_the_kit_is_empty(tmp_path):
    project = make_project(tmp_path, {"value.txt": "1\n"})

    summary = run_kit(project, make_kit(tmp_path), tmp_path / "out", "exit 4")

    assert summary == [("unchanged", "failed (exit 4)")]


def test_the_command_runs_through_the_shell_from_the_copys_root(tmp_path):
    project = make_project(tmp_path, {"sub/inner.txt": "a b\n"})

    summary = run_kit(project, make_kit(tmp_path), tmp_path / "out",
                      "test -d sub && cd sub && grep -qx 'a b' inner.txt")

    assert summary == [("unchanged", "passed")]


def test_a_kit_file_that_does_not_apply_is_recorded_and_its_command_not_run(tmp_path):
    project = make_project(tmp_path, {"value.txt": "1\n"})
    kit = make_kit(tmp_path)
    stale_patch(kit, "stale")
    runs = tmp_path / "runs.txt"

    summary = run_kit(project, kit, tmp_path / "out", f"echo ran >> '{runs}'")

    assert sorted(summary) == [("stale", "did not apply"), ("unchanged", "passed")]
    assert runs.read_text().splitlines() == ["ran"]


def test_each_run_logs_its_exit_code_and_both_output_streams(tmp_path):
    project = make_project(tmp_path, {"value.txt": "41\n"})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "fix.v2", "value.txt", "42\n")
    change_patch(project, kit, "passes", "value.txt", "0\n")
    out = tmp_path / "missing" / "parent" / "out"

    run_kit(project, kit, out,
            "echo to-stdout; echo to-stderr >&2; exit $(cat value.txt)")

    unchanged_log = (out / "unchanged.log").read_text()
    for expected in ["41", "to-stdout", "to-stderr"]:
        assert expected in unchanged_log, unchanged_log
    change_log = (out / "fix.v2.log").read_text()
    for expected in ["42", "to-stdout", "to-stderr"]:
        assert expected in change_log, change_log
    passing_log = (out / "passes.log").read_text()
    for expected in ["0", "to-stdout", "to-stderr"]:
        assert expected in passing_log, passing_log


def test_the_summary_has_one_line_per_run_with_its_outcome(tmp_path):
    project = make_project(tmp_path, {"code.txt": "0\n"})
    kit = make_kit(tmp_path)
    change_patch(project, kit, "fails", "code.txt", "1\n")
    change_patch(project, kit, "fails-other", "code.txt", "7\n")
    stale_patch(kit, "stale")

    summary = run_kit(project, kit, tmp_path / "out", "exit $(cat code.txt)")

    assert summary[0] == ("unchanged", "passed")
    assert sorted(summary) == [("fails", "failed (exit 1)"), ("fails-other", "failed (exit 7)"),
                               ("stale", "did not apply"), ("unchanged", "passed")]


def test_runs_have_no_time_limit_without_the_option(tmp_path):
    project = make_project(tmp_path, {"value.txt": "1\n"})

    summary = run_kit(project, make_kit(tmp_path), tmp_path / "out", "sleep 1")

    assert summary == [("unchanged", "passed")]


def test_a_run_over_the_time_limit_is_stopped_and_the_runner_moves_on(tmp_path):
    project = make_project(tmp_path, {"check.sh": "true\n"})
    kit = make_kit(tmp_path)
    pid_file = tmp_path / "command.pid"
    # exec makes the long-running sleep the command's own process, not a child of it.
    change_patch(project, kit, "slow", "check.sh", f"echo $$ > '{pid_file}'\nexec sleep 60\n")
    change_patch(project, kit, "quick", "check.sh", "exit 5\n")
    started = time.monotonic()

    summary = run_kit(project, kit, tmp_path / "out", "exec sh check.sh", "--timeout", "2")

    assert time.monotonic() - started < 20
    assert sorted(summary) == [("quick", "failed (exit 5)"), ("slow", "timed out"),
                               ("unchanged", "passed")]
    assert not process_is_running(int(pid_file.read_text()))


def test_a_run_over_the_time_limit_is_stopped_with_every_process_it_started(tmp_path):
    project = make_project(tmp_path, {"check.sh": "true\n"})
    kit = make_kit(tmp_path)
    pid_file = tmp_path / "sleeper.pid"
    change_patch(project, kit, "slow", "check.sh", f"sleep 60 &\necho $! > '{pid_file}'\nwait\n")
    started = time.monotonic()

    try:
        summary = run_kit(project, kit, tmp_path / "out", "sh check.sh", "--timeout", "2")

        assert time.monotonic() - started < 20
        assert sorted(summary) == [("slow", "timed out"), ("unchanged", "passed")]
        assert not process_is_running(int(pid_file.read_text()))
    finally:
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass


def process_is_running(pid: int) -> bool:
    """True when `pid` is still alive two seconds from now; a finished, unreaped process counts as gone."""
    for _ in range(20):
        try:
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        except FileNotFoundError:
            return False
        if state == "Z":
            return False
        time.sleep(0.1)
    return True
