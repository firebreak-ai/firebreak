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

## Scope

Python analysis uses the AST for static imports, including relative imports.
Resolution assumes a project-root import path and also checks siblings for
standalone scripts. Custom import hooks, runtime imports and changes to
`sys.path` are outside its scope.

GDScript analysis recognizes literal `load` and `preload` calls such as
`preload("res://ui/menu.gd")`. It uses a token scan, so it cannot validate
all GDScript syntax or resolve scene links, class names or computed paths.
The graph describes file references. It cannot establish which functions
run or who owns and changes state.
