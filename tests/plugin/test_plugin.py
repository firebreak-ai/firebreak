"""Checks on Firebreak as a Claude Code plugin: the plugin folder is assets/, the catalog is this repo."""

import json
import re
import shlex
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "assets"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


RELATIVE_PATH = re.compile(r"(?<![\w.])(\.\./[\w./-]*[\w-])")


def missing_relative_paths(plugin):
    """(skill, path) for each ../ path a skill names that does not exist, resolved against the skill's folder."""
    return sorted(
        (skill.parent.name, path)
        for skill in plugin.glob("skills/*/SKILL.md")
        for path in RELATIVE_PATH.findall(skill.read_text())
        if not (skill.parent / path).exists()
    )


def version_disagreement(root):
    """None when plugin.json and pyproject.toml carry the top numbered changelog version; else what differs."""
    released = re.search(r"^##\s*\[(\d+\.\d+\.\d+[^\]]*)\]", (root / "CHANGELOG.md").read_text(), re.M)
    expected = released[1] if released else None
    found = {
        "assets/.claude-plugin/plugin.json": read_json(root / "assets/.claude-plugin/plugin.json").get("version"),
        "assets/fbk-scripts/pyproject.toml": tomllib.loads((root / "assets/fbk-scripts/pyproject.toml").read_text())["project"]["version"],
    }
    wrong = [f"{name} says {version}" for name, version in found.items() if version != expected]
    return f"the changelog's top numbered heading is {expected}, but " + "; ".join(wrong) if wrong else None


# fbk:acceptance
# test: test_the_plugin_and_catalog_describe_firebreak
# requirement: The plugin and catalog describe Firebreak
# example: assets/.claude-plugin/plugin.json names the plugin firebreak.
# example: .claude-plugin/marketplace.json is named firebreak-ai, names an owner, and lists exactly one plugin, firebreak, with source ./assets.
def test_the_plugin_and_catalog_describe_firebreak():
    assert read_json(PLUGIN / ".claude-plugin/plugin.json")["name"] == "firebreak"
    catalog = read_json(ROOT / ".claude-plugin/marketplace.json")
    assert catalog["name"] == "firebreak-ai"
    assert catalog["owner"]["name"]
    assert [(p["name"], p["source"]) for p in catalog["plugins"]] == [("firebreak", "./assets")]


# fbk:acceptance
# test: test_the_three_version_numbers_agree
# requirement: The three version numbers agree
# example: When plugin.json says 0.7.3, pyproject.toml says 0.7.3 and the top numbered changelog heading is ## [0.7.3], they agree.
# example: A heading without a number, ## [Unreleased], above ## [0.7.3] is skipped, so 0.7.3 is the number compared.
# example: When plugin.json says 0.7.2 and the other two say 0.7.3, the check fails naming plugin.json, 0.7.2 and 0.7.3.
def write_versions(root, plugin, package, changelog_headings):
    (root / "assets/.claude-plugin").mkdir(parents=True)
    (root / "assets/fbk-scripts").mkdir(parents=True)
    (root / "assets/.claude-plugin/plugin.json").write_text(json.dumps({"name": "firebreak", "version": plugin}))
    (root / "assets/fbk-scripts/pyproject.toml").write_text(f'[project]\nname = "fbk-scripts"\nversion = "{package}"\n')
    (root / "CHANGELOG.md").write_text("# Changelog\n\n" + "".join(f"## {h}\n\nText.\n\n" for h in changelog_headings))


def test_the_three_version_numbers_agree(tmp_path):
    agreeing = tmp_path / "agreeing"
    write_versions(agreeing, "0.7.3", "0.7.3", ["[0.7.3]", "[0.7.2]"])
    assert version_disagreement(agreeing) is None

    unreleased_on_top = tmp_path / "unreleased"
    write_versions(unreleased_on_top, "0.7.3", "0.7.3", ["[Unreleased]", "[0.7.3]", "[0.7.2]"])
    assert version_disagreement(unreleased_on_top) is None

    behind = tmp_path / "behind"
    write_versions(behind, "0.7.2", "0.7.3", ["[0.7.3]"])
    problem = version_disagreement(behind)
    assert "plugin.json" in problem and "0.7.2" in problem and "0.7.3" in problem

    assert version_disagreement(ROOT) is None


# fbk:acceptance
# test: test_every_plugin_root_path_a_skill_names_exists
# requirement: Every relative path a skill names, resolved against the skill's folder, exists
# example: fbk-build names ../../fbk-scripts/fbk.py and ../../fbk-docs/build/plan.md; resolved against assets/skills/fbk-build/, both exist.
# example: A skill naming ../../fbk-docs/missing.md fails, naming the skill and the path.
def test_every_plugin_root_path_a_skill_names_exists(tmp_path):
    build = (PLUGIN / "skills/fbk-build/SKILL.md").read_text()
    assert "../../fbk-scripts/fbk.py" in build
    assert "../../fbk-docs/build/plan.md" in build
    assert missing_relative_paths(PLUGIN) == []

    broken = tmp_path / "plugin/skills/broken"
    broken.mkdir(parents=True)
    (broken / "SKILL.md").write_text("Read `../../fbk-docs/missing.md` first.\n")
    assert missing_relative_paths(tmp_path / "plugin") == [("broken", "../../fbk-docs/missing.md")]


# fbk:acceptance
# test: test_no_skill_or_doc_uses_the_old_lookups
# requirement: No skill's text uses Claude Code-only lookups
# example: No skill's text outside its allowed-tools line contains ${CLAUDE_PLUGIN_ROOT} or $ARGUMENTS.
# example: No file under assets/skills/ or assets/fbk-docs/ contains firebreak_dir or .claude/fbk-.
# example: fbk-build's allowed-tools line, which contains ${CLAUDE_PLUGIN_ROOT}, is allowed.
def claude_only_lines(skill_file):
    """Lines of a skill's text, other than its allowed-tools line, that use ${CLAUDE_PLUGIN_ROOT} or $ARGUMENTS."""
    return [line for line in skill_file.read_text().splitlines()
            if not line.startswith("allowed-tools:") and ("${CLAUDE_PLUGIN_ROOT}" in line or "$ARGUMENTS" in line)]


def test_no_skill_or_doc_uses_the_old_lookups():
    skill_texts = sorted((PLUGIN / "skills").rglob("*.md"))
    assert {str(f.relative_to(PLUGIN)): claude_only_lines(f) for f in skill_texts if claude_only_lines(f)} == {}
    assert any(line.startswith("allowed-tools:") and "${CLAUDE_PLUGIN_ROOT}" in line
               for line in (PLUGIN / "skills/fbk-build/SKILL.md").read_text().splitlines())

    texts = {path: path.read_text() for folder in ("skills", "fbk-docs")
             for path in (PLUGIN / folder).rglob("*.md")}
    assert [str(p) for p, text in texts.items() if "firebreak_dir" in text or ".claude/fbk-" in text] == []


# fbk:acceptance
# test: test_the_cross_model_review_opt_in_command_runs_from_the_plugin_folder
# requirement: The cross-model review opt-in command runs from a project elsewhere
# example: The --check-opt-in command taken from the fbk-cross-model-review skill, its path resolved against the skill's folder, run with plain python3 in an empty project outside the plugin, gives status skipped.
def test_the_cross_model_review_opt_in_command_runs_from_the_plugin_folder(tmp_path):
    skill_folder = PLUGIN / "skills/fbk-cross-model-review"
    skill = (skill_folder / "SKILL.md").read_text()
    command, = [block for block in re.findall(r"```bash\n(.*?)```", skill, re.S) if "--check-opt-in" in block]
    project = tmp_path / "review project"
    project.mkdir()
    command = RELATIVE_PATH.sub(lambda m: str((skill_folder / m[1]).resolve()), command)
    command = command.replace("<root>", shlex.quote(str(project)))
    assert command.strip().startswith("python3 ")
    result = subprocess.run(["bash", "-c", command], cwd=project, capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "skipped"


# fbk:acceptance
# test: test_each_skill_grants_itself_the_plugin_access_it_needs
# requirement: Each skill that uses Firebreak's files grants itself read access to the plugin folder and runs of the scripts it uses, and nothing more
# example: fbk-build allows Read(/${CLAUDE_PLUGIN_ROOT}/**) and Bash(python3 ${CLAUDE_PLUGIN_ROOT}/fbk-scripts/fbk.py *).
# example: fbk-refactor and fbk-test-cleanup allow the Read rule and Bash(python3 ${CLAUDE_PLUGIN_ROOT}/fbk-scripts/run-kit.py *).
# example: fbk-cross-model-review allows the Read rule and Bash(python3 ${CLAUDE_PLUGIN_ROOT}/fbk-scripts/cross_review.py *).
# example: fbk-context-asset-authoring allows only the Read rule.
# example: fbk-grilling, which uses no plugin file, has no allowed-tools line.
def allowed_tools(skill):
    """The skill's allowed-tools rules, as a set; empty when it has no such line."""
    front = (PLUGIN / "skills" / skill / "SKILL.md").read_text().split("---")[1]
    line = next((x for x in front.splitlines() if x.startswith("allowed-tools:")), "allowed-tools:")
    return {rule.strip() for rule in line.split(":", 1)[1].split(",") if rule.strip()}


def test_each_skill_grants_itself_the_plugin_access_it_needs():
    read = "Read(/${CLAUDE_PLUGIN_ROOT}/**)"

    def run(script):
        return f"Bash(python3 ${{CLAUDE_PLUGIN_ROOT}}/fbk-scripts/{script} *)"

    assert {skill.name: allowed_tools(skill.name) for skill in (PLUGIN / "skills").iterdir()} == {
        "fbk-build": {read, run("fbk.py")},
        "fbk-refactor": {read, run("run-kit.py")},
        "fbk-test-cleanup": {read, run("run-kit.py")},
        "fbk-cross-model-review": {read, run("cross_review.py")},
        "fbk-context-asset-authoring": {read},
        "fbk-grilling": set(),
    }
