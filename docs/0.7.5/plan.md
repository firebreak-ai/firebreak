# Firebreak 0.7.5 plan

Branch: `develop/0.7.5`, cut from `main` at the 0.7.4 release (`f7df9ee`).

## Objective

Evaluate Firebreak on Rust, and fix what that shows.

## Scope

1. **Rust in the benchmark kit.** `STACK=rust` builds the benchmark program in Rust. It may use the standard library and, because Rust's has no JSON, the `serde` and `serde_json` crates. Hidden tests score it.
2. **The lint check reads both output streams.** The first Rust build showed that `fbk.py` read a linter's findings only from standard output, while `cargo clippy` prints them to standard error, so the check counted none. In a second build with the fix, the check refused a step that added a finding, and the build finished with no more findings than it started with.
3. **A full Rust pass:** three builds each of Firebreak (one session, with a fresh subagent for the final refactor) and the specification with no skills or method, over checkpoints 6 to 8 from one Rust starting program. The results go in the README's evaluation section.
4. **Next, to be settled with the operator:** measures of complexity and of the cost of later changes that mean the same thing in every language. The kit's code measures read only Python, so the Rust results cannot yet say how maintainable the code is.

## Known about the Rust starting program

Five plain sessions built it. It fails one hidden test of checkpoint 5, a wrong error type for a malformed `.bench` file. Every Rust build starts with that failure, so it is reported apart from what a build broke.
