Review the bodies of the planned tests once, reading only. The request is in `.fbk/testplan/request.md`; to run a test that is still skipped, use the test runner's own option for that or a scratch copy, and leave the files as they are.

For each test under an `fbk:planned` mark, judge:

- **Does the body check every example its mark gives?** Name a plausible wrong implementation and ask whether this test, or another in the plan, fails on it. Ask also whether a different correct implementation would pass, and whether another test in the plan shows the same behaviour.
- **Does it go through the owner its mark names,** using the real interface?
- **Do the request's words or the recorded answer support each example?** An example neither supports is a finding, whatever its merit.
- **Does it assert only what the examples state?** An assertion on a detail the request leaves open is a finding.

Check too that the production changes made alongside the tests add no behaviour.

Return each finding as the test's id, what is wrong, and the correction. When nothing is wrong, say so.
