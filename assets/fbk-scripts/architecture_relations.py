"""Project declarations and static relationship evidence."""

import ast
import io
import tokenize
from collections import defaultdict
from dataclasses import dataclass, field

STATIC = ["inherits", "type", "read", "write", "call"]
CAPABILITIES = {
    "python": {
        "supported": ["import", *STATIC],
        "unavailable": [
            "runtime dispatch",
            "dynamic imports",
            "flow-sensitive type inference",
        ],
    },
    "gdscript": {
        "supported": ["load", "preload", *STATIC],
        "unavailable": [
            "runtime dispatch",
            "computed resource paths",
            "scene tree resolution",
            "full syntax validation",
        ],
    },
}


@dataclass
class Unit:
    path: str
    classes: set = field(default_factory=set)
    aliases: dict = field(default_factory=dict)
    bases: list = field(default_factory=list)
    declarations: list = field(default_factory=list)
    accesses: list = field(default_factory=list)


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = dotted(node.value)
        return f"{prefix}.{node.attr}" if prefix else None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def python_from_module(path, node):
    parent = path.split("/")[: -node.level] if node.level else []
    return "/".join(parent + (node.module or "").split(".")).strip("/")


def bind_from_import(unit, node, resolve):
    module = python_from_module(unit.path, node)
    for alias in node.names:
        name = alias.asname or alias.name
        child = resolve(unit.path, f"{module}/{alias.name}".strip("/"))
        unit.aliases[name] = (
            (child, "") if child else (resolve(unit.path, module), alias.name)
        )


def untyped_fields(unit, owner, scope, node):
    for target in node.targets:
        name = dotted(target)
        if name and (scope is None or name.startswith("self.")):
            unit.declarations.append(
                (owner, None, "field", name.removeprefix("self."), None, node.lineno)
            )


def python_declarations(unit, body, owner=None, scope=None):
    for node in body:
        if isinstance(node, ast.ClassDef):
            python_declarations(unit, node.body, node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            key = node.lineno
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                unit.declarations.append(
                    (
                        owner,
                        key,
                        "parameter",
                        arg.arg,
                        dotted(arg.annotation),
                        arg.lineno,
                    )
                )
            unit.declarations.append(
                (owner, None, "return", node.name, dotted(node.returns), key)
            )
            python_declarations(unit, node.body, owner, key)
        elif isinstance(node, ast.Assign):
            untyped_fields(unit, owner, scope, node)
        elif isinstance(node, ast.AnnAssign):
            name = dotted(node.target)
            if not name:
                continue
            local = None if name.startswith("self.") else scope
            unit.declarations.append(
                (
                    owner,
                    local,
                    "local" if local else "field",
                    name.removeprefix("self."),
                    dotted(node.annotation),
                    node.lineno,
                )
            )


def gd_scoped_rows(rows):
    scope = None
    for row in rows:
        if not row[0].start[1]:
            scope = None
        if any(t.string == "func" for t in row):
            scope = row[0].start[0]
        yield scope, row


def gd_declarations(unit, rows, owner):
    for scope, row in gd_scoped_rows(rows):
        words = [t.string for t in row] + ["", "", ""]
        line = row[0].start[0]
        if "func" in words:
            for i, t in enumerate(row):
                if (
                    t.string == ":"
                    and words[i + 1].isidentifier()
                    and i
                    and words[i - 1] != ")"
                ):
                    unit.declarations.append(
                        (owner, line, "parameter", words[i - 1], words[i + 1], line)
                    )
            ret = words[words.index("->") + 1] if "->" in words else None
            unit.declarations.append(
                (owner, None, "return", words[words.index("func") + 1], ret, line)
            )
        elif "var" in words:
            i = words.index("var")
            ref = words[i + 3] if words[i + 2] == ":" else None
            unit.declarations.append(
                (owner, scope, "local" if scope else "field", words[i + 1], ref, line)
            )


class PythonAccess(ast.NodeVisitor):
    def __init__(self, unit):
        self.unit = unit
        self.scope = None
        self.owner = None

    def visit_ClassDef(self, node):
        previous = self.owner
        self.owner = node.name
        for child in node.body:
            self.visit(child)
        self.owner = previous

    def visit_FunctionDef(self, node):
        previous = self.scope
        self.scope = node.lineno
        for child in node.body:
            self.visit(child)
        self.scope = previous

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_AnnAssign(self, node):
        self.visit(node.target)
        if node.value:
            self.visit(node.value)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Attribute):
            self.visit_Attribute(node.func, "call")
            for arg in node.args + node.keywords:
                self.visit(arg)
        else:
            self.generic_visit(node)

    def visit_AugAssign(self, node):
        if isinstance(node.target, ast.Attribute):
            self.visit_Attribute(node.target, "update")
        else:
            self.visit(node.target)
        self.visit(node.value)

    def visit_Attribute(self, node, operation=None):
        chain = dotted(node)
        if chain and not isinstance(node.value, ast.Constant):
            self.unit.accesses.append(
                (
                    self.owner,
                    self.scope,
                    node.lineno,
                    node.col_offset,
                    chain,
                    operation
                    or ("write" if isinstance(node.ctx, ast.Store) else "read"),
                )
            )
        else:
            self.generic_visit(node)


def gd_operation(token):
    if token == "(":
        return "call"
    if token in {"+=", "-=", "*=", "/=", "**=", "%=", "&=", "|=", "^=", ">>=", "<<="}:
        return "update"
    return "write" if token == "=" else "read"


def gd_accesses(unit, rows, owner):
    for scope, row in gd_scoped_rows(rows):
        i = 0
        while i < len(row):
            start = i
            while (
                i + 2 < len(row)
                and row[i].type == row[i + 2].type == tokenize.NAME
                and row[i + 1].string == "."
            ):
                i += 2
            if i > start:
                chain = "".join(t.string for t in row[start : i + 1])
                following = row[i + 1].string if i + 1 < len(row) else ""
                unit.accesses.append(
                    (
                        owner,
                        scope,
                        *row[start].start,
                        chain,
                        gd_operation(following),
                    )
                )
            i += 1


def python_unit(path, data, resolve):
    unit = Unit(path)
    tree = ast.parse(data)
    python_declarations(unit, tree.body)
    PythonAccess(unit).visit(tree)
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            bind_from_import(unit, node, resolve)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                unit.aliases[alias.asname or alias.name] = (
                    resolve(path, alias.name.replace(".", "/")),
                    "",
                )
        elif isinstance(node, ast.ClassDef):
            unit.classes.add(node.name)
            for base in node.bases:
                unit.bases.append((node.name, dotted(base), base.lineno))
    return unit


def statements(data):
    row = []
    for token in tokenize.tokenize(io.BytesIO(data).readline):
        if token.type in (tokenize.NEWLINE, tokenize.ENDMARKER) or token.string == ";":
            if row:
                yield row
            row = []
        elif token.type not in (
            tokenize.NL,
            tokenize.COMMENT,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.ENCODING,
        ):
            row.append(token)


def gd_unit(path, data):
    unit = Unit(path)
    rows = list(statements(data))
    name = next(
        (r[1].string for r in rows if len(r) > 1 and r[0].string == "class_name"), ""
    )
    unit.classes.add(name)
    gd_declarations(unit, rows, name)
    gd_accesses(unit, rows, name)
    for row in rows:
        if len(row) > 1 and row[0].string == "extends":
            base = row[1]
            ref = base.string
            if base.type == tokenize.STRING:
                value = ast.literal_eval(ref)
                if not isinstance(value, str):
                    raise ValueError("expected script path")
                ref = value.removeprefix("res://")
            unit.bases.append((name, ref, base.start[0]))
    return unit


def bind_python(unit, units):
    bindings = {name: (unit.path, name) for name in unit.classes}
    for name, (path, symbol) in unit.aliases.items():
        if path not in units:
            continue
        for declared in units[path].classes:
            if not symbol or symbol == declared:
                bindings[name if symbol else name + "." + declared] = (path, declared)
    return bindings


def bindings_for(units):
    names = defaultdict(list)
    for path, u in units.items():
        if path.endswith(".gd"):
            for name in u.classes:
                names[path].append((path, name))
                if name:
                    names[name].append((path, name))
    global_names = {k: v[0] for k, v in names.items() if len(v) == 1}
    return {
        path: global_names if path.endswith(".gd") else bind_python(u, units)
        for path, u in units.items()
    }


def parse_units(sources, resolve, issues):
    skipped = {d["file"] for d in issues if d["reason"] == "parse"}
    units = {}
    for path in sorted(sources.keys() - skipped):
        data = sources[path]
        try:
            units[path] = (
                python_unit(path, data, resolve)
                if path.endswith(".py")
                else gd_unit(path, data)
            )
        except (SyntaxError, ValueError, tokenize.TokenError, RecursionError) as exc:
            issues.append(
                {"file": path, "line": getattr(exc, "lineno", None), "reason": "parse"}
            )
    return units


def declaration_edges(unit, bindings):
    for _owner, ref, line in unit.bases:
        target = bindings.get(ref)
        if target and target[0] != unit.path:
            yield {"from": unit.path, "to": target[0], "kind": "inherits", "line": line}
    for _, _, role, _, ref, line in unit.declarations:
        target = bindings.get(ref)
        if target and target[0] != unit.path:
            yield {
                "from": unit.path,
                "to": target[0],
                "kind": "type",
                "role": role,
                "line": line,
            }


def relationships(sources, resolve, issues):
    units = parse_units(sources, resolve, issues)
    bindings = bindings_for(units)
    edges = []
    for path, unit in units.items():
        edges.extend(declaration_edges(unit, bindings[path]))
    records = access_records(units, bindings)
    edges.extend(member_edges(records))
    return edges, records


class Symbols:
    """Look up declarations by file, enclosing class, function and local name."""

    def __init__(self, units, bindings):
        self.bindings = bindings
        self.members = {}
        self.parents = defaultdict(list)
        for path, u in units.items():
            for owner, scope, role, name, ref, line in u.declarations:
                self.members[path, owner, scope, name] = (
                    bindings[path].get(ref),
                    line,
                    role,
                )
            for owner, ref, _ in u.bases:
                if ref in bindings[path]:
                    self.parents[path, owner].append(bindings[path][ref])

    def root(self, path, owner, scope, name):
        if owner is not None and name == "self":
            return path, owner
        for label in (
            (path, owner, scope, name),
            (path, owner, None, name),
            (path, None, None, name),
        ):
            if label in self.members:
                return self.members[label][0]
        return self.bindings[path].get(name)

    def member(self, target, name):
        seen = set()
        while target and target not in seen:
            seen.add(target)
            info = self.members.get((*target, None, name))
            if info:
                return target, info
            parents = self.parents.get(target, [])
            target = parents[0] if len(parents) == 1 else None
        return None

    def trace(self, path, owner, scope, parts):
        current = self.root(path, owner, scope, parts[0])
        steps = []
        for name in parts[1:]:
            match = self.member(current, name)
            if not match:
                break
            (file, declaring), (current, line, role) = match
            steps.append(
                {
                    "member": name,
                    "target": file,
                    "owner": declaring,
                    "declaration_line": line,
                    "role": role,
                }
            )
        return steps


def member_edges(records):
    for record in records:
        for depth, step in enumerate(record["steps"], 1):
            if step["target"] == record["file"]:
                continue
            kind = record["kind"] if depth == record["depth"] else "read"
            yield {
                "from": record["file"],
                "to": step["target"],
                "line": record["line"],
                "kind": kind,
                "member": step["member"],
                "chain": record["chain"],
            }


def access_records(units, bindings):
    symbols = Symbols(units, bindings)
    records = []
    for path, unit in units.items():
        for owner, scope, line, col, chain, operation in unit.accesses:
            parts = chain.split(".")
            steps = symbols.trace(path, owner, scope, parts)
            record = {
                "file": path,
                "line": line,
                "column": col + 1,
                "chain": chain,
                "components": len(parts),
                "depth": len(parts) - 1,
                "steps": steps,
                "receiver": chain.rpartition(".")[0],
                "member": parts[-1],
                "resolution": "unresolved",
            }
            if len(steps) == len(parts) - 1:
                record.update(steps[-1], resolution="confirmed")
            else:
                record["unresolved"] = parts[len(steps) + 1 :]
                if steps:
                    record["resolution"] = "partial"
            for kind in ("read", "write") if operation == "update" else (operation,):
                records.append({**record, "kind": kind})
    return records
