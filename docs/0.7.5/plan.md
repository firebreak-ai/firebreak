# Firebreak 0.7.5 plan

Branch: `develop/0.7.5`, cut from `main` at the 0.7.4 release (`f7df9ee`).

## Objective

Evaluate Firebreak on Rust, and fix what that shows.

## Scope

1. **Rust in the benchmark kit.** `STACK=rust` builds the benchmark program in Rust. It may use the standard library and, because Rust's has no JSON, the `serde` and `serde_json` crates. Hidden tests score it.
2. **The lint check reads both output streams.** The first Rust build showed that `fbk.py` read a linter's findings only from standard output, while `cargo clippy` prints them to standard error, so the check counted none. In a second build with the fix, the check refused a step that added a finding, and the build finished with no more findings than it started with.
3. **A full Rust pass:** three builds each of Firebreak (one session, with a fresh subagent for the final refactor) and the specification with no skills or method, over checkpoints 6 to 8 from one Rust starting program. The results go in the README's evaluation section.
4. **Size, complexity and duplication measured by one set of rules in Python, Go and Rust:** `measure/across.py` in the benchmark kit. Done 2026-12-03.
5. **The cost of a later change, measured on the Rust builds:** fresh sessions with no skills or method each make one change to a finished build. Done 2026-12-03; results below. The kit does this for Python and Rust, not yet Go.
6. **Still to be settled with the operator:** the strength of the tests, which the kit measures for Python only, and whether to make the same comparison of later changes on the Python builds.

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
- Correctness does not separate the two approaches. The code is simpler with Firebreak; the next section measures what that does to later changes. 0.7.5 is not pushed until the operator has settled the measures.

## Results of later changes to the Rust builds (2026-12-03)

The six finished builds above, two change requests, three sessions for each build and request: 36 sessions of Claude Opus 5.5, $57. Each number is the average of three builds, each build the average of its three sessions.

| Measure | Unknown values: specification only | Unknown values: Firebreak | All errors: specification only | All errors: Firebreak |
| --- | --- | --- | --- | --- |
| Lines of code changed (added and removed) | 281 | 77 | 545 | 616 |
| Code files changed | 9.1 | 6.4 | 5.4 | 5.3 |
| Existing functions modified | 18.6 | 9.6 | 12.3 | 15.0 |
| Longest function modified, in lines | 159 | 107 | 159 | 111 |
| Highest complexity of a function modified | 32 | 25 | 32 | 25 |
| Lines held in the modified functions | 587 | 296 | 450 | 433 |
| Reads and searches before the first code edit | 10.7 | 10.0 | 6.9 | 8.1 |
| Text read before the first code edit, thousand characters | 238 | 227 | 140 | 146 |
| Old tests that fail after the change | 3 | 3 | 6 | 7 |
| Test lines added | 225 | 270 | 244 | 276 |
| Minutes | 3.9 | 2.4 | 4.8 | 6.0 |
| Cost | $1.7 | $1.4 | $1.5 | $1.7 |

- **The result depends on the change.** Accepting unknown values took about a quarter of the changed lines on Firebreak's builds (69 to 82 a session, against 238 to 338). Reporting every error took about 13% more (550 to 660 a session, against 467 to 592; the averages of the builds do not overlap, single sessions do). This is not an overall advantage for either approach.
- **Correctness is a tie.** All 36 sessions passed every hidden test except two that fail because of the starting program, both described below. No session broke anything.
- **Why unknown values differ:** each specification-only build has a second, faster two-valued simulator for commands that try every input, and the change had to teach it about unknown values. Firebreak's builds use one evaluator everywhere, which already handled them.
- **What the second simulator buys:** speed on those commands. On one circuit with 16 input bits, `truth-table` took about 0.02 seconds against 1.2, and `equiv` at most 0.03 against 2.3 to 2.4 (single timings).
- **The speed request was left out.** All six unchanged builds already pass its 43 hidden tests, so it asks nothing of a Rust program.
- **Reading before the first edit** hardly differs between the approaches.
- **Rework is not reported:** most session records are incomplete for it.
- **The audit** flagged two sessions. One listed the parent folder and was refused permission. The other searched the machine's running processes for its own program in order to stop it; that could also have stopped another session's copy, but every session finished with its tests passing.

## Known about the Rust starting program

Five plain sessions built it. It fails one hidden test of checkpoint 5, a wrong error type for a malformed `.bench` file. Every Rust build starts with that failure, so it is reported apart from what a build broke. It also rejects a comment at the end of a statement's line, which one hidden test of the request to report every error needs.
