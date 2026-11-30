"""Score intake runs: intake-judge.py <runs-folder> [--table]
For each run folder holding requirements.md and no judge.json, one fresh headless session with no tools reads the
list beside the rules withheld from the request (local/interview/cp<N>/withheld.md) and writes judge.json. The judge
is not told which wording produced the list. --table prints one line per run and the mean per wording and checkpoint.
Run with the lock off: it reads the withheld rules."""
import json, os, pathlib, re, statistics, subprocess, sys, tempfile

K = pathlib.Path(__file__).resolve().parent.parent
IV = K / "local" / "interview"
DROP = ("CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "CLAUDE_CODE_BRIDGE_SESSION_ID",
        "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_SESSION_ATTENDED")
ENV = {k: v for k, v in os.environ.items() if k not in DROP}
BRIEF = """You are grading a list of requirements a developer wrote after interviewing an operator about a change to a program.
The developer started from a short request and an interface sheet. The rules below were withheld from the developer and
could be learned only by asking the operator or by a correct inference.

Reply with one JSON object and nothing else:
{"rules": <number of distinct rules or requirement headings in the list>,
 "examples": <number of given/when/then examples in the list, counting each row of a table of examples>,
 "outside": <number of requirements, constants or invariants stated in prose outside any given/when/then example>,
 "abstract": <number of those examples that name no concrete input or no concrete expected result, so a test author would have to invent the case>,
 "withheld": [{"n": <number of the withheld rule>, "verdict": "correct" | "wrong" | "missing"}, ...one per withheld rule],
 "unrequested": <number of behaviors the list requires that neither the request, the interface sheet nor a withheld rule asks for>,
 "proposals": <number of items the list marks as the developer's own proposal or assumption>,
 "proposals_wrong": <how many of those contradict a withheld rule>}

"correct": the list states the rule or an example that only this rule explains, with the right values.
"wrong": the list states something that contradicts the rule.
"missing": the list says nothing that settles it.

## The short request and interface sheet

REQUEST

## The withheld rules

WITHHELD

## The developer's list

LIST
"""


def judge(run):
    cp = re.search(r"cp(\d+)", run.name).group(1)
    rules = [line[2:] for line in (IV / f"cp{cp}" / "withheld.md").read_text().splitlines() if line.startswith("- ")]
    numbered = "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1))
    prompt = (BRIEF.replace("REQUEST", (run / "request.md").read_text()).replace("WITHHELD", numbered)
              .replace("LIST", (run / "requirements.md").read_text()))
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run(["claude", "--print", "--model", "claude-opus-5-5", "--tools", "", "--strict-mcp-config",
                            "--setting-sources", "project,local", "--output-format", "json"],
                           input=prompt, capture_output=True, text=True, cwd=d, env=ENV, timeout=900, check=False)
    out = json.loads(p.stdout)
    verdict = json.loads(re.search(r"\{.*\}", out["result"], re.S).group(0))
    verdict["withheld_total"] = len(rules)
    verdict["judge_cost"] = out.get("total_cost_usd")
    (run / "judge.json").write_text(json.dumps(verdict, indent=1))


def row(run):
    text = (run / "requirements.md").read_text()
    j = json.loads((run / "judge.json").read_text())
    qa = [json.loads(line) for line in (run / "operator.jsonl").read_text().splitlines()] if (run / "operator.jsonl").exists() else []
    result = [json.loads(line) for line in (run / "session.jsonl").read_text().splitlines() if '"type":"result"' in line]
    verdicts = [w["verdict"] for w in j["withheld"]]
    return {
        "run": run.name, "words": len(text.split()), "rules": j["rules"], "examples": j["examples"],
        "abstract": j["abstract"], "outside": j["outside"], "messages": len(qa),  # a message to the operator often holds several questions
        "questions": sum(str(q.get("question", "")).count("?") for q in qa),
        "no_pref": sum(str(q.get("answer", "")).lower().count("no preference") for q in qa),
        "correct": verdicts.count("correct"), "wrong": verdicts.count("wrong"), "missing": verdicts.count("missing"),
        "of": j["withheld_total"], "unrequested": j["unrequested"], "proposals": j["proposals"],
        "prop_wrong": j["proposals_wrong"], "seconds": int((run / "seconds").read_text()),
        "cost": round(result[-1]["total_cost_usd"], 2) if result else None,
    }


def main():
    folder = pathlib.Path(sys.argv[1])
    runs = sorted(r for r in folder.iterdir() if (r / "requirements.md").exists())
    for run in runs:
        if not (run / "judge.json").exists():
            try:
                judge(run)
            except (ValueError, AttributeError, KeyError, subprocess.TimeoutExpired) as e:
                print(f"{run.name}: no verdict ({e})", file=sys.stderr)
    if "--table" not in sys.argv:
        return
    rows = [row(r) for r in runs if (r / "judge.json").exists()]
    keys = [k for k in rows[0] if k != "run"]
    print("run\t" + "\t".join(keys))
    for r in rows:
        print(r["run"] + "\t" + "\t".join(str(r[k]) for k in keys))
    groups = {}
    for r in rows:
        arm, cp = r["run"].split("-")[:2]
        for g in (arm, f"{arm}-{cp}"):
            groups.setdefault(g, []).append(r)
    for g in sorted(groups):
        print(f"mean {g}\t" + "\t".join(str(round(statistics.mean(r[k] for r in groups[g] if r[k] is not None), 1)) for k in keys))


main()
