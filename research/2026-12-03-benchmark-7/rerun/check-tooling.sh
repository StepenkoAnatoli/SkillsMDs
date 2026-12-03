#!/bin/bash
# check-tooling.sh HOLDSHORT_CLONE SCRATCH
#
# The negative checks of rerun-anywhere.sh, tree-check.sh and compare.py (GPT's reviews of PR #3, rounds 2 and 3).
# SCRATCH must not exist; the script writes only inside it. Each line says what was checked and PASS or FAIL; the exit
# code is 0 only if all pass. No real probe runs: every rerun-anywhere.sh call here has a stub `timeout` first on PATH
# (rerun-anywhere.sh starts every probe through `timeout`), which records the launch in a canary file and runs nothing.
set -uo pipefail
HERE=$(cd -- "$(dirname -- "$0")" && pwd -P)
CLONE=$1; S=$2
[ -n "$S" ] && [ ! -e "$S" ] || { echo "SCRATCH must be a path that does not exist yet"; exit 2; }
mkdir -- "$S" || exit 2
S=$(cd -- "$S" && pwd -P)
fails=0
check() { # check DESCRIPTION CONDITION...: run the condition, print PASS or FAIL
  local what=$1; shift
  if "$@"; then echo "PASS  $what"; else echo "FAIL  $what"; fails=$((fails + 1)); fi
}
mkdir -- "$S/stub"
cat > "$S/stub/timeout" << EOF
#!/bin/sh
echo "\$*" >> "$S/canary"
exit 0
EOF
chmod +x "$S/stub/timeout"
mkdir -- "$S/outside" && echo keep > "$S/outside/sentinel"  # nothing may appear here
outside_ok() { [ "$(ls -A "$S/outside")" = sentinel ] && [ "$(cat "$S/outside/sentinel")" = keep ]; }
launched() { [ -e "$S/canary" ]; }
run() { # run NAME ARGS...: rerun-anywhere.sh with the stub timeout first on PATH; prints its exit code
  local n=$1; shift
  rm -f -- "$S/canary"
  PATH="$S/stub:$PATH" "$HERE/rerun-anywhere.sh" "$@" > "$S/$n.out" 2>&1; echo $?
}

# 1. inputs, checked before anything is written
rc=$(run badclone "$S/no-such-clone" "$S/root1")
check "a clone path that does not exist: exit 2, NEW_ROOT not created, no launch" test "$rc" = 2 -a ! -e "$S/root1" -a ! -e "$S/canary"
rc=$(run emptyclone "" "$S/root2")
check "an empty clone path: exit 2, NEW_ROOT not created, no launch" test "$rc" = 2 -a ! -e "$S/root2" -a ! -e "$S/canary"
rc=$(run badparent "$CLONE" "$S/no/such/parent/root3")
check "a NEW_ROOT whose parent does not exist: exit 2, nothing created, no launch" test "$rc" = 2 -a ! -e "$S/no" -a ! -e "$S/canary"
rc=$(run emptyroot "$CLONE" "")
check "an empty NEW_ROOT: exit 2, no launch" test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/exists" && echo keep > "$S/exists/marker"
rc=$(run exists "$CLONE" "$S/exists")
check "an existing NEW_ROOT: exit 2, its content unchanged, no launch" \
  test "$rc" = 2 -a "$(ls -A "$S/exists")" = marker -a "$(cat "$S/exists/marker")" = keep -a ! -e "$S/canary"
ln -s "$S/outside" "$S/linkroot"
rc=$(run linkroot "$CLONE" "$S/linkroot")
check "a NEW_ROOT that is a symlink: exit 2, its target unchanged, no launch" test "$rc" = 2 -a ! -e "$S/canary" && outside_ok
mkdir -- "$S/notgit"
rc=$(run notgit "$S/notgit" "$S/root4")
check "a clone that is not a git repository: exit 2, NEW_ROOT not created, no launch" test "$rc" = 2 -a ! -e "$S/root4" -a ! -e "$S/canary"
git init -q "$S/emptygit"
rc=$(run nocommits "$S/emptygit" "$S/root5")
check "a clone without the seven heads: exit 2, NEW_ROOT not created (checked first), no launch" \
  test "$rc" = 2 -a ! -e "$S/root5" -a ! -e "$S/canary"

# 2. a tree with a symlink or submodule is refused before anything is written
git init -q "$S/symrepo" && ( cd "$S/symrepo" && mkdir docs && echo x > docs/a && git add docs &&
  git -c user.name=t -c user.email=t@t commit -qm plain && ln -s "$S/outside" adr && git add adr &&
  git -c user.name=t -c user.email=t@t commit -qm link )
"$HERE/tree-check.sh" "$S/symrepo" HEAD~1 > /dev/null 2>&1; rc_plain=$?
"$HERE/tree-check.sh" "$S/symrepo" HEAD > "$S/treecheck.out" 2>&1; rc_link=$?
check "tree-check: a tree of regular files passes (exit 0)" test "$rc_plain" = 0
check "tree-check: a tree with a symlink to outside is refused (exit 2)" test "$rc_link" = 2 && outside_ok
for h in ff1ebfa d301f9d da8ec95 dc4eeeb 767abc6 01384eb 3f2101d; do
  "$HERE/tree-check.sh" "$CLONE" "$h" > /dev/null 2>&1 || { echo "FAIL  tree-check: head $h"; fails=$((fails + 1)); }
done
echo "PASS  tree-check: the seven heads hold no symlink or submodule (each checked above; a FAIL line would name it)"

# 3. setup failures stop the script before any launch
mkdir -- "$S/fakegit" && cat > "$S/fakegit/git" << 'EOF'
#!/bin/sh
[ "$3" = archive ] && exit 1
exec /usr/bin/git "$@"
EOF
chmod +x "$S/fakegit/git"
rc=$(PATH="$S/fakegit:$PATH" run archivefails "$CLONE" "$S/root6")
check "git archive fails: exit 2, no launch" test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/fakepy" && printf '#!/bin/sh\nexit 1\n' > "$S/fakepy/python3" && chmod +x "$S/fakepy/python3"
rc=$(PATH="$S/fakepy:$PATH" run venvfails "$CLONE" "$S/root7")
check "creating the venv fails: exit 2, no launch" test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/partial" && cp -R -- "$HERE/.." "$S/partial/bench" && rm -rf -- "$S/partial/bench/767abc6/probes"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" "$S/partial/bench/rerun/rerun-anywhere.sh" "$CLONE" "$S/root8" > "$S/copyfails.out" 2>&1; rc=$?
check "a head's probes missing: exit 2, NEW_ROOT not created (checked first), no launch" \
  test "$rc" = 2 -a ! -e "$S/root8" -a ! -e "$S/canary"

# 4. a whole setup under hostile Python settings writes nothing outside NEW_ROOT; the stub sees all twenty launches
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" PYTHONPYCACHEPREFIX="$S/outside/pycache" PYTHONPATH="$S/outside/pp" PYTHONUSERBASE="$S/outside/ub" \
  "$HERE/rerun-anywhere.sh" "$CLONE" "$S/root9" > "$S/fullsetup.out" 2>&1; rc=$?
check "a full setup with PYTHONPYCACHEPREFIX, PYTHONPATH and PYTHONUSERBASE outside: exit 0, nothing written outside" \
  test "$rc" = 0 && outside_ok
check "the stub timeout saw all twenty launches (the canary above can see a launch)" \
  test "$(wc -l < "$S/canary")" = 20
check "the shim landed in the venv inside NEW_ROOT, and the 0006 ADR is gone from each head" \
  test -n "$(find "$S/root9/dc4eeeb/executor/tmp/venv-h6" -name _bt_shim.pth)" -a -z "$(find "$S/root9" -path '*/docs/adr/0006-*')"

# 5. compare.py rejects incomplete or contradicting evidence (copies of the historical rerun, altered)
cmp_rc() { python3 "$HERE/compare.py" "$HERE/summary.txt" "$1" > "$S/cmp.out" 2>&1; echo $?; }
fresh() { rm -rf -- "$S/c" && mkdir -- "$S/c" && cp -- "$HERE"/*.log "$HERE/summary.txt" "$S/c/"; }
mut() { # mut DESCRIPTION FILE PYTHON-EXPRESSION: alter FILE (text in t), then expect a rejection
  local what=$1 f=$2 expr=$3
  fresh
  python3 - "$S/c/$f" "$expr" << 'EOF'
import sys
p, expr = sys.argv[1], sys.argv[2]
t = open(p).read()
new = eval(expr)
assert new != t, "the mutation changed nothing"
open(p, "w").write(new)
EOF
  check "$what: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
}
check "the historical rerun against itself: exit 0" test "$(cmp_rc "$HERE/summary.txt")" = 0
fresh; : > "$S/c/summary.txt"
check "an empty summary: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; grep -v '^=== 01-R16-realctl ' "$HERE/summary.txt" > "$S/c/summary.txt"
check "a summary missing one run: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; grep '^=== ff-R1-reuse ' "$HERE/summary.txt" >> "$S/c/summary.txt"
check "a run listed twice: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; echo "=== zz-extra rc=0" >> "$S/c/summary.txt"
check "an unexpected run: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; rm -- "$S/c/ff-R1-control.log"
check "a missing log of an exit-code probe: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
mut "an exit code that differs (da-R4)" summary.txt 't.replace("=== da-R4-reuse rc=1", "=== da-R4-reuse rc=0")'
mut "a reuse log that records no harm (dc-R12)" dc-R12-reuse.log 't.replace("\"replacement_status\": \"ended -9\"", "\"replacement_status\": \"running\"")'
mut "R1: the SIGKILL to the reused group missing" ff-R1-reuse.log '"\n".join(l for l in t.split("\n") if not (l.startswith("signal (x1): ") and "\"mechanism\": \"killpg\"" in l and "\"signal\": 9" in l))'
mut "R1: the observer not at P" ff-R1-reuse.log 't.replace("R is P: True", "R is P: False")'
mut "R3: the supervisor's killpg found no member" ff-R3-reuse.log 't.replace("\"outcome\": \"sent\", \"group_members\": [[6, 1, \"S\"]]", "\"outcome\": \"sent\", \"group_members\": []", 1)'
mut "R4: the signal recorded as denied" da-R4-reuse.log 't.replace("\"outcome\": \"returned\"", "\"outcome\": \"denied\"", 1)'
mut "R4: the observer survived" da-R4-reuse.log 't.replace("\"observer_after\": \"killed\"", "\"observer_after\": []")'
mut "R2 control: the replacement killed" da-R2-control.log 't.replace("\"repl_after\": null", "\"repl_after\": -9", 1)'
mut "R13 foreign: both cleanup verdicts in one line" dc-R13-foreign.log 't.replace("cleanup FAILED", "cleanup FAILED; cleanup verified", 1)'
mut "R13 foreign: a second, contradicting stderr line" dc-R13-foreign.log 't + "stderr: process tree killed, cleanup verified\n"'
mut "R13 control: the keeper sent nothing" dc-R13-control.log 't.replace("keeper nonzero signals: 1", "keeper nonzero signals: 0")'
fresh
python3 - "$S/c/3f-R9F10-eperm.log" "$S/c/3f-R9F10-control.log" << 'EOF'
import sys
for p in sys.argv[1:]:
    t = open(p).read()
    new = t.replace("a descendant that left the group may still run",
                    "a descendant that left the group may still run; the SIGKILL to the keeper's group was refused")
    assert new != t
    open(p, "w").write(new)
EOF
check "R9/F10: both reasons speak of the keeper's group (identical, flags false): rejected" \
  test "$(cmp_rc "$S/c/summary.txt")" = 1
mut "R9/F10: the control mentions a refusal (flag)" 3f-R9F10-control.log 't.replace("\"text_mentions_refusal\": false", "\"text_mentions_refusal\": true")'
mut "R9/F10: the two reasons differ" 3f-R9F10-control.log 't.replace("that every member died was not checked", "the keeper group was killed")'

echo "checks failed: $fails"
outside_ok || echo "FAIL  the outside sentinel changed"
exit $((fails > 0))
