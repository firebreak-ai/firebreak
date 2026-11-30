# Working on existing code

Two skills work on code you already have. `/fbk-refactor` restructures it, and `/fbk-test-cleanup` improves the tests that protect it. You point each one at a module or directory, and each run is its own piece of work, separate from any build. Both work in any language.

## How both of them start

A refactor and a test cleanup both depend on knowing what the code is supposed to do, so both start the same way.

**First, Firebreak writes down the rules.** For each entry point into the code, it writes in plain words what that entry point must do, taking it from your specs and docs first and from the code second. Some details the code shows, such as a message's wording or the order of its output, count as rules: a document states them, other code depends on them, or they matter for safety or security. The rest are left open. The tests shouldn't pin an open detail, because a correct rewrite might change it.

You're only asked where the sources disagree, such as a spec describing something the code doesn't do. That can turn up real bugs: on one Go project, it found a bug and eight places where the docs and the code disagreed.

**Then a separate agent builds a scoring kit.** It writes two sets of changes to the code: wrong versions, each breaking one rule in a believable way, and correct rewrites, each changing the code without breaking any rule. Good tests fail on every wrong version and pass on every correct rewrite. Firebreak runs the tests against each one in a throwaway copy of the project, so your files never change. A wrong version the tests miss is a bug that could slip through. A test that fails a correct rewrite is checking how the code is written rather than what it does, and it will fight every future change.

## `/fbk-refactor`

Use it when a module has become hard to change: long functions, decisions tangled together, the same knowledge in several places.

1. **Pick the target** and the command that runs its tests. If some tests already fail, you decide whether to go on.
2. **Check the tests.** A refactor is only as safe as the tests behind it. If the scoring kit shows the tests are weak, Firebreak stops and recommends `/fbk-test-cleanup` first. You can go on anyway, and the report will list which rules nothing guards.
3. **Refactor.** An agent for each folder restructures the code by the four rules of simple design: the tests pass, the code shows its intent, nothing is duplicated, and there are as few parts as those allow. The tests aren't touched - that's what makes them a safety net.
4. **Check the result.** Every test passes, only production code changed, and each agent's account of its work matches the actual diff.
5. **Commit.** You get a branch, `refactor/<target>`, with one commit and a report in `.fbk/refactor/<target>.md`.

## `/fbk-test-cleanup`

Use it when a test suite has grown cluttered or weak: several tests checking the same thing, tests that reach into internal functions instead of the real entry points, or tests that break whenever some wording changes.

1. **Pick the target.** If you're not sure where to start, Firebreak can survey the whole suite without changing anything and rank modules by how much they need it.
2. **Write the rules and build the scoring kit.** About a third of the kit is held back until the end, so the final score isn't something the cleanup was tuned to pass.
3. **Rewrite the tests.** An agent removes duplicates and tests that pin open details, moves tests to the real entry points, and adds tests only where a believable bug would get through. It never sees the scoring kit, since that's what grades its work.
4. **Score it.** The new suite has to pass on the current code and every correct rewrite, and fail on every wrong version. Misses go back to the agent as the rule that was broken, never as the change that broke it. When that's done, the held-back third is scored once, and any miss goes in the report.
5. **Commit.** You get a branch, `test-cleanup/<target>`, with a commit that changes only tests and a report in `.fbk/test-cleanup/<target>.md`.

Sometimes good tests need the code itself to change: a real entry point the tests can call, or a fix for a bug the cleanup found. Each of those comes to you as its own plan. If you approve it, a different agent from the one that wrote the tests builds it test-first, in its own commit.

## Results so far

I've run both skills on three packages of a real Go project, measuring with golangci-lint before and after:

- **Checking the tests first was worth it.** On the hardest module the tests caught only 46 of 86 wrong versions, so the refactor sent it to test cleanup first. Afterwards they caught 84 of 86.
- **The worst functions got much simpler.** In two packages, the most complex function dropped from 58 to 11 and from 52 to 15.
- **What isn't measured yet** is whether the next change to that code is actually cheaper. That's the real test, and it takes time.

The full figures are in the [0.7.0 plan](../0.7.0/plan.md#collected).
