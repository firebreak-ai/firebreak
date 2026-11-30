"""The test-list tool, driven as an agent drives it: through its commands, in a project that is not Python.

The project under test is a shell program with a shell test file. A test is one `check` line; a planned test is
held back by the word `skip` in front of it, which stands for a test framework's own way of skipping."""
import datetime
import json
import os
import re
import subprocess
import sys

import pytest

TOOL = __file__.replace("tests/test_testplan.py", "testplan.py")
CHECK = "sh tests/app_test.sh"

REQUEST = "Add a `double` command. double 2 prints 4. The `greet` command now prints Hello, not Hi.\n"

APP = 'greet() { echo Hi; }\nshout() { echo "$1" | tr a-z A-Z; }\n'
HELLO = APP.replace("echo Hi", "echo Hello")
DOUBLE = HELLO + 'double() { echo $(($1 * 2)); }\n'

HEAD = '''. ./app.sh
fail=0
check() { [ "$2" = "$3" ] || { echo "FAIL $1: got $2, want $3"; fail=1; }; }
skip() { :; }
'''
TAIL = "exit $fail\n"

EXISTING = HEAD + '''check test_greet_says_hi "$(greet)" Hi
check test_old_alias "$(greet | wc -w | tr -d ' ')" 1
check test_shout "$(shout a)" A
''' + TAIL

REMOVE = '''# fbk:planned
# test: test_old_alias
# action: remove
# rule: greet prints Hello
# example: greet prints one word.
# source: request: now prints Hello, not Hi
# reason: it only repeats the greeting test
check test_old_alias "$(greet | wc -w | tr -d ' ')" 1
'''

PLANNED = HEAD + '''# fbk:planned
# test: test_greet_says_hi
# action: change
# rule: greet prints Hello
# example: greet prints Hello.
# source: request: The `greet` command now prints Hello
# owner: app.greet
# was: greet prints Hi
# reason: the request changes the greeting
check test_greet_says_hi "$(greet)" Hi
''' + REMOVE + '''# fbk:planned
# test: test_shout
# action: protect
# rule: shout is unchanged
# example: shout a gives A.
# owner: app.shout
check test_shout "$(shout a)" A
# fbk:planned
# test: test_double_two
# rule: double doubles a number
# example: double 2 gives 4.
# source: request: double 2 prints 4
# owner: app.double
# new_owner: nothing in app does arithmetic
skip check test_double_two "$(double 2 2>/dev/null)" 4
# fbk:planned
# test: test_double_zero
# rule: double doubles a number
# example: double 0 gives 0.
# source: answer: 1
# owner: app.double
skip check test_double_zero "$(double 0 2>/dev/null)" 0
''' + TAIL

# The test author's work: the changed test now expects Hello and is held back like the new ones.
BODIES = PLANNED.replace('check test_greet_says_hi "$(greet)" Hi', 'skip check test_greet_says_hi "$(greet)" Hello')


def reached(text, *names):
    """The test file after the session removes the skip of each named test."""
    for name in names:
        text = text.replace(f"skip check {name} ", f"check {name} ")
    return text


class Project:
    def __init__(self, root):
        self.root = root
        (root / "tests").mkdir()
        self.app(APP)
        self.tests(EXISTING)
        (root / "request.md").write_text(REQUEST)

    def app(self, text):
        (self.root / "app.sh").write_text(text)

    def tests(self, text):
        (self.root / "tests" / "app_test.sh").write_text(text)

    def test_text(self):
        return (self.root / "tests" / "app_test.sh").read_text()

    def run(self, *args):
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.root / "claude-config")}  # never the real session logs
        return subprocess.run([sys.executable, TOOL, "--root", str(self.root), *args], capture_output=True, text=True, env=env)

    def ok(self, *args):
        done = self.run(*args)
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout

    def refused(self, *args):
        done = self.run(*args)
        assert done.returncode == 1, done.stdout + done.stderr
        return done.stderr

    def planned(self, bodies="author"):
        self.ok("init", "--request", str(self.root / "request.md"), "--bodies", bodies, "--check", CHECK)
        self.ok("answer", "What does double 0 give?", "0")
        self.tests(PLANNED)
        return self

    def approved(self, bodies="author"):
        self.planned(bodies)
        self.ok("approve", "--reason", "looks right")
        return self


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)


def test_printout_groups_the_plan_by_rule_and_shows_each_kind(project):
    project.planned().ok("park", "A triple command")
    plan = project.ok("plan")
    assert "2 rules; 2 new tests, 1 existing tests to change, 1 to remove, 1 protecting existing behaviour." in plan
    assert "## double doubles a number" in plan and "## Protecting existing behaviour" in plan
    assert "**New test:** double 2 gives 4." in plan
    assert "Today it says: greet prints Hi" in plan and "Why: it only repeats the greeting test" in plan
    assert "new; no existing owner fits because: nothing in app does arithmetic" in plan
    assert "From your answer 1" in plan and "What does double 0 give? — **0**" in plan
    assert "- A triple command" in plan


@pytest.mark.parametrize("comment", ["// {}", "-- {}", " * {}", "/* {} */", "<!-- {} -->", "    # {}"])
def test_a_mark_is_read_in_any_comment_style(project, comment):
    project.ok("init", "--request", str(project.root / "request.md"), "--check", CHECK)
    mark = ["fbk:planned", "test: adds two", "rule: double doubles a number", "example: double 2 gives 4.",
            "source: request: double 2 prints 4", "owner: app.double"]
    (project.root / "tests" / "other.test").write_text("\n".join(comment.format(line) for line in mark) + "\nsome test code\n")
    plan = project.ok("plan")
    assert "**New test:** double 2 gives 4." in plan and "`tests/other.test::adds two`" in plan
    assert 'From the request: "double 2 prints 4"' in plan and "Goes through: `app.double`" in plan


@pytest.mark.parametrize("old, new, complaint", [
    ("request: double 2 prints 4", "request: double 3 prints 6", "not in the request"),
    ("answer: 1", "answer: 7", "names answer 7"),
    ("# source: answer: 1\n", "", "needs `source`"),
    ("# reason: it only repeats the greeting test\n", "", "needs `reason`"),
    ("# example: double 0 gives 0.\n", "", "needs `example`"),
    ("# owner: app.shout\n", "", "needs `owner`"),
    ("# test: test_double_zero\n", "", "needs `test`"),
    ("# test: test_double_zero\n", "# test: test_double_two\n", "two marks name this test"),
    ("# action: protect\n", "# action: guard\n", "action must be one of"),
])
def test_a_plan_entry_missing_what_the_operator_must_see_is_refused(project, old, new, complaint):
    project.planned().tests(PLANNED.replace(old, new))
    assert complaint in project.refused("plan")
    assert complaint in project.refused("approve", "--reason", "ok")


def test_each_step_must_pass_and_be_reviewed_and_finish_leaves_the_lasting_labels(project):
    project.approved()
    project.tests(BODIES)
    project.ok("lock")
    assert "Task 1: app.greet" in project.ok("tasks") and "Task 2: app.double" in project.ok("tasks")
    assert "Next test: `tests/app_test.sh::test_greet_says_hi`" in project.ok("next", "1")
    project.tests(reached(BODIES, "test_greet_says_hi"))
    assert "must pass" in project.refused("next", "1", "--review", "done")  # greet still says Hi
    project.app(HELLO)
    assert "--review" in project.refused("next", "1")
    assert "Task 1 is complete" in project.ok("next", "1", "--review", "one line changed; nothing to tidy")
    project.ok("next", "2")
    project.app(DOUBLE)
    project.tests(reached(BODIES, "test_greet_says_hi", "test_double_two"))
    assert "Next test: `tests/app_test.sh::test_double_zero`" in project.ok("next", "2", "--review", "double is one expression")
    project.tests(reached(BODIES, "test_greet_says_hi", "test_double_two", "test_double_zero"))
    project.ok("next", "2", "--review", "covered by the same expression")
    assert "test_old_alias" in project.refused("finish")
    project.tests(project.test_text().replace(REMOVE, ""))
    assert "Finished" in project.ok("finish")
    finished = project.test_text()
    assert "fbk:planned" not in finished and finished.count("# fbk:acceptance\n") == 4
    assert ('# fbk:acceptance\n# test: test_double_two\n# rule: double doubles a number\n# example: double 2 gives 4.\n'
            'check test_double_two') in finished
    assert "source:" not in finished and "owner:" not in finished


def test_a_rule_shown_by_several_cases_keeps_every_case_from_the_plan_to_the_label(project):
    cases = "# example: double 2 gives 4.\n# example: double 3 gives 6.\n"
    planned = PLANNED.replace("# example: double 2 gives 4.\n", cases)
    project.planned().tests(planned)
    assert "- **New test**, checking each case:\n  - double 2 gives 4.\n  - double 3 gives 6." in project.ok("plan")
    project.ok("approve", "--reason", "looks right")
    bodies = planned.replace('check test_greet_says_hi "$(greet)" Hi', 'skip check test_greet_says_hi "$(greet)" Hello')
    bodies = bodies.replace('"$(double 2 2>/dev/null)" 4', '"$(double 2 2>/dev/null) $(double 3 2>/dev/null)" "4 6"')
    project.tests(bodies)
    project.ok("lock")
    assert "  - Example: double 2 gives 4.\n  - Example: double 3 gives 6." in project.ok("brief", "2")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(bodies, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "one line changed")
    assert "  Example: double 2 gives 4.\n  Example: double 3 gives 6." in project.ok("next", "2")
    project.app(DOUBLE)
    project.tests(reached(bodies, "test_greet_says_hi", "test_double_two"))
    project.ok("next", "2", "--review", "double is one expression")
    project.tests(reached(bodies, "test_greet_says_hi", "test_double_two", "test_double_zero"))
    project.ok("next", "2", "--review", "nothing to tidy")
    project.tests(project.test_text().replace(REMOVE, ""))
    project.ok("finish")
    assert "# rule: double doubles a number\n" + cases + "check test_double_two" in project.test_text()


def test_a_finished_plan_keeps_its_request_and_leaves_nothing_for_the_next(project):
    project.approved()
    project.tests(BODIES)
    project.ok("lock")
    folder = project.root / ".fbk" / "testplan"
    assert (folder / ".gitignore").read_text() == "*\n"
    assert "Abandoned" in project.ok("finish", "--abandon")
    record, = folder.glob("finished-*.json")
    assert json.loads(record.read_text())["request"] == REQUEST
    assert {p.name for p in folder.iterdir()} == {".gitignore", record.name, record.stem + "-retrospective.md"}


def test_tests_of_a_finished_plan_stay_out_of_the_next_plan_and_a_changed_one_replaces_its_label(project):
    project.approved("implementer")
    project.ok("next", "1")
    project.app(DOUBLE)
    project.tests(reached(BODIES, "test_greet_says_hi", "test_double_two", "test_double_zero"))
    project.ok("next", "1", "--review", "tidy")
    project.ok("next", "2")
    project.ok("next", "2", "--review", "tidy")
    project.ok("next", "2", "--review", "tidy")
    project.refused("finish")
    project.tests(project.test_text().replace(REMOVE, ""))
    project.ok("finish")
    project.ok("init", "--request", str(project.root / "request.md"), "--bodies", "implementer", "--check", CHECK)
    assert "0 new tests, 0 existing tests to change" in project.ok("plan")
    again = ("# fbk:planned\n# test: test_shout\n# action: change\n# rule: shout is louder\n# example: shout a gives A!\n"
             "# source: request: double 2 prints 4\n# owner: app.shout\n# was: shout a gives A\n# reason: a new request\n")
    project.tests(project.test_text().replace("# fbk:acceptance\n# test: test_shout\n", again + "# fbk:acceptance\n# test: test_shout\n"))
    project.ok("approve", "--reason", "ok")
    project.ok("next", "1")
    project.ok("next", "1", "--review", "tidy")
    project.ok("finish")
    relabelled = project.test_text()
    assert relabelled.count("# test: test_shout\n") == 1 and "# rule: shout is louder\n" in relabelled
    assert "shout is unchanged" not in relabelled


def test_a_locked_test_file_may_lose_a_skip_and_nothing_else(project):
    project.approved()
    project.tests(BODIES)
    project.ok("lock")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi").replace('"$(double 2 2>/dev/null)" 4', '"$(double 2 2>/dev/null)" 5'))
    assert "Locked test files changed beyond removing a skip: tests/app_test.sh" in project.refused("next", "1", "--review", "tidy")
    project.tests(reached(BODIES, "test_greet_says_hi"))
    assert "Task 1 is complete" in project.ok("next", "1", "--review", "tidy")


def test_a_plan_changed_after_approval_stops_lock_and_steps(project):
    project.approved()
    extra = "# fbk:planned\n# test: test_extra\n# rule: extra\n# example: Unapproved.\n# source: request: double 2 prints 4\n# owner: app.double\n"
    project.tests(BODIES.replace(TAIL, extra + TAIL))
    assert "differs from the one the operator approved" in project.refused("lock")
    assert "differs from the one the operator approved" in project.refused("next", "1")


def test_when_the_implementer_writes_bodies_there_is_no_lock_but_the_plan_still_holds(project):
    project.approved("implementer")
    assert "no lock" in project.refused("lock")
    assert "write its body" in project.ok("next", "1")
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.app(HELLO)
    assert "Task 1 is complete" in project.ok("next", "1", "--review", "tidy")
    project.tests(project.test_text().replace("double 0 gives 0", "double 0 gives nothing"))
    assert "differs from the one the operator approved" in project.refused("next", "2")


def test_approval_needs_the_existing_suite_to_pass(project):
    project.planned().app(APP.replace("tr a-z A-Z", "cat"))
    assert "must pass with the planned tests skipped" in project.refused("approve", "--reason", "ok")


def test_a_skeleton_test_forms_the_first_task(project):
    project.planned().tests(PLANNED.replace("# source: answer: 1\n", "# source: answer: 1\n# skeleton: true\n"))
    tasks = project.ok("tasks")
    assert tasks.index("test_double_zero") < tasks.index("test_greet_says_hi")


LINT = "grep -n TODO app.sh /dev/null | sed 's/$/ todo left in code/'"


def test_a_step_that_adds_lint_findings_is_refused_until_they_are_gone(project):
    project.app(APP + "# TODO\n")
    project.ok("init", "--request", str(project.root / "request.md"), "--bodies", "implementer", "--check", CHECK,
               "--lint", f"sh -c \"{LINT}\"")
    project.ok("answer", "What does double 0 give?", "0")
    project.tests(PLANNED)
    project.ok("approve", "--reason", "ok")
    project.ok("next", "1")
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.app(HELLO + "# TODO\n# TODO\n")
    refusal = project.refused("next", "1", "--review", "tidy")
    assert "2 findings against 1 when the plan started" in refusal and "app.sh:4:" in refusal
    project.app(HELLO + "# TODO\n")
    assert "Task 1 is complete" in project.ok("next", "1", "--review", "tidy")


def test_every_step_is_checked_against_the_whole_suite(project):
    project.approved("implementer")
    project.ok("next", "2")
    project.app(DOUBLE.replace("echo Hello", "echo Hi").replace("tr a-z A-Z", "cat"))  # double works, shout breaks
    project.tests(reached(PLANNED, "test_double_two"))
    refusal = project.refused("next", "2", "--review", "tidy")
    assert "The suite must pass before the next test's turn" in refusal and "FAIL test_shout" in refusal


def test_one_session_writes_its_own_test_bodies_and_status_says_so(project):
    assert "--bodies implementer" in project.refused("init", "--request", str(project.root / "request.md"), "--session", "one", "--bodies", "author", "--check", CHECK)
    project.ok("init", "--request", str(project.root / "request.md"), "--session", "one", "--check", CHECK)
    status = project.ok("status")
    assert "this one session, with no subagents" in status and "Bodies written by: the implementer" in status
    assert "Final refactor by: this session" in status


def test_one_session_can_hand_the_final_refactor_to_a_fresh_subagent(project):
    project.ok("init", "--request", str(project.root / "request.md"), "--session", "one", "--tidy", "agent", "--check", CHECK)
    status = project.ok("status")
    assert "Work done by: this one session\n" in status and "Final refactor by: a fresh subagent" in status


DOUBLE_FOUR = ('# fbk:planned\n# test: test_double_four\n# rule: double doubles a number\n# example: double 4 gives 8.\n'
               '# source: request: double 2 prints 4\n# owner: app.double\nskip check test_double_four "$(double 4 2>/dev/null)" 8\n')


def test_an_approved_plan_can_be_amended_mid_build_except_for_tests_already_reached(project):
    project.approved("implementer")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")
    built = project.test_text()
    project.tests(built.replace("example: greet prints Hello.", "example: greet prints Hello!"))
    assert "already had their turn" in project.refused("approve", "--reason", "ok")
    project.tests(built.replace(TAIL, DOUBLE_FOUR + TAIL))
    assert "- Added: `tests/app_test.sh::test_double_four`" in project.ok("plan")
    assert "task numbers may have moved" in project.ok("approve", "--reason", "add double 4")
    assert "Nothing has changed." in project.ok("plan")
    project.ok("next", "2")
    project.app(DOUBLE)
    project.tests(reached(built.replace(TAIL, DOUBLE_FOUR + TAIL), "test_double_two", "test_double_zero"))
    project.ok("next", "2", "--review", "tidy")
    assert "Next test: `tests/app_test.sh::test_double_four`" in project.ok("next", "2", "--review", "tidy")


def test_an_amendment_to_locked_tests_needs_a_new_lock(project):
    project.approved()
    project.tests(BODIES)
    project.ok("lock")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")
    project.tests(project.test_text().replace(TAIL, DOUBLE_FOUR + TAIL))
    assert "bodies of the added and changed tests" in project.ok("approve", "--reason", "add double 4")
    assert "not locked yet" in project.refused("next", "2")
    project.ok("lock")
    assert "Next test: `tests/app_test.sh::test_double_two`" in project.ok("next", "2")


def test_the_retrospective_logs_each_refusal_and_is_kept_when_the_plan_ends(project):
    project.planned()
    folder = project.root / ".fbk" / "testplan"
    (folder / "retrospective.md").write_text((folder / "retrospective.md").read_text() + "- the operator renamed the rule\n")
    project.refused("next", "1")
    project.ok("finish", "--abandon")
    kept, = folder.glob("finished-*-retrospective.md")
    text = kept.read_text()
    assert "## Summary" in text and "- the operator renamed the rule\n" in text
    assert "`testplan.py next` refused: The operator has not approved the plan" in text
    assert "## Session facts" in text and "No session logs found" in text
    project.ok("init", "--request", str(project.root / "request.md"), "--check", CHECK)
    assert "the operator renamed" not in (folder / "retrospective.md").read_text()


def session_log(*records):
    return "\n".join(json.dumps(r) for r in records) + "\nnot json\n"


def test_the_finish_adds_facts_read_from_the_session_logs_of_the_plan(project):
    project.planned()
    at = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    reply = {"type": "assistant", "timestamp": at, "message": {"id": "m1", "model": "claude-x", "usage": {
        "input_tokens": 10, "cache_read_input_tokens": 90, "output_tokens": 5},
        "content": [{"type": "tool_use", "id": "t1", "name": "Bash"}, {"type": "tool_use", "id": "t2", "name": "Edit"}]}}
    failed = {"type": "user", "timestamp": at, "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "Exit code 2\nmore"},
        {"type": "tool_result", "tool_use_id": "t2", "is_error": True, "content": "The user doesn't want to proceed with this tool use."}]}}
    others = [{"type": "user", "timestamp": at, "message": {"content": "[Request interrupted by user]"}},
              {"type": "system", "subtype": "compact_boundary", "timestamp": at},
              {"type": "system", "subtype": "compact_boundary", "timestamp": "2000-01-01T00:00:00Z"}]
    logs = project.root / "claude-config" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project.root.resolve()))
    (logs / "s1" / "subagents").mkdir(parents=True)
    (logs / "s1.jsonl").write_text(session_log(reply, reply, failed, *others))
    (logs / "s1" / "subagents" / "agent-a.jsonl").write_text(session_log(reply | {"message": reply["message"] | {"id": "m2"}}))
    project.ok("finish", "--abandon")
    text, = [p.read_text() for p in (project.root / ".fbk" / "testplan").glob("finished-*-retrospective.md")]
    assert "- Sessions: 1; subagents: 1" in text
    assert "- Tokens, claude-x: 200 in, 10 out" in text
    assert "- Compactions: 1; operator interruptions: 1; tool calls the operator rejected: 1" in text
    assert "- Failed tool calls: 1\n" in text and "Bash: Exit code 2\n" in text
    assert "- Log lines that could not be read: 2" in text
