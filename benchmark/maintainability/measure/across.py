#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["tree-sitter==0.25.2", "tree-sitter-python==0.25.0", "tree-sitter-go==0.25.0", "tree-sitter-rust==0.24.0"]
# ///
"""Size, complexity and duplication by one set of rules for Python, Go and Rust: across.py [--tag <tag>] [--json <path>] <repo>...

One row per repo and language, read from git at <tag> (default HEAD), then the mean of each group of repos whose names
differ only in a trailing -<number>. A repo is named after its folder, or the folder above when that is "project".
Compare rows of one language. Languages need different amounts of branching for the same logic, so a share in Rust
does not compare with a share in Python.

Read: tracked .py, .go and .rs files that are not tests. Tests are files under tests/, test_*.py, conftest.py, *_test.go,
tests.rs, *_test.rs and *_tests.rs, and in Rust any item marked #[cfg(test)]. The workflow's own files (.claude, .fbk)
are left out.

loc      lines holding code: not blank, not only a comment, not a Python docstring.
funcs    named functions and methods with a body. A nested named function is one of its own and does not count in its
         parent; a closure, lambda or function literal counts in the function that holds it.
cc       cyclomatic complexity: 1, plus 1 for each if, else-if, conditional expression, loop, caught exception, assert
         statement, comprehension loop and condition, boolean and/or, guard, and each way through a match, switch or
         select beyond the default. Rust's match has no separate default, so its last arm is the default.
         Rust's ? is not counted, and neither is anything inside a macro call, whose contents the parser leaves unread.
cc>10    functions above 10. share = their part of the total "mass", where a function's mass is cc * sqrt(its loc);
         SlopCodeBench's erosion formula.
longest  loc of the longest function.
dup      loc inside a duplicated block: a function, if, loop, match/switch/select, with or try of at least 3 loc whose
         syntax tree occurs at least twice, where names may differ if they differ consistently and literals may
         differ freely. This is scb-check's rule (see NOTICE.md), with each language's own block types.
dup6     the same for blocks of at least 6 loc. Go's three-line "if err != nil { return err }" is a repeated block by
         the first rule and not by this one.
unread   files the parser found a syntax error in. Their numbers cannot be trusted.

--json also writes every function with its numbers and every duplicated block with its places.
"""
import collections, hashlib, json, math, pathlib, re, statistics, subprocess, sys

import tree_sitter_go, tree_sitter_python, tree_sitter_rust
from tree_sitter import Language, Parser

LANGS = {
    ".py": {"name": "python", "parser": Parser(Language(tree_sitter_python.language())), "functions": {"function_definition"},
            "branches": {"if_statement", "elif_clause", "conditional_expression", "for_statement", "while_statement", "except_clause",
                         "assert_statement", "for_in_clause", "if_clause", "boolean_operator"},
            "blocks": {"if_statement", "for_statement", "while_statement", "with_statement", "try_statement", "match_statement"}},
    ".go": {"name": "go", "parser": Parser(Language(tree_sitter_go.language())), "functions": {"function_declaration", "method_declaration"},
            "branches": {"if_statement", "for_statement", "expression_case", "type_case", "communication_case"},
            "blocks": {"if_statement", "for_statement", "expression_switch_statement", "type_switch_statement", "select_statement"}},
    ".rs": {"name": "rust", "parser": Parser(Language(tree_sitter_rust.language())), "functions": {"function_item"},
            "branches": {"if_expression", "for_expression", "while_expression", "loop_expression"},
            "blocks": {"if_expression", "for_expression", "while_expression", "loop_expression", "match_expression"}},
}
COMMENTS = {"comment", "line_comment", "block_comment"}
NAMES = {"identifier", "field_identifier", "type_identifier", "package_identifier", "shorthand_field_identifier", "label_name"}
LITERALS = {"string": "STR", "string_literal": "STR", "raw_string_literal": "STR", "interpreted_string_literal": "STR", "char_literal": "STR",
            "rune_literal": "STR", "integer": "INT", "integer_literal": "INT", "int_literal": "INT", "float": "FLOAT", "float_literal": "FLOAT",
            "true": "BOOL", "false": "BOOL", "boolean_literal": "BOOL", "none": "NONE", "nil": "NONE"}


def is_test(path):
    name = pathlib.PurePosixPath(path).name
    return ("tests" in path.split("/")[:-1] or name in ("conftest.py", "tests.rs")
            or re.fullmatch(r"test_.*\.py|.*_test\.go|.*_tests?\.rs", name) is not None)


def is_docstring(node):
    return node.type == "expression_statement" and [c.type for c in node.named_children] == ["string"]


def children(node):
    """A node's children without comments, docstrings and Rust items marked #[cfg(test)]."""
    kept, marked = [], False
    for c in node.children:
        if c.type in COMMENTS or is_docstring(c):
            continue
        if c.type == "attribute_item":
            marked = marked or re.sub(rb"\s", b"", c.text) == b"#[cfg(test)]"
            kept.append(c)
        elif marked:
            while kept and kept[-1].type == "attribute_item":
                kept.pop()
            marked = False
        else:
            kept.append(c)
    return kept


def walk(node):
    yield node
    for c in children(node):
        yield from walk(c)


def code_lines(node):
    return {row for n in walk(node) if not n.children and n.text.strip() for row in range(n.start_point[0], n.end_point[0] + 1)}


def branches(node, lang):
    """The branches a node adds by itself, without its children."""
    if node.type in lang["branches"]:
        return 1
    if node.type in ("binary_expression", "let_chain"):
        return sum(c.type in ("&&", "||") for c in node.children)
    if node.type == "match_block":
        return max(0, sum(c.type == "match_arm" for c in node.children) - 1)
    if node.type == "match_pattern":
        return sum(c.type == "if" for c in node.children)
    if node.type == "case_clause":
        return int([c.text for c in node.children if c.type == "case_pattern"] != [b"_"])
    return 0


def complexity(node, lang):
    return branches(node, lang) + sum(complexity(c, lang) for c in children(node) if c.type not in lang["functions"])


def shape(node):
    """The node's syntax tree as text, with names numbered by first use and literals reduced to their kind."""
    seen = {}

    def text(n):
        if n.type in NAMES:
            return f"${seen.setdefault(n.text, len(seen))}"
        if n.type in LITERALS:
            return LITERALS[n.type]
        if not n.children:
            return f"{n.type}:{n.text.decode()}"
        return f"{n.type}({','.join(map(text, children(n)))})"
    return hashlib.sha256(text(node).encode()).hexdigest()


def measure(sources, ext):
    """One language's files, {path: text}: (the row, its functions, its duplicated blocks, the files with a syntax error)."""
    lang, functions, found, loc, unread = LANGS[ext], [], collections.defaultdict(list), 0, []
    for path, text in sources.items():
        root = lang["parser"].parse(text.encode()).root_node
        lines = code_lines(root); loc += len(lines)
        if root.has_error:
            unread.append(path)
        for n in walk(root):
            is_function = n.type in lang["functions"] and n.child_by_field_name("body") is not None
            if not is_function and n.type not in lang["blocks"]:
                continue
            own = code_lines(n)
            if is_function:
                functions.append({"function": f"{path}::{n.child_by_field_name('name').text.decode()}", "line": n.start_point[0] + 1,
                                  "cc": 1 + sum(complexity(c, lang) for c in children(n)), "loc": len(own)})
            if len(own) >= 3:
                found[shape(n)].append((path, own))
    repeated = [places for places in found.values() if len(places) > 1]
    dup = lambda least: len({(path, row) for places in repeated for path, own in places if len(own) >= least for row in own})
    blocks = [{"loc": len(places[0][1]), "places": [f"{path}:{min(own) + 1}" for path, own in places]} for places in repeated]
    mass = lambda fs: sum(f["cc"] * math.sqrt(f["loc"]) for f in fs)
    high, total = [f for f in functions if f["cc"] > 10], mass(functions)
    return {"loc": loc, "funcs": len(functions), "cc mean": statistics.mean(f["cc"] for f in functions) if functions else 0,
            "cc max": max((f["cc"] for f in functions), default=0), "cc>10": len(high), "share %": 100 * mass(high) / total if total else 0,
            "longest": max((f["loc"] for f in functions), default=0), "dup": dup(3), "dup %": 100 * dup(3) / loc if loc else 0,
            "dup6": dup(6), "dup6 %": 100 * dup(6) / loc if loc else 0, "unread": len(unread)}, functions, blocks, unread


def sources(repo, tag):
    """{extension: {path: text}} of the code files at a tag."""
    def git(*a):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout
    found = collections.defaultdict(dict)
    for path in git("ls-tree", "-r", "--name-only", "-z", tag).split("\0"):
        ext = pathlib.PurePosixPath(path).suffix
        if ext in LANGS and not is_test(path) and not path.startswith((".claude/", ".fbk/")):
            found[ext][path] = git("show", f"{tag}:{path}")
    return found


def show(rows):
    cell = lambda v: f"{v:.1f}" if isinstance(v, float) else str(v)
    grid = [list(rows[0])] + [[cell(v) for v in r.values()] for r in rows]
    width = [max(len(r[i]) for r in grid) for i in range(len(grid[0]))]
    for r in grid:
        print("  ".join(c.ljust(w) if i < 2 else c.rjust(w) for i, (c, w) in enumerate(zip(r, width))))


def main(args):
    def take(name, default=None):
        if name not in args:
            return default
        i = args.index(name); args.pop(i)
        return args.pop(i)
    tag, out = take("--tag", "HEAD"), take("--json")
    if not args:
        sys.exit("usage: across.py [--tag <tag>] [--json <path>] <repo>...")
    rows, detail, groups = [], [], collections.defaultdict(list)
    for repo in (pathlib.Path(a).resolve() for a in args):
        name = repo.parent.name if repo.name == "project" else repo.name
        for ext, files in sorted(sources(repo, tag).items()):
            numbers, functions, blocks, unread = measure(files, ext)
            row = {"repo": name, "language": LANGS[ext]["name"], **numbers}
            rows.append(row); detail.append({**row, "path": str(repo), "tag": tag, "unread_files": unread, "functions": functions, "duplicates": blocks})
            groups[re.sub(r"-\d+$", "", name), LANGS[ext]["name"]].append(numbers)
    if not rows:
        sys.exit("no Python, Go or Rust code files found")
    means = [{"repo": f"mean of {len(g)}: {name}", "language": language, **{k: float(statistics.mean(n[k] for n in g)) for k in g[0]}}
             for (name, language), g in groups.items() if len(g) > 1]
    show(rows + means)
    for d in detail:
        for f in d["unread_files"]:
            print(f"syntax error, numbers not to be trusted: {d['repo']} {f}", file=sys.stderr)
    if out:
        pathlib.Path(out).write_text(json.dumps({"rows": detail, "means": means}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
