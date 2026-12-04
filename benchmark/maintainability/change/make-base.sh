#!/usr/bin/env bash
# A finished build as a codebase for maintainers: make-base.sh <run-dir> <tag> <name>
# Writes local/anchors/<problem>/<name>, one commit holding the build's code at <tag> without the workflow's own files.
# The commit names neither the build nor its approach, because the maintainer can read it. Env: PROBLEM.
set -euo pipefail
[ $# -eq 3 ] || { echo "usage: make-base.sh <run-dir> <tag> <name>" >&2; exit 2; }
. "$(dirname "$0")/../settings.sh"; R=$(realpath "$1"); D=$LOCAL/anchors/${PROBLEM:-circuit_eval}/$3
[ -e "$D" ] && { echo "refusing: $D exists" >&2; exit 2; }
mkdir -p "$D"; git -C "$R/project" archive "$2" | tar -x -C "$D"; rm -rf "$D/.claude" "$D/.fbk" "$D/prompt.md"; cd "$D"
git init -q; git add -A; git -c user.name=dev -c user.email=dev@x commit -q -m "Current code"; echo "$3: $(git ls-files | wc -l) files"
