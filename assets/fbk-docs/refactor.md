<!-- Adapted from EXACT Coding's Predictive TDD v1.2 refactor phase (MIT) — https://github.com/marcoemrich/agentic_coding_lab/tree/main/research/workflow-dev/export/2026-10-29-exact-coding-ptdd-v1.2 -->

Refactor the code under review so that the next change to it is cheap and safe, without changing what it does.

Code is changed many times after it is written, usually by someone who has never seen it: a person or an agent who knows the language but not this code. When they cannot follow the code, they misread it or work around it, and later changes are built on that mistake.

So the code is better when that reader can:

- tell what a function or module is for from its name, what it needs from its inputs, and what it returns from its result;
- find the one place that owns the requirement they came to change;
- change it there without having to change much else.

The tests and the requirements you are given define what the code does. Every test passes before you start and after every change you keep. Change only production code and leave the tests as they are: their passing shows the behavior is unchanged.

## Review in this order

Judge the code against the four rules of simple design, in priority order:

1. It passes the tests.
2. It reveals its intention: names use the words of the requirements, and the purpose of each function, class or module is clear from its name.
3. It contains no duplication, including the same knowledge written twice in different forms.
4. It has the fewest elements the first three allow.

Linters and other automated code checks are evidence for this review, not a replacement for it.

## Make responsibilities visible through types

Where the language supports it, declare the types of parameters, results, stored state and dependencies when you first introduce them. Choose types that show what the code needs from its collaborators and preserve the full range of valid inputs. Let the language infer local types when their meaning is clear.

Use the words of the requirements to name types. Reuse an existing type when it expresses the same concept. Introduce a well-defined type when it distinguishes values that are easy to confuse, makes invalid combinations harder to express or gives a shared rule one home.

During review, ask which decisions each type leaves to its callers. If several callers unpack the same fields or repeat the same conversion, consider moving that decision to the unit that owns it. For example, a display that needs seconds remaining should be able to ask for that value without knowing how a timer is stored.

## What each unit does

For each unit (function, class or module) under review:

- Say what it does in one sentence, in the words of the requirements. A sentence such as "processes data" or "handles the request" is too vague to show what belongs together.
- List the requirements it handles, and which of them could change separately from the others.
- Ask: if one of those requirements changed while another stayed the same, would this unit change for both? If so, the unit may be worth splitting between them.
- Keep business decisions apart from orchestration (code that calls the other parts in order) and from adapters (code that deals with the outside world, such as parsing, storage, network and display).
- Keep knowledge that changes together in one place. Split code only when the split separates requirements that change independently.

A well-named unit that holds one requirement that changes independently makes the code's intention clearer. Rule 2 ranks above rule 4, so keep that unit even though it adds an element. Apply rule 4 only after you have decided where the splits go.

## Try the split

When the review finds a split that seems worth making, try the most promising one by making the change in the code. Thinking it through does not count as trying it.

Use the smallest change that shows the split:

- move a calculation, or a check of when a requirement applies, into its own function, named in the words of the requirements;
- separate orchestration or adapter code from a business decision;
- bring knowledge written in several places together into the one place that owns it.

Keep the split when the requirement becomes easier to find and change, and every test passes. Otherwise undo all of it. An undone split still counts as having tried.

When no split seems worth making, explain why the code in the unit belongs together.

## Making changes

Make one change at a time and run the tests after each. A refactor must not change what the code does, so if a test fails, the change broke something: undo it. When no change improves the code by the four rules, leave it as it is.

## What to return

For each unit under review:

- the one-sentence description of what it does, and the requirements it handles;
- the split you tried, or "none" and why its code belongs together;
- whether you kept or undid the split, and why;
- each other change you kept, with the rule of simple design it serves.

Then give the final test result. When nothing changed, return the review anyway, so the record shows it took place.
