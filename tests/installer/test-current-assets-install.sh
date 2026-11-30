#!/usr/bin/env bash
set -uo pipefail

PASS=0
FAIL=0
TOTAL=0

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
INSTALL_SCRIPT="$PROJECT_ROOT/installer/install.sh"

ok() {
  TOTAL=$((TOTAL + 1))
  PASS=$((PASS + 1))
  echo "ok $TOTAL - $1"
}

not_ok() {
  TOTAL=$((TOTAL + 1))
  FAIL=$((FAIL + 1))
  echo "not ok $TOTAL - $1"
  fbk_diag "$1${2:+: $2}"
}

setup_mock_home() {
  MOCK_HOME=$(mktemp -d)
}

source "$PROJECT_ROOT/tests/lib/test-report.sh"
fbk_test_init "$0" || exit 2

for prerequisite in python3 uv; do
  if ! command -v "$prerequisite" >/dev/null 2>&1; then
    echo "Bail out! setup error: required command unavailable: $prerequisite"
    exit 2
  fi
done

echo "TAP version 13"

# Setup
setup_mock_home

# Phase 1: Install
HOME="$MOCK_HOME" fbk_run "install" bash "$INSTALL_SCRIPT" --source "$PROJECT_ROOT/assets" --target "$MOCK_HOME/.claude" >/dev/null 2>&1
INSTALL_EXIT=$?

if [ "$INSTALL_EXIT" -ne 0 ]; then
  not_ok "installer exits 0" "exit code: $INSTALL_EXIT"
  echo "1..$TOTAL"
  exit 1
fi
ok "installer exits 0"

# Exactly the six skills of this release are installed.
INSTALLED_SKILLS=$(ls "$MOCK_HOME/.claude/skills" 2>/dev/null | tr '\n' ' ')
EXPECTED_SKILLS="fbk-context-asset-authoring fbk-cross-model-review fbk-grilling fbk-refactor fbk-test-cleanup fbk-testplan "
if [ "$INSTALLED_SKILLS" = "$EXPECTED_SKILLS" ]; then
  ok "exactly the six skills are installed"
else
  not_ok "exactly the six skills are installed" "found: $INSTALLED_SKILLS"
fi

# Every file the skills and guides send a session to, including the test-list flow.
MISSING=""
for f in skills/fbk-refactor/SKILL.md fbk-docs/refactor.md skills/fbk-test-cleanup/SKILL.md skills/fbk-test-cleanup/test-trim.md fbk-docs/test-integrity.md fbk-docs/scoring-kit/procedure.md fbk-docs/scoring-kit/kit-writer.md fbk-scripts/run-kit.py skills/fbk-cross-model-review/SKILL.md skills/fbk-cross-model-review/references/cross-model-review-guide.md fbk-scripts/cross_review.py skills/fbk-grilling/SKILL.md skills/fbk-context-asset-authoring/SKILL.md fbk-docs/fbk-context-assets.md \
         skills/fbk-testplan/SKILL.md fbk-scripts/testplan.py fbk-docs/testplan/plan.md fbk-docs/testplan/build.md fbk-docs/testplan/build-one-context.md fbk-docs/testplan/steps.md fbk-docs/testplan/steps-own-tests.md fbk-docs/testplan/test-author.md fbk-docs/testplan/test-review.md; do
  [ -f "$MOCK_HOME/.claude/$f" ] || MISSING="$MISSING $f"
done
if [ -z "$MISSING" ]; then
  ok "every file the skills name is installed"
else
  not_ok "every file the skills name is installed" "missing:$MISSING"
fi

# The installed tool starts a plan in each way of building the plan guide offers.
if HOME="$MOCK_HOME" fbk_run "start a test-list plan each way" python3 - "$MOCK_HOME/.claude" <<'PYEOF'
import subprocess, sys
from pathlib import Path
root = Path(sys.argv[1])
tool = root / 'fbk-scripts/testplan.py'
ways = {
    'one': (['--session', 'one', '--tidy', 'agent'], ['Work done by: this one session', 'Final refactor by: a fresh subagent']),
    'agents': ([], ['Work done by: a subagent for each piece', 'Bodies written by: the test author (locked)']),
}
for name, (flags, expected) in ways.items():
    project = root.parent / f'testplan-{name}'
    (project / 'tests').mkdir(parents=True)
    (project / 'request.txt').write_text('Orders of 100 or more get 10% off.\n')
    started = subprocess.run([sys.executable, str(tool), 'init', '--request', 'request.txt', '--check', 'true', *flags],
                             cwd=project, capture_output=True, text=True)
    assert started.returncode == 0, (name, started.stdout, started.stderr)
    status = subprocess.run([sys.executable, str(tool), 'status'], cwd=project, capture_output=True, text=True)
    assert status.returncode == 0, (name, status.stderr)
    for line in expected:
        assert line in status.stdout, (name, line, status.stdout)
PYEOF
then
  ok "installed testplan.py starts a plan in one session and with separate subagents"
else
  not_ok "installed testplan.py starts a plan in one session and with separate subagents"
fi

# The 0.6.0 runtime is gone: no hooks, no agents, no dispatcher.
if HOME="$MOCK_HOME" python3 -c "import json,sys; sys.exit(1 if json.load(open('$MOCK_HOME/.claude/settings.json')).get('hooks') else 0)"; then
  ok "no hooks installed"
else
  not_ok "no hooks installed" "settings.json has hooks"
fi

PRESENT=""
for f in agents fbk-scripts/fbk.py fbk-scripts/fbk; do
  [ ! -e "$MOCK_HOME/.claude/$f" ] || PRESENT="$PRESENT $f"
done
if [ -z "$PRESENT" ]; then
  ok "no 0.6.0 agents or dispatcher installed"
else
  not_ok "no 0.6.0 agents or dispatcher installed" "found:$PRESENT"
fi

# Phase 2: Uninstall
HOME="$MOCK_HOME" fbk_run "uninstall" bash "$INSTALL_SCRIPT" --uninstall --target "$MOCK_HOME/.claude" >/dev/null 2>&1

# fbk-scripts tree gone after uninstall
if [ ! -d "$MOCK_HOME/.claude/fbk-scripts" ]; then
  ok "fbk-scripts tree absent after uninstall"
else
  not_ok "fbk-scripts tree absent after uninstall" "directory still exists"
fi

# Summary
echo ""
echo "# $PASS/$TOTAL tests passed"
echo "1..$TOTAL"

if [ "$FAIL" -gt 0 ]; then
  exit 1
fi
exit 0
