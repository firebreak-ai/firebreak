#!/usr/bin/env bash
# Measure the intake step alone: from a short request to a written list of requirements, with a simulated operator.
#   intake-batch.sh               (env: CPS "6 7 8", ARMS "skill plain", RUNS 3, JOBS 3, OUT local/intake-runs)
# Each run is one session named <arm>-cp<N>-<n> under OUT. It gets the starting program, request.md (the paragraph
# request and interface sheet of local/interview/cp<N>, rules left out) and the wording in prompts/intake/<arm>.txt.
# It asks through a command; build/operator-server.py answers from the full specification and logs each question.
# The session writes requirements.md and stops: nothing is built. Starts are those of interview-batch.sh.
# Everything that reads the answers happens before the lock goes on. intake-judge.py reads the results afterwards.
. "$(dirname "$0")/../settings.sh"; need SCB_PROBLEMS
PROB=circuit_eval; O=$(realpath -m "${OUT:-$LOCAL/intake-runs}"); WORK=${WORK:-$HOME/.cache/wk}; IV=$LOCAL/interview
SB=$(realpath "${SRCBUILD:-$LOCAL/runs-ce/fbktl-one-tidy-2}")
mkdir -p "$O" "$WORK" && chmod 300 "$WORK" || exit 2
TOOLS="$HOME/.cache/wk-tools"; mkdir -p "$TOOLS" && chmod 300 "$TOOLS" || exit 2
. "$K/build/build-lib.sh"  # CLEAN_ENV
rnd() { od -An -N8 -tx1 /dev/urandom | tr -d ' \n'; }
start_for() {  # the start a checkpoint builds on; made once from the source build's tag
  local cp=$1 s; [ "$cp" = 6 ] && { echo "$LOCAL/starts/$PROB-cp5"; return; }
  s="$LOCAL/starts/$PROB-iv-cp$((cp-1))"
  [ -d "$s" ] || { mkdir "$s" && git -C "$SB/project" archive "cp$((cp-1))" | tar -x -C "$s" && rm -rf "$s/.claude" &&
    ( cd "$s" && git init -q && git config user.email e2e@example.invalid && git config user.name e2e && git add -A &&
      git commit -qm "Starting codebase" && git tag start ) || return 1; }
  echo "$s"
}
declare -A WD TD; RUNSLIST=(); SERVERS=(); port=${PORT0:-47400}
for cp in ${CPS:-6 7 8}; do
  s=$(start_for "$cp") || { echo "no start for checkpoint $cp" >&2; exit 2; }
  spec="$TOOLS/spec-$cp-$$.md"; python3 "$K/setup/render-prompt.py" "$cp" "$PROB" tests > "$spec" || exit 2
  for arm in ${ARMS:-skill plain}; do for n in $(seq "${RUNS:-3}"); do
    r="$arm-cp$cp-$n"; [ -e "$O/$r" ] && { echo "skipping $r: it exists"; continue; }
    mkdir "$O/$r" || exit 2; RUNSLIST+=("$r"); w="$WORK/$(rnd)"; t="$TOOLS/$(rnd)"; WD[$r]=$w; TD[$r]=$t; mkdir "$t"
    git clone -q "$s" "$w" && rm -rf "$w/.git" || exit 2
    { sed 's/\bcircopt \(stats\|lint\|dot\|cone\|truth-table\|equiv\|opt\) /python circopt.py \1 /' "$IV/cp$cp/request-paragraph.md"; echo
      sed 's/^    circopt /    python circopt.py /' "$IV/cp$cp/interface.md"; } > "$w/request.md" || exit 2
    port=$((port+1))
    printf '#!/usr/bin/env bash\n[ -n "$*" ] || { echo "usage: ask-operator \\"<question>\\"" >&2; exit 2; }\nprintf "%%s" "$*" | curl -sS --max-time 660 --data-binary @- http://127.0.0.1:%s/\necho\n' "$port" > "$t/ask-operator"; chmod 755 "$t/ask-operator"
    python3 "$K/build/operator-server.py" "$port" "$spec" "$IV/operator-brief.md" "$t/operator.jsonl" < /dev/null > "$t/server.err" 2>&1 & SERVERS+=($!); disown
    sed "s|ASKCMD|$t/ask-operator|" "$K/prompts/intake/$arm.txt" > "$t/ask.txt"; cp "$w/request.md" "$O/$r/"
  done; done
done
sleep 2; rm -f "$TOOLS"/spec-*-$$.md  # the servers hold the specifications in memory from here on
set -m; "$K/change/lock.sh" lock || { kill "${SERVERS[@]}" 2>/dev/null; exit 1; }
"$K/change/lock.sh" add "$IV"
cleanup() { for j in $(jobs -p); do kill -- -$j 2>/dev/null; done; wait 2>/dev/null; kill "${SERVERS[@]}" 2>/dev/null; "$K/change/lock.sh" unlock
  for r in "${RUNSLIST[@]}"; do cp "${TD[$r]}/operator.jsonl" "$O/$r/" 2>/dev/null; cp "${WD[$r]}/requirements.md" "$O/$r/" 2>/dev/null; done; }
trap cleanup EXIT; trap 'exit 130' INT TERM
one() {  # run name
  local r=$1 w=${WD[$1]} t=${TD[$1]} start set; cd "$w" || return; set=$("$K/change/clean-settings.sh" "$w") || return
  start=$(date +%s)
  "${CLEAN_ENV[@]}" CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1 timeout --signal=TERM --kill-after=30s "${LIMIT:-2400}" \
    claude --dangerously-skip-permissions --strict-mcp-config --setting-sources project,local --settings "$set" \
    --model claude-opus-5-5 --output-format stream-json --verbose --print "$(cat "$t/ask.txt")" > "$O/$r/session.jsonl" 2> "$O/$r/session.err"
  echo $? > "$O/$r/exit"; echo $(( $(date +%s) - start )) > "$O/$r/seconds"
}
for r in "${RUNSLIST[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-3}" ]; do wait -n; done
  one "$r" &
done
wait
echo ALLDONE
