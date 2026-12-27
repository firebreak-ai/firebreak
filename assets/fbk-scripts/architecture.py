"""Inspect local project dependencies without running project code."""

import argparse
import ast
import io
import json
import os
import subprocess
import sys
import tokenize
from fnmatch import fnmatchcase
from pathlib import Path

from architecture_relations import CAPABILITIES, python_from_module, relationships


def python_refs(path, data, sources):
    for node in ast.walk(ast.parse(data)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, "import", alias.name.replace(".", "/")
        elif isinstance(node, ast.ImportFrom):
            module = python_from_module(path, node)
            for alias in node.names:
                child = f"{module}/{alias.name}".strip("/")
                yield node.lineno, "from", child if resolve(child, sources) else module


def resolve(name, sources):
    return next(
        (p for p in (name + ".py", name + "/__init__.py") if p in sources), None
    )


def gd_refs(data):
    tokens = [
        t
        for t in tokenize.tokenize(io.BytesIO(data).readline)
        if t.type not in (tokenize.COMMENT, tokenize.NL)
    ]
    for i, t in enumerate(tokens):
        if t.string not in ("load", "preload") or tokens[i + 1].string != "(":
            continue
        arg = tokens[i + 2]
        name = None
        if arg.type == tokenize.STRING and tokens[i + 3].string == ")":
            value = ast.literal_eval(arg.string)
            if isinstance(value, str):
                name = value.removeprefix("res://")
        yield t.start[0], t.string, name


def consumers(path, reverse):
    direct = reverse[path] - {path}
    seen = direct | {path}
    pending = list(direct)
    while pending:
        more = reverse[pending.pop()] - seen
        pending.extend(more)
        seen.update(more)
    return {"direct": sorted(direct), "indirect": sorted(seen - direct - {path})}


def impact(files, edges):
    reverse = {path: set() for path in files}
    for edge in edges:
        reverse[edge["to"]].add(edge["from"])
    return {path: consumers(path, reverse) for path in files}


def return_path(graph, start, goal):
    parents = {start: None}
    queue = [start]
    for node in queue:
        if node == goal:
            path = []
            while node != start:
                path.append(node)
                node = parents[node]
            return list(reversed(path))
        for target in sorted(graph[node]):
            if target not in parents:
                parents[target] = node
                queue.append(target)
    return None


def cycles(files, edges):
    graph = {path: {} for path in files}
    for edge in edges:
        graph[edge["from"]].setdefault(edge["to"], edge)
    witnesses = {}
    for node in sorted(graph):
        for neighbor in sorted(graph[node]):
            back = return_path(graph, neighbor, node)
            if back is None:
                continue
            ring = [neighbor, *back]
            index = ring.index(min(ring))
            ring = ring[index:] + ring[:index]
            witnesses[tuple(ring)] = [
                graph[src][dst]
                for src, dst in zip(ring, ring[1:] + ring[:1], strict=True)
            ]
    return [{"rule": "cycle", "path": witnesses[key]} for key in sorted(witnesses)]


CONFIG = "architecture.json"


def boundaries(raw):
    config = json.loads(raw)
    if (
        not isinstance(config, dict)
        or set(config) - {"forbid"}
        or not isinstance(config.get("forbid", []), list)
    ):
        raise ValueError("architecture.json expects a forbid list")
    rules = set()
    for rule in config.get("forbid", []):
        if (
            not isinstance(rule, dict)
            or set(rule) != {"from", "to"}
            or not all(isinstance(v, str) and v for v in rule.values())
        ):
            raise ValueError("each forbidden dependency needs from and to patterns")
        rules.add((rule["from"], rule["to"]))
    return sorted(rules)


def forbidden(edges, rules):
    matches = {}
    for edge in edges:
        src, dst = edge["from"], edge["to"]
        if any(fnmatchcase(src, a) and fnmatchcase(dst, b) for a, b in rules):
            matches.setdefault((src, dst), {"rule": "forbidden", "path": [edge]})
    return [matches[key] for key in sorted(matches)]


def project_import(path, name, sources):
    target = resolve(name, sources)
    parent = Path(path).parent
    if target or (parent / "__init__.py").as_posix() in sources:
        return target
    return resolve((parent / name).as_posix(), sources)


def references(path, data, sources):
    python = path.endswith(".py")
    refs = python_refs(path, data, sources) if python else gd_refs(data)
    edges, issues = [], []
    try:
        for line, kind, name in refs:
            target = project_import(path, name, sources) if python else name
            if python and not target and name.split("/")[0] in sys.stdlib_module_names:
                continue
            if target in sources:
                edges.append({"from": path, "to": target, "line": line, "kind": kind})
            else:
                issues.append(
                    {
                        "file": path,
                        "line": line,
                        "reason": "dynamic" if name is None else "unresolved",
                        "reference": name,
                    }
                )
    except (SyntaxError, ValueError, tokenize.TokenError, RecursionError) as exc:
        return [], [
            {"file": path, "line": getattr(exc, "lineno", None), "reason": "parse"}
        ]
    return edges, issues


def basis(rules, issues):
    return {
        "schema": 2,
        "tool": 2,
        "runtime": list(sys.version_info[:3]),
        "adapters": {"python": "ast-2", "gdscript": "static-2"},
        "capabilities": CAPABILITIES,
        "rules": {"version": 1, "forbid": rules},
        "coverage": sorted(
            {(d["file"], d["reason"], d.get("reference") or "") for d in issues}
        ),
    }


def analyze(sources):
    rules = boundaries(sources.pop(CONFIG, b"{}"))
    edges, issues = [], []
    for path, data in sorted(sources.items()):
        found, gaps = references(path, data, sources)
        edges.extend(found)
        issues.extend(gaps)
    extra, records = relationships(
        sources, lambda path, name: project_import(path, name, sources), issues
    )
    edges.extend(extra)
    return {
        "relationships": records,
        "files": sorted(sources),
        "basis": basis(rules, issues),
        "issues": issues,
        "edges": edges,
        "impact": impact(sources, edges),
        "findings": cycles(sources, edges) + forbidden(edges, rules),
    }


def git(*args, data=None):
    return subprocess.run(
        ["git", *args],
        input=data,
        stdout=subprocess.PIPE,
        check=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
    ).stdout


def selected(name):
    return name == CONFIG or name.endswith((".py", ".gd"))


def revision_blobs(ref):
    tree = (
        git("rev-parse", "--verify", "--end-of-options", ref + "^{tree}")
        .strip()
        .decode()
    )
    blobs = {}
    for row in git("ls-tree", "-rz", tree).split(b"\0"):
        if row.startswith(b"100"):
            meta, raw_name = row.split(b"\t", 1)
            name = os.fsdecode(raw_name)
            if selected(name):
                blobs[name] = meta.split()[2]
    return blobs


def revision(ref):
    blobs = revision_blobs(ref)
    stream = io.BytesIO(
        git("cat-file", "--batch", data=b"".join(oid + b"\n" for oid in blobs.values()))
    )
    files = {}
    for path in blobs:
        header = stream.readline().split()
        if len(header) != 3 or header[1] != b"blob":
            raise ValueError(f"missing blob: {path}")
        files[path] = stream.read(int(header[2]))
        stream.read(1)
    return files


def checkout():
    if Path(".git").exists():
        names = map(os.fsdecode, git("ls-files", "-z").split(b"\0"))
    else:
        names = (p.as_posix() for p in Path(".").rglob("*"))
    return {
        name: Path(name).read_bytes()
        for name in names
        if selected(name) and Path(name).is_file() and not Path(name).is_symlink()
    }


def index_findings(report):
    return {
        (f["rule"], tuple((e["from"], e["to"]) for e in f["path"])): f
        for f in report["findings"]
    }


def change_status(key, old, new, before, after):
    if key in old and key in new:
        return "unchanged"
    missing = after if key in old else before
    gaps = {d["file"] for d in missing["issues"]}
    if any(src in gaps for src, dst in key[1]):
        return "no longer assessable"
    return "resolved" if key in old else "introduced"


def relationship_index(report):
    groups = {}
    for item in report["relationships"]:
        declarations = tuple(
            (step["target"], step["owner"], step["member"]) for step in item["steps"]
        )
        key = (item["file"], item["chain"], item["kind"], declarations)
        groups.setdefault(key, []).append(item)
    return groups


def relationship_changes(before, after):
    old, new = relationship_index(before), relationship_index(after)
    for current, other, missing, status in (
        (old, new, after, "removed"),
        (new, old, before, "added"),
    ):
        failed = {d["file"] for d in missing["issues"] if d["reason"] == "parse"}
        for key, items in sorted(current.items()):
            for item in items[len(other.get(key, ())) :]:
                affected = item["file"] in failed or any(
                    s["target"] in failed for s in item["steps"]
                )
                yield {**item, "status": "no longer assessable" if affected else status}


def describe_access(item):
    owner = (
        f" → `{item['target']}:{item['declaration_line']}`" if "target" in item else ""
    )
    return f"{item['kind']} `{item['chain']}` at `{item['file']}:{item['line']}` ({item['resolution']}){owner}"


def compare(before, after):
    old, new = index_findings(before), index_findings(after)
    changes = []
    for key in sorted(old.keys() | new.keys()):
        status = change_status(key, old, new, before, after)

        changes.append({**(new.get(key) or old[key]), "status": status})
    changed = sorted(k for k, v in before["basis"].items() if after["basis"][k] != v)
    return {
        "before": before,
        "after": after,
        "changes": changes,
        "basis_changes": changed,
        "relationship_changes": list(relationship_changes(before, after)),
    }


def summary(report):
    yield f"{len(report['files'])} files, {len(report['edges'])} project dependencies, {len(report['issues'])} analysis gaps."
    for issue in report["issues"]:
        yield f"- {issue['reason']} at `{issue['file']}:{issue['line'] or '?'}` {issue.get('reference') or ''}".rstrip()


def markdown(report):
    lines = ["# Architecture report", ""]
    if "changes" in report:
        findings = report["changes"]
        if report["basis_changes"]:
            lines.append(
                "Changed comparison basis — " + ", ".join(report["basis_changes"])
            )
        for side in ("before", "after"):
            lines.extend([f"## {side.title()}", "", *summary(report[side]), ""])
    else:
        findings = report["findings"]
        lines.extend([*summary(report), ""])
    lines.extend(["## Findings", ""])
    if not findings:
        lines.append("No findings in the assessed dependencies.")
    for finding in findings:
        status = finding.get("status", "")
        lines.append(f"- **{finding['rule']}** {status}".rstrip())
        for edge in finding["path"]:
            lines.append(f"  - `{edge['from']}:{edge['line']}` → `{edge['to']}`")
    if "relationship_changes" in report:
        lines.extend(["", "## Relationship changes", ""])
        lines.extend(
            f"- {item['status']} {describe_access(item)}"
            for item in report["relationship_changes"]
        )
        if not report["relationship_changes"]:
            lines.append("No member access changes.")
    else:
        lines.extend(["", "## Member access", ""])
        lines.extend(f"- {describe_access(item)}" for item in report["relationships"])

    lines.extend(["", "## Static analysis coverage", ""])
    for language, caps in report.get("after", report)["basis"]["capabilities"].items():
        lines.append(
            f"- **{language}** supports {', '.join(caps['supported'])}. Unavailable — {', '.join(caps['unavailable'])}."
        )

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="inspect the current project")
    diff = commands.add_parser("compare", help="compare two local Git revisions")
    diff.add_argument("before")
    diff.add_argument("after")
    for command in (scan, diff):
        command.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    try:
        if args.command == "scan":
            report = analyze(checkout())
        else:
            report = compare(
                analyze(revision(args.before)), analyze(revision(args.after))
            )
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(
        markdown(report)
        if args.format == "markdown"
        else json.dumps(report, sort_keys=True, indent=2)
    )


if __name__ == "__main__":
    main()
