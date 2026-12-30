"""The build workflow's script, fbk.py, driven as an agent drives it: through its commands, in a project that is not Python.

The project under test is a shell program with a shell test file. A test is one `check` line; a planned test is
held back by the word `skip` in front of it, which stands for a test framework's own way of skipping.

The tool's messages and printouts may be worded and laid out any way, so these tests look for the information a
printout must carry (test names, examples, numbers) rather than its sentences, and compare two printouts where a
setting must show."""
import collections
import datetime
import json
import os
import re
import subprocess
import sys

import pytest

TOOL = __file__.replace("tests/test_fbk.py", "fbk.py")
CHECK = "sh tests/app_test.sh"
FILE = "tests/app_test.sh"

# Odd spacing on purpose: the request is kept word for word.
REQUEST = "Add a `double` command.  double 2 prints 4.\n\tThe `greet` command now prints Hello, not Hi.  \n"

APP = 'greet() { echo Hi; }\nshout() { echo "$1" | tr a-z A-Z; }\n'
HELLO = APP.replace("echo Hi", "echo Hello")
DOUBLE = HELLO + 'double() { echo $(($1 * 2)); }\n'
BROKEN_SHOUT = "tr a-z A-Z", "cat"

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
# requirement: greet prints Hello
# example: greet prints one word.
# source: request: now prints Hello, not Hi
# reason: it only repeats the greeting test
check test_old_alias "$(greet | wc -w | tr -d ' ')" 1
'''

DOUBLE_ZERO = '''# fbk:planned
# test: test_double_zero
# requirement: double doubles a number
# example: double 0 gives 0.
# source: answer: 1
# owner: app.double
skip check test_double_zero "$(double 0 2>/dev/null)" 0
'''

PLANNED = HEAD + '''# fbk:planned
# test: test_greet_says_hi
# action: change
# requirement: greet prints Hello
# example: greet prints Hello.
# source: request: The `greet` command now prints Hello
# owner: app.greet
# was: greet prints Hi
# reason: the request changes the greeting
check test_greet_says_hi "$(greet)" Hi
''' + REMOVE + '''# fbk:planned
# test: test_shout
# action: protect
# requirement: shout is unchanged
# example: shout a gives A.
# owner: app.shout
check test_shout "$(shout a)" A
# fbk:planned
# test: test_double_two
# requirement: double doubles a number
# example: double 2 gives 4.
# example: double 3 gives 6.
# source: request: double 2 prints 4
# owner: app.double
# new_owner: nothing in app does arithmetic
skip check test_double_two "$(double 2 2>/dev/null) $(double 3 2>/dev/null)" "4 6"
''' + DOUBLE_ZERO + TAIL

# The test author's work: the changed test now expects Hello and is held back like the new ones.
BODIES = PLANNED.replace('check test_greet_says_hi "$(greet)" Hi', 'skip check test_greet_says_hi "$(greet)" Hello')
STEPPED = ("test_greet_says_hi", "test_double_two", "test_double_zero")

# The test file once the build has reached every test, the test marked for removal is gone and the plan is finished.
FINISHED = HEAD + '''# fbk:acceptance
# test: test_greet_says_hi
# requirement: greet prints Hello
# example: greet prints Hello.
check test_greet_says_hi "$(greet)" Hello
# fbk:acceptance
# test: test_shout
# requirement: shout is unchanged
# example: shout a gives A.
check test_shout "$(shout a)" A
# fbk:acceptance
# test: test_double_two
# requirement: double doubles a number
# example: double 2 gives 4.
# example: double 3 gives 6.
check test_double_two "$(double 2 2>/dev/null) $(double 3 2>/dev/null)" "4 6"
# fbk:acceptance
# test: test_double_zero
# requirement: double doubles a number
# example: double 0 gives 0.
check test_double_zero "$(double 0 2>/dev/null)" 0
''' + TAIL

DOUBLE_FOUR = ('# fbk:planned\n# test: test_double_four\n# requirement: double doubles a number\n# example: double 4 gives 8.\n'
               '# source: request: double 2 prints 4\n# owner: app.double\nskip check test_double_four "$(double 4 2>/dev/null)" 8\n')

# A linter over the production code: one `path:line:` line per TODO. The plan starts with 4 findings, all in notes.txt.
LINT = "grep -n TODO app.sh notes.txt"
LINT_ON_STDERR = f"sh -c '{LINT} >&2'"  # as cargo clippy prints its findings
NOTES = "TODO one\nTODO two\nTODO three\nTODO four\n"


def reached(text, *names):
    """The test file after the session removes the skip of each named test."""
    for name in names:
        text = text.replace(f"skip check {name} ", f"check {name} ")
    return text


def mark(comment="# {}", kind="planned", **fields):
    """A mark in the given comment style; a list value gives one line per item."""
    lines = [f"fbk:{kind}"] + [f"{name}: {v}" for name, value in fields.items()
                                for v in (value if isinstance(value, list) else [value])]
    return "".join(comment.format(line) + "\n" for line in lines)


def numbers(text):
    """Every whole number in the text, with any punctuation after it; a decimal or a thousands group is not one."""
    return set(re.findall(r"(?<!\d)(?<!\d[.,])\d+(?!\d|[.,]\d)", text))


def strings(value):
    """Every string inside a JSON value."""
    if isinstance(value, str):
        return [value]
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [s for item in items for s in strings(item)]


class Project:
    def __init__(self, root):
        self.root = root
        self.removal = True  # whether the plan marks a test for removal
        self.folder = root / ".fbk" / "build"
        (root / "tests").mkdir(parents=True)
        self.app(APP)
        self.tests(EXISTING)
        (root / "request.md").write_text(REQUEST)

    def app(self, text):
        (self.root / "app.sh").write_text(text)

    def tests(self, text, name=FILE):
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text)

    def test_text(self):
        return (self.root / FILE).read_text()

    def run(self, *args, env=None):
        env = env or {**os.environ, "CLAUDE_CONFIG_DIR": str(self.root / "claude-config")}  # never the real session logs
        return subprocess.run([sys.executable, TOOL, "--root", str(self.root), *args], capture_output=True, text=True, env=env)

    def ok(self, *args, env=None):
        done = self.run(*args, env=env)
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout

    def snapshot(self):
        """Every file the tool or the session could touch, apart from the retrospective, which logs each refusal."""
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and p.name != "retrospective.md" and "claude-config" not in p.relative_to(self.root).parts}

    def retrospective(self):
        path = self.folder / "retrospective.md"
        return path.read_text() if path.is_file() else None

    def refused(self, *args, records=False):
        """Run a command that must be refused: non-zero exit, a reason on standard error, no recorded state changed,
        and, while a plan is open, one line in the retrospective's log naming the command and the refusal."""
        log, before = self.retrospective(), self.snapshot()
        done = self.run(*args)
        assert done.returncode != 0, done.stdout + done.stderr
        assert done.stderr.strip(), done.stdout
        if not records:
            assert self.snapshot() == before
        if log is not None:
            added = collections.Counter(self.retrospective().splitlines()) - collections.Counter(log.splitlines())
            assert len(list(added.elements())) == 1, added
            line, = added
            reasons = [text.strip()[-20:] for text in done.stderr.splitlines() if text.strip()]
            assert args[0] in line and any(reason in line for reason in reasons), (line, done.stderr)
        return done.stderr

    def init(self, *options, bodies=None):
        args = ["init", "--request", str(self.root / "request.md"), "--check", CHECK, *options]
        if bodies == "author":
            args.extend(["--session", "agents"])
        self.ok(*args, *(["--bodies", bodies] if bodies else []))
        return self

    def planned(self, bodies="author", *options):
        self.init(*options, bodies=bodies)
        self.ok("answer", "What does double 0 give?", "0")
        self.tests(self.planned_text(PLANNED))
        return self

    def planned_text(self, text):
        return text if self.removal else text.replace(REMOVE, "")

    def approved(self, bodies="author", *options):
        self.planned(bodies, *options)
        self.ok("approve", "--reason", "looks right")
        return self

    def built(self, bodies="author", *options, last_review=True):
        """The build has reached and reviewed every planned test; only the test marked for removal stands in the way."""
        self.approved(bodies, *options)
        bodies_text = self.planned_text(BODIES)
        if bodies == "author":
            self.tests(bodies_text)
            self.ok("lock")
        self.ok("next", "1")
        self.app(HELLO)
        self.tests(reached(bodies_text, "test_greet_says_hi"))
        self.ok("next", "1", "--review", "one line changed")
        self.ok("next", "2")
        self.app(DOUBLE)
        self.tests(reached(bodies_text, *STEPPED[:2]))
        self.ok("next", "2", "--review", "double is one expression")
        self.tests(reached(bodies_text, *STEPPED))
        if last_review:
            self.ok("next", "2", "--review", "nothing to tidy")
        return self

    def without_removed(self):
        self.tests(self.test_text().replace(REMOVE, ""))
        return self

    def status(self):
        return self.ok("status")

    def facts(self):
        text, = [p.read_text() for p in self.folder.glob("finished-*-retrospective.md")]
        return text.split("## Session facts", 1)[1]


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path / "my_app.v2")  # a project path with characters the session-log folder name replaces


def assert_finished_record(project):
    record, = project.folder.glob("finished-*.json")
    assert {p.name for p in project.folder.iterdir()} == {".gitignore", record.name, record.stem + "-retrospective.md"}
    assert "*" in (project.folder / ".gitignore").read_text().split()
    assert REQUEST in strings(json.loads(record.read_text()))


# ---------- plan marks ----------

@pytest.mark.parametrize("comment", ["// {}", "-- {}", " * {}", "/* {} */", "<!-- {} -->", "    # {}"])
def test_a_mark_is_read_in_any_comment_style(project, comment):
    project.init()
    project.tests(mark(comment, test="adds two", requirement="double doubles a number", example="double 2 gives 4.",
                       source="request: double 2 prints 4", owner="app.double") + "some test code\n", "tests/other.test")
    plan = project.ok("plan")
    for shown in ("double doubles a number", "double 2 gives 4.", "tests/other.test", "adds two", "double 2 prints 4", "app.double"):
        assert shown in plan


@pytest.mark.parametrize("between", ["check test_x\n", "#\n"], ids=["code", "bare comment"])
def test_a_mark_ends_at_the_first_line_that_is_not_a_field(project, between):
    project.init()
    project.tests(mark(test="test_x", requirement="double doubles a number", example="double 2 gives 4.",
                       source="request: double 2 prints 4") + between + "# owner: app.double\n", "tests/other.test")
    refusal = project.refused("plan")
    assert "test_x" in refusal and "owner" in refusal


def test_only_a_line_holding_nothing_but_the_mark_word_starts_a_mark(project):
    project.init()
    project.tests(PLANNED.replace("# fbk:planned\n# test: test_double_zero", "# see fbk:planned below\n# test: test_double_zero"))
    plan = project.ok("plan")
    assert "test_double_two" in plan and "test_double_zero" not in plan and "double 0 gives 0." not in plan


# ---------- where marks are read ----------

def test_outside_git_marks_are_read_from_every_file_but_those_in_tool_and_dependency_folders(project):
    project.init()
    fields = dict(requirement="double doubles a number", example="double 2 gives 4.", source="request: double 2 prints 4", owner="app.double")
    project.tests(mark(test="test_seen", **fields), "lib/seen.test")
    hidden = [".git", ".fbk", ".claude", "node_modules", ".venv", "venv", "__pycache__"]
    for folder in hidden:
        project.tests(mark(test=f"test_in{folder.replace('.', '_')}", **fields), f"pkg/{folder}/hidden.test")
    plan = project.ok("plan")
    assert "test_seen" in plan and "test_in" not in plan


def test_in_a_git_repository_marks_are_read_from_files_git_tracks_or_would_track(project):
    subprocess.run(["git", "init", "-q", str(project.root)], check=True)
    project.init()
    fields = dict(requirement="double doubles a number", example="double 2 gives 4.", source="request: double 2 prints 4", owner="app.double")
    project.tests("ignored/\n", ".gitignore")
    project.tests(mark(test="test_tracked", **fields), "tests/tracked.test")
    subprocess.run(["git", "-C", str(project.root), "add", "tests/tracked.test"], check=True)
    project.tests(mark(test="test_untracked", **fields), "tests/untracked.test")
    project.tests(mark(test="test_ignored", **fields), "ignored/ignored.test")
    plan = project.ok("plan")
    assert "test_tracked" in plan and "test_untracked" in plan and "test_ignored" not in plan


def test_test_globs_limit_the_files_read_and_may_name_files_written_after_init(project):
    project.init("--tests", "tests/*.test", "spec/new.test")
    fields = dict(requirement="double doubles a number", example="double 2 gives 4.", source="request: double 2 prints 4", owner="app.double")
    project.tests(mark(test="test_globbed", **fields), "tests/a.test")
    project.tests(mark(test="test_named", **fields), "spec/new.test")
    project.tests(mark(test="test_elsewhere", **fields), "other/b.test")
    plan = project.ok("plan")
    assert "test_globbed" in plan and "test_named" in plan and "test_elsewhere" not in plan


def test_files_that_are_not_text_are_passed_over(project):
    project.planned()
    (project.root / "tests" / "data.bin").write_bytes(b"\x00\xff\xfe\x80 fbk:planned \x81\n")
    assert "test_double_two" in project.ok("plan")


# ---------- what a plan needs ----------

@pytest.mark.parametrize("old, new, named", [
    ("# action: protect\n", "# action: guard\n", ["test_shout", "action"]),
    ("# test: test_double_zero\n", "", [FILE, "test"]),
    ("# test: test_double_zero\n# requirement: double doubles a number\n", "# test: test_double_zero\n", ["test_double_zero", "requirement"]),
    ("# example: double 0 gives 0.\n", "", ["test_double_zero", "example"]),
    ("# owner: app.shout\n", "", ["test_shout", "owner"]),
    ("# reason: the request changes the greeting\n", "", ["test_greet_says_hi", "reason"]),
    ("# reason: it only repeats the greeting test\n", "", ["test_old_alias", "reason"]),
    ("# was: greet prints Hi\n", "", ["test_greet_says_hi", "was"]),
    ("# action: protect\n", "# action: protect\n# source: request: double 2 prints 4\n", ["test_shout", "source"]),
    ("# source: answer: 1\n", "", ["test_double_zero", "source"]),
    ("# source: request: now prints Hello, not Hi\n", "", ["test_old_alias", "source"]),
    ("# source: answer: 1\n", "# source: the operator said so\n", ["test_double_zero", "source"]),
    ("request: double 2 prints 4", "request: double 3 prints 6", ["test_double_two", "source"]),
    ("answer: 1", "answer: 2", ["test_double_zero", "source"]),
    ("# test: test_double_zero\n", "# test: test_double_two\n", ["test_double_two"]),
])
def test_a_mark_missing_or_misstating_what_the_plan_needs_is_refused(project, old, new, named):
    project.planned().tests(PLANNED.replace(old, new))
    for command in (["plan"], ["approve", "--reason", "ok"]):
        refusal = project.refused(*command)
        assert all(name in refusal for name in named), refusal


def test_a_quoted_source_matches_the_request_whatever_its_spacing_and_capitals(project):
    project.planned().tests(PLANNED.replace("request: double 2 prints 4", "request: DOUBLE  2\tPrints 4"))
    project.ok("plan")
    project.ok("approve", "--reason", "ok")


def test_a_plan_with_problems_is_printed_and_every_problem_named(project):
    project.planned().tests(PLANNED.replace("# owner: app.shout\n", "").replace("# was: greet prints Hi\n", ""))
    done = project.run("plan")
    assert done.returncode != 0 and "double 2 gives 4." in done.stdout
    assert "test_shout" in done.stderr and "owner" in done.stderr
    assert "test_greet_says_hi" in done.stderr and "was" in done.stderr


def test_approve_refuses_a_plan_with_no_marks(project):
    project.init()
    project.refused("approve", "--reason", "ok")


# ---------- starting a plan ----------

def test_init_keeps_a_retrospective_already_there(project):
    project.tests("# Retrospective\n\n## Summary\n\nwritten before the plan\n\n## Log\n", ".fbk/build/retrospective.md")
    project.init()
    assert "written before the plan" in project.retrospective()


def test_init_refuses_while_a_plan_is_open(project):
    project.init()
    project.refused("init", "--request", str(project.root / "request.md"), "--check", CHECK)


def test_a_plan_in_the_folder_used_before_0_7_2_carries_on_and_the_operator_is_told_to_rename_it(project):
    status = project.init().status()
    old = project.root / ".fbk" / "testplan"
    project.folder.rename(old)

    done = project.run("status")
    project.ok("answer", "Who is greeted?", "Everyone")

    assert done.returncode == 0, done.stderr
    assert done.stdout == status
    assert ".fbk/testplan" in done.stderr and ".fbk/build" in done.stderr
    assert "Everyone" in json.dumps(json.loads((old / "plan.json").read_text()))
    assert not project.folder.exists()


def test_one_session_cannot_have_bodies_written_by_a_separate_author(project):
    project.refused("init", "--request", str(project.root / "request.md"), "--session", "one", "--bodies", "author", "--check", CHECK)


@pytest.mark.parametrize("command", [["answer", "q", "a"], ["plan"], ["next", "1"], ["finish"]])
def test_commands_refuse_when_no_plan_is_open(project, command):
    project.refused(*command)


def status_after_init(project, *options):
    project.init(*options)
    status = project.status()
    project.ok("finish", "--abandon")
    return status


@pytest.mark.parametrize("given, defaults", [
    ([], ["--session", "one", "--bodies", "implementer", "--tidy", "agent"]),
    (["--session", "agents"], ["--session", "agents", "--bodies", "author", "--tidy", "agent"]),
    (["--session", "one"], ["--session", "one", "--bodies", "implementer", "--tidy", "agent"]),
])
def test_who_does_what_by_default(project, given, defaults):
    assert status_after_init(project, *given) == status_after_init(project, *defaults)


@pytest.mark.parametrize("one, other", [
    (["--session", "agents", "--bodies", "implementer", "--tidy", "agent"], ["--session", "one", "--tidy", "agent"]),
    (["--session", "one", "--tidy", "self"], ["--session", "one", "--tidy", "agent"]),
    (["--session", "agents", "--tidy", "self"], ["--session", "agents", "--tidy", "agent"]),
    (["--session", "agents", "--bodies", "author"], ["--session", "agents", "--bodies", "implementer"]),
], ids=["work", "refactor-one-session", "refactor-agents", "bodies"])
def test_status_shows_who_does_the_work_the_final_refactor_and_the_bodies(project, one, other):
    assert status_after_init(project, *one) != status_after_init(project, *other)


# ---------- answers, parked items and the printed plan ----------

def test_answers_are_numbered_from_one_and_shown_with_parked_items_in_the_plan(project):
    project.init()
    assert "1" in numbers(project.ok("answer", "What does double 0 give?", "nought"))
    assert "2" in numbers(project.ok("answer", "Does double take negatives?", "never negatives"))
    project.ok("park", "A triple command")
    project.ok("park", "A halve command")
    project.tests(PLANNED.replace("answer: 1", "answer: 2"))
    plan = project.ok("plan")
    for shown in ("What does double 0 give?", "nought", "Does double take negatives?", "never negatives",
                  "A triple command", "A halve command"):
        assert shown in plan


def test_the_printout_shows_each_test_with_what_the_operator_must_see(project):
    plan = project.planned().ok("plan")
    assert plan.count("double doubles a number") == 1
    for shown in ("greet prints Hello", "shout is unchanged",
                  "greet prints Hello.", "greet prints one word.", "shout a gives A.", "double 2 gives 4.", "double 3 gives 6.",
                  "double 0 gives 0.", "greet prints Hi", "the request changes the greeting", "it only repeats the greeting test",
                  "app.greet", "app.shout", "app.double", "nothing in app does arithmetic",
                  "The `greet` command now prints Hello", "now prints Hello, not Hi", "double 2 prints 4", FILE, *STEPPED,
                  "test_old_alias", "test_shout"):
        assert shown in plan, shown
    assert plan.index("double 2 gives 4.") < plan.index("double 3 gives 6.")


def test_the_printout_shows_which_answer_a_test_comes_from(project):
    project.planned().ok("answer", "Does double take negatives?", "no")
    first = project.ok("plan")
    project.tests(PLANNED.replace("answer: 1", "answer: 2"))
    assert project.ok("plan") != first


def test_the_printout_counts_the_requirements_and_the_tests_of_each_kind(project):
    project.init()
    common = dict(source="request: Add a `double` command", owner="app.double")
    marks = [mark(test="test_aa", requirement="alpha requirement", example="aa", **common),
             mark(test="test_ab", requirement="alpha requirement", example="ab", **common),
             mark(test="test_b", requirement="beta requirement", example="b", **common),
             mark(test="test_c", requirement="gamma requirement", example="c", **common),
             mark(test="test_da", action="change", requirement="delta requirement", example="da", was="old", reason="new", **common),
             mark(test="test_db", action="change", requirement="delta requirement", example="db", was="old", reason="new", **common),
             mark(test="test_e", action="remove", requirement="epsilon requirement", example="e", reason="gone", source=common["source"]),
             *[mark(test=f"test_kept_{n}", action="protect", requirement=f"kept {n}", example=n, owner="app.shout") for n in ("x", "y", "z")]]
    project.tests("".join(marks), "tests/count.test")
    assert {"5", "4", "2", "1", "3"} <= numbers(project.ok("plan"))  # requirements, new, to change, to remove, protecting


def test_after_approval_the_printout_lists_the_tests_changed_since(project):
    project.planned()
    before = project.ok("plan")
    project.ok("approve", "--reason", "ok")
    assert project.ok("plan") != before  # says nothing has changed
    project.tests(PLANNED.replace("double 0 gives 0.", "double 0 gives nothing.").replace(REMOVE, "").replace(TAIL, DOUBLE_FOUR + TAIL))
    plan = project.ok("plan")
    assert "test_old_alias" in plan  # dropped
    assert plan.count("test_double_zero") > plan.count("test_double_two")  # changed: listed as well as shown
    assert plan.count("test_double_four") > plan.count("test_double_two")  # added


# ---------- approval and the fixed plan ----------

def test_approval_needs_the_existing_suite_to_pass(project):
    project.planned().app(APP.replace(*BROKEN_SHOUT))
    project.refused("approve", "--reason", "ok")


def test_approval_names_the_next_step_lock_or_tasks(project):
    project.planned("author")
    assert "lock" in project.ok("approve", "--reason", "ok")
    project.ok("finish", "--abandon")
    project.planned("implementer")
    follow = project.ok("approve", "--reason", "ok")
    assert "tasks" in follow and "lock" not in follow


@pytest.mark.parametrize("command", [["lock"], ["brief", "1"], ["next", "1"], ["finish"]])
def test_lock_brief_next_and_finish_refuse_before_any_approval(project, command):
    project.planned()
    project.refused(*command)


@pytest.mark.parametrize("old, new", [
    (TAIL, DOUBLE_FOUR + TAIL),
    ("# fbk:planned\n# test: test_double_zero\n# requirement: double doubles a number\n# example: double 0 gives 0.\n"
     "# source: answer: 1\n# owner: app.double\n", ""),
    ("# test: test_double_zero\n", "# test: test_double_nil\n"),
    ("# action: change\n", "# action: add\n"),
    ("# test: test_double_zero\n# requirement: double doubles a number\n", "# test: test_double_zero\n# requirement: double doubles any number\n"),
    ("double 0 gives 0.", "double 0 gives zero."),
    ("# source: answer: 1\n", "# source: request: double 2 prints 4\n"),
    ("# owner: app.greet\n", "# owner: app.hello\n"),
    ("nothing in app does arithmetic", "nothing else does arithmetic"),
    ("# was: greet prints Hi\n", "# was: greet says Hi\n"),
    ("the request changes the greeting", "the request asks for Hello"),
    ("# source: answer: 1\n", "# source: answer: 1\n# skeleton: true\n"),
], ids=["added", "dropped", "test", "action", "requirement", "example", "source", "owner", "new_owner", "was", "reason", "skeleton"])
def test_a_mark_added_dropped_or_changed_after_approval_stops_the_next_step(project, old, new):
    project.approved("implementer")
    project.tests(PLANNED.replace(old, new))
    project.refused("next", "1")
    project.tests(PLANNED)
    project.ok("next", "1")


def test_a_changed_plan_also_stops_the_lock_and_the_brief(project):
    project.approved()
    changed = BODIES.replace("double 0 gives 0.", "double 0 gives zero.")
    project.tests(changed)
    project.refused("lock")
    project.tests(BODIES)
    project.ok("lock")
    project.tests(changed)
    project.refused("brief", "2")
    project.tests(BODIES)
    project.ok("brief", "2")


# ---------- amending mid-build ----------

@pytest.mark.parametrize("old, new", [
    ("example: greet prints Hello.", "example: greet prints Hello!"),
    ("# fbk:planned\n# test: test_greet_says_hi\n# action: change\n# requirement: greet prints Hello\n# example: greet prints Hello.\n"
     "# source: request: The `greet` command now prints Hello\n# owner: app.greet\n# was: greet prints Hi\n"
     "# reason: the request changes the greeting\n", ""),
], ids=["changed", "dropped"])
def test_an_amendment_may_not_touch_a_test_that_has_had_its_turn(project, old, new):
    project.approved("implementer")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")
    built = project.test_text()
    project.tests(built.replace(old, new))
    project.refused("approve", "--reason", "ok")
    project.tests(built.replace(TAIL, DOUBLE_FOUR + TAIL))
    project.ok("approve", "--reason", "add double 4")
    project.ok("next", "2")
    project.app(DOUBLE)
    project.tests(reached(built.replace(TAIL, DOUBLE_FOUR + TAIL), "test_double_two", "test_double_zero"))
    project.ok("next", "2", "--review", "tidy")
    assert "test_double_four" in project.ok("next", "2", "--review", "tidy")


def test_an_amendment_mid_build_says_task_numbers_may_have_moved(project):
    amended = BODIES.replace("double 0 gives 0.", "double 0 gives zero.")
    project.approved("implementer")
    project.tests(amended)
    before_any_turn = project.ok("approve", "--reason", "amended")
    project.ok("finish", "--abandon")
    project.approved("implementer")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(amended, "test_greet_says_hi"))
    assert project.ok("approve", "--reason", "amended") != before_any_turn


def test_an_amendment_to_locked_tests_needs_a_new_lock(project):
    project.approved()
    project.tests(BODIES)
    project.ok("lock")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")
    project.tests(project.test_text().replace(DOUBLE_ZERO, ""))  # only text removed, which the old lock lets through
    project.ok("approve", "--reason", "double 0 is not needed")
    project.refused("next", "2")
    project.ok("lock")
    assert "test_double_two" in project.ok("next", "2")


# ---------- the lock ----------

def test_the_lock_needs_the_suite_to_pass(project):
    project.approved()
    project.tests(BODIES)
    project.app(APP.replace(*BROKEN_SHOUT))
    project.refused("lock")


@pytest.mark.parametrize("name, change", [
    (FILE, lambda text: text.replace('"$(double 0 2>/dev/null)" 0', '"$(double 0 2>/dev/null)" 1')),
    ("tests/more_test.sh", lambda text: text + "check test_more_extra 1 1\n"),
    ("tests/kept_test.sh", lambda text: text + "check test_kept_extra 1 1\n"),  # a file holding only a protect mark
    (FILE, lambda text: text.replace("check test_shout", "  check test_shout") + "\n"),  # only spacing added
])
def test_a_locked_test_file_may_lose_text_and_nothing_else(project, name, change):
    project.approved()
    more = mark(test="test_more", requirement="double doubles a number", example="double 5 gives 10.",
                source="request: double 2 prints 4", owner="app.double") + "skip check test_more 10 10\n"
    kept = mark(test="test_kept", action="protect", requirement="shout is unchanged", example="shout b gives B.",
                owner="app.shout") + 'check test_kept "$(shout b)" B\n'
    project.tests(more, "tests/more_test.sh")
    project.tests(kept, "tests/kept_test.sh")
    project.ok("approve", "--reason", "with more")
    project.tests(BODIES)
    project.ok("lock")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.tests(change((project.root / name).read_text()), name)
    assert name in project.refused("next", "1", "--review", "tidy")
    project.tests(more, "tests/more_test.sh")
    project.tests(kept, "tests/kept_test.sh")
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")


def test_with_bodies_by_the_implementer_there_is_no_lock(project):
    project.approved("implementer")
    project.refused("lock")
    assert "test_greet_says_hi" in project.ok("next", "1")


# ---------- tasks and the brief ----------

def test_tasks_group_tests_by_owner_in_the_order_each_owner_first_appears(project):
    project.init(bodies="implementer")
    common = dict(requirement="double doubles a number", source="request: double 2 prints 4")
    project.tests("filler\nfiller\n" + mark(test="test_zeta_a", owner="zeta", example="a", **common) + "filler\n"
                  + mark(test="test_alpha_a", owner="alpha", example="b", **common), "tests/a.test")
    project.tests(mark(test="test_alpha_b", owner="alpha", example="c", **common)
                  + mark(test="test_mid", owner="mid", example="d", **common)
                  + mark(test="test_zeta_b", owner="zeta", example="e", **common), "tests/b.test")
    project.ok("approve", "--reason", "ok")
    tasks = project.ok("tasks")
    assert all(name in tasks for name in ("zeta", "alpha", "mid", "test_zeta_a", "test_zeta_b", "test_alpha_a", "test_alpha_b", "test_mid"))
    assert "test_zeta_a" in project.ok("next", "1")
    assert "test_zeta_b" in project.ok("next", "1", "--review", "tidy")
    assert "test_alpha_a" in project.ok("next", "2")
    assert "test_alpha_b" in project.ok("next", "2", "--review", "tidy")
    assert "test_mid" in project.ok("next", "3")


@pytest.mark.parametrize("value", ["true", "yes"])
def test_skeleton_tests_form_the_first_task(project, value):
    project.planned("implementer").tests(PLANNED.replace("# source: answer: 1\n", f"# source: answer: 1\n# skeleton: {value}\n"))
    project.ok("approve", "--reason", "ok")
    assert "test_double_zero" in project.ok("next", "1")
    assert "test_greet_says_hi" in project.ok("next", "2")


def test_tests_to_remove_or_protect_form_no_task(project):
    project.approved("implementer")
    for task in ("1", "2"):
        brief = project.ok("brief", task)
        assert "test_shout" not in brief and "test_old_alias" not in brief
    project.refused("brief", "3")


def test_tasks_show_which_tests_have_had_their_turn(project):
    project.approved("implementer")
    before = project.ok("tasks")
    project.ok("next", "1")
    assert project.ok("tasks") != before


def test_the_brief_shows_the_tasks_tests_the_commands_and_every_owner(project):
    project.tests(NOTES, "notes.txt")
    project.approved("implementer", "--lint", LINT)
    brief = project.ok("brief", "2")
    assert brief.index("test_double_two") < brief.index("test_double_zero")
    for shown in ("double doubles a number", "double 2 gives 4.", "double 3 gives 6.", "double 0 gives 0.", CHECK, LINT,
                  "app.greet", "greet prints Hello", "app.shout", "shout is unchanged", "app.double"):
        assert shown in brief, shown
    assert "4" in numbers(brief.replace("double 2 gives 4.", ""))  # the findings when the plan started


def test_the_brief_says_who_writes_the_bodies(project):
    author = project.approved("author").ok("brief", "1")
    project.ok("finish", "--abandon")
    assert project.approved("implementer").ok("brief", "1") != author


# ---------- steps ----------

@pytest.mark.parametrize("review", [[], ["--review", "  "]], ids=["missing", "blank"])
def test_a_step_closes_only_with_a_review(project, review):
    project.approved("implementer")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.refused("next", "1", *review)
    project.ok("next", "1", "--review", "one line changed")


def test_closing_a_step_leaves_focused_testing_to_the_implementer(project):
    project.approved("implementer")
    project.ok("next", "1")
    project.app(HELLO.replace(*BROKEN_SHOUT))  # greet is done, shout breaks
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")


def test_opening_a_step_does_not_run_the_full_suite(project):
    project.approved("implementer")
    project.app(APP.replace(*BROKEN_SHOUT))
    project.ok("next", "2")


@pytest.mark.parametrize("lint", [LINT, LINT_ON_STDERR], ids=["stdout", "stderr"])
def test_a_step_that_raises_the_lint_total_is_refused_showing_the_new_findings(project, lint):
    project.tests(NOTES, "notes.txt")
    project.approved("implementer", "--lint", lint)
    project.ok("next", "1")
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.app(HELLO + "# TODO\n")
    assert "app.sh:3" in project.refused("next", "1", "--review", "tidy")
    project.tests(NOTES.replace("TODO four\n", ""), "notes.txt")  # one file rose, another fell: the total is as it started
    project.ok("next", "1", "--review", "tidy")


def test_a_task_whose_tests_all_had_their_turn_and_review_is_complete(project):
    project.approved("implementer")
    project.ok("next", "1")
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")
    status = project.status()
    done = project.ok("next", "1")
    assert done.strip() and "test_greet_says_hi" not in done
    assert project.status() == status


# ---------- status ----------

def test_status_shows_the_plans_tests_problems_approval_lock_turns_and_reviews(project):
    project.planned()
    seen = [project.status()]
    assert project.status() == seen[0]
    project.tests(PLANNED.replace(TAIL, DOUBLE_FOUR + TAIL))
    seen.append(project.status())  # one more test
    project.tests(PLANNED.replace("# owner: app.shout\n", ""))
    seen.append(project.status())  # a problem
    project.tests(PLANNED)
    project.ok("approve", "--reason", "ok")
    seen.append(project.status())
    project.tests(BODIES)
    project.ok("lock")
    seen.append(project.status())
    project.ok("next", "1")
    seen.append(project.status())
    project.app(HELLO)
    project.tests(reached(BODIES, "test_greet_says_hi"))
    project.ok("next", "1", "--review", "tidy")
    seen.append(project.status())
    assert len(set(seen)) == len(seen)


# ---------- finishing ----------

def test_finish_removes_the_tests_marked_for_removal_first_then_labels_every_mark(project):
    project.built()
    assert "test_old_alias" in project.refused("finish", records=True)
    project.without_removed().ok("finish")
    assert project.test_text() == FINISHED
    assert_finished_record(project)


@pytest.mark.parametrize("comment", ["// {}", "<!-- {} -->", "    # {}"])
def test_a_label_keeps_the_files_comment_style(project, comment):
    project.init(bodies="implementer")
    fields = dict(test="test_x", requirement="double doubles a number", example=["double 2 gives 4.", "double 3 gives 6."])
    project.tests("before\n" + mark(comment, **fields, source="request: double 2 prints 4", owner="app.double")
                  + "the test\nafter\n", "tests/other.test")
    project.ok("approve", "--reason", "ok")
    project.ok("next", "1")
    project.ok("next", "1", "--review", "tidy")
    project.ok("finish")
    assert (project.root / "tests/other.test").read_text() == "before\n" + mark(comment, "acceptance", **fields) + "the test\nafter\n"


def test_finish_refuses_while_the_last_test_has_not_had_its_review(project):
    project.removal = False
    project.built("implementer", last_review=False)
    project.refused("finish")
    project.ok("next", "2", "--review", "nothing to tidy")
    project.ok("finish")


def test_finish_refuses_a_locked_file_changed_beyond_removed_text(project):
    project.built().without_removed()
    project.tests(project.test_text() + "# added after the lock\n")
    assert FILE in project.refused("finish")
    project.tests(project.test_text().replace("# added after the lock\n", ""))
    project.ok("finish")


def test_finish_refuses_more_lint_findings_than_at_the_start(project):
    project.tests(NOTES, "notes.txt")
    project.built("implementer", "--lint", LINT).without_removed()
    project.tests(NOTES + "TODO five\n", "notes.txt")
    project.refused("finish")
    project.tests(NOTES, "notes.txt")
    project.ok("finish")


def test_finish_does_not_repeat_the_full_suite(project):
    project.built().without_removed()
    project.app(DOUBLE.replace(*BROKEN_SHOUT))
    project.ok("finish")


def test_finish_refuses_marks_that_differ_from_the_approved_plan_beyond_the_removed_tests(project):
    project.built("implementer")
    project.refused("finish", records=True)
    project.without_removed()
    project.tests(project.test_text().replace("double 0 gives 0.", "double 0 gives zero."))
    project.refused("finish")
    project.tests(project.test_text().replace("double 0 gives zero.", "double 0 gives 0."))
    project.ok("finish")


def test_a_later_plan_leaves_finished_tests_out_and_a_new_mark_replaces_only_the_label_right_below_it(project):
    project.built("implementer")
    project.refused("finish", records=True)
    project.without_removed().ok("finish")
    project.init(bodies="implementer")
    assert "double 2 gives 4." not in project.ok("plan")
    again = mark(test="test_shout", action="change", requirement="shout is louder", example="shout a gives A!",
                 source="request: double 2 prints 4", owner="app.shout", was="shout a gives A", reason="a new request")
    shout = "# fbk:acceptance\n# test: test_shout\n# requirement: shout is unchanged\n# example: shout a gives A.\n"
    two = "# fbk:acceptance\n# test: test_double_two\n"  # a label below another test's code, not below its mark
    project.tests(FINISHED.replace(shout, again + shout).replace(two, DOUBLE_FOUR + two))
    project.ok("approve", "--reason", "ok")
    project.ok("next", "1")
    project.ok("next", "1", "--review", "tidy")
    project.ok("next", "2")
    project.tests(reached(project.test_text(), "test_double_four"))
    project.ok("next", "2", "--review", "tidy")
    project.ok("finish")
    relabelled = "# fbk:acceptance\n# test: test_shout\n# requirement: shout is louder\n# example: shout a gives A!\n"
    four = ("# fbk:acceptance\n# test: test_double_four\n# requirement: double doubles a number\n# example: double 4 gives 8.\n"
            'check test_double_four "$(double 4 2>/dev/null)" 8\n')
    assert project.test_text() == FINISHED.replace(shout, relabelled).replace(two, four + two)


# ---------- abandoning, the finished record and the retrospective ----------

def test_abandoning_ends_the_plan_without_checks_and_leaves_the_test_files(project):
    project.planned().app(APP.replace(*BROKEN_SHOUT))
    project.ok("finish", "--abandon")
    assert project.test_text() == PLANNED
    assert_finished_record(project)
    project.init()


def test_the_retrospective_keeps_the_sessions_text_and_gains_the_session_facts(project):
    project.planned()
    assert "## Summary" in project.retrospective() and "## Log" in project.retrospective()
    (project.folder / "retrospective.md").write_text(project.retrospective() + "- the operator renamed the requirement\n")
    project.refused("next", "1")
    project.ok("finish", "--abandon")
    kept, = project.folder.glob("finished-*-retrospective.md")
    assert "- the operator renamed the requirement\n" in kept.read_text() and "## Session facts" in kept.read_text()
    project.init()
    assert "the operator renamed" not in project.retrospective()


# ---------- session facts ----------

def log_folder(config, project):
    folder = config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project.root.resolve()))
    folder.mkdir(parents=True)
    return folder


def write_log(path, *records, unreadable=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records) + "not json\n" * unreadable)


def reply(at, key, model, usage, *tools):
    return {"type": "assistant", "timestamp": at, "message": {"id": key, "model": model, "usage": usage,
            "content": [{"type": "tool_use", "id": t, "name": name} for t, name in tools]}}


def test_the_finish_adds_facts_read_from_the_session_logs_of_the_plans_time(project):
    """Every count is above 59, so none can be mistaken for part of a date or a time."""
    project.planned()
    at = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    logs = log_folder(project.root / "claude-config", project)
    first = reply(at, "m1", "claude-a", {"input_tokens": 300, "cache_creation_input_tokens": 200,
                                         "cache_read_input_tokens": 100, "output_tokens": 70}, ("t1", "Bash"))
    failed = {"type": "user", "timestamp": at, "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "Exit code 2\nsecond-line-detail"}]}}
    rejected = {"type": "user", "timestamp": at, "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t9", "is_error": True, "content": "The user doesn't want to proceed with this tool use."}]}}
    interrupted = {"type": "user", "timestamp": at, "message": {"content": "[Request interrupted by user]"}}
    compact = {"type": "system", "subtype": "compact_boundary", "timestamp": at}
    outside = [compact | {"timestamp": "2000-01-01T00:00:00Z"}, compact | {"timestamp": "2999-01-01T00:00:00Z"}]
    write_log(logs / "s00.jsonl", first, first, failed, *[rejected] * 102, *[interrupted] * 101, *[compact] * 100, *outside,
              unreadable=103)
    for n in range(1, 60):
        write_log(logs / f"s{n:02}.jsonl", interrupted | {"message": {"content": "hello"}})
    write_log(logs / "old.jsonl", *outside)
    write_log(logs / "s00" / "subagents" / "a00.jsonl", reply(at, "m2", "claude-b", {"input_tokens": 80, "output_tokens": 90}))
    for n in range(1, 61):
        write_log(logs / "s00" / "subagents" / f"a{n:02}.jsonl", interrupted | {"message": {"content": "hello"}})
    project.ok("finish", "--abandon")
    facts = project.facts()
    # sessions, subagents, tokens in and out by model, compactions, interruptions, rejected calls, unreadable lines
    assert {"60", "61", "600", "70", "80", "90", "100", "101", "102", "103"} <= numbers(facts), facts
    assert "claude-a" in facts and "claude-b" in facts
    assert "Bash" in facts and "Exit code 2" in facts and "second-line-detail" not in facts
    assert "want to proceed" not in facts and "2000" not in facts and "2999" not in facts


def test_without_a_session_log_folder_the_facts_say_so(project):
    project.planned().ok("finish", "--abandon")
    missing = project.facts()
    for kept in project.folder.glob("finished-*"):
        kept.unlink()
    log_folder(project.root / "claude-config", project)  # a folder with no logs in it
    project.planned().ok("finish", "--abandon")
    assert missing.strip() and project.facts() != missing


def test_without_a_config_folder_set_the_logs_are_read_from_the_home_folder(project):
    project.planned()
    at = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    home = project.root / "home"
    write_log(log_folder(home / ".claude", project) / "s.jsonl", reply(at, "m1", "claude-home", {"output_tokens": 61}))
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"} | {"HOME": str(home)}
    project.ok("finish", "--abandon", env=env)
    assert "claude-home" in project.facts()


def test_unreadable_session_logs_never_stop_the_finish(project):
    project.planned()
    logs = log_folder(project.root / "claude-config", project)
    (logs / "bad.jsonl").write_bytes(b"\xff\xfe\x00\n[1, 2]\n\"text\"\n{\"timestamp\": 5}\n"
                                     b"{\"type\": \"assistant\", \"timestamp\": \"now\", \"message\": \"x\"}\n")
    (logs / "folder.jsonl").mkdir()
    project.ok("finish", "--abandon")
    assert project.facts().strip()
