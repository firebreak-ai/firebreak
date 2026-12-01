"""Behaviour of installer/install.sh: install, upgrade and uninstall.

Every test drives install.sh the way an operator does and checks what lands in
the target folder. merge-settings.py is internal to the installer, so its rules
are checked through install.sh too. Hook groups are compared without regard to
their order, which the installer does not promise.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
INSTALLER = ROOT / "installer/install.sh"
MANIFEST = ".firebreak-manifest.json"


# --- Helpers ---------------------------------------------------------------

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, data):
    write(path, json.dumps(data, indent=2))


def make_release(folder, files, settings=None, changelog=None):
    """Lay out a release like the repository: assets/ beside CHANGELOG.md."""
    assets = folder / "assets"
    assets.mkdir(parents=True)
    for rel, text in files.items():
        write(assets / rel, text)
    if settings is not None:
        write_json(assets / "settings.json", settings)
    if changelog is not None:
        write(folder / "CHANGELOG.md", changelog)
    return assets


def canonical(settings):
    """Settings with each event's hook groups as a sorted list, empty parts dropped."""
    result = {k: v for k, v in settings.items() if k not in ("hooks", "env")}
    hooks = {event: sorted(json.dumps(g, sort_keys=True) for g in groups)
             for event, groups in settings.get("hooks", {}).items() if groups}
    if hooks:
        result["hooks"] = hooks
    if settings.get("env"):
        result["env"] = settings["env"]
    return result


def owned_entries(target):
    entries = read_json(target / MANIFEST)["settings_entries"]
    return canonical({"hooks": entries.get("hooks_added", {}), "env": entries.get("env_added", {})})


def snapshot(root, skip=()):
    """Every folder, file (with its bytes) and link under root, except the skipped paths."""
    state = {}
    for folder, dirs, files in os.walk(root):
        folder = Path(folder)
        dirs[:] = [d for d in dirs if folder / d not in skip]
        for name in dirs + files:
            path = folder / name
            if path in skip:
                continue
            rel = str(path.relative_to(root))
            if path.is_symlink():
                state[rel] = ("link", os.readlink(path))
            elif path.is_dir():
                state[rel] = ("folder",)
            else:
                state[rel] = ("file", path.read_bytes())
    return state


class Sandbox:
    """A private HOME and temporary folder, so nothing touches the real machine."""

    def __init__(self, root):
        self.root = root
        self.home = root / "home"
        self.tmp = root / "tmp"
        self.project = root / "project"
        self.target = self.project / ".claude"
        for folder in (self.home, self.tmp, self.project):
            folder.mkdir()
        self.env = {**os.environ, "HOME": str(self.home), "TMPDIR": str(self.tmp)}
        # Share only uv's package cache, outside the sandbox, to keep installs fast.
        self.env.setdefault("UV_CACHE_DIR", str(Path.home() / ".cache/uv"))
        for name in ("VIRTUAL_ENV", "PYTHONPATH", "FIREBREAK_GITHUB_REPO", "FIREBREAK_GITHUB_BRANCH"):
            self.env.pop(name, None)

    def run(self, *args, installer=INSTALLER, cwd=None, stdin=None, env=None):
        return subprocess.run(
            ["bash", str(installer), *map(str, args)],
            cwd=cwd or self.root, env=env or self.env, input=stdin,
            capture_output=True, text=True, timeout=120,
        )

    def install(self, source, target, *extra):
        result = self.run("--source", source, "--target", target, *extra)
        assert result.returncode == 0, describe(result)
        return result

    def uninstall(self, target):
        return self.run("--uninstall", "--target", target)


def describe(result):
    return f"exit={result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"


@pytest.fixture
def sandbox(tmp_path):
    return Sandbox(tmp_path)


# Release contents shared by several tests. Hook commands name "$HOME"/.claude/,
# which a project install rewrites, so the project forms are spelled out too.
FILES = {
    "skills/fbk-example/SKILL.md": "skill v1\n",
    "fbk-docs/guide.md": "guide v1\n",
    "fbk-scripts/tool.py": "print('tool v1')\n",
}
OWNED_HOOK = {"type": "command", "command": 'python3 "$HOME"/.claude/fbk-scripts/tool.py check'}
OWNED_HOOK_PROJECT = {"type": "command",
                      "command": 'python3 "$CLAUDE_PROJECT_DIR"/.claude/fbk-scripts/tool.py check'}
SETTINGS = {
    "hooks": {"PreToolUse": [{"matcher": "Write", "hooks": [OWNED_HOOK]}]},
    "env": {"FBK_SETTING": "1"},
}
OPERATOR_GROUP = {"matcher": "Bash", "hooks": [{"type": "command", "command": "operator-guard.sh"}]}
OPERATOR_SETTINGS = {
    "permissions": {"allow": ["Read"], "deny": ["Bash"]},
    "model": "operator-choice",
    "hooks": {"PreToolUse": [OPERATOR_GROUP]},
    "env": {"OPERATOR_SETTING": "mine"},
}


# --- Copying -----------------------------------------------------------------

def test_install_copies_every_source_file_to_the_same_relative_path(sandbox):
    files = {
        **FILES,
        "skills/fbk-example/references/deep/notes.md": "nested\n",
        "fbk-docs/.hidden-note": "dotfile\n",
        "top-level.md": "top\n",
    }
    source = make_release(sandbox.root / "release", files)
    target = sandbox.target
    write(target / "skills/fbk-example/operator-notes.md", "operator file\n")
    write(target / "fbk-docs/guide.md", "stale copy the operator edited\n")

    sandbox.install(source, target)

    for rel, text in files.items():
        assert (target / rel).read_text() == text, rel
    assert (target / "skills/fbk-example/operator-notes.md").read_text() == "operator file\n"
    assert set(read_json(target / MANIFEST)["files"]) == set(files)


def test_install_skips_settings_claude_md_and_development_clutter(sandbox):
    skipped = [
        "skills/fbk-example/settings.json",
        "CLAUDE.md",
        "skills/fbk-example/CLAUDE.md",
        "fbk-scripts/.venv/lib/site.py",
        "fbk-scripts/venv/lib/site.py",
        "fbk-scripts/pkg/__pycache__/cache.txt",
        "fbk-scripts/.pytest_cache/v/cache/lastfailed",
        "fbk-scripts/.ruff_cache/content",
        "fbk-scripts/fbk_scripts.egg-info/PKG-INFO",
        "fbk-scripts/tests/test_tool.py",
        "skills/fbk-example/tests/case.md",
        ".claude/notes.md",
        ".git/HEAD",
        "fbk-scripts/pkg/mod.pyc",
        ".DS_Store",
        "skills/fbk-example/.DS_Store",
        "fbk-docs/guide.md.deprecated-0.6.0",
    ]
    # Names that only resemble a skipped one are ordinary files.
    copied = [
        "skills/fbk-example/SKILL.md",
        "skills/fbk-example/settings.json.example",
        "fbk-docs/CLAUDE-guide.md",
        "fbk-docs/testing/guide.md",
        "fbk-scripts/pkg/mod.py",
    ]
    source = make_release(sandbox.root / "release", {rel: "x\n" for rel in skipped + copied},
                          settings=SETTINGS)
    target = sandbox.target

    sandbox.install(source, target)

    listed = set(read_json(target / MANIFEST)["files"])
    assert [rel for rel in skipped if (target / rel).exists() or rel in listed] == []
    assert [rel for rel in copied if not (target / rel).is_file() or rel not in listed] == []
    assert "settings.json" not in listed


def test_trailing_slashes_on_source_and_target_change_nothing(sandbox):
    source = make_release(sandbox.root / "release", FILES)
    target = sandbox.target
    target.mkdir()

    sandbox.install(f"{source}/", f"{target}/")

    for rel, text in FILES.items():
        assert (target / rel).read_text() == text, rel
    assert set(read_json(target / MANIFEST)["files"]) == set(FILES)


# --- Manifest ------------------------------------------------------------------

def installed_version(sandbox, source_changelog, installer_changelog):
    """Install with a copy of the installer whose own folder may hold a CHANGELOG."""
    kit = sandbox.root / "kit"
    (kit / "installer").mkdir(parents=True)
    for name in ("install.sh", "merge-settings.py"):
        shutil.copy(ROOT / "installer" / name, kit / "installer" / name)
    if installer_changelog is not None:
        write(kit / "CHANGELOG.md", installer_changelog)
    source = make_release(sandbox.root / "release", FILES, changelog=source_changelog)
    result = sandbox.run("--source", source, "--target", sandbox.target, installer=kit / "installer/install.sh")
    assert result.returncode == 0, describe(result)
    return read_json(sandbox.target / MANIFEST)["firebreak_version"]


RELEASE_CHANGELOG = """# Changelog

## [Unreleased]
- work in progress

## [9.8.7] - 2026-01-02
- the newest release

## [9.8.6] - 2026-01-01
- an older release
"""


def test_manifest_records_the_first_numbered_release_beside_the_source(sandbox):
    version = installed_version(sandbox, RELEASE_CHANGELOG, "## [1.2.3]\n")
    assert version == "9.8.7"


def test_manifest_falls_back_to_the_changelog_beside_the_installer(sandbox):
    version = installed_version(sandbox, None, "# Changelog\n\n## [1.2.3]\n- release\n")
    assert version == "1.2.3"


def test_manifest_records_unknown_when_no_changelog_is_found(sandbox):
    assert installed_version(sandbox, None, None) == "unknown"


def test_upgrade_records_the_new_release_and_keeps_the_install_date(sandbox):
    target = sandbox.target
    sandbox.install(make_release(sandbox.root / "v1", FILES, changelog="## [1.0.0]\n"), target)
    manifest = read_json(target / MANIFEST)
    manifest["installed_at"] = "2020-01-01T00:00:00Z"
    write_json(target / MANIFEST, manifest)

    sandbox.install(make_release(sandbox.root / "v2", FILES, changelog="## [2.0.0]\n"), target)

    manifest = read_json(target / MANIFEST)
    assert manifest["firebreak_version"] == "2.0.0"
    assert manifest["installed_at"] == "2020-01-01T00:00:00Z"


# --- Settings merge --------------------------------------------------------------

SHARED_GROUP = {"hooks": [{"type": "command", "command": "fbk-shared-check"}]}
NEW_GROUP = {"matcher": "Edit", "hooks": [{"type": "command", "command": "fbk-edit-check"}]}
STOP_GROUP = {"hooks": [{"type": "command", "command": "fbk-stop-check"}]}


def install_over_operator_settings(sandbox):
    """Install a release into settings that already hold one of its hook groups and env keys."""
    target = sandbox.target
    existing = {**OPERATOR_SETTINGS,
                "hooks": {"PreToolUse": [OPERATOR_GROUP, SHARED_GROUP]},
                "env": {"OPERATOR_SETTING": "mine", "FBK_SHARED": "operator value"}}
    write_json(target / "settings.json", existing)
    source = make_release(sandbox.root / "release", FILES, settings={
        "hooks": {"PreToolUse": [SHARED_GROUP, NEW_GROUP], "Stop": [STOP_GROUP]},
        "env": {"FBK_SHARED": "1", "FBK_NEW": "1"},
    })
    sandbox.install(source, target)
    return target, existing


def test_merge_adds_missing_hooks_and_env_and_keeps_everything_else(sandbox):
    target, existing = install_over_operator_settings(sandbox)

    expected = {**existing,
                "hooks": {"PreToolUse": [OPERATOR_GROUP, SHARED_GROUP, NEW_GROUP],
                          "Stop": [STOP_GROUP]},
                "env": {"OPERATOR_SETTING": "mine", "FBK_SHARED": "operator value", "FBK_NEW": "1"}}
    assert canonical(read_json(target / "settings.json")) == canonical(expected)


def test_manifest_records_only_the_settings_the_merge_added(sandbox):
    target, _ = install_over_operator_settings(sandbox)

    assert owned_entries(target) == canonical({
        "hooks": {"PreToolUse": [NEW_GROUP], "Stop": [STOP_GROUP]},
        "env": {"FBK_NEW": "1"},
    })


def test_merge_creates_settings_when_the_target_has_none(sandbox):
    source = make_release(sandbox.root / "release", FILES, settings={
        "hooks": {"Stop": [STOP_GROUP]}, "env": {"FBK_SETTING": "1"}})
    target = sandbox.target

    sandbox.install(source, target)

    assert canonical(read_json(target / "settings.json")) == canonical(
        {"hooks": {"Stop": [STOP_GROUP]}, "env": {"FBK_SETTING": "1"}})


def test_merge_keeps_the_operators_value_for_other_keys_the_release_also_sets(sandbox):
    target = sandbox.target
    write_json(target / "settings.json", OPERATOR_SETTINGS)
    release_settings = {**SETTINGS, "model": "release-choice", "permissions": {"allow": ["Write"]}}

    sandbox.install(make_release(sandbox.root / "release", FILES, settings=release_settings), target)

    settings = read_json(target / "settings.json")
    assert settings["model"] == OPERATOR_SETTINGS["model"]
    assert settings["permissions"] == OPERATOR_SETTINGS["permissions"]


TWO_HOME_PATHS = 'python3 "$HOME"/.claude/fbk-scripts/a.py && "$HOME"/.claude/fbk-scripts/b.sh'


@pytest.mark.parametrize("kind, expected_command", [
    ("project", 'python3 "$CLAUDE_PROJECT_DIR"/.claude/fbk-scripts/a.py'
                ' && "$CLAUDE_PROJECT_DIR"/.claude/fbk-scripts/b.sh'),
    ("global", TWO_HOME_PATHS),
])
def test_project_installs_point_hooks_at_the_project(sandbox, kind, expected_command):
    group = {"hooks": [{"type": "command", "command": TWO_HOME_PATHS}]}
    source = make_release(sandbox.root / "release", FILES, settings={"hooks": {"Stop": [group]}})
    target = sandbox.target if kind == "project" else sandbox.home / ".claude"

    sandbox.install(source, target)

    installed = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": expected_command}]}]}}
    assert canonical(read_json(target / "settings.json")) == canonical(installed)
    assert owned_entries(target) == canonical(installed)


@pytest.mark.parametrize("original", [
    b'{"model":   "operator-choice",\n "env": {"OPERATOR_SETTING": "mine"}}\n',
    None,
], ids=["target has settings", "target has none"])
def test_a_release_without_settings_leaves_the_target_settings_untouched(sandbox, original):
    target = sandbox.target
    target.mkdir()
    if original is not None:
        (target / "settings.json").write_bytes(original)

    sandbox.install(make_release(sandbox.root / "release", FILES), target)

    if original is None:
        assert not (target / "settings.json").exists()
    else:
        assert (target / "settings.json").read_bytes() == original


# --- Backup -----------------------------------------------------------------------

def test_install_backs_up_existing_settings_before_changing_them(sandbox):
    target = sandbox.target
    original = json.dumps(OPERATOR_SETTINGS).encode()
    target.mkdir()
    (target / "settings.json").write_bytes(original)

    sandbox.install(make_release(sandbox.root / "release", FILES, settings=SETTINGS), target)

    assert (target / "settings.json.pre-firebreak").read_bytes() == original


def test_an_earlier_backup_is_kept_and_a_new_one_written_beside_it(sandbox):
    target = sandbox.target
    target.mkdir()
    (target / "settings.json.pre-firebreak").write_bytes(b"earlier backup\n")
    current = json.dumps(OPERATOR_SETTINGS).encode()
    (target / "settings.json").write_bytes(current)

    sandbox.install(make_release(sandbox.root / "release", FILES, settings=SETTINGS), target)

    assert (target / "settings.json.pre-firebreak").read_bytes() == b"earlier backup\n"
    new_backups = list(target.glob("settings.json.pre-firebreak.?*"))
    assert [b.read_bytes() for b in new_backups] == [current]


# --- Malformed settings -------------------------------------------------------------

def test_malformed_settings_stop_the_install_and_change_nothing(sandbox):
    target = sandbox.target
    sandbox.install(make_release(sandbox.root / "v1", FILES, settings=SETTINGS), target)
    write(target / "settings.json", "{this is not valid json")
    next_release = make_release(sandbox.root / "v2", {"fbk-docs/guide.md": "guide v2\n"},
                                settings={"env": {"FBK_NEW": "1"}})
    before = snapshot(target)

    result = sandbox.run("--source", next_release, "--target", target)

    assert result.returncode != 0, describe(result)
    assert result.stderr.strip()
    assert snapshot(target) == before


# --- Upgrade pruning -----------------------------------------------------------------

def test_upgrade_removes_files_no_longer_shipped_and_keeps_operator_files(sandbox):
    target = sandbox.target
    v1 = {
        "keep.md": "kept\n",
        "skills/fbk-old/SKILL.md": "retired skill\n",
        "skills/fbk-old/references/deep.md": "retired reference\n",
        "fbk-docs/retired.md": "retired doc\n",
        "fbk-docs/kept.md": "kept doc\n",
    }
    v2 = {"keep.md": "kept\n", "fbk-docs/kept.md": "kept doc\n", "skills/fbk-new/SKILL.md": "new\n"}
    sandbox.install(make_release(sandbox.root / "v1", v1), target)
    write(target / "skills/fbk-old/references/operator.md", "operator file\n")
    write(target / "fbk-docs/operator.md", "operator file\n")

    sandbox.install(make_release(sandbox.root / "v2", v2), target)

    for rel in ("skills/fbk-old/SKILL.md", "skills/fbk-old/references/deep.md", "fbk-docs/retired.md"):
        assert not (target / rel).exists(), rel
    for rel, text in v2.items():
        assert (target / rel).read_text() == text, rel
    assert (target / "skills/fbk-old/references/operator.md").read_text() == "operator file\n"
    assert (target / "fbk-docs/operator.md").read_text() == "operator file\n"
    assert set(read_json(target / MANIFEST)["files"]) == set(v2)


def test_upgrade_removes_the_folders_its_deletions_leave_empty(sandbox):
    target = sandbox.target
    v1 = {"keep.md": "kept\n", "skills/fbk-old/references/deep/notes.md": "retired\n"}
    sandbox.install(make_release(sandbox.root / "v1", v1), target)

    sandbox.install(make_release(sandbox.root / "v2", {"keep.md": "kept\n"}), target)

    assert not (target / "skills").exists()
    assert (target / "keep.md").is_file()


def test_upgrade_removes_bytecode_caches_left_in_the_folders_it_empties(sandbox):
    target = sandbox.target
    v1 = {"fbk-scripts/tool.py": "tool\n", "fbk-scripts/old/pkg/helper.py": "retired\n",
          "fbk-scripts/old/__init__.py": "retired\n"}
    sandbox.install(make_release(sandbox.root / "v1", v1), target)
    # Bytecode the retired modules left behind when they ran.
    write(target / "fbk-scripts/old/pkg/__pycache__/helper.cpython-311.pyc", "bytecode")
    write(target / "fbk-scripts/old/__pycache__/__init__.cpython-311.pyc", "bytecode")

    sandbox.install(make_release(sandbox.root / "v2", {"fbk-scripts/tool.py": "tool\n"}), target)

    assert not (target / "fbk-scripts/old").exists()
    assert (target / "fbk-scripts/tool.py").is_file()


def test_upgrade_skips_previous_entries_outside_the_target(sandbox):
    target = sandbox.target
    source = make_release(sandbox.root / "release", FILES)
    sandbox.install(source, target)
    beside = sandbox.root / "project/victim.txt"
    elsewhere = sandbox.root / "elsewhere/victim.txt"
    write(beside, "outside the target\n")
    write(elsewhere, "outside the target\n")
    manifest = read_json(target / MANIFEST)
    manifest["files"] += ["../victim.txt", str(elsewhere)]
    write_json(target / MANIFEST, manifest)

    sandbox.install(source, target)

    assert beside.read_text() == "outside the target\n"
    assert elsewhere.read_text() == "outside the target\n"


def test_upgrade_over_an_unreadable_manifest_keeps_old_files_and_succeeds(sandbox):
    # The releases carry no settings.json; see the possible-bug note in the report
    # for the same upgrade with one.
    target = sandbox.target
    sandbox.install(make_release(sandbox.root / "v1", FILES), target)
    write(target / MANIFEST, "{not json")
    v2 = {"skills/fbk-example/SKILL.md": "skill v2\n"}

    sandbox.install(make_release(sandbox.root / "v2", v2), target)

    assert (target / "fbk-docs/guide.md").read_text() == "guide v1\n"
    assert (target / "skills/fbk-example/SKILL.md").read_text() == "skill v2\n"
    assert set(read_json(target / MANIFEST)["files"]) == set(v2)


# --- Upgrade settings ownership ---------------------------------------------------------

def test_upgrade_replaces_the_previous_release_settings_and_keeps_the_operators(sandbox):
    target = sandbox.target
    owned_stop = {"hooks": [{"type": "command", "command": "fbk-old-stop"}]}
    write_json(target / "settings.json", OPERATOR_SETTINGS)
    sandbox.install(make_release(sandbox.root / "v1", FILES, settings={
        "hooks": {"PreToolUse": [{"matcher": "Write", "hooks": [OWNED_HOOK]}], "Stop": [owned_stop]},
        "env": {"FBK_OLD": "1"},
    }), target)
    # The operator adds a hook of their own to the group the release installed.
    operator_hook = {"type": "command", "command": "operator-write-check"}
    settings = read_json(target / "settings.json")
    for group in settings["hooks"]["PreToolUse"]:
        if group.get("matcher") == "Write":
            group["hooks"].append(operator_hook)
    write_json(target / "settings.json", settings)

    sandbox.install(make_release(sandbox.root / "v2", FILES, settings={
        "hooks": {"SessionStart": [STOP_GROUP]}, "env": {"FBK_NEW": "1"}}), target)

    expected = {**OPERATOR_SETTINGS,
                "hooks": {"PreToolUse": [OPERATOR_GROUP, {"matcher": "Write", "hooks": [operator_hook]}],
                          "SessionStart": [STOP_GROUP]},
                "env": {"OPERATOR_SETTING": "mine", "FBK_NEW": "1"}}
    assert canonical(read_json(target / "settings.json")) == canonical(expected)
    assert owned_entries(target) == canonical({"hooks": {"SessionStart": [STOP_GROUP]},
                                               "env": {"FBK_NEW": "1"}})


def test_upgrade_keeps_release_settings_the_operator_changed(sandbox):
    target = sandbox.target
    sandbox.install(make_release(sandbox.root / "v1", FILES, settings={
        "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "fbk-old-stop"}]}]},
        "env": {"FBK_OLD": "1"},
    }), target)
    edited_group = {"hooks": [{"type": "command", "command": "operator version"}]}
    write_json(target / "settings.json", {"hooks": {"Stop": [edited_group]}, "env": {"FBK_OLD": "custom"}})

    sandbox.install(make_release(sandbox.root / "v2", FILES, settings={"env": {"FBK_NEW": "1"}}), target)

    assert canonical(read_json(target / "settings.json")) == canonical(
        {"hooks": {"Stop": [edited_group]}, "env": {"FBK_OLD": "custom", "FBK_NEW": "1"}})


def test_reinstalling_a_release_keeps_one_copy_of_its_settings_and_still_owns_them(sandbox):
    target = sandbox.target
    write_json(target / "settings.json", OPERATOR_SETTINGS)
    source = make_release(sandbox.root / "release", FILES, settings=SETTINGS)
    sandbox.install(source, target)

    sandbox.install(source, target)

    installed = {**OPERATOR_SETTINGS,
                 "hooks": {"PreToolUse": [OPERATOR_GROUP, {"matcher": "Write", "hooks": [OWNED_HOOK_PROJECT]}]},
                 "env": {"OPERATOR_SETTING": "mine", "FBK_SETTING": "1"}}
    assert canonical(read_json(target / "settings.json")) == canonical(installed)
    result = sandbox.uninstall(target)
    assert result.returncode == 0, describe(result)
    assert canonical(read_json(target / "settings.json")) == canonical(OPERATOR_SETTINGS)


# --- Uninstall ---------------------------------------------------------------------------

def test_uninstall_without_a_manifest_fails(sandbox):
    target = sandbox.target
    write(target / "skills/operator/SKILL.md", "operator file\n")
    before = snapshot(target)

    result = sandbox.uninstall(target)

    assert result.returncode != 0, describe(result)
    assert result.stderr.strip()
    assert snapshot(target) == before


def unsafe_files(kind, target, outside):
    victim = outside / "victim.txt"
    if kind == "files is not a list":
        return {rel: True for rel in FILES}
    if kind == "absolute entry":
        return [*FILES, str(victim)]
    if kind == "entry with .. that stays inside":
        return [*FILES, "skills/../fbk-docs/guide.md"]
    if kind == "entry with .. that leaves":
        return [*FILES, "../../outside/victim.txt"]
    (target / "linked").symlink_to(outside, target_is_directory=True)
    return [*FILES, "linked/victim.txt"]


@pytest.mark.parametrize("kind", [
    "files is not a list",
    "absolute entry",
    "entry with .. that stays inside",
    "entry with .. that leaves",
    "entry through a link that leaves",
])
def test_uninstall_refuses_an_unsafe_manifest_and_removes_nothing(sandbox, kind):
    target = sandbox.target
    outside = sandbox.root / "outside"
    write(outside / "victim.txt", "operator document\n")
    sandbox.install(make_release(sandbox.root / "release", FILES, settings=SETTINGS), target)
    manifest = read_json(target / MANIFEST)
    manifest["files"] = unsafe_files(kind, target, outside)
    write_json(target / MANIFEST, manifest)
    before = snapshot(sandbox.root, skip={sandbox.tmp})

    result = sandbox.uninstall(target)

    assert result.returncode != 0, describe(result)
    assert snapshot(sandbox.root, skip={sandbox.tmp}) == before


def test_uninstall_removes_what_the_install_added_and_keeps_the_operators(sandbox):
    target = sandbox.target
    write_json(target / "settings.json", OPERATOR_SETTINGS)
    files = {**FILES, "fbk-scripts/pkg/helper.py": "helper\n"}
    sandbox.install(make_release(sandbox.root / "release", files, settings=SETTINGS), target)
    # Operator files beside and apart from the installed ones, and bytecode left by use.
    write(target / "skills/fbk-example/operator-notes.md", "operator file\n")
    write(target / "skills/operator-skill/SKILL.md", "operator skill\n")
    write(target / "fbk-scripts/__pycache__/tool.cpython-311.pyc", "bytecode")
    write(target / "fbk-scripts/pkg/__pycache__/helper.cpython-311.pyc", "bytecode")
    assert (target / "fbk-scripts/.venv").is_dir()

    result = sandbox.uninstall(target)

    assert result.returncode == 0, describe(result)
    for rel in files:
        assert not (target / rel).exists(), rel
    assert not (target / "fbk-scripts").exists()
    assert not (target / "fbk-docs").exists()
    assert not (target / MANIFEST).exists()
    assert (target / "skills/fbk-example/operator-notes.md").read_text() == "operator file\n"
    assert (target / "skills/operator-skill/SKILL.md").read_text() == "operator skill\n"
    assert read_json(target / "settings.json.pre-firebreak") == OPERATOR_SETTINGS
    assert canonical(read_json(target / "settings.json")) == canonical(OPERATOR_SETTINGS)


def test_uninstall_succeeds_when_listed_files_are_already_gone(sandbox):
    target = sandbox.target
    sandbox.install(make_release(sandbox.root / "release", FILES, settings=SETTINGS), target)
    for rel in FILES:
        (target / rel).unlink()

    result = sandbox.uninstall(target)

    assert result.returncode == 0, describe(result)
    assert not (target / MANIFEST).exists()


def test_uninstall_keeps_a_release_env_key_the_operator_changed(sandbox):
    target = sandbox.target
    sandbox.install(make_release(sandbox.root / "release", FILES, settings=SETTINGS), target)
    settings = read_json(target / "settings.json")
    settings["env"]["FBK_SETTING"] = "custom"
    write_json(target / "settings.json", settings)

    result = sandbox.uninstall(target)

    assert result.returncode == 0, describe(result)
    assert read_json(target / "settings.json")["env"] == {"FBK_SETTING": "custom"}


# --- Python environment -------------------------------------------------------------------

def test_install_creates_a_python_environment_with_pyyaml(sandbox):
    target = sandbox.target

    sandbox.install(make_release(sandbox.root / "release", FILES), target)

    check = subprocess.run(
        [str(target / "fbk-scripts/.venv/bin/python"), "-c",
         "import sys, yaml; assert sys.version_info >= (3, 11), sys.version"],
        capture_output=True, text=True, env=sandbox.env,
    )
    assert check.returncode == 0, check.stderr


def test_upgrade_keeps_the_existing_python_environment(sandbox):
    target = sandbox.target
    source = make_release(sandbox.root / "release", FILES)
    sandbox.install(source, target)
    write(target / "fbk-scripts/.venv/operator-marker", "kept\n")

    sandbox.install(source, target)

    assert (target / "fbk-scripts/.venv/operator-marker").read_text() == "kept\n"


def path_without_uv(folder):
    """PATH with every folder that holds uv replaced by links to its other programs."""
    folders = []
    for index, entry in enumerate(os.environ["PATH"].split(os.pathsep)):
        if not (Path(entry) / "uv").exists():
            folders.append(entry)
            continue
        shadow = folder / f"path-{index}"
        shadow.mkdir(parents=True)
        for program in Path(entry).iterdir():
            if program.name != "uv":
                (shadow / program.name).symlink_to(program)
        folders.append(str(shadow))
    return os.pathsep.join(folders)


@pytest.mark.parametrize("files", [FILES, {"skills/fbk-example/SKILL.md": "skill\n"}],
                         ids=["with fbk-scripts", "without fbk-scripts"])
def test_install_without_uv_fails(sandbox, files):
    env = {**sandbox.env, "PATH": path_without_uv(sandbox.root / "bin")}
    assert shutil.which("uv", path=env["PATH"]) is None
    source = make_release(sandbox.root / "release", files)

    result = sandbox.run("--source", source, "--target", sandbox.target, env=env)

    assert result.returncode != 0, describe(result)
    assert result.stderr.strip()


# --- Dry run --------------------------------------------------------------------------------

@pytest.mark.parametrize("existing", [True, False], ids=["over an installation", "into a new folder"])
def test_dry_run_reports_and_changes_nothing(sandbox, existing):
    target = sandbox.target
    if existing:
        write_json(target / "settings.json", OPERATOR_SETTINGS)
        sandbox.install(make_release(sandbox.root / "v1", {**FILES, "fbk-docs/retired.md": "old\n"},
                                     settings=SETTINGS), target)
    next_release = make_release(sandbox.root / "v2", {**FILES, "skills/fbk-new/SKILL.md": "new\n"},
                                settings={"hooks": {"Stop": [STOP_GROUP]}, "env": {"FBK_NEW": "1"}})
    before = snapshot(sandbox.root, skip={sandbox.tmp})

    result = sandbox.run("--source", next_release, "--target", target, "--dry-run")

    assert result.returncode == 0, describe(result)
    assert (result.stdout + result.stderr).strip()
    assert snapshot(sandbox.root, skip={sandbox.tmp}) == before


# --- Arguments --------------------------------------------------------------------------------

STAND_IN_CURL = """#!/bin/sh
# Records the arguments it was given and fails like an unreachable server.
printf '%s\\n' "$@" > "$CURL_ARGS"
exit 22
"""


@pytest.mark.parametrize("repo, branch, expected_url", [
    (None, None, "https://github.com/firebreak-ai/firebreak/archive/main.tar.gz"),
    ("someone/fork", "v0.7.0", "https://github.com/someone/fork/archive/v0.7.0.tar.gz"),
], ids=["defaults", "from the environment"])
def test_without_a_source_the_install_downloads_the_release_archive(sandbox, repo, branch, expected_url):
    bin_folder = sandbox.root / "bin"
    write(bin_folder / "curl", STAND_IN_CURL)
    (bin_folder / "curl").chmod(0o755)
    args_file = sandbox.root / "curl-args"
    env = {**sandbox.env, "PATH": f"{bin_folder}{os.pathsep}{sandbox.env['PATH']}", "CURL_ARGS": str(args_file)}
    if repo:
        env.update(FIREBREAK_GITHUB_REPO=repo, FIREBREAK_GITHUB_BRANCH=branch)

    result = sandbox.run("--target", sandbox.target, env=env)

    assert args_file.is_file(), describe(result)
    assert expected_url in args_file.read_text().split()


def test_an_unknown_argument_fails(sandbox):
    result = sandbox.run("--source", make_release(sandbox.root / "release", FILES),
                         "--target", sandbox.target, "--frobnicate")

    assert result.returncode != 0, describe(result)
    assert result.stderr.strip()
    assert not sandbox.target.exists()


def test_help_prints_usage(sandbox):
    result = sandbox.run("--help")

    assert result.returncode == 0, describe(result)
    assert (result.stdout + result.stderr).strip()


@pytest.mark.parametrize("answer", ["global", "project"])
def test_without_a_target_the_operator_chooses_global_or_project(sandbox, answer):
    project = sandbox.project
    source = make_release(sandbox.root / "release", FILES)
    stdin = "1\n" if answer == "global" else f"2\n{project}\n"

    result = sandbox.run("--source", source, stdin=stdin)

    assert result.returncode == 0, describe(result)
    in_home = list(sandbox.home.rglob("SKILL.md"))
    in_project = list(project.rglob("SKILL.md"))
    if answer == "global":
        assert [p.relative_to(sandbox.home) for p in in_home] == [Path(".claude/skills/fbk-example/SKILL.md")]
        assert in_project == []
    else:
        assert len(in_project) == 1 and in_home == []


# --- Confinement ------------------------------------------------------------------------------

def test_install_upgrade_and_uninstall_touch_nothing_outside_the_target(sandbox):
    project = sandbox.project
    target = project / ".claude"
    write(sandbox.home / ".bashrc", "operator shell\n")
    write(project / "README.md", "operator project\n")
    (project / "empty-folder").mkdir()
    (sandbox.root / "neighbour").mkdir()
    v1 = make_release(sandbox.root / "v1", {**FILES, "fbk-docs/retired/old.md": "old\n"}, settings=SETTINGS)
    v2 = make_release(sandbox.root / "v2", FILES, settings={"hooks": {"Stop": [STOP_GROUP]}})
    write_json(target / "settings.json", OPERATOR_SETTINGS)
    before = snapshot(sandbox.root, skip={target, sandbox.tmp})

    for args in (["--source", v1, "--target", target],
                 ["--source", v2, "--target", target],
                 ["--uninstall", "--target", target]):
        result = sandbox.run(*args, cwd=project)
        assert result.returncode == 0, describe(result)

    assert snapshot(sandbox.root, skip={target, sandbox.tmp}) == before


def test_uninstall_leaves_the_folders_above_the_target(sandbox):
    above = sandbox.root / "outer/inner"
    above.mkdir(parents=True)
    target = above / ".claude"
    sandbox.install(make_release(sandbox.root / "release", FILES), target)

    result = sandbox.uninstall(target)

    assert result.returncode == 0, describe(result)
    assert above.is_dir()


@pytest.mark.parametrize("linked", ["settings.json", "fbk-scripts"])
def test_uninstall_leaves_files_reached_through_links_alone(sandbox, linked):
    target = sandbox.target
    outside = sandbox.root / "outside"
    sandbox.install(make_release(sandbox.root / "release", {"skills/fbk-example/SKILL.md": "skill\n"},
                                 settings=SETTINGS), target)
    if linked == "settings.json":
        write(outside / "settings.json", (target / "settings.json").read_text())
        (target / "settings.json").unlink()
        (target / "settings.json").symlink_to(outside / "settings.json")
    else:
        write(outside / ".venv/operator-data", "operator environment\n")
        write(outside / "pkg/__pycache__/operator.pyc", "operator bytecode")
        (target / "fbk-scripts").symlink_to(outside, target_is_directory=True)
    before = snapshot(outside)

    sandbox.uninstall(target)

    assert snapshot(outside) == before
