"""Installed skill commands must work without another Firebreak installation.

These are executable documentation checks, not simulated model reviews. Extract
the command the skill actually supplies, fill its documented parameters, and run
it against the installed scripts.
"""

import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]


def run_bounded(argv, timeout, **kwargs):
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


@pytest.fixture(scope="module", params=["project", "global"])
def installed_skill_environment(request, tmp_path_factory):
    sandbox = tmp_path_factory.mktemp(f"skill-{request.param}")
    home = sandbox / "home"
    project = sandbox / "review project"
    home.mkdir()
    project.mkdir()
    target = (project if request.param == "project" else home) / ".claude"
    env = {**os.environ, "HOME": str(home), "CLAUDE_PROJECT_DIR": str(project)}
    # Share only the package cache; HOME and all installed assets stay isolated.
    env.setdefault("UV_CACHE_DIR", str(Path.home() / ".cache/uv"))
    env.pop("PYTHONPATH", None)
    env.pop("VIRTUAL_ENV", None)
    result = run_bounded(
        ["bash", str(ROOT / "installer/install.sh"), "--source", str(ROOT / "assets"),
         "--target", str(target)],
        timeout=120, cwd=project, env=env,
    )
    assert result.returncode == 0, f"Install failed:\n{result.stdout}\n{result.stderr}"
    assert (target / "fbk-scripts/cross_review.py").is_file()
    if request.param == "project":
        assert not (home / ".claude").exists(), "Project-only test has a global install"
    return target, project, env


def skill_command(target, skill, operation):
    text = (target / "skills" / skill / "SKILL.md").read_text()
    # Skills use both fenced shell examples and inline executable commands.
    snippets = re.findall(r"```[^\n]*\n(.*?)```|`([^`\n]+)`", text, re.DOTALL)
    commands = [fenced or inline for fenced, inline in snippets
                if "fbk-scripts/" in (fenced or inline) and operation in (fenced or inline)]
    assert commands, f"No executable {operation!r} example found in {skill}"
    return commands[0].strip()


def test_installed_cross_model_review_opt_in_check(installed_skill_environment):
    target, project, env = installed_skill_environment
    command = skill_command(target, "fbk-cross-model-review", "--check-opt-in")
    command = command.replace("<root>", shlex.quote(str(project)))
    result = run_bounded(
        ["bash", "-o", "pipefail", "-c", command], timeout=30, cwd=project, env=env,
    )
    assert result.returncode == 0, (
        f"command failed in {project}:\n{command}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    # The clean project has not opted in. This exercises startup without
    # credentials or external model calls.
    assert json.loads(result.stdout)["status"] == "skipped"
