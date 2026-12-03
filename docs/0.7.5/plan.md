# Firebreak 0.7.5 plan

Branch: `develop/0.7.5`, cut from `main` at the 0.7.4 release (`f7df9ee`).

## Objective

Evaluate Firebreak on Rust, and fix what that shows.

## Scope

1. **Rust in the benchmark kit.** `STACK=rust` builds the benchmark program in Rust. It may use the standard library and, because Rust's has no JSON, the `serde` and `serde_json` crates. Hidden tests score it.
2. **The lint check reads both output streams.** The first Rust build showed that `fbk.py` read a linter's findings only from standard output, while `cargo clippy` prints them to standard error, so the check counted none. In a second build with the fix, the check refused a step that added a finding, and the build finished with no more findings than it started with.
3. **A full Rust pass:** three builds each of Firebreak (one session, with a fresh subagent for the final refactor) and the specification with no skills or method, over checkpoints 6 to 8 from one Rust starting program. The results go in the README's evaluation section.
4. **Next, to be settled with the operator:** measures of complexity and of the cost of later changes that mean the same thing in every language. The kit's code measures read only Python, so the Rust results cannot yet say how maintainable the code is.

## Results of the Rust pass (2026-12-03)

Firebreak at commit `deed308`. Averages of three builds at checkpoint 8; time and cost cover checkpoints 6 to 8.

| Approach | Unseen tests failed, of 566 | Lines of code | Test lines | Tests | Time | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| Specification only, no skills or method | 1 | 4,527 | 1,287 | 42 | 24 min | $6.08 |
| Firebreak, one session | 1 | 4,124 | 2,391 | 80 | 54 min | $14.90 |

- The one failure is the starting program's own, described below. No build added another at any checkpoint.
- Every Firebreak build is smaller than every specification-only build: 4,012 to 4,197 lines against 4,471 to 4,621.
- Lines of code leave out tests, blank lines and comment lines. A short script counted them, not the checker behind the Python table, so compare within Rust only.
- The audit flagged `..` in all 18 sessions. A search of their shell commands found parent-folder paths only inside the build's own project; the rest appear to be Rust syntax.
- Correctness does not separate the two approaches, and maintainability is not measured yet. 0.7.5 is not pushed until the measures in item 4 are worked out.

## Known about the Rust starting program

Five plain sessions built it. It fails one hidden test of checkpoint 5, a wrong error type for a malformed `.bench` file. Every Rust build starts with that failure, so it is reported apart from what a build broke.
