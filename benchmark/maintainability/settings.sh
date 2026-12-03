# Sourced by the kit's shell scripts: where the kit, its data folder and the outside checkouts are.
# Sets K (the kit), LOCAL (K/local: data and runs, ignored by git) and REPO (the Firebreak repository the kit sits in).
# Each setting is taken from the environment, else from local/settings.env (NAME=value lines; see settings.example.env).
K="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LOCAL="$K/local"; REPO="$(cd "$K/../.." && pwd)"
if [ -f "$LOCAL/settings.env" ]; then
  while IFS='=' read -r k v; do case $k in ''|\#*) ;; *) [ -n "${!k:-}" ] || export "$k=$v";; esac; done < "$LOCAL/settings.env"
fi
case ${STACK:-} in ''|go|rust) ;; *) echo "unknown STACK $STACK: go, rust, or unset for Python" >&2; exit 2;; esac  # the language the program is written in
need() { local v; for v in "$@"; do [ -n "${!v:-}" ] || { echo "$v is not set: put it in $LOCAL/settings.env (see settings.example.env)" >&2; exit 2; }; done; }
# The build workflow's skill for a Firebreak commit or assets folder: fbk-testplan up to 0.7.1, fbk-build from 0.7.2.
# Its prompts are in prompts/<skill>/ and a plan's working folder is .fbk/<skill without fbk->/.
build_skill() { case $1 in /*) [ -d "$1/skills/fbk-build" ];; *) git -C "$REPO" cat-file -e "$1:assets/skills/fbk-build/SKILL.md" 2>/dev/null;; esac && echo fbk-build || echo fbk-testplan; }
# Whether a Firebreak assets folder is a plugin (from 0.7.3), which sessions load with --plugin-dir; an earlier one is
# installed by its own commit's installer.
is_fbk_plugin() { [ -f "$1/.claude-plugin/plugin.json" ]; }
