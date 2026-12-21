# Glossary

Canonical source of agreed terminology and definitions for the firebreak repo.

Every term used in firebreak artifacts shapes downstream agent behavior. Misleading or value-laden terminology steers the model in unintended directions; even subtle priors (virtue, judgment, expectation) propagate through agentic reads. This document captures the agreed meaning of each term *and* the priors it activates in a context-empty agent reading it for the first time.

## Authoring principles

- Each entry names the term, gives a one-sentence agreed definition, and notes the LLM priors it activates (what a fresh agent would assume).
- Where a term loads a value judgment, state whether the loading is intended (e.g., "this term is intentionally value-loaded to signal X") or accidental and tolerated (e.g., "term is retained for historical reasons; downstream readers should weight the value-loading at zero").
- New terms enter the glossary when a spec or context asset introduces them. Asset authoring checks that newly-introduced terms have entries.
- Prefer renaming over annotating when a term is actively misleading and not yet load-bearing across the repo.

## Entries

### grilling technique

**Definition**: The one-question-at-a-time ambiguity-resolution capability of the `fbk-grilling` skill, used when a plan or design contains decisions the operator should make rather than the agent guessing at. Surfaces each decision with full natural-language context, the agent's recommendation, and the justification — then waits for the operator's answer and reflects it back before moving on.

**LLM priors activated**: "Grilling" signals adversarial questioning, which is partially intended — the technique is rigorous and surfaces ambiguity that inference would close. Risk: connotes hostile or aggressive register; the technique is structured and respectful, not confrontational. The reflect-back-to-confirm step is load-bearing and not implied by the name.

---

### durable-artifact discipline

**Definition**: The discipline governing the small curated set of git-tracked markdown that outlives a feature — the glossary, the decisions log, and the architecture/intent overview — as opposed to working files (plans in progress, reports, scratch) that do not outlive the work. Durable docs are updated in the feature branch and merge with the change; git co-location keeps them in sync. Not a memory system or wiki: no tooling, index, or install contract.

**LLM priors activated**: "Durable" signals persistence, intended. Risk: conflated with the cut project-memory wiki — this is plainer (just files plus an authoring habit) and deliberately lighter. "Discipline" signals a practice, not infrastructure.

---

### architecture/intent overview

**Definition**: A living, edited-in-place durable doc describing what a project is and how it works, now — kept to onboarding length, the doc a new human hire or a cold agent reads to come up to speed. Where sticky project intent lives; it is updated when intent shifts.

**LLM priors activated**: "Overview" signals breadth at low depth, intended (not exhaustive design documentation). Risk: confused with a release plan — a plan is release-scoped; the overview is project-scoped and durable.

---

### decisions log

**Definition**: A durable, chronological git-tracked file recording the *why* behind current choices — what was decided, the alternatives, the rationale, what it constrains. A new entry supersedes rather than rewriting an old one; superseded entries leave the file at a release and stay in git history.

**LLM priors activated**: "Log" signals chronological append, intended. Risk: read as a complete history — it holds current decisions only, and git history holds the rest.

---

### cross-model review

**Definition**: A second-opinion review of a document or code change by a different external model (e.g. Codex / GPT-5.5) through the `fbk-cross-model-review` skill. It produces candidate findings, not verified findings: the session reads each against its source before acting on it. Opt-in only — enabling it sends the reviewed content to the external third-party model. Configured via the `cross_model_review` object in `.claude/automation/config.json`.

**LLM priors activated**: "Cross-model" signals multi-model comparison, which is the intended reading. Risk: read as implying the external model's findings are lower-quality or should be down-weighted — they are ordinary candidate findings, held to the same verification bar. "Review" activates general review-process priors; the "candidate findings" qualification is load-bearing and distinguishes this from a verified quality verdict.

---

### rule

**Definition**: A practice for writing good code: the four rules of simple design, the guidance in Firebreak's skills and references, and good practice the agent already knows. What the software itself must do is a requirement.

**LLM priors activated**: "Rule" also reads as a business rule or a constraint the software enforces. Risk: read as what the code must do; in Firebreak that is always a requirement.

### requirement

**Definition**: Something the software being built must do, in the operator's terms. Each behavioural acceptance test checks one requirement through its examples, and its plan mark names it in the `requirement:` field.

**LLM priors activated**: "Requirement" suggests a formal requirements document. Risk: read as a long written specification; here a requirement is one plain-language statement the operator agreed, checked by one test.

### change detector

**Definition**: A test that fails when the code is changed in a way that keeps every agreed requirement true, for example an internal function renamed or a message nobody decided reworded. It costs upkeep on every correct change and catches no bug the requirements define. Test cleanup confirms one by running the test against a correct rewrite from its scoring kit.

**LLM priors activated**: "Detector" sounds useful, as if the test guards something; the name is intentionally ironic, since what it detects is change, not error. Risk: read as any test that fails after a code change; a test that fails because a requirement broke is doing its job.

### test cleanup

**Definition**: The standalone skill `fbk-test-cleanup`, which works on an existing project's tests one operator-chosen target at a time, as its own piece of work. It settles the requirements the code must meet from evidence (a document states it, something outside the target depends on it, or it guards safety or security) and asks the operator only when sources conflict; the tests are trimmed, strengthened where a plausible bug would escape, and merged, all checked against a scoring kit; the result is a test-only commit with a committed report at `.fbk/test-cleanup/<target>.md`, followed by tests-first commits for any production change the operator approves.

**LLM priors activated**: "Cleanup" reads as tidying style or formatting. Risk: read as cosmetic; it removes and rewrites tests and can add them, and every change carries run evidence.

### scoring kit

**Definition**: The set of small code changes test cleanup judges a suite with: wrong versions, each breaking one requirement in a way an implementer plausibly might, and correct rewrites, each keeping every requirement true while changing what no requirement fixes. A separate subagent writes it from the requirements and the production code alone, without seeing the tests, before any test changes, and the subagent that edits the tests never sees it, so the kit result measures the tests rather than serving as their target. Each change is applied only in a disposable copy of the project.

**LLM priors activated**: "Scoring" suggests a numeric grade; the kit gives a pass or fail per change, not a score. "Kit" suggests reusable tooling; it is rebuilt when the production code changes.

### build workflow

**Definition**: Firebreak's way to build a change, started with `/fbk-build` and driven by `fbk.py`: an interview, a plain-language list of behaviours the operator approves, one behavioural acceptance test per behaviour, then the code built against those tests one at a time with a refactor after each. It is Firebreak's form of spec-driven development (SDD): the approved list and the tests made from it are the spec, and the tests stay as its lasting record. Called the test-list flow up to 0.7.1.

**LLM priors activated**: "Build" suggests compiling or a CI build step, and "spec-driven development" suggests a long written specification document. Risk: read as either; the spec here is the approved list and its tests, and no separate specification document is kept.

### behavioural acceptance test

**Definition**: A test of one behaviour the operator approved, checked through examples of its requirement in terms the operator could read: given a starting state, when something happens, then an observable result. The examples show the requirement's boundaries and a typical case or two. It goes through the real interface of the function or module that owns the requirement and asserts only what the examples state. In the build workflow these tests are the plan for a change and its lasting record.

**LLM priors activated**: "Acceptance test" suggests a slow end-to-end test through the user interface. Risk: read as a test level; it names what the test is evidence of, an approved behaviour, and most are fast tests of one owner.

### plan mark

**Definition**: The block of comment lines, in the language's own comment style, that starts `fbk:planned` and sits directly above a planned test. It gives the test's name, its requirement, one `example` line for each example the test checks, the source in the request or a recorded answer, the owner, and the action (`add`, `change`, `remove` or `protect`). `fbk.py` reads plan marks as text and fingerprints them at approval.

**LLM priors activated**: "Mark" suggests a test-framework marker or decorator. Risk: read as something the test runner interprets; a plan mark is a comment that only `fbk.py` and readers use.

### acceptance label

**Definition**: What a plan mark becomes when its plan finishes: a comment block starting `fbk:acceptance` that keeps the test's name, requirement and example. Later plans leave a labelled test alone unless they change or remove it, in which case a new plan mark goes directly above the label.

**LLM priors activated**: "Label" signals a passive tag, intended. Risk: read as a claim that the test was accepted by a review; it records that the operator approved the example.

### owner (of a requirement)

**Definition**: The function or module that already does the job a requirement concerns, found by what it does as well as by its name during the plan step's survey. A requirement extends or changes its owner; a new owner is planned only when no existing one fits, and the plan states why. Tests are grouped into build tasks by owner.

**LLM priors activated**: "Owner" suggests a person or team responsible for code. Here it is a place in the code.

### protective test

**Definition**: A test the plan adds to guard existing behaviour that the change puts at risk and that no existing test covers. It is marked `protect`, takes no source because the request did not ask for the behaviour, and passes before the change is built.

**LLM priors activated**: "Protective" signals guarding against regressions, intended. Risk: read as licence to add tests for all untested behaviour; it covers only behaviour in an owner the change alters.

### final refactor

**Definition**: The refactor of the whole change after its last test passes, following the same refactor guide as the refactor after each test. A fresh subagent does it by default. Called the "tidy-up" before 0.7.0; the tool's `--tidy` flag keeps that name.

**LLM priors activated**: "Final" signals the last step before the report, intended. "Refactor" carries the prior of structure-only change, intended: behaviour and tests stay as they are.

### plugin and marketplace

**Definition**: Terms from Claude Code that Codex, Copilot CLI and Devin also use. A plugin is a folder of skills and support files that the agent installs, updates and removes; Firebreak's plugin is the `assets/` folder, named `firebreak`. A marketplace is a catalog of plugins in a git repository; this repository is the `firebreak-ai` marketplace, so Firebreak installs as `firebreak@firebreak-ai`. Firebreak's skills reach the plugin's other files by paths relative to their own folder.

**LLM priors activated**: "Plugin" signals an optional add-on to a host program, intended. "Marketplace" suggests buying and selling; here it is only a catalog file, with nothing for sale.
