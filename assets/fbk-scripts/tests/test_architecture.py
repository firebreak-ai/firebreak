"""Acceptance tests through the installed command line."""

import json
from pathlib import Path
import subprocess
import sys


CLI = Path(__file__).resolve().parents[1] / "architecture.py"


def write(root, **files):
    for name, content in files.items():
        (root / name).write_text(content)


def run(root, *args):
    result = subprocess.run(
        [sys.executable, CLI, *args], cwd=root, capture_output=True, check=False
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def scan(root):
    return json.loads(run(root, "scan"))


def paired(root, source="a", target="b"):
    write(
        root,
        **{
            source + ".py": f"import {target}",
            target + ".py": "",
            source + ".gd": f'const B = preload("res://{target}.gd")',
            target + ".gd": "",
        },
    )


def cycle(root):
    write(root, **{"a.py": "import b", "b.py": "# reverse\nimport a"})


def policy(root):
    write(
        root,
        **{
            "architecture.json": json.dumps(
                {"forbid": [{"from": "ui.*", "to": "persistence.*"}]}
            )
        },
    )


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def commit(root):
    git(root, "init", "-q")
    git(root, "add", ".")
    git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit",
        "-qm",
        "fixture",
        "--allow-empty",
    )
    return git(root, "rev-parse", "HEAD").decode().strip()


def compare(root, before, after):
    return json.loads(run(root, "compare", before, after))


# fbk:acceptance
# test: test_inventory
# requirement: Scan a project
# example: Python A imports B and C is isolated, scan lists all three.
def test_inventory(tmp_path):
    write(tmp_path, **{"a.py": "import b", "b.py": "", "c.py": ""})
    assert sorted(scan(tmp_path)["files"]) == ["a.py", "b.py", "c.py"]


# fbk:acceptance
# test: test_languages
# requirement: Support equivalent languages
# example: Python import B and GDScript preload of B give the same A to B edge.
def test_languages(tmp_path):
    paired(tmp_path)
    edges = scan(tmp_path)["edges"]
    assert sorted((e["from"], e["to"], e["line"]) for e in edges) == [
        ("a.gd", "b.gd", 1),
        ("a.py", "b.py", 1),
    ]


# fbk:acceptance
# test: test_exposure
# requirement: Explain change exposure
# example: In A to B to C, C has direct consumer B and indirect consumer A.
def test_exposure(tmp_path):
    write(tmp_path, **{"a.py": "import b", "b.py": "import c", "c.py": ""})
    report = scan(tmp_path)
    assert report["impact"]["c.py"]["direct"] == ["b.py"]
    assert report["impact"]["c.py"]["indirect"] == ["a.py"]


# fbk:acceptance
# test: test_cycle
# requirement: Detect dependency cycles
# example: Adding B to A closes A to B with both files and lines.
def test_cycle(tmp_path):
    cycle(tmp_path)
    (finding,) = scan(tmp_path)["findings"]
    assert finding["rule"] == "cycle"
    assert [(e["from"], e["to"], e["line"]) for e in finding["path"]] == [
        ("a.py", "b.py", 1),
        ("b.py", "a.py", 2),
    ]


# fbk:acceptance
# test: test_boundary
# requirement: Enforce configured boundaries
# example: UI importing persistence in either language gives a forbidden edge.
def test_boundary(tmp_path):
    paired(tmp_path, "ui", "persistence")
    assert not scan(tmp_path)["findings"]
    policy(tmp_path)
    findings = scan(tmp_path)["findings"]
    assert sorted(
        (f["rule"], f["path"][0]["from"], f["path"][0]["to"]) for f in findings
    ) == [("forbidden", "ui." + ext, "persistence." + ext) for ext in ("gd", "py")]


# fbk:acceptance
# test: test_revisions
# requirement: Compare revisions
# example: Adding, keeping and removing A to B to A gives introduced, unchanged and resolved.
def test_revisions(tmp_path):
    write(tmp_path, **{"a.py": "import b", "b.py": ""})
    base = commit(tmp_path)
    cycle(tmp_path)
    new = commit(tmp_path)
    same = commit(tmp_path)
    write(tmp_path, **{"b.py": ""})
    end = commit(tmp_path)
    for left, right, status in [
        (base, new, "introduced"),
        (new, same, "unchanged"),
        (same, end, "resolved"),
    ]:
        (item,) = compare(tmp_path, left, right)["changes"]
        assert item["status"] == status and item["rule"] == "cycle"


# fbk:acceptance
# test: test_edits
# requirement: Ignore harmless edits
# example: A local rename and comment shifting A's import leave the cycle unchanged.
def test_edits(tmp_path):
    cycle(tmp_path)
    write(tmp_path, **{"a.py": "import b\ndef f():\n    old = 2"})
    before = commit(tmp_path)
    write(tmp_path, **{"a.py": "# comment\nimport b\ndef f():\n    new = 2"})
    (item,) = compare(tmp_path, before, commit(tmp_path))["changes"]
    assert item["status"] == "unchanged"
    assert item["path"][0]["line"] == 2


# fbk:acceptance
# test: test_uncertainty
# requirement: Report uncertainty
# example: Dynamic loads, unsupported references and syntax failures are explicit and lost coverage makes a cycle unassessable.
def test_uncertainty(tmp_path):
    cycle(tmp_path)
    before = commit(tmp_path)
    write(
        tmp_path,
        **{
            "a.py": "import (",
            "x.gd": 'var x = load(path)\nvar y = preload("res://art.png")',
            "broken.gd": "var x = preload(",
        },
    )
    result = compare(tmp_path, before, commit(tmp_path))
    assert {(d["file"], d["reason"]) for d in result["after"]["issues"]} == {
        ("a.py", "parse"),
        ("x.gd", "dynamic"),
        ("x.gd", "unresolved"),
        ("broken.gd", "parse"),
    }
    assert result["changes"][0]["status"] == "no longer assessable"


# fbk:acceptance
# test: test_stable
# requirement: Produce deterministic results
# example: Identical sources in two roots created in reverse order give byte-identical JSON.
def test_stable(tmp_path):
    left, right = tmp_path / "left", tmp_path / "right"
    left.mkdir()
    right.mkdir()
    files = {"a.py": "import b", "b.py": "import a", "c.gd": "var x = load(path)"}
    write(left, **files)
    write(right, **dict(reversed(files.items())))
    first = run(left, "scan")
    assert first == run(right, "scan")
    assert str(tmp_path).encode() not in first


# fbk:acceptance
# test: test_markdown
# requirement: Explain results to people
# example: Markdown gives the JSON cycle and its two evidence locations.
def test_markdown(tmp_path):
    cycle(tmp_path)
    (finding,) = scan(tmp_path)["findings"]
    md = run(tmp_path, "scan", "--format", "markdown").decode()
    assert finding["rule"] in md
    for edge in finding["path"]:
        assert f"{edge['from']}:{edge['line']}" in md


# fbk:acceptance
# test: test_preserve
# requirement: Preserve the working tree
# example: Comparing two commits leaves staged, unstaged and untracked edits untouched.
def test_preserve(tmp_path):
    cycle(tmp_path)
    before = commit(tmp_path)
    write(tmp_path, **{"a.py": ""})
    after = commit(tmp_path)
    write(tmp_path, **{"a.py": "staged"})
    git(tmp_path, "add", "a.py")
    write(tmp_path, **{"a.py": "unstaged", "extra.py": "untracked"})

    def snapshot():
        return (
            git(tmp_path, "rev-parse", "HEAD"),
            git(tmp_path, "ls-files", "--stage"),
            {p.name: p.read_bytes() for p in tmp_path.glob("*.py")},
        )

    original = snapshot()
    assert compare(tmp_path, before, after)["changes"][0]["status"] == "resolved"
    assert snapshot() == original


# fbk:acceptance
# test: test_basis
# requirement: Identify analysis changes
# example: Changing the boundary rule or losing analysis capability reports the changed comparison basis.
def test_basis(tmp_path):
    paired(tmp_path, "ui", "persistence")
    base = commit(tmp_path)
    policy(tmp_path)
    changed = commit(tmp_path)
    assert "rules" in compare(tmp_path, base, changed)["basis_changes"]
    write(tmp_path, **{"ui.py": "import ("})
    report = compare(tmp_path, changed, commit(tmp_path))
    assert "coverage" in report["basis_changes"]
    assert {item["status"] for item in report["changes"]} == {
        "unchanged",
        "no longer assessable",
    }
