#!/usr/bin/env bash
# Check that a Firebreak version still has what the benchmark's prompts and driver name:
#   check-fbk-interface.sh [commit | absolute path of an assets folder]     (default: the working tree's assets/)
# It reads files only and costs nothing. It checks the workflows the version has: for the 0.6.0 phase workflow, every
# skill a phase prompt names exists, the guide the council prompts point to exists and the driver's phase names are the
# workflow's; for the build workflow, every skill its prompts folder names exists. A version from 0.7.3 is a plugin named
# firebreak; an earlier one has an installer that takes --target and --source. It cannot check what only a real session shows (how a closed phase is recorded in
# .fbk/<unit>/state.json, what the skills ask the operator), so after it passes, run one checkpoint for real:
#   CPS="6 6" FBK_ASSETS=<commit> build/fbk-drive.sh start <run>   and the five turns, as the README describes.
set -uo pipefail
. "$(dirname "$0")/../settings.sh"
V=${1:-}; T=
case $V in
  "") A="$REPO/assets" ;;
  /*) A=$V ;;
  *)  T=$(mktemp -d) && git -C "$REPO" archive "$V" assets | tar -x -C "$T" && A="$T/assets" || { echo "cannot export assets of $V" >&2; exit 2; } ;;
esac
trap '[ -n "$T" ] && rm -rf "$T"' EXIT
[ -d "$A/skills" ] || { echo "no skills folder in $A" >&2; exit 2; }
bad=0; miss() { echo "MISSING: $*"; bad=1; }

named_skills() {  # every skill the given prompt files name exists in this version
  local f s
  for f in "$@"; do
    for s in $(grep -o 'fbk-[a-z-]* skill' "$f" | cut -d' ' -f1 | sort -u); do
      [ -f "$A/skills/$s/SKILL.md" ] || miss "skill $s, named in ${f#"$K"/}"
    done
  done
}
found=
if [ -f "$A/skills/fbk-intent/SKILL.md" ]; then  # the 0.6.0 phase workflow, up to v0.7.0
  found=1; named_skills "$K"/prompts/fbk*/[1-5]-*.txt
  if grep -qi 'review selection guide' "$K"/prompts/fbk*/*.txt; then
    [ -n "$(find "$A" -iname '*review-selection*' -print -quit)" ] || miss "a review selection guide, named in the council prompts"
  fi
  for p in intent design spec breakdown implement; do
    [ -f "$A/skills/fbk-$p/SKILL.md" ] || miss "phase skill fbk-$p (the driver's turn names and the stand-in session assume these five phases)"
  done
fi
S=$(build_skill "$A")  # the build workflow: fbk-testplan up to 0.7.1, fbk-build from 0.7.2
if [ -f "$A/skills/$S/SKILL.md" ]; then
  found=1; named_skills "$K/prompts/$S"/*.txt
fi
[ -n "$found" ] || miss "a workflow the kit can drive: neither the phase skills nor a build skill (fbk-build or fbk-testplan)"
if is_fbk_plugin "$A"; then  # sessions load a copy of it with --plugin-dir
  [ "$(jq -r .name "$A/.claude-plugin/plugin.json")" = firebreak ] || miss "the plugin name firebreak in .claude-plugin/plugin.json"
elif [ -z "$T" ]; then miss "a plugin manifest: a folder from before 0.7.3 is installed by its own commit's installer, so name the commit"
else
  inst=$(git -C "$REPO" show "$V:installer/install.sh" 2>/dev/null)  # before 0.7.3 the kit runs the installer of the same commit (build/build-lib.sh, run_fbk_installer)
  for o in --target --source; do grep -q -- "$o)" <<< "$inst" || miss "installer option $o in $V's installer/install.sh"; done
fi
[ $bad = 0 ] && echo "ok: the prompts and driver match $A" || { echo "update the prompts or the driver (README, \"When Firebreak changes\") before building"; exit 1; }
