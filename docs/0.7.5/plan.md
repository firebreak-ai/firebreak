# Firebreak 0.7.5 plan

Branch: `develop/0.7.5`, cut from `main` at the 0.7.4 release (`f7df9ee`).

## Objective

Evaluate Firebreak on Rust, and fix what that shows.

## Scope

1. **Rust in the benchmark kit.** `STACK=rust` builds the benchmark program in Rust. It may use the standard library and, because Rust's has no JSON, the `serde` and `serde_json` crates. Hidden tests score it.
2. **The lint check reads both output streams.** The first Rust build showed that `fbk.py` read a linter's findings only from standard output, while `cargo clippy` prints them to standard error, so the check counted none. In a second build with the fix, the check refused a step that added a finding, and the build finished with no more findings than it started with.
3. **A full Rust pass:** three builds each of Firebreak (one session, with a fresh subagent for the final refactor) and the specification with no skills or method, over checkpoints 6 to 8 from one Rust starting program. The results go in the README's evaluation section.
4. **Size, complexity and duplication measured by one set of rules in Python, Go and Rust:** `measure/across.py` in the benchmark kit. Done 2026-12-03.
5. **Next, to be settled with the operator:** the cost of a later change and the strength of the tests, for builds in any language. The kit measures both for Python only.

## Results of the Rust pass (2026-12-03)

Firebreak at commit `deed308`. Averages of three builds at checkpoint 8; time and cost cover checkpoints 6 to 8.

| Approach | Unseen tests failed, of 566 | Lines of code | Share of complexity in complex functions | Functions above complexity 10 | Longest function | Duplicated lines | Test lines | Tests | Time | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Specification only, no skills or method | 1 | 4,538 | 60% | 21 | 278 | 84 | 1,287 | 42 | 24 min | $6.08 |
| Firebreak, one session | 1 | 4,135 | 39% | 12 | 125 | 89 | 2,391 | 80 | 54 min | $14.90 |

- The one failure is the starting program's own, described below. No build added another at any checkpoint.
- Every Firebreak build is smaller than every specification-only build: 4,023 to 4,208 lines against 4,482 to 4,632.
- Size, complexity and duplication are from `measure/across.py`. The ranges of the complexity share do not overlap: 36% to 43% for Firebreak, 58% to 62% for the specification only. The starting program's is 48%. Counting Rust's `?` as a branch gave 47% against 63% in a prototype with the same rules, so the order does not depend on that choice.
- Duplication does not separate the two: about 2% of the code in every build. Each Firebreak build has slightly more lines in repeated blocks of six lines or more (28 to 35, against 14).
- On nine Python builds the script finds the same duplicated lines as SlopCodeBench's checker, complexity shares within a point of it (72%, 63% and 61%, against 72%, 62% and 60%), and about 1% more lines of code. The README's Python table keeps the checker's numbers.
- The audit flagged `..` in all 18 sessions. A search of their shell commands found parent-folder paths only inside the build's own project; the rest appear to be Rust syntax.
- Correctness does not separate the two approaches. The code is simpler with Firebreak, but the cost of a later change is not measured yet. 0.7.5 is not pushed until the operator has settled item 5.

## Known about the Rust starting program

Five plain sessions built it. It fails one hidden test of checkpoint 5, a wrong error type for a malformed `.bench` file. Every Rust build starts with that failure, so it is reported apart from what a build broke.
