# Inspect project dependencies

Run the standalone utility from the project root with Python 3.11 or newer.
Set `analyzer` to the path in your Firebreak installation. For example,
from a Firebreak checkout run

```sh
analyzer="$PWD/assets/fbk-scripts/architecture.py"
python3 "$analyzer" scan > architecture-report.json
python3 "$analyzer" compare HEAD~1 HEAD --format markdown
```

Both commands default to JSON and accept `--format markdown` for a summary.
Findings are advisory. An invalid configuration or Git revision gives an error.
The analyzer reads source without running the project or starting Godot.

In a Git root, `scan` reads the current contents of tracked Python and GDScript
files, including unstaged edits. Stage new files to include them. Outside Git,
it walks the directory. Run `compare` at the repository root to read two local
Git trees directly, including each revision's own rules. It leaves the index
and working files alone.

## Set boundaries

To flag imports from UI code into persistence code, add `architecture.json`
to the root and track it alongside the source.

```json
{
  "forbid": [
    {"from": "ui/*", "to": "persistence/*"}
  ]
}
```

Patterns match the whole repository-relative file path, case sensitively.
Use forward slashes. A star can match across directory separators. Each rule
applies to direct dependencies. Without this file the analyzer still checks cycles.

## Read a report

- `files` includes isolated modules. Each entry in `edges` names a source,
  target, reference kind and line. In `impact`, direct consumers reference
  the file themselves. Indirect consumers reach it through other files.
  These lists describe potential exposure to changes.
- `findings` gives a source path for each forbidden dependency and cycle
  witness. The analyzer finds a shortest return path for each cyclic edge.
  Overlapping cycles can share evidence. It does not enumerate every possible loop.
- `issues` records parse failures, dynamic loads and unresolved references.
  Check these before interpreting an empty list of findings. Third-party
  packages can appear here because the analyzer only resolves project files.
- `compare` includes both reports and a list of `changes`. The rule and
  directed file path identify a finding across line shifts. Look for
  introduced, unchanged, resolved or no longer assessable findings.
  A gap in a source file can prevent a conclusion when a finding is missing.
  Review `basis_changes` for policy or coverage differences before attributing
  changes to the code.

For reproducible JSON use identical source bytes, policy, analyzer and Python
versions. The report records versions in `basis` and omits checkout paths and
timestamps.

## Inspect a member access

Keep `architecture_relations.py` beside `architecture.py`. Both use the Python
standard library. In schema 2, `relationships` lists member expressions and
`edges` includes cross-file inheritance, declared types and member accesses
alongside imports and resource loads.

Consider this expression in a Python or GDScript function with a parameter
declared as `combat: Combat`.

```text
combat.scene.inspection.render_origin
```

The analyzer records four components and a depth of three. If `Combat.scene`
has type `Scene`, `Scene.inspection` has type `Inspection` and `Inspection`
declares `render_origin`, the report identifies `Inspection` as the declaring
type. Each entry in `steps` points to a file and declaration line. The access
itself has a separate file, line and column.

- **Confirmed** means the static declarations support every step. Runtime
  dispatch can still select a different implementation.
- **Partial** means the analyzer found some declarations. For example, if
  `scene` exists but has no declared type, `unresolved` contains
  `inspection` and `render_origin`.
- **Unresolved** means the analyzer could not establish the first member.
  The expression is still available for inspection.

Confirmed cross-file steps contribute to impact, cycles and forbidden edges.
Intermediate steps count as reads. An assignment records a terminal write,
a compound assignment records both a read and a write, and a method call
records its receiver and method. Several references can connect the same
pair of files. Count distinct source and target pairs to measure graph size.

In comparisons, `relationship_changes` lists added and removed member accesses.
An edit from reading `combat.health` to assigning it produces a removed read
and an added write even when the same files remain connected. Matching uses
file, expression, operation and declaration path, ignoring line shifts.
A renamed receiver can change the expression. A parse failure can make a
change unassessable. Review unresolved expressions separately from confirmed
ownership changes.

## Scope

Python analysis uses the AST for imports, class bases, annotations and
member expressions. It recognizes import aliases and checks project-root
and standalone sibling modules. Dynamic imports, custom import hooks,
runtime changes to `sys.path` and inferred runtime types are outside its scope.

GDScript uses a token scan for literal `load` and `preload`, resource-path
inheritance such as `extends "res://missile_specs.gd"`, unique `class_name`
references, explicit types and dotted expressions. It does not validate all
GDScript syntax, follow scene links or evaluate computed paths.

Both adapters work best with explicit, simple type names. Complex expressions,
dynamic bindings, containers, shadowing and multiple inheritance can limit
accuracy. Check `basis.capabilities` and each relationship's resolution before
drawing conclusions. The issue count alone does not include every unresolved
member access. Static declarations cannot establish which code actually ran.
