#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest", "tree-sitter==0.25.2", "tree-sitter-python==0.25.0", "tree-sitter-go==0.25.0", "tree-sitter-rust==0.24.0"]
# ///
"""Tests of across.py: measure/test_across.py"""
import pathlib, sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from across import is_test, measure

# The same function in each language: a loop, an if with "and", an else-if, and a three-way choice with a default. cc 1 + 1 + 2 + 1 + 2 = 7.
SAME = {
    ".py": '''
def f(xs, k):
    """Not code."""
    n = 0
    for x in xs:
        # not code
        if x > 1 and x < 9:
            n += 1
        elif x == 0:
            n += 2
    match k:
        case 1:
            return n
        case 2:
            return 0
        case _:
            return 1
''',
    ".go": '''
package p

func f(xs []int, k int) int {
	n := 0
	for _, x := range xs {
		// not code
		if x > 1 && x < 9 {
			n += 1
		} else if x == 0 {
			n += 2
		}
	}
	switch k {
	case 1:
		return n
	case 2:
		return 0
	default:
		return 1
	}
}
''',
    ".rs": '''
fn f(xs: &[i32], k: i32) -> i32 {
    let mut n = 0;
    for &x in xs {
        // not code
        if x > 1 && x < 9 {
            n += 1;
        } else if x == 0 {
            n += 2;
        }
    }
    match k {
        1 => n,
        2 => 0,
        _ => 1,
    }
}
''',
}
BLOCK = {
    ".py": "def {f}({a}):\n    {b} = {a} + {n}\n    print({b})\n    return {b}\n",
    ".go": "func {f}({a} int) int {{\n\t{b} := {a} + {n}\n\tprint({b})\n\treturn {b}\n}}\n",
    ".rs": "fn {f}({a}: i32) -> i32 {{\n    let {b} = {a} + {n};\n    print({b});\n    {b}\n}}\n",
}
HEAD = {".py": "", ".go": "package p\n", ".rs": ""}


def row(ext, *texts):
    return measure({f"f{i}{ext}": t for i, t in enumerate(texts)}, ext)[0]


@pytest.mark.parametrize("ext", SAME)
def test_the_same_logic_has_the_same_complexity_in_every_language(ext):
    r = row(ext, SAME[ext])
    assert (r["funcs"], r["cc max"], r["unread"]) == (1, 7, 0)


@pytest.mark.parametrize("ext, loc", [(".py", 14), (".go", 19), (".rs", 15)])
def test_blank_lines_comments_and_docstrings_are_not_code(ext, loc):
    assert row(ext, SAME[ext])["loc"] == loc


@pytest.mark.parametrize("ext", BLOCK)
def test_a_block_repeated_with_other_names_and_literals_is_duplicated(ext):
    one, two = (HEAD[ext] + BLOCK[ext].format(**v) for v in ({"f": "f", "a": "a", "b": "b", "n": 1}, {"f": "g", "a": "x", "b": "y", "n": 2}))
    assert row(ext, one)["dup"] == 0
    lines = len(BLOCK[ext].splitlines())
    r = row(ext, one, two)
    assert (r["dup"], r["dup6"]) == (2 * lines, 0)


@pytest.mark.parametrize("ext", BLOCK)
def test_a_block_that_uses_its_names_or_operators_differently_is_not_duplicated(ext):
    one = HEAD[ext] + BLOCK[ext].format(f="f", a="a", b="b", n=1)
    assert row(ext, one, one.replace("print(b)", "print(a)"))["dup"] == 0
    assert row(ext, one, one.replace("a + 1", "a - 1"))["dup"] == 0


def test_a_rust_test_module_is_not_code():
    tests = "\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn t() { if true {} }\n}\n"
    after = "fn after() {}\n"
    assert row(".rs", SAME[".rs"] + tests + after) == row(".rs", SAME[".rs"] + after)


def test_a_nested_function_counts_by_itself_and_a_closure_in_its_holder():
    nested = row(".rs", "fn f() {\n    fn g(a: bool) { if a {} }\n    g(true);\n}\n")
    closure = row(".rs", "fn f() {\n    let g = |a: bool| if a {};\n    g(true);\n}\n")
    assert (nested["funcs"], nested["cc mean"]) == (2, 1.5)
    assert (closure["funcs"], closure["cc max"]) == (1, 2)


def test_rust_guards_and_let_chains_count_and_the_question_mark_does_not():
    assert row(".rs", "fn f(a: O) { match a { S(x) if x > 1 => {} , _ => {} } }")["cc max"] == 3
    assert row(".rs", "fn f(a: O) { if let S(x) = a && x > 1 {} }")["cc max"] == 3
    assert row(".rs", "fn f(a: O) -> O { a?; a }")["cc max"] == 1


def test_a_file_with_a_syntax_error_is_reported():
    assert row(".rs", "fn f( {")["unread"] == 1


def test_which_files_are_tests():
    assert all(map(is_test, ["tests/cli.rs", "a/tests/x.py", "test_a.py", "conftest.py", "a_test.go", "src/tests.rs", "src/a_test.rs"]))
    assert not any(map(is_test, ["src/main.rs", "latest.py", "contest.go", "src/testing.rs"]))


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
