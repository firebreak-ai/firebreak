Write the body of every test in the plan marked `add`, `change` or `protect`. The operator approved each test's mark, so the marks stay exactly as they are; the tool refuses a plan that differs from the approved one. The request is in `.fbk/build/request.md`.

Apply [Domain Concepts and Responsibilities](../domain-concepts.md) when choosing examples of interface use and declaring any new interface. Each test checks every example its mark gives, through the owner the mark names, using the real interface and real collaborators. Reuse the project's existing test helpers, and the test framework's own way of running one test over several cases.

Test behaviour, so the code can change and grow: a different correct implementation passes every test, and each plausible wrong one fails at least one. Assert what the examples state and leave everything else open, including details the request does not fix. Keep fixtures consistent with each other, and assert results the code must produce, not values the test just assigned.

Change production code only as far as the suite needs to load against a new or changed interface: signatures, types and fields, with new code doing nothing meaningful. A stub returns a value no test expects, so each new test fails on its assertion.

Every `add` and `change` test stays skipped, by the test framework's own way of skipping, until an implementer reaches it. Write the skip so that removing it takes text away and changes nothing else. You are done when:

- the suite passes with those tests skipped;
- each `add` and `change` test, run once without its skip, fails on an assertion about behaviour not built yet, with the test file loading and the test found;
- every `protect` test passes.

When an example cannot be checked through its named owner, or the plan looks wrong against the request, report the test and the reason in place of changing its mark.

Return the tests written, the production files touched, and any such reports.
