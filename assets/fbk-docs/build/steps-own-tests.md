In this plan you write each test's body when its turn comes, before the code that makes it pass.

The body checks every example the mark gives, through the owner the mark names, using the real interface. Assert what the examples state and leave other details open, so a different correct implementation would also pass. Run the test and see it fail on its assertion, with the test file loading and the test found, before you write the code.

For a test marked `change`, rewrite the existing body to the new examples. A `protect` test whose owner is in your task has no body yet either: write it before your first step and see it pass against the code as it stands.
