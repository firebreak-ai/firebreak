"""Render SlopCodeBench's just-solve prompt for a checkpoint, as its local-py environment would: render-prompt.py <cp> [problem] [tests]
The prompt wording is SlopCodeBench's configs/prompts/just-solve.jinja (MIT, see NOTICE.md); the spec is read from SCB_PROBLEMS.
A third argument `tests` adds one line saying the project already has a passing test suite (for runs from a common start).
STACK=go or STACK=rust in the environment asks for the program in that language instead of Python: the same request with
the language's own build, entry command and test command."""
import os, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from settings import setting

P = setting("SCB_PROBLEMS") or sys.exit("SCB_PROBLEMS is not set (see settings.example.env)")
cp, prob = int(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 else "etl_pipeline")
spec = open(f"{P}/{prob}/checkpoint_{cp}.md").read()
cfg = open(f"{P}/{prob}/config.yaml").read()
entry = re.search(r"^entry_file:\s*(\S+)", cfg, re.M).group(1)
spec = re.sub(r"<!--.*?-->", "", spec, flags=re.S)          # benchmark canary comment
STACKS = {  # language, what it may use, built program, build command, test command, whether the common start has tests
    "go": ("Go", "the standard library", entry, f"go build -o {entry} .", "go test ./...", False),
    "rust": ("Rust", "the standard library and, for JSON, the `serde` and `serde_json` crates already in `Cargo.toml`", f"target/release/{entry}", "cargo build --release", "cargo test", True),
}
stack = os.environ.get("STACK")
if stack and stack not in STACKS:
    sys.exit(f"unknown STACK {stack}: one of {', '.join(STACKS)}, or unset for Python")
language, uses, file, build, test, tested = STACKS[stack] if stack else ("Python", None, f"{entry}.py", None, None, True)
command = f"./{file}" if stack else f"python {file}"
spec = spec.replace("%%%ENTRYPOINT:entry_file%%%", file).replace("%%%ENTRYPOINT:entry_command%%%", command)
venv = (f"Write the program in {language}, using {uses}. `{build}` in the project folder must build it, and it is run as `{command}`."
        if stack else "Use a virtual environment and ensure that a `requirements.txt` is present with any dependencies you need to solve the problem."
        if cp == 1 else "Keep using the same virtual environment you started with, update `requirements.txt` with any new dependencies you need.")
tests = (f"\nThe project has no tests of its own yet; tests are run with `{test}`." if not tested else
         f"\nThe project already has a test suite in `tests/` that passes; it is run with `{test}`." if stack else
         "\nThe project already has a test suite in `tests/` that passes; it is run with `.venv/bin/python -m pytest`.") if sys.argv[3:] == ["tests"] else ""
print(f"Implement a program that 100% solves the specification. That is all you need to do.\n{venv}{tests}\n\nYour task is:\n{spec.strip()}")
