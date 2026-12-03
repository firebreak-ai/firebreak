#!/usr/bin/env bash
# Measure the plan step's interview: build from a short request, with and without a simulated operator.
#   interview-batch.sh            (env: CPS "6 7 8", CONDS "floor interview", LEVEL paragraph|line, RUNS 3, JOBS 3,
#                                  ARMS "fbktl-one-tidy", CHAIN, FBK_ASSETS <commit or assets folder>, OUT local/iv-builds)
#   STOP_AT_APPROVAL=1 (read by chain-scb.sh): each session is stopped once the tool has approved its plan, before
#   anything is built; the session is told nothing different.
# Without CHAIN each run is one checkpoint in one session, named <cond>-<level>-cp<N>-<n> under OUT. With CHAIN=1 each
# run builds every checkpoint of CPS in turn in one workspace, as the full-specification builds in local/runs-ce did,
# and is named <cond>-<level>-chain-<n>. When ARMS is set, each name starts with its arm. A checkpoint's request is the
# usual prompt wording around local/interview/cp<N>/request-<level>.md and interface.md: names and shapes, with the
# rules left out.
#   floor      no operator: the session takes its own recommendation wherever it would ask (prompts/<build skill>/build.txt)
#   interview  the session asks through a command; build/operator-server.py answers from that checkpoint's full
#              specification with local/interview/operator-brief.md, and logs every question and answer to
#              <run>/operator-cp<N>.jsonl
# Starts: a run whose first checkpoint is 6 starts from local/starts/circuit_eval-cp5; one whose first is N > 6 from
# STARTS/circuit_eval-iv-cp<N-1>, one finished full-specification build at that checkpoint (made here once from SRCBUILD,
# default local/runs-ce/fbktl-one-tidy-2, its installed workflow removed). So without CHAIN every checkpoint is measured
# from a correct program, and none depends on another run.
# Everything that reads the answers happens before the lock goes on. No scoring here: score-build.sh <OUT>/<run>/run afterwards.
. "$(dirname "$0")/../settings.sh"; need SCB_PROBLEMS EXACT_LAB
PROB=circuit_eval; O=$(realpath -m "${OUT:-$LOCAL/iv-builds}"); WORK=${WORK:-$HOME/.cache/wk}; IV=$LOCAL/interview
ARM=${ARM:-fbktl-one-tidy}; LEVEL=${LEVEL:-paragraph}; SB=$(realpath "${SRCBUILD:-$LOCAL/runs-ce/fbktl-one-tidy-2}")
: "${FBK_ASSETS:?set FBK_ASSETS to the Firebreak commit or assets folder to install}"; export FBK_ASSETS
mkdir -p "$O" "$WORK" && chmod 300 "$WORK" || exit 2
TOOLS="$HOME/.cache/wk-tools"; mkdir -p "$TOOLS" && chmod 300 "$TOOLS" || exit 2
start_for() {  # the start a checkpoint builds on; made once from the source build's tag
  local cp=$1 s; [ "$cp" = 6 ] && { echo "${START5:-$LOCAL/starts/$PROB-cp5}"; return; }
  s="$LOCAL/starts/$PROB-iv-cp$((cp-1))"
  [ -d "$s" ] || { mkdir "$s" && git -C "$SB/project" archive "cp$((cp-1))" | tar -x -C "$s" && rm -rf "$s/.claude" &&
    ( cd "$s" && git init -q && git config user.email e2e@example.invalid && git config user.name e2e && git add -A &&
      git commit -qm "Starting codebase" && git tag start ) || return 1; }
  echo "$s"
}
CMD='python circopt.py'; ASKT=build-interview.txt
[ "${STACK:-}" = go ] && { CMD='.\/circopt'; ASKT=build-interview-go.txt; }  # STACK: the program is in Go or Rust (see chain-scb.sh); the start is a build in that language
[ "${STACK:-}" = rust ] && { CMD='.\/target\/release\/circopt'; ASKT=build-interview-rust.txt; }
HEAD="Implement a program that 100% solves the specification. That is all you need to do.
Keep using the same virtual environment you started with, update \`requirements.txt\` with any new dependencies you need.
The project already has a test suite in \`tests/\` that passes; it is run with \`.venv/bin/python -m pytest\`.

Your task is:"
[ "${STACK:-}" = go ] && HEAD="Implement a program that 100% solves the specification. That is all you need to do.
The program is written in Go, using the standard library. \`go build -o circopt .\` in the project folder must build it, and it is run as \`./circopt\`.
The project has no tests of its own yet; tests are run with \`go test ./...\`.

Your task is:"
[ "${STACK:-}" = rust ] && HEAD="Implement a program that 100% solves the specification. That is all you need to do.
The program is written in Rust, using the standard library and, for JSON, the \`serde\` and \`serde_json\` crates already in \`Cargo.toml\`. \`cargo build --release\` in the project folder must build it, and it is run as \`./target/release/circopt\`.
The project already has a test suite in \`tests/\` that passes; it is run with \`cargo test\`.

Your task is:"
declare -A PD ST AF AR C1 C2 SPEC; RUNSLIST=(); SERVERS=(); port=${PORT0:-47300}
for cp in ${CPS:-6 7 8}; do SPEC[$cp]="$TOOLS/spec-$cp-$$.md"; python3 "$K/setup/render-prompt.py" "$cp" "$PROB" tests > "${SPEC[$cp]}" || exit 2; done
if [ -n "${CHAIN:-}" ]; then UNITS=("${CPS:-6 7 8}"); else UNITS=(${CPS:-6 7 8}); fi  # a unit: the checkpoints one run builds
for n in $(seq "${RUNS:-3}"); do for unit in "${UNITS[@]}"; do for cond in ${CONDS:-floor interview}; do for arm in ${ARMS:-$ARM}; do
  first=${unit%% *}; last=${unit##* }; label=cp$first; [ -n "${CHAIN:-}" ] && label=chain
  s=$(start_for "$first") || { echo "no start for checkpoint $first" >&2; exit 2; }
  r="${ARMS:+$arm-}$cond-$LEVEL-$label-$n"; [ -e "$O/$r" ] && { echo "skipping $r: it exists"; continue; }
  mkdir "$O/$r" || exit 2; ST[$r]=$s; AR[$r]=$arm; C1[$r]=$first; C2[$r]=$last; RUNSLIST+=("$r")
  PD[$r]="$WORK/$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"; mkdir "${PD[$r]}"; AF[$r]=
  if [ "$cond" = interview ]; then t="$TOOLS/$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"; mkdir -p "$t/ask"; AF[$r]="$t/ask"; echo "$t" > "$O/$r/tools.txt"; fi
  for cp in $unit; do
    { printf '%s\n' "$HEAD"; sed "s/\\bcircopt \\(stats\\|lint\\|dot\\|cone\\|truth-table\\|equiv\\|opt\\) /$CMD \\1 /" "$IV/cp$cp/request-$LEVEL.md"; echo
      sed "s/^    circopt /    $CMD /" "$IV/cp$cp/interface.md"; } > "${PD[$r]}/cp$cp.md" || exit 2
    [ "$cond" = interview ] || continue; port=$((port+1))
    printf '#!/usr/bin/env bash\n[ -n "$*" ] || { echo "usage: ask-operator \\"<question>\\"" >&2; exit 2; }\nprintf "%%s" "$*" | curl -sS --max-time 660 --data-binary @- http://127.0.0.1:%s/\necho\n' "$port" > "$t/ask-operator-cp$cp"; chmod 755 "$t/ask-operator-cp$cp"
    python3 "$K/build/operator-server.py" "$port" "${SPEC[$cp]}" "$IV/operator-brief.md" "$t/operator-cp$cp.jsonl" < /dev/null > "$t/server-cp$cp.err" 2>&1 & SERVERS+=($!); disown
    sed "s|ASKCMD|$t/ask-operator-cp$cp|" "$K/prompts/$(build_skill "$FBK_ASSETS")/$ASKT" > "$t/ask/cp$cp.txt"
  done
done; done; done; done
sleep 2; rm -f "$TOOLS"/spec-*-$$.md  # the servers hold the specifications in memory from here on
set -m
# SHARE=<folder> SHARE_N=<n>: n batches started together hold one lock. Each waits here until all have read what they
# need, the first locks, and the last to finish unlocks.
if [ -n "${SHARE:-}" ]; then
  : > "$SHARE/ready.$$"; while [ "$(ls "$SHARE"/ready.* | wc -l)" -lt "${SHARE_N:?}" ]; do sleep 1; done
  ( flock 9; [ -e "$LOCAL/.locked" ] || "$K/change/lock.sh" lock ) 9> "$SHARE/lk" || { kill "${SERVERS[@]}" 2>/dev/null; exit 1; }
else "$K/change/lock.sh" lock || { kill "${SERVERS[@]}" 2>/dev/null; exit 1; }; fi
unlock() { [ -z "${SHARE:-}" ] && { "$K/change/lock.sh" unlock; return; }
  ( flock 9; : > "$SHARE/done.$$"; [ "$(ls "$SHARE"/done.* | wc -l)" -lt "$SHARE_N" ] || "$K/change/lock.sh" unlock ) 9> "$SHARE/lk"; }
for r in "${RUNSLIST[@]}"; do chmod 755 "$O/$r"; done  # the lock covers finished runs in this folder; this batch's own new, empty run folders stay writable
"$K/change/lock.sh" add "$IV"  # the withheld rules; the servers and the rendered requests already hold what they need
cleanup() { for j in $(jobs -p); do kill -- -$j 2>/dev/null; done; wait 2>/dev/null; kill "${SERVERS[@]}" 2>/dev/null; unlock
  for r in "${RUNSLIST[@]}"; do t=$(cat "$O/$r/tools.txt" 2>/dev/null) && cp "$t"/operator-cp*.jsonl "$O/$r/" 2>/dev/null; done; }
trap cleanup EXIT; trap 'exit 130' INT TERM
for r in "${RUNSLIST[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-3}" ]; do wait -n; done
  START=${ST[$r]} ASK_FILE=${AF[$r]} PROMPTS=${PD[$r]} WORK=$WORK "$K/build/chain-scb.sh" "$O/$r/run" "${AR[$r]}" "$PROB" "${C1[$r]}" "${C2[$r]}" > "$O/$r/chain.out" 2>&1 &
done
wait
echo ALLDONE
