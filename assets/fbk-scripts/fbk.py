"""fbk.py: the test files are the plan, in any language.

A change is planned as tests that each carry a plan mark: a block of comment lines above the test, starting
`fbk:planned`, that states the requirement, its examples and where they come from. This tool finds those marks as text,
so it works with any language and test framework. It keeps the record of the plan (request, answers, approval,
steps), prints the plan the operator approves, refuses to go on when approved marks or locked test files change,
and runs the project's own suite and lint commands before a step is closed.

It does not read test code and does not switch tests on or off. The session holds a planned test back with the
test framework's own way of skipping, and removes the skip when this tool names the test as next.

When a plan finishes, each `fbk:planned` mark becomes `fbk:acceptance`: the lasting label of a behavioural
acceptance test, which later plans leave alone.
State lives in `.fbk/build/` at the project root, beside the plan's retrospective: a summary and a log the
session keeps, to which this tool adds each refusal and, at the finish, facts read from the session logs.
Standard library only.
"""

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

import session_logs

STATE_DIR = ".fbk/build"
OLD_STATE_DIR = ".fbk/testplan"  # the folder before 0.7.2; read until a later release drops it
ACTIONS = ("add", "change", "remove", "protect")
STEPPED = ("add", "change")  # held back until the implementer reaches them
FIELDS = ("test", "action", "requirement", "example", "source", "owner", "new_owner", "was", "reason", "skeleton")
KEPT = ("test", "requirement", "example")  # the fields the lasting label keeps
SKIPPED_DIRS = {".git", ".fbk", ".claude", "node_modules", ".venv", "venv", "__pycache__"}
MARK = re.compile(r"^\W*fbk:(planned|acceptance)\W*$")
FIELD = re.compile(r"^\W*(%s)\s*:\s*(.*?)\s*(?:\*/|-->)?\s*$" % "|".join(FIELDS))
FINDING = re.compile(r"^(\S[^:]*):\d+(?::\d+)?[:\s]")


class Refused(Exception):
    """The command cannot go ahead; the message says what to do."""


# ---------- state ----------

def state_path(root):
    return root / STATE_DIR / "plan.json"  # not state.json: the runtime reads every .fbk/**/state.json as a unit


def load(root):
    try:
        return json.loads(state_path(root).read_text())
    except OSError:
        raise Refused(f"No plan here: run `fbk.py init --request <file>` in the project root ({root}).") from None


def save(root, state):
    path = state_path(root)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    tmp.replace(path)


RETROSPECTIVE = "# Retrospective\n\n## Summary\n\nNothing yet.\n\n## Log\n"


def retrospective_path(root):
    return root / STATE_DIR / "retrospective.md"


def log_refusal(root, command, refusal):
    """Add a refusal to the open plan's retrospective log; there is none before `init` or after `finish`."""
    path = retrospective_path(root)
    if path.is_file():
        with path.open("a") as log:
            log.write(f"- {now()} `fbk.py {command}` refused: {str(refusal).splitlines()[0]}\n")


def close_retrospective(root, state, stamp):
    """Add the session facts and keep the retrospective beside the finished record."""
    path = retrospective_path(root)
    text = path.read_text() if path.is_file() else RETROSPECTIVE
    facts = session_logs.session_facts(root, state["started"], state["finished"])
    path.write_text(text.rstrip("\n") + "\n\n## Session facts\n\nRead from the Claude Code session logs by `fbk.py finish`.\n\n"
                    + "\n".join(facts) + "\n")
    path.rename(root / STATE_DIR / f"finished-{stamp}-retrospective.md")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def squash(text):
    return " ".join(text.split()).lower()


# ---------- reading the plan out of the marks ----------

def project_files(root, state):
    """The files that may carry marks: the globs given at init, or every file git knows, or every file."""
    if state.get("tests"):
        found = {p for pattern in state["tests"] for p in root.glob(pattern)}
    else:
        listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True,
                                text=True, check=False)
        names = listed.stdout.splitlines() if listed.returncode == 0 else []
        found = {root / name for name in names} or set(root.rglob("*"))
    return sorted(p for p in found if p.is_file() and not SKIPPED_DIRS & set(p.relative_to(root).parts))


def read_blocks(text):
    """Every mark in a file's text: its kind, its fields, and the lines it spans (0-based, end exclusive)."""
    lines, blocks, at = text.splitlines(), [], 0
    while at < len(lines):
        mark = MARK.match(lines[at])
        if not mark:
            at += 1
            continue
        block = {"kind": mark.group(1), "start": at, "fields": {}, "field_lines": {}}
        at += 1
        while at < len(lines) and (field := FIELD.match(lines[at])):
            name, value = field.groups()
            if name == "example" and block["fields"].get(name):
                value = block["fields"][name] + "\n" + value  # a requirement shown by several cases: one `example` line each
            block["fields"][name] = value
            block["field_lines"][at] = field.group(1)
            at += 1
        block["end"] = at
        blocks.append(block)
    return blocks


def marked_files(root, state):
    """Each file holding a mark, with its text."""
    for path in project_files(root, state):
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        if "fbk:planned" in text or "fbk:acceptance" in text:
            yield path, text


def read_plan(root, state):
    """Every planned mark, in file then line order, and the problems that keep the plan from being approved."""
    entries, problems = [], []
    for path, text in marked_files(root, state):
        relative = path.relative_to(root).as_posix()
        for block in read_blocks(text):
            if block["kind"] != "planned":
                continue
            entry = {"action": "add", **block["fields"], "file": relative, "line": block["start"] + 1}
            entry["skeleton"] = entry.get("skeleton", "").lower() in ("true", "yes")
            entry["id"] = f"{relative}::{entry.get('test') or 'line ' + str(entry['line'])}"
            entries.append(entry)
    request = squash((root / STATE_DIR / "request.md").read_text())
    for entry in entries:
        problems.extend(f"{entry['id']}: {text}" for text in entry_problems(entry, request, state))
    seen = [e["id"] for e in entries]
    problems.extend(f"{name}: two marks name this test" for name in sorted({i for i in seen if seen.count(i) > 1}))
    return entries, problems


def needed_fields(entry):
    """Each field this entry needs, with what to tell the session when it is missing."""
    action = entry["action"]
    yield "test", "needs `test`: the test's name as the test runner reports it"
    yield "requirement", "needs `requirement`: the requirement this test checks, in plain words"
    yield "example", "needs `example`: an example in plain words with its concrete values, one line for each case"
    if action != "remove":
        yield "owner", "needs `owner`: the function or module the test goes through"
    if action in ("change", "remove"):
        yield "reason", "needs `reason`: why the existing test no longer holds"
    if action == "change":
        yield "was", "needs `was`: what the test says today, in plain words"


def source_problem(entry, request, state):
    if entry["action"] == "protect":
        return "a protective test takes no `source`: it guards behaviour that already exists" if "source" in entry else None
    kind, _, body = entry.get("source", "").partition(":")
    body = body.strip()
    if kind == "request" and body:
        return None if squash(body) in request else "its `source` quotes words that are not in the request; quote the request exactly"
    if kind == "answer" and body.isdigit():
        if 1 <= int(body) <= len(state["answers"]):
            return None
        return f"its `source` names answer {body}, which is not recorded (see `fbk.py answer`)"
    return "needs `source`: `request: <exact words from the request>` or `answer: <number>`"


def entry_problems(entry, request, state):
    if entry["action"] not in ACTIONS:
        yield f"action must be one of {', '.join(ACTIONS)}"
        return
    yield from (message for field, message in needed_fields(entry) if not entry.get(field, "").strip())
    problem = source_problem(entry, request, state)
    if problem:
        yield problem


def fingerprint(entries, *, without_removed=False):
    rows = [[e["id"], *[e.get(f) for f in FIELDS]] for e in entries if not (without_removed and e["action"] == "remove")]
    return hashlib.sha256(json.dumps(sorted(rows, key=lambda r: r[0])).encode()).hexdigest()


def entry_prints(entries):
    """Each entry's own fingerprint by test, so a later plan can be compared test by test."""
    return {e["id"]: hashlib.sha256(json.dumps([e.get(f) for f in FIELDS]).encode()).hexdigest() for e in entries}


def changes_since_approval(state, entries):
    """The plan's tests added, changed and dropped since the operator last approved it."""
    before, after = state["approved"]["entries"], entry_prints(entries)
    return {"Added": [i for i in after if i not in before],
            "Changed": [i for i in after if i in before and after[i] != before[i]],
            "Dropped": [i for i in before if i not in after]}


def locked_copy(root, name):
    return root / STATE_DIR / "locked" / name.replace("/", "__")


def only_text_removed(new, old):
    """Whether `new` is `old` with text taken out and nothing added or altered: what removing a skip does to a file."""
    rest = iter(old)
    return all(char in rest for char in new)


def label_finished(root, state):
    """Turn every planned mark into the lasting `fbk:acceptance` label, replacing a label the test already had."""
    for path, text in marked_files(root, state):
        lines = text.splitlines(keepends=True)
        blocks = read_blocks(text)
        for index in range(len(blocks) - 1, -1, -1):
            block = blocks[index]
            if block["kind"] != "planned":
                continue
            after = blocks[index + 1] if index + 1 < len(blocks) else None
            end = after["end"] if after and after["kind"] == "acceptance" and after["start"] == block["end"] else block["end"]
            kept = [lines[n] for n, name in block["field_lines"].items() if name in KEPT]
            lines[block["start"]:end] = [lines[block["start"]].replace("fbk:planned", "fbk:acceptance"), *kept]
        path.write_text("".join(lines))


# ---------- tasks ----------

def tasks(entries):
    """Stepped tests grouped by owner, in the order each owner first appears; skeleton tests form the first task."""
    groups = {}
    for entry in entries:
        if entry["action"] in STEPPED:
            key = (not entry["skeleton"], "" if entry["skeleton"] else entry["owner"])
            groups.setdefault(key, []).append(entry)
    ordered = sorted(groups.items(), key=lambda item: item[0][0])
    return [{"number": n, "owner": tests[0]["owner"], "tests": tests} for n, (_, tests) in enumerate(ordered, 1)]


def find_task(entries, number):
    for task in tasks(entries):
        if task["number"] == number:
            return task
    raise Refused(f"No task {number}; `fbk.py tasks` lists them.")


# ---------- checks ----------

def require_green(root, state, when):
    done = subprocess.run(state["check"], cwd=root, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        output = (done.stdout + done.stderr)[-3000:]
        raise Refused(f"The suite must pass {when}; `{shlex.join(state['check'])}` exited {done.returncode}:\n{output}")


def lint_findings(root, state):
    """The lint command's finding lines by file, from either output stream; a finding line starts `path:line`."""
    done = subprocess.run(state["lint"], cwd=root, capture_output=True, text=True, check=False)
    found = {}
    for line in done.stdout.splitlines() + done.stderr.splitlines():
        match = FINDING.match(line)
        if match:
            found.setdefault(match.group(1), []).append(line)
    return found


def require_no_new_findings(root, state):
    if not state.get("lint"):
        return
    found = lint_findings(root, state)
    before, total = state["lint_start"], sum(map(len, found.values()))
    if total <= sum(before.values()):
        return
    risen = [line for key, lines in sorted(found.items()) if len(lines) > before.get(key, 0) for line in lines]
    raise Refused(
        f"The linter reports {total} findings against {sum(before.values())} when the plan started. A step leaves no more "
        "findings than the plan began with: fix what this work added by restructuring the code, not by silencing the "
        "rule. Findings in the files that rose:\n" + "\n".join(risen[:40])
    )


def require_plan_unchanged(state, entries, problems):
    if problems:
        raise Refused("The plan no longer reads cleanly:\n" + "\n".join(f"- {p}" for p in problems))
    if not state.get("approved"):
        raise Refused("The operator has not approved the plan (`fbk.py plan`, then `approve`).")
    if fingerprint(entries) != state["approved"]["fingerprint"]:
        raise Refused(
            "The plan differs from the one the operator approved: a mark was added, dropped or changed. "
            "Restore it, or show the operator the new plan and run `approve` again."
        )


def require_lock(root, state, entries):
    if state["bodies"] != "author" or state.get("removing"):
        return
    if not state.get("locked"):
        raise Refused("The tests are not locked yet: write and review the test bodies, then run `fbk.py lock`.")
    changed = [name for name in state["locked"]
               if not (root / name).is_file() or not only_text_removed((root / name).read_text(), locked_copy(root, name).read_text())]
    if changed:
        raise Refused(
            "Locked test files changed beyond removing a skip: " + ", ".join(changed) + ". Restore them (for example "
            "with `git checkout`) and remove only the skip of the test you are working on now. "
            "A test that contradicts the request is reported to the lead, not edited."
        )


# ---------- commands ----------

def cmd_init(root, args):
    folder = root / STATE_DIR
    if state_path(root).exists():
        raise Refused(f"A plan already exists in {folder}; `fbk.py finish` ends it.")
    if args.session == "one" and args.bodies == "author":
        raise Refused("One session doing all the work writes each test body at its step: use `--bodies implementer`, or leave `--bodies` out.")
    request = pathlib.Path(args.request).read_text()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".gitignore").write_text("*\n")  # the plan in progress belongs to this working folder, not to the repository
    (folder / "request.md").write_text(request)
    if not retrospective_path(root).exists():
        retrospective_path(root).write_text(RETROSPECTIVE)
    state = {
        "bodies": "implementer" if args.session == "one" else (args.bodies or "author"), "session": args.session,
        "tidy": args.tidy or ("self" if args.session == "one" else "agent"),
        "tests": args.tests, "check": shlex.split(args.check),
        "answers": [], "parked": [], "on": [], "steps": [], "started": now(),
    }
    if args.lint:
        state["lint"] = shlex.split(args.lint)
        state["lint_start"] = {key: len(lines) for key, lines in lint_findings(root, state).items()}
    save(root, state)
    print(f"Plan started. The request is saved in {STATE_DIR}/request.md.")


def cmd_answer(root, args):
    state = load(root)
    state["answers"].append({"question": args.question, "answer": args.answer})
    save(root, state)
    print(f"Recorded as answer {len(state['answers'])}; a test built on it uses `source: answer: {len(state['answers'])}`.")


def cmd_park(root, args):
    state = load(root)
    state["parked"].append(args.title)
    save(root, state)
    print(f"Parked: {args.title}")


def render(state, entries):
    lines = ["# The plan", ""]
    count = lambda action: sum(e["action"] == action for e in entries)
    requirements = list(dict.fromkeys(e.get("requirement", "(no requirement)") for e in entries if e["action"] != "protect"))
    lines.append(f"{len(requirements)} requirements; {count('add')} new tests, {count('change')} existing tests to change, "
                 f"{count('remove')} to remove, {count('protect')} protecting existing behaviour.")
    for requirement in requirements:
        lines += ["", f"## {requirement}"]
        for entry in (e for e in entries if e.get("requirement", "(no requirement)") == requirement and e["action"] != "protect"):
            lines += render_entry(state, entry)
    protect = [e for e in entries if e["action"] == "protect"]
    if protect:
        lines += ["", "## Protecting existing behaviour", "",
                  "These tests guard behaviour that already works and that this change puts at risk."]
        for entry in protect:
            lines += [*labelled_cases(entry.get("requirement", ""), entry),
                      f"  - Goes through: `{entry.get('owner', '?')}`", f"  - Test: `{entry['id']}`"]
    lines += ["", "## Your answers"]
    lines += [f"{n}. {a['question']} — **{a['answer']}**" for n, a in enumerate(state["answers"], 1)] or ["None asked."]
    lines += ["", "## Parked, not part of this change"]
    lines += [f"- {title}" for title in state["parked"]] or ["Nothing parked."]
    return "\n".join(lines)


def render_source(state, entry):
    kind, _, body = entry.get("source", "").partition(":")
    body = body.strip()
    if kind == "answer" and body.isdigit() and 1 <= int(body) <= len(state["answers"]):
        return [f"  - From your answer {body}"]
    return [f"  - From the request: \"{body}\""] if kind == "request" else []


def examples(entry):
    return [line for line in entry.get("example", "").split("\n") if line.strip()]


def labelled_cases(label, entry):
    """A bulleted label followed by the entry's example, or by each of its cases on a line of its own."""
    cases = examples(entry)
    if len(cases) == 1:
        return ["", f"- **{label}:** {cases[0]}"]
    return ["", f"- **{label}**, checking each case:", *(f"  - {case}" for case in cases)]


def render_entry(state, entry):
    label = {"add": "New test", "change": "Existing test to change", "remove": "Existing test to remove"}[entry["action"]]
    out = labelled_cases(label, entry)
    if entry["action"] == "change":
        out.append(f"  - Today it says: {entry.get('was', '?')}")
    if entry["action"] in ("change", "remove"):
        out.append(f"  - Why: {entry.get('reason', '?')}")
    if entry["action"] != "remove":
        owner = f"`{entry.get('owner', '?')}`"
        if entry.get("new_owner"):
            owner += f" (new; no existing owner fits because: {entry['new_owner']})"
        out.append(f"  - Goes through: {owner}")
    return [*out, *render_source(state, entry), f"  - Test: `{entry['id']}`"]


def readable_plan(root, state):
    entries, problems = read_plan(root, state)
    if any(e["action"] not in ACTIONS for e in entries):
        raise Refused("The plan cannot be printed yet:\n" + "\n".join(f"- {p}" for p in problems))
    return entries, problems


def render_changes(state, entries):
    changes = {kind: ids for kind, ids in changes_since_approval(state, entries).items() if ids}
    lines = ["", "## Since your last approval"]
    for kind, ids in changes.items():
        lines += [f"- {kind}: " + ", ".join(f"`{i}`" for i in ids)]
    return "\n".join(lines if changes else [*lines, "Nothing has changed."])


def cmd_plan(root, args):
    state = load(root)
    entries, problems = readable_plan(root, state)
    print(render(state, entries))
    if state.get("approved"):
        print(render_changes(state, entries))
    if problems:
        raise Refused("The plan cannot be approved yet:\n" + "\n".join(f"- {p}" for p in problems))


def cmd_approve(root, args):
    state = load(root)
    entries, problems = read_plan(root, state)
    if problems:
        raise Refused("The plan cannot be approved yet:\n" + "\n".join(f"- {p}" for p in problems))
    if not entries:
        raise Refused("The plan has no tests.")
    if state["on"]:
        require_reached_unchanged(state, entries)
        state.setdefault("amendments", []).append(state["approved"])
    require_green(root, state, "with the planned tests skipped")
    state["approved"] = {"fingerprint": fingerprint(entries), "kept": fingerprint(entries, without_removed=True),
                         "entries": entry_prints(entries), "reason": args.reason, "at": now()}
    state.pop("locked", None)
    state.pop("removing", None)
    save(root, state)
    follow = "write and review the test bodies, then `fbk.py lock`" if state["bodies"] == "author" else "`fbk.py tasks`"
    if state["on"]:
        follow = follow.replace("the test bodies", "the bodies of the added and changed tests") + "; task numbers may have moved"
    print(f"Approved: {len(entries)} tests. Next: {follow}.")


def require_reached_unchanged(state, entries):
    """An amendment mid-build leaves alone every test the build has already reached."""
    changes = changes_since_approval(state, entries)
    touched = [i for i in state["on"] if i in changes["Changed"] or i in changes["Dropped"]]
    if touched:
        raise Refused("The build has already reached these tests, so their marks stay as approved: " + ", ".join(touched)
                      + ". Restore them; an amendment adds tests or changes tests the build has not reached yet.")


def cmd_lock(root, args):
    state = load(root)
    if state["bodies"] != "author":
        raise Refused("This plan has the implementer write each test body, so there is no lock; go to `fbk.py tasks`.")
    entries, problems = read_plan(root, state)
    require_plan_unchanged(state, entries, problems)
    require_green(root, state, "with the planned tests skipped")
    state["locked"] = sorted({e["file"] for e in entries})
    for name in state["locked"]:
        copy = locked_copy(root, name)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text((root / name).read_text())
    save(root, state)
    print(f"Locked {len(state['locked'])} test files. Next: `fbk.py tasks`.")


def cmd_tasks(root, args):
    state = load(root)
    entries, _ = readable_plan(root, state)
    on = set(state["on"])
    for task in tasks(entries):
        done = sum(t["id"] in on for t in task["tests"])
        print(f"Task {task['number']}: {task['owner']} ({done} of {len(task['tests'])} tests reached)")
        for test in task["tests"]:
            print(f"  {'reached' if test['id'] in on else 'waiting'} {test['id']}")


def cmd_brief(root, args):
    state = load(root)
    entries, problems = read_plan(root, state)
    require_plan_unchanged(state, entries, problems)
    task = find_task(entries, args.task)
    owners = {}
    for entry in entries:
        if entry["action"] != "remove":
            owners.setdefault(entry["owner"], []).append(entry.get("requirement", ""))
    print(f"# Task {task['number']}: {task['owner']}\n")
    print(f"Check command: `{shlex.join(state['check'])}`")
    if state.get("lint"):
        print(f"Lint command: `{shlex.join(state['lint'])}` ({sum(state['lint_start'].values())} findings when the plan started)")
    print(f"Test bodies: {'written and locked; when you reach a test, remove its skip and leave the rest of the test file as it is' if state['bodies'] == 'author' else 'you write each one when you reach it'}\n")
    print("## Tests, in order")
    for test in task["tests"]:
        print(f"- `{test['id']}`\n  - Requirement: {test['requirement']}\n" + "\n".join(f"  - Example: {case}" for case in examples(test)))
    print("\n## Who owns what in this change")
    for owner, requirements in owners.items():
        print(f"- `{owner}`: {'; '.join(dict.fromkeys(requirements))}")
    print(f"\nGet the first test with `fbk.py next {task['number']}`.")


def close_step(root, state, task, open_step, review, when):
    if not (review and review.strip()):
        raise Refused(f"Finish the step for `{open_step['id']}` first: tidy the code it touched, then pass "
                      "`--review \"<what you reviewed and what you changed, or why nothing needed changing>\"`.")
    require_green(root, state, when)
    require_no_new_findings(root, state)
    state["steps"].append({"id": open_step["id"], "task": task["number"], "review": review, "at": now()})


def cmd_next(root, args):
    state = load(root)
    entries, problems = read_plan(root, state)
    require_plan_unchanged(state, entries, problems)
    require_lock(root, state, entries)
    task = find_task(entries, args.task)
    on = set(state["on"])
    reviewed = {s["id"] for s in state["steps"]}
    open_step = next((t for t in task["tests"] if t["id"] in on and t["id"] not in reviewed), None)
    upcoming = next((t for t in task["tests"] if t["id"] not in on), None)
    when = "before you move to the next test" if upcoming else "before the task ends"
    if open_step:
        close_step(root, state, task, open_step, args.review, when)
    else:
        require_green(root, state, when)
    if upcoming is None:
        save(root, state)
        print(f"Task {task['number']} is complete: every test in it is done and the whole suite passes.")
        return
    state["on"].append(upcoming["id"])
    save(root, state)
    print(f"Next test: `{upcoming['id']}`\n  Requirement: {upcoming['requirement']}\n" + "\n".join(f"  Example: {case}" for case in examples(upcoming)))
    if state["bodies"] == "implementer":
        print("  Remove its skip, write its body, see it fail for the right reason, then make it pass.")
    else:
        print("  Remove its skip and nothing else, then make it pass with the smallest change.")


def tidy_by(state):
    return state.get("tidy") or ("self" if state.get("session") == "one" else "agent")


def cmd_status(root, args):
    state = load(root)
    entries, problems = read_plan(root, state)
    stepped = [e for e in entries if e["action"] in STEPPED]
    print(f"Work done by: {('this one session, with no subagents' if tidy_by(state) == 'self' else 'this one session') if state.get('session') == 'one' else 'a subagent for each piece'}")
    print(f"Final refactor by: {'this session' if tidy_by(state) == 'self' else 'a fresh subagent'}")
    print(f"Bodies written by: the {'test author (locked)' if state['bodies'] == 'author' else 'implementer'}")
    print(f"Plan: {len(entries)} tests, {len(problems)} problems; "
          f"approved: {'yes' if state.get('approved') else 'no'}; locked: {'yes' if state.get('locked') else 'no'}")
    print(f"Reached: {sum(e['id'] in state['on'] for e in stepped)} of {len(stepped)}; steps reviewed: {len(state['steps'])}")


def require_complete(root, state, entries):
    """The build has reached and reviewed every stepped test, and the tests marked for removal are gone."""
    stepped = [e["id"] for e in entries if e["action"] in STEPPED]
    done = {s["id"] for s in state["steps"]}
    missing = [i for i in stepped if i not in state["on"] or i not in done]
    if missing:
        raise Refused("The build has not reached and reviewed these tests yet: " + ", ".join(missing))
    removed = [e["id"] for e in entries if e["action"] == "remove"]
    if removed:
        if not state.get("removing"):
            require_lock(root, state, entries)
            state["removing"] = True  # the lock is released so the marked tests can be deleted
            save(root, state)
        raise Refused("Delete these tests and their marks, which the plan marks for removal, then run `finish` again: " + ", ".join(removed))
    if fingerprint(entries) != state["approved"]["kept"]:
        raise Refused("The remaining marks differ from the approved plan; only the tests marked for removal may go.")


def cmd_finish(root, args):
    state = load(root)
    if not args.abandon:
        entries, problems = read_plan(root, state)
        if problems:
            raise Refused("The plan no longer reads cleanly:\n" + "\n".join(f"- {p}" for p in problems))
        if not state.get("approved"):
            raise Refused("Nothing was approved; `finish --abandon` drops the plan.")
        require_complete(root, state, entries)
        require_lock(root, state, entries)
        require_no_new_findings(root, state)
        require_green(root, state, "with no planned test still skipped")
        label_finished(root, state)
    state["finished"] = now()
    state["request"] = (root / STATE_DIR / "request.md").read_text()
    save(root, state)
    stamp = state["finished"].replace(":", "")
    state_path(root).rename(root / STATE_DIR / f"finished-{stamp}.json")
    close_retrospective(root, state, stamp)
    (root / STATE_DIR / "request.md").unlink()  # the finished record now holds the request; nothing of this plan is left for the next
    shutil.rmtree(root / STATE_DIR / "locked", ignore_errors=True)
    print("Abandoned: tests still carrying a planned mark will join the next plan unless the mark is removed." if args.abandon
          else "Finished: the build has reached every planned test, the suite passes, and each plan mark is now an `fbk:acceptance` label.")


def use_folder_from_before_0_7_2(root):
    """Carry on with plans kept in the old folder, and ask the operator to rename it rather than moving their files."""
    global STATE_DIR
    if not (root / STATE_DIR).exists() and (root / OLD_STATE_DIR).is_dir():
        STATE_DIR = OLD_STATE_DIR
        print(f"Note: this project's plans are in {OLD_STATE_DIR}/, the folder Firebreak used before 0.7.2. "
              f"Rename it to .fbk/build/ (`mv {OLD_STATE_DIR} .fbk/build`); a later release stops reading the old name.",
              file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="project root (default: current folder)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="start a plan from the operator's request")
    p.add_argument("--request", required=True, help="file holding the request, word for word")
    p.add_argument("--check", required=True, help="command that runs the project's whole test suite")
    p.add_argument("--bodies", choices=("author", "implementer"),
                   help="who writes test bodies: a separate author before the lock (the default), or the implementer at each step")
    p.add_argument("--session", choices=("agents", "one"), default="agents",
                   help="who does the work: a subagent for each piece (the default), or this one session for all of it")
    p.add_argument("--tidy", choices=("self", "agent"),
                   help="who does the final refactor of the whole change: a fresh subagent (the default with a subagent for each piece), or this session (the default with one session)")
    p.add_argument("--tests", nargs="+", default=[],
                   help="globs of the files that carry marks (default: every file git tracks or would track)")
    p.add_argument("--lint", help="linter command over the production code, printing one `path:line...` line per finding; "
                                  "each step and the finish then leave no more findings than the plan started with")
    p = sub.add_parser("answer", help="record an operator answer")
    p.add_argument("question")
    p.add_argument("answer")
    p = sub.add_parser("park", help="record something left out of this change")
    p.add_argument("title")
    sub.add_parser("plan", help="print the plan for the operator")
    p = sub.add_parser("approve", help="record the operator's approval of the printed plan")
    p.add_argument("--reason", required=True, help="the operator's words")
    sub.add_parser("lock", help="lock the reviewed test files")
    sub.add_parser("tasks", help="list tasks, grouped by owner")
    p = sub.add_parser("brief", help="print one task's brief for its implementer")
    p.add_argument("task", type=int)
    p = sub.add_parser("next", help="close the current step and name the task's next test")
    p.add_argument("task", type=int)
    p.add_argument("--review", help="the review of the step just finished")
    sub.add_parser("status", help="where the plan stands")
    p = sub.add_parser("finish", help="end the plan")
    p.add_argument("--abandon", action="store_true", help="drop the plan without the closing checks")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root).resolve()
    use_folder_from_before_0_7_2(root)
    try:
        globals()[f"cmd_{args.command}"](root, args)
    except Refused as refusal:
        log_refusal(root, args.command, refusal)
        print(f"Refused: {refusal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
