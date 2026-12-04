#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest", "radon==6.0.1", "cognitive_complexity==1.3.0", "tree-sitter==0.25.2", "tree-sitter-python==0.25.0", "tree-sitter-go==0.25.0", "tree-sitter-rust==0.24.0"]
# ///
"""Tests of how measure.py reads a Rust project: measure/test_measure.py"""
import pathlib, sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from measure import footprint, functions, git, outside, split_inline_tests, test_functions as own_tests, without_inline_tests

BEFORE = """use std::fmt;

struct A;

impl A {
    /// Doubles.
    #[inline]
    fn twice(&self, n: i32) -> i32 {
        if n > 1 && n < 9 { n * 2 } else { 0 }
    }
}

fn main() {
    A.twice(1);
}

#[cfg(test)]
mod tests {
    #[test]
    fn doubles() {
        assert_eq!(super::A.twice(2), 4);
    }
}
"""
AFTER = BEFORE.replace("n * 2", "n * 3").replace("twice(2), 4", "twice(2), 6").replace("fn main", "fn extra() {}\n\nfn main")


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "src").mkdir(); (tmp_path / "tests").mkdir(); git(tmp_path, "init", "-q")
    for n, text in enumerate((BEFORE, AFTER)):
        (tmp_path / "src/main.rs").write_text(text); (tmp_path / "tests/cli.rs").write_text("#[test]\nfn runs() {}\n" * (n + 1))
        git(tmp_path, "add", "-A"); git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@x", "commit", "-qm", str(n)); git(tmp_path, "tag", f"v{n}")
    return tmp_path


def test_functions_are_named_by_their_type_and_start_at_their_attributes():
    found = functions(BEFORE, "src/main.rs")
    assert {k: v[:2] for k, v in found.items()} == {"A.twice": (7, 10), "main": (13, 15), "tests.doubles": (19, 22)}


def test_inline_tests_are_split_from_the_code():
    code, tests = split_inline_tests(BEFORE)
    assert "doubles" not in code and code.endswith("}\n\n") and tests.startswith("#[cfg(test)]\nmod tests {")
    assert len((code + tests).splitlines()) == len(BEFORE.splitlines())


def test_a_change_is_counted_in_code_and_in_tests(repo, tmp_path_factory):
    landed, difficulty = footprint(without_inline_tests(repo, "v0", tmp_path_factory.mktemp("split")), "start", "end")
    code, tests = landed["code"], landed["tests"]
    assert (code["file_list"], code["lines_added"], code["lines_removed"]) == (["src/main.rs"], 3, 1)
    assert (tests["file_list"], tests["lines_added"], tests["lines_removed"]) == (["tests/cli.rs", "tests/inline/src/main.rs"], 3, 1)
    assert code["functions_added_list"] == ["src/main.rs::extra"]
    assert difficulty["detail"] == [{"function": "src/main.rs::A.twice", "lines": 4, "cyclomatic": 3, "cognitive": None}]


def test_only_functions_marked_as_tests_are_tests():
    text = "fn helper() {}\n\n#[test]\n#[ignore]\nfn one() {}\n\n#[test]\nfn two() {}\n"
    assert set(own_tests({"tests/cli.rs": text})) == {"tests/cli.rs::one", "tests/cli.rs::two"}


@pytest.mark.parametrize("command, flagged", [("ls ..", True), ("cd .. && ls", True), ("ls -la '..'", True), ("cat src/a.rs; find .. -name x", True),
                                              ("cat > a.rs <<'E'\nlet S { a, .. } = s;\nE", False), ("sed -i 's/A(..)/B/' a.rs", False)])
def test_the_audit_tells_the_parent_folder_from_rust_syntax(command, flagged):
    assert outside({"1": ("Bash", {"command": command})}, "/home/x/wk/abc", [], [], [])["touched_answers"] == flagged


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
