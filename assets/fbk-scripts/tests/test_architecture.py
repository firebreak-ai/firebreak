"""Acceptance tests through the installed command line."""

import json
import subprocess
import sys
from pathlib import Path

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


def combat_types(root):
    write(
        root,
        **{
            "combat.py": "class Combat:\n    health: int\n    def update(self): pass",
            "combat.gd": "class_name Combat\nvar health: int\nfunc update(): pass",
        },
    )


CHAIN = "combat.scene.inspection.render_origin"


def use(root, expr):
    combat_types(root)
    write(
        root,
        **{
            "ui.py": f"from combat import Combat\ndef inspect(combat: Combat):\n    {expr}",
            "ui.gd": f"func inspect(combat: Combat):\n    {expr}",
        },
    )


def accesses(report, chain):
    return [item for item in report["relationships"] if item["chain"] == chain]


def operations(root, expr):
    use(root, expr)
    records = accesses(scan(root), "combat.health")
    return sorted((item["file"], item["kind"]) for item in records)


def scene(root, typed=True):
    use(root, "return " + CHAIN)
    write(
        root,
        **{
            "combat.py": "from scene import Scene\nclass Combat:\n    scene"
            + (": Scene" if typed else " = None"),
            "combat.gd": "class_name Combat\nvar scene" + (": Scene" if typed else ""),
            "scene.py": "from inspection import Inspection\nclass Scene:\n    inspection: Inspection",
            "scene.gd": "class_name Scene\nvar inspection: Inspection",
            "inspection.py": "class Inspection:\n    render_origin: int",
            "inspection.gd": "class_name Inspection\nvar render_origin: int",
        },
    )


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


# fbk:acceptance
# test: test_bases
# requirement: Resolve inheritance
# example: Missile extends Specs by Python alias or GDScript path, Specs extends named Base, and Base has an indirect consumer Missile.
def test_bases(tmp_path):
    write(
        tmp_path,
        **{
            "base.py": "class Base: pass",
            "base.gd": "class_name Base",
            "missile_specs.py": "import base as b\nclass Specs(b.Base): pass",
            "missile_specs.gd": "class_name Specs\nextends Base",
            "missile.py": "from missile_specs import Specs as S\nclass Missile(S): pass",
            "missile.gd": 'extends "res://missile_specs.gd"',
        },
    )
    r = scan(tmp_path)
    assert not accesses(r, "b.Base")
    for ext in ("py", "gd"):
        assert {
            (e["from"], e["to"], e["line"])
            for e in r["edges"]
            if e["kind"] == "inherits" and e["from"].endswith(ext)
        } == {
            ("missile." + ext, "missile_specs." + ext, 1 if ext == "gd" else 2),
            ("missile_specs." + ext, "base." + ext, 2),
        }
        assert r["impact"]["base." + ext]["indirect"] == ["missile." + ext]


# fbk:acceptance
# test: test_annotations
# requirement: Resolve type references
# example: Combat on a field, parameter and return type links to Combat in both languages.
def test_annotations(tmp_path):
    combat_types(tmp_path)
    write(
        tmp_path,
        **{
            "ui.py": "from combat import Combat as C\nclass UI:\n    current: C\n    def select(self, other: C) -> C: return other",
            "ui.gd": "class_name UI\nvar current: Combat\nfunc select(other: Combat) -> Combat: return other",
        },
    )
    report = scan(tmp_path)
    for ext in ("py", "gd"):
        assert sorted(
            e["role"]
            for e in report["edges"]
            if e["kind"] == "type"
            and e["from"] == "ui." + ext
            and e["to"] == "combat." + ext
        ) == ["field", "parameter", "return"]


# fbk:acceptance
# test: test_chain
# requirement: Preserve member chains
# example: Both adapters preserve combat.scene.inspection.render_origin and the location of its use.
def test_chain(tmp_path):
    use(tmp_path, "position = " + CHAIN)
    assert sorted((x["file"], x["line"]) for x in accesses(scan(tmp_path), CHAIN)) == [
        ("ui.gd", 2),
        ("ui.py", 3),
    ]


# fbk:acceptance
# test: test_reads
# requirement: Identify state reads
# example: Reading combat.health records a read in both languages.
def test_reads(tmp_path):
    assert operations(tmp_path, "return combat.health") == [
        ("ui.gd", "read"),
        ("ui.py", "read"),
    ]


# fbk:acceptance
# test: test_writes
# requirement: Identify state writes
# example: Assigning combat.health = 0 records a write in both languages.
def test_writes(tmp_path):
    assert operations(tmp_path, "combat.health = 0") == [
        ("ui.gd", "write"),
        ("ui.py", "write"),
    ]


# fbk:acceptance
# test: test_updates
# requirement: Recognize compound assignments
# example: combat.health += 1 reads and writes the member in both languages.
def test_updates(tmp_path):
    assert operations(tmp_path, "combat.health += 1") == [
        (file, kind) for file in ("ui.gd", "ui.py") for kind in ("read", "write")
    ]


# fbk:acceptance
# test: test_calls
# requirement: Identify method calls
# example: combat.update() records receiver combat and method update in both languages.
def test_calls(tmp_path):
    use(tmp_path, "combat.update()")
    records = accesses(scan(tmp_path), "combat.update")
    assert sorted(
        (r["file"], r["kind"], r["receiver"], r["member"]) for r in records
    ) == [(f, "call", "combat", "update") for f in ("ui.gd", "ui.py")]


# fbk:acceptance
# test: test_owners
# requirement: Resolve ownership
# example: Following typed combat.scene.inspection.render_origin identifies Inspection and its script in both languages.
def test_owners(tmp_path):
    scene(tmp_path)
    records = accesses(scan(tmp_path), CHAIN)
    assert sorted(
        (r["resolution"], r["owner"], r["target"], r["member"]) for r in records
    ) == [
        ("confirmed", "Inspection", "inspection." + ext, "render_origin")
        for ext in ("gd", "py")
    ]


# fbk:acceptance
# test: test_partial
# requirement: Preserve partial resolution
# example: When scene has no declared type the remaining inspection.render_origin is unresolved in both languages.
def test_partial(tmp_path):
    scene(tmp_path, False)
    items = accesses(scan(tmp_path), CHAIN)
    assert len(items) == 2
    for item in items:
        assert item["resolution"] == "partial"
        assert item["unresolved"] == ["inspection", "render_origin"]
        assert "target" not in item


# fbk:acceptance
# test: test_depth
# requirement: Measure structural coupling
# example: The four-component example has three traversals and records the intermediate scene and inspection relationships.
def test_depth(tmp_path):
    scene(tmp_path)
    items = accesses(scan(tmp_path), CHAIN)
    assert len(items) == 2
    for item in items:
        assert (item["components"], item["depth"]) == (4, 3)
        assert [(s["owner"], s["member"]) for s in item["steps"]] == [
            ("Combat", "scene"),
            ("Scene", "inspection"),
            ("Inspection", "render_origin"),
        ]


# fbk:acceptance
# test: test_rules
# requirement: Apply graph rules
# example: A forbidden access from UI to Inspection and reverse dependency give a boundary violation and cycle in both languages.
def test_rules(tmp_path):
    scene(tmp_path)
    write(
        tmp_path,
        **{
            "architecture.json": json.dumps(
                {"forbid": [{"from": "ui.*", "to": "inspection.*"}]}
            )
        },
    )
    for ext, back in [
        ("py", "import ui"),
        ("gd", 'const Screen = preload("res://ui.gd")'),
    ]:
        with (tmp_path / f"inspection.{ext}").open("a") as f:
            f.write("\n" + back)
    r = scan(tmp_path)
    for ext in ("gd", "py"):
        ui, target = "ui." + ext, "inspection." + ext
        assert ui in r["impact"][target]["direct"]
        assert {
            f["rule"]
            for f in r["findings"]
            if any(
                e["from"] == ui and e["to"] == target and e["kind"] == "read"
                for e in f["path"]
            )
        } == {"cycle", "forbidden"}


# fbk:acceptance
# test: test_delta
# requirement: Compare relationships
# example: Converting combat.health from read to write changes evidence in both languages with the same file edges.
def test_delta(tmp_path):
    use(tmp_path, "return combat.health")
    before = commit(tmp_path)
    use(tmp_path, "combat.health = 0")
    after = commit(tmp_path)
    r = compare(tmp_path, before, after)
    assert {(e["from"], e["to"]) for e in r["before"]["edges"]} == {
        (e["from"], e["to"]) for e in r["after"]["edges"]
    }
    assert sorted(
        (item["file"], item["kind"], item["status"])
        for item in r["relationship_changes"]
    ) == [
        (f, k, s)
        for f in ("ui.gd", "ui.py")
        for k, s in (("read", "removed"), ("write", "added"))
    ]
    assert (
        "combat.health"
        in run(tmp_path, "compare", before, after, "--format", "markdown").decode()
    )


# fbk:acceptance
# test: test_precision
# requirement: Avoid false positives
# example: Strings and comments do not yield accesses and unknown or ambiguous types never confirm ownership.
def test_precision(tmp_path):
    write(
        tmp_path,
        **{
            "invalid.gd": 'extends b"res://first.gd"',
            "first.gd": "class_name Combat\nvar health: int",
            "second.gd": "class_name Combat\nvar health: int",
            "ui.gd": 'func f(combat: Combat, other: Missing):\n    # ignore.fake\n    print("ignore.fake", combat.health, other.value)',
            "ui.py": 'def f(combat: Combat, other: Missing):\n    # ignore.fake\n    print("ignore.fake", combat.health, other.value)',
        },
    )
    r = scan(tmp_path)
    assert any(
        d["file"] == "invalid.gd" and d["reason"] == "parse" for d in r["issues"]
    )
    assert (
        sorted(item["chain"] for item in r["relationships"])
        == ["combat.health"] * 2 + ["other.value"] * 2
    )
    assert all(
        item["resolution"] == "unresolved" and "target" not in item
        for item in r["relationships"]
    )
    assert not r["edges"]


# fbk:acceptance
# test: test_repeatable
# requirement: Keep results deterministic
# example: Reversing the creation order of matched typed projects in two directories produces identical JSON.
def test_repeatable(tmp_path):
    left, right = tmp_path / "left", tmp_path / "right"
    left.mkdir()
    right.mkdir()
    scene(left)
    for path in reversed(list(left.iterdir())):
        (right / path.name).write_bytes(path.read_bytes())
    assert run(left, "scan") == run(right, "scan")


# fbk:acceptance
# test: test_capabilities
# requirement: Declare adapter capabilities
# example: Reports explain supported static relationships and limits on runtime resolution for both adapters.
def test_capabilities(tmp_path):
    scene(tmp_path)
    basis = scan(tmp_path)["basis"]
    for language in ("python", "gdscript"):
        caps = basis["capabilities"][language]
        assert {"inherits", "type", "read", "write", "call"} <= set(caps["supported"])
        assert "runtime dispatch" in caps["unavailable"]


# fbk:acceptance
# test: test_compatibility
# requirement: Preserve existing behaviour
# example: Existing Python imports and GDScript preloads still appear alongside new relationships and all twelve previous tests pass.
def test_compatibility(tmp_path):
    scene(tmp_path)
    paired(tmp_path)
    r = scan(tmp_path)
    assert {e["kind"] for e in r["edges"] if e["from"] in ("a.py", "a.gd")} == {
        "import",
        "preload",
    }
    assert len(accesses(r, CHAIN)) == 2
