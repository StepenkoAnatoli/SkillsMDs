# $S/gate.sh: L=$S/logs/NAME sh "$S/gate.sh", in the box, at the top of a clone. The `step` lines are an example (npm, vitest): put
# the project's own commands in their place, one to a line, each with a name of its own
[ -n "${BASH_VERSION-}" ] || [ ! -f "$0" ] || ! command -v bash > /dev/null || exec bash "$0" "$@"  # by bash, where there
# is one: dash sends a step that has &> to the background, where its failure is not seen
[ -n "${BT_BOX-}" ] || { echo "NOT IN THE BOX: nothing was run. Start this with boxed, of layout.sh" >&2; exit 2; }
[ "$(cat .git/break-test-clone 2> /dev/null)" = "$(pwd -P)" ] ||  # as mkclone, or settle, marks each clone, at its top
  { echo "NOT IN A CLONE of this run: nothing was run" >&2; exit 2; }
: "${L:?set it to a directory under \$S/logs that is not there yet}"
mkdir "$L" || exit 2                   # new: no earlier run's log in it
mkdir "$L/tmp" && TMPDIR=$(CDPATH= cd "$L/tmp" && pwd) || exit 2; export TMPDIR  # new too: no earlier run's files
export CI="${CI:-true}"                # as in layout.sh
GATE=0
say() {  # in a ( ), so that a reader that stops reading does not stop the gate; a run without its record is not green
  (printf '%s\n' "$1") 2> /dev/null; printf '%s\n' "$1" >> "$L/gate.log" || { GATE=1; echo "gate.log NOT WRITTEN" >&2; }; }
step() { name=$1; shift; say "### $name: $*"
  hash -r                              # a tool that a step has just installed, not the one this shell found before
  rc=0; "$@" > "$L/$name.log" 2>&1 || rc=$?; say "### $name rc=$rc"
  [ "$rc" = 0 ] || GATE=1; }           # every step runs and is logged; any failure fails the gate
must() { step "$@"; [ "$rc" = 0 ] || { say "### $1 failed: NOTHING AFTER IT WAS RUN"; say "### gate rc=1"; exit 1; }; }
# for a step that starts a service of the run's own, and fails where that is not up: the tests would go to one of the user's.
# Just before it, `must free5432 free 5432`, with its port: a start script can take a service that is up already for its own
free() { command -v bash > /dev/null || { echo "no bash here: nobody has looked at port $1" >&2; return 1; }
  ! bash -c "exec 3<> /dev/tcp/localhost/$1"; }
if h=$(git rev-parse HEAD) && st=$(git status --porcelain); then
  say "### commit $h, $(printf '%s' "$st" | grep -c .) files changed, in $PWD"
else GATE=1; say "### commit and changed files NOT KNOWN: git cannot read the clone, in $PWD"; fi
m=.git/break-test-ran; { [ ! -e $m ] && [ ! -e $m.gate ]; } ||
  say "### NOT A NEW CLONE: a gate or tests ran here before; a pass can rest on what they left"
true > $m.gate || { GATE=1; say "### $m.gate could not be made"; }  # now: a gate cut short leaves its build too
# not the user's cache, which can have what the registry no longer gives; under `newhome` a new one: what earlier runs
# fetched with the user's token or registry would hide here that a clean machine cannot
step install   npm ci --cache "${BT_CACHE:-$L/../../npm-cache}"
step typecheck npm run typecheck
step lint      npm run lint
step build     npm run build
[ -e $m ] || { true > $m && sleep 1; } ||  # `fresh` names what changes in the clone from the first gate's tests on
  { GATE=1; say "### $m could not be made"; }
step test1     npx vitest run --reporter=json --outputFile="$L/tests1.json" --reporter=default
say "### gate rc=$GATE"
exit "$GATE"                           # the script's own exit status is the gate's
