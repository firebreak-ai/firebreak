# Domain Concepts and Responsibilities

Use the words of the requirements to name concepts and the code that owns their rules. Choose a representation that makes it clear what a value means, which values are valid and what each caller needs to know.

## During authoring

As each behaviour needs a new interface, ask which values a caller could accidentally interchange. For example, a mission definition and a ship's saved state might both arrive as records. Make their roles clear at the point of use. A test should show what happens when a mission starts with saved state while leaving the internal record layout open.

Where the language supports explicit types, declare the types of parameters, results, stored state and dependencies when you introduce them. Preserve the full range of valid inputs. Let the language infer local types when their meaning is clear.

When structured data crosses a module boundary, decide who validates it and who interprets it. If several callers need to know the same fields, units or rules, give that knowledge one home. Use the language's own tools, such as a named type, a constructor that checks its inputs or a module with named operations. Reuse an existing representation when it already expresses the concept. Introduce an abstraction when the current behaviour needs the distinction.

## During refactoring

Look for callers that unpack the same fields, repeat a conversion or depend on how another module stores its state. Check whether a broad input such as a dictionary or a generic object hides a more specific responsibility. Could a caller pass the wrong kind of value and have the mistake go unnoticed?

Consider moving the decision to the code that owns it. For example, a display could ask for seconds remaining and leave the timer's storage units to the clock. Judge the change by whether it makes the responsibility easier to find, prevents a mistake or reduces how many callers would need to change together.
