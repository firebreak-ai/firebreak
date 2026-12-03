# Shared by chain-scb.sh, fbk-drive.sh and refactor-run.sh (sourced): the pieces of a build that are the same whoever drives it.
# The caller sets K, LAB, ARM, PROB, START, FIRST, W (work folder), L (the run's files) and defines install_arm, wf_label, log.
CLEAN_ENV=(env -u CLAUDE_CODE_CHILD_SESSION -u CLAUDE_CODE_SESSION_ID -u CLAUDECODE -u CLAUDE_CODE_BRIDGE_SESSION_ID
  -u CLAUDE_CODE_MESSAGING_SOCKET -u CLAUDE_CODE_MESSAGING_TOKEN -u CLAUDE_CODE_SESSION_ATTENDED)
name() { od -An -N8 -tx1 /dev/urandom | tr -d ' \n'; }
SP=; await() { SP=${1:-$!}; wait "$SP"; local rc=$?; SP=; return $rc; }  # the session runs in the background, so an interrupt reaches the script at once
result() { jq -cR 'fromjson? | select(.type == "result")' "$1.jsonl" 2>/dev/null | tail -1 > "$1.json"; }
clone_start() {  # a new workspace in $W from the common start, the arm's workflow installed, tagged cp<FIRST-1>; leaves the shell in $W
  git clone -q "$START" "$W" || return 1; cd "$W" || return 1; git remote remove origin
  rm -rf .git/logs; echo 'tdd-events*' >> .git/info/exclude  # the clone's log names the kit; the skeleton's test recorder writes tdd-events.jsonl
  git config user.email e2e@example.invalid; git config user.name e2e
  if [ -z "${STACK:-}" ]; then  # a Python codebase
    "$LAB/stacks/python-pytest/install.sh" > "$L/venv.log" 2>&1
    grep -qv '^[[:space:]]*\(#\|$\)' requirements.txt 2>/dev/null && uv pip install --python .venv/bin/python -r requirements.txt >> "$L/venv.log" 2>&1
  fi
  install_arm
  git add -A; git commit -qm "Start: $ARM workflow" --allow-empty; git tag cp$((FIRST-1))
  echo "$ARM $(wf_label) claude-opus-5-5 $PROB start $(basename "$START") $(git rev-parse --short start)" > "$L/arm.txt"
  echo "$FIRST" > "$L/start-first-cp.txt"
  log "start tagged cp$((FIRST-1))"
}
# Firebreak version $2 (a commit, or an absolute path to an assets folder), exported to assets folder $1, put into the
# project folder $3: as a plugin from 0.7.3, else by the installer of its own commit.
install_fbk() {
  if is_fbk_plugin "$1"; then copy_fbk_plugin "$1" "$2" "$3/.claude/fbk-plugin" && is_fbk_plugin "$3/.claude/fbk-plugin" ||
    { echo "the copy of $1 has no plugin manifest: is the folder ignored by git?" >&2; return 1; }
  else run_fbk_installer "$1" "$2" "$3/.claude"; fi
}
# The plugin in assets folder $1 (version $2) copied to folder $3, which freezes it for the run; fbk_plugin_args gives
# sessions the flag that loads it. A local folder is copied as git sees it (tracked and new files, not ignored ones), as
# a plugin install would; an export is copied whole.
copy_fbk_plugin() {
  mkdir -p "$3" || return 1
  case $2 in /*) if git -C "$1" rev-parse 2>/dev/null; then
    (cd "$1" && git ls-files -coz --exclude-standard . | tar --null -cf - -T -) | tar -xf - -C "$3"; return; fi;; esac
  cp -r "$1/." "$3"
}
# Assets folder $1 installed into folder $3 by the installer of its own commit $2, exported once to
# local/installer-<commit>: how a version from before 0.7.3 is installed.
run_fbk_installer() {
  case $2 in /*) echo "$1 is from before 0.7.3, which needs its own installer: set its commit instead" >&2; return 1;; esac
  local i="$LOCAL/installer-$2"; export_once "$2" installer "$i" || return 1
  bash "$i/install.sh" --target "$3" --source "$1"
}
# Folder $2 of this repository at commit $1, exported to folder $3 unless it is there already. A parallel build may be
# exporting the same one: then this waits up to a minute for it.
export_once() {
  [ -d "$3" ] || { mkdir "$3.new" && git -C "$REPO" archive "$1" "$2" | tar -x -C "$3.new" --strip-components=1 && mv "$3.new" "$3"; } ||
    { for _ in $(seq 60); do [ -d "$3" ] && break; sleep 1; done; [ -d "$3" ]; }
}
# The flag that loads the Firebreak plugin copied into the project in the current folder, if there is one.
fbk_plugin_args() { [ ! -d .claude/fbk-plugin ] || printf '%s\n' --plugin-dir "$PWD/.claude/fbk-plugin"; }
