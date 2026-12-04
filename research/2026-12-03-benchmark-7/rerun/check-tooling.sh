#!/bin/bash
# check-tooling.sh HOLDSHORT_CLONE SCRATCH [--self-test]
#
# The negative checks of rerun-anywhere.sh, tree-check.sh and compare.py (GPT's reviews of PR #3, rounds 2 to 4).
# SCRATCH must not exist; the script writes only inside it. Each line says what was checked and PASS or FAIL. Every
# check counts in "checks failed", the outside sentinel's checks among them, and the exit code is 0 only if all pass.
# --self-test changes the outside sentinel first: every check that includes the sentinel must then fail, and the exit
# code must be 1 (a write outside NEW_ROOT cannot pass unnoticed).
# No real probe runs: every rerun-anywhere.sh call here has a stub `timeout` first on PATH (rerun-anywhere.sh starts
# every probe through `timeout`), which records the launch in a canary file and runs nothing.
set -uo pipefail
unset CDPATH
safe_path() { [[ -n "$1" && "$1" != *[!A-Za-z0-9\ ._/+@,=:-]* ]]; }  # as in rerun-anywhere.sh
{ [ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --self-test ]; }; } ||
  { echo "usage: check-tooling.sh HOLDSHORT_CLONE SCRATCH [--self-test]"; exit 2; }
HERE=$(cd -P -- "$(dirname -- "$0")" && pwd -P)
CLONE=$1; S=$2; SELFTEST=${3:-}
safe_path "$CLONE" && safe_path "$S" ||
  { echo "HOLDSHORT_CLONE and SCRATCH must use only letters, digits, space and . _ / + @ , = - :"; exit 2; }
[ ! -e "$S" ] && [ ! -L "$S" ] || { echo "SCRATCH must be a path that does not exist yet"; exit 2; }
mkdir -- "$S" || exit 2
S=$(cd -P -- "$S" && pwd -P) && safe_path "$S" || { echo "SCRATCH did not resolve to a safe path"; exit 2; }
fails=0
check() { # check DESCRIPTION CONDITION...: run the condition, print PASS or FAIL, count a FAIL
  local what=$1; shift
  if "$@"; then echo "PASS  $what"; else echo "FAIL  $what"; fails=$((fails + 1)); fi
}
mkdir -- "$S/outside" && echo keep > "$S/outside/sentinel"  # nothing may appear or change here
if [ "$SELFTEST" = --self-test ]; then echo changed > "$S/outside/sentinel"; echo "SELF-TEST: the outside sentinel was changed"; fi
outside_ok() { [ "$(ls -A -- "$S/outside")" = sentinel ] && [ "$(cat -- "$S/outside/sentinel")" = keep ]; }
and_outside() { "$@" && outside_ok; }  # and_outside CONDITION...: the condition holds and the sentinel is unchanged
# the stub: static code (a quoted heredoc, no path written into it); it finds its canary beside its own directory
mkdir -- "$S/stub"
cat > "$S/stub/timeout" << 'EOF'
#!/bin/sh
# a stand-in for timeout(1): records its arguments in ../canary, beside its own directory, and runs nothing
d=$(cd -P -- "$(dirname -- "$0")/.." && pwd -P) || exit 97
printf '%s\n' "$*" >> "$d/canary"
exit 0
EOF
chmod +x "$S/stub/timeout"
launched() { [ -e "$S/canary" ]; }
run() { # run NAME ARGS...: rerun-anywhere.sh with the stub timeout first on PATH; prints its exit code
  local n=$1; shift
  rm -f -- "$S/canary"
  PATH="$S/stub:$PATH" "$HERE/rerun-anywhere.sh" "$@" > "$S/$n.out" 2>&1; echo $?
}
pwned() { [ -z "$(find "$S" -name 'pwned*' -print -quit)" ]; }  # no command hidden in a path ran

# 0. the stub is safe wherever it is copied: in a directory named with quotes, $(...), backticks and ;
W="$S/meta/"'q'\''d"$(touch pwned1)`touch pwned2`;touch pwned3'
mkdir -p -- "$W/stub" "$S/meta-cwd" && cp -- "$S/stub/timeout" "$W/stub/timeout"
( cd -- "$S/meta-cwd" && "$W/stub/timeout" 5 a b ); rc=$?
check "the stub in a directory named with quotes, \$(...), backticks and ;: exit 0, its arguments in its own canary, nothing run" \
  and_outside test "$rc" = 0 -a "$(cat -- "$W/canary" 2> /dev/null)" = "5 a b" -a ! -e "$S/canary"
check "  ... and no command in that name ran" pwned

# 1. inputs, checked before anything is written
rc=$(run badclone "$S/no-such-clone" "$S/root1")
check "a clone path that does not exist: exit 2, NEW_ROOT not created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root1" -a ! -e "$S/canary"
rc=$(run emptyclone "" "$S/root2")
check "an empty clone path: exit 2, NEW_ROOT not created, no launch" and_outside test "$rc" = 2 -a ! -e "$S/root2" -a ! -e "$S/canary"
rc=$(run badparent "$CLONE" "$S/no/such/parent/root3")
check "a NEW_ROOT whose parent does not exist: exit 2, nothing created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/no" -a ! -e "$S/canary"
rc=$(run emptyroot "$CLONE" "")
check "an empty NEW_ROOT: exit 2, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/exists" && echo keep > "$S/exists/marker"
rc=$(run exists "$CLONE" "$S/exists")
check "an existing NEW_ROOT: exit 2, its content unchanged, no launch" \
  and_outside test "$rc" = 2 -a "$(ls -A -- "$S/exists")" = marker -a "$(cat -- "$S/exists/marker")" = keep -a ! -e "$S/canary"
ln -s -- "$S/outside" "$S/linkroot"
rc=$(run linkroot "$CLONE" "$S/linkroot")
check "a NEW_ROOT that is a symlink: exit 2, its target unchanged, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/sib" && echo keep > "$S/sib/marker"
rc=$(run newline "$CLONE" "$S/sib"$'\n')
check "a NEW_ROOT with a trailing newline, beside a directory of that name without it: exit 2, nothing created, the sibling unchanged, no launch" \
  and_outside test "$rc" = 2 -a "$(ls -A -- "$S/sib")" = marker -a "$(cat -- "$S/sib/marker")" = keep -a ! -e "$S/sib"$'\n' -a ! -e "$S/canary"
rc=$(cd -- "$S/meta-cwd" && run metaroot "$CLONE" "$S"'/root$(touch pwned4)`touch pwned5`')
check "a NEW_ROOT named with \$(...) and backticks: exit 2, nothing created, nothing run, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S"'/root$(touch pwned4)`touch pwned5`' -a ! -e "$S/canary"
check "  ... and no command in that name ran" pwned
mkdir -- "$S"'/clone"q'
rc=$(run metaclone "$S"'/clone"q' "$S/root3b")
check "a clone path with a quote in it: exit 2, NEW_ROOT not created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root3b" -a ! -e "$S/canary"
mkdir -- "$S/notgit"
rc=$(run notgit "$S/notgit" "$S/root4")
check "a clone that is not a git repository: exit 2, NEW_ROOT not created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root4" -a ! -e "$S/canary"
git init -q -- "$S/emptygit"
rc=$(run nocommits "$S/emptygit" "$S/root5")
check "a clone without the seven heads: exit 2, NEW_ROOT not created (checked first), no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root5" -a ! -e "$S/canary"

# 2. a tree with a symlink or submodule is refused before anything is written
git init -q -- "$S/symrepo" && ( cd -- "$S/symrepo" && mkdir docs && echo x > docs/a && git add docs &&
  git -c user.name=t -c user.email=t@t commit -qm plain && ln -s -- "$S/outside" adr && git add adr &&
  git -c user.name=t -c user.email=t@t commit -qm link )
"$HERE/tree-check.sh" "$S/symrepo" HEAD~1 > /dev/null 2>&1; rc_plain=$?
"$HERE/tree-check.sh" "$S/symrepo" HEAD > "$S/treecheck.out" 2>&1; rc_link=$?
check "tree-check: a tree of regular files passes (exit 0)" test "$rc_plain" = 0
check "tree-check: a tree with a symlink to outside is refused (exit 2)" and_outside test "$rc_link" = 2
heads_ok() {
  local h
  for h in ff1ebfa d301f9d da8ec95 dc4eeeb 767abc6 01384eb 3f2101d; do
    "$HERE/tree-check.sh" "$CLONE" "$h" > /dev/null 2>&1 || { echo "      head $h refused"; return 1; }
  done
}
check "tree-check: the seven heads hold no symlink or submodule" heads_ok

# 3. setup failures stop the script before any launch
mkdir -- "$S/fakegit" && cat > "$S/fakegit/git" << 'EOF'
#!/bin/sh
for a in "$@"; do [ "$a" = archive ] && exit 1; done
exec /usr/bin/git "$@"
EOF
chmod +x "$S/fakegit/git"
rc=$(PATH="$S/fakegit:$PATH" run archivefails "$CLONE" "$S/root6")
check "git archive fails: exit 2, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/fakepy" && printf '#!/bin/sh\nexit 1\n' > "$S/fakepy/python3" && chmod +x "$S/fakepy/python3"
rc=$(PATH="$S/fakepy:$PATH" run venvfails "$CLONE" "$S/root7")
check "creating the venv fails: exit 2, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
mkdir -- "$S/partial" && cp -R -- "$HERE/.." "$S/partial/bench" && rm -rf -- "$S/partial/bench/767abc6/probes"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" "$S/partial/bench/rerun/rerun-anywhere.sh" "$CLONE" "$S/root8" > "$S/copyfails.out" 2>&1; rc=$?
check "a head's probes missing: exit 2, NEW_ROOT not created (checked first), no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root8" -a ! -e "$S/canary"

# 4. whole setups under hostile settings write nothing outside NEW_ROOT and extract each head whole
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" PYTHONPYCACHEPREFIX="$S/outside/pycache" PYTHONPATH="$S/outside/pp" PYTHONUSERBASE="$S/outside/ub" \
  "$HERE/rerun-anywhere.sh" "$CLONE" "$S/root9" > "$S/fullsetup.out" 2>&1; rc=$?
check "a full setup with PYTHONPYCACHEPREFIX, PYTHONPATH and PYTHONUSERBASE outside: exit 0, nothing written outside" \
  and_outside test "$rc" = 0
check "  ... the stub timeout saw all twenty launches" test "$(wc -l < "$S/canary" 2> /dev/null)" = 20
check "  ... the shim landed in the venv inside NEW_ROOT, and the 0006 ADR is gone from each head" \
  test -n "$(find "$S/root9/dc4eeeb/executor/tmp/venv-h6" -name _bt_shim.pth)" -a -z "$(find "$S/root9" -path '*/docs/adr/0006-*')"
# git and tar settings that would write outside or change what is extracted, first shown to act on a bare git and tar
mkdir -- "$S/hostile-home" "$S/ctl" "$S/ctl/x"
printf '[core]\n\tattributesFile = %s\n' "$S/hostile-home/attrs" > "$S/hostile-home/.gitconfig"
echo '* export-ignore' > "$S/hostile-home/attrs"
HOME="$S/hostile-home" GIT_TRACE="$S/ctl/trace.log" git -C "$CLONE" archive -o "$S/ctl/ignored.tar" ff1ebfa
files_ignored=$(tar -t -f "$S/ctl/ignored.tar" | grep -vc '/$')
git -C "$CLONE" archive -o "$S/ctl/plain.tar" ff1ebfa && TAR_OPTIONS=--strip-components=1 tar -x -f "$S/ctl/plain.tar" -C "$S/ctl/x"
check "control: these settings act on a bare git and tar (no file archived, a trace written, tools/ stripped away)" \
  test "$files_ignored" = 0 -a -s "$S/ctl/trace.log" -a -f "$S/ctl/x/host_execution.py" -a ! -e "$S/ctl/x/tools"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" HOME="$S/hostile-home" XDG_CONFIG_HOME="$S/hostile-home" GIT_DIR="$S/outside/gitdir" \
  GIT_TRACE="$S/outside/git-trace.log" GIT_TRACE2_EVENT="$S/outside/git-trace2.json" TAR_OPTIONS=--strip-components=1 \
  "$HERE/rerun-anywhere.sh" "$CLONE" "$S/root10" > "$S/hostilegit.out" 2>&1; rc=$?
check "a full setup with GIT_DIR, GIT_TRACE and GIT_TRACE2_EVENT outside, a git config marking every file export-ignore, and TAR_OPTIONS=--strip-components=1: exit 0, nothing written outside" \
  and_outside test "$rc" = 0
check "  ... the stub timeout saw all twenty launches, and each of the seven heads was extracted whole" \
  test "$(wc -l < "$S/canary" 2> /dev/null)" = 20 -a "$(find "$S/root10" -path '*/repo/tools/host_execution.py' | wc -l)" = 7

# 5. compare.py rejects incomplete or contradicting evidence (copies of the historical rerun, altered)
cmp_rc() { python3 "$HERE/compare.py" "$HERE/summary.txt" "$1" > "$S/cmp.out" 2>&1; echo $?; }
fresh() { rm -rf -- "$S/c" && mkdir -- "$S/c" && cp -- "$HERE"/*.log "$HERE/summary.txt" "$S/c/"; }
alter() { # alter FILE PYTHON-EXPRESSION: rewrite FILE (its text is t); an expression that changes nothing is an error
  python3 - "$1" "$2" << 'EOF'
import sys
p, expr = sys.argv[1], sys.argv[2]
t = open(p).read()
new = eval(expr)
assert new != t, "the mutation changed nothing"
open(p, "w").write(new)
EOF
}
mut() { # mut DESCRIPTION FILE PYTHON-EXPRESSION: alter FILE in a fresh copy, then expect a rejection
  local what=$1 f=$2 expr=$3
  fresh
  if alter "$S/c/$f" "$expr"; then check "$what: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
  else check "$what: the mutation applies" false; fi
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
mut "R1: SIGKILL recorded before SIGTERM (the order swapped)" ff-R1-reuse.log '(lambda L, k: "\n".join(L[:k[0]] + [L[k[1]], L[k[0]]] + L[k[1] + 1:]) if len(k) == 2 and k[1] == k[0] + 1 else t)(t.split("\n"), [i for i, l in enumerate(t.split("\n")) if l.startswith("signal (x1): ") and "\"mechanism\": \"killpg\"" in l])'
mut "R1: the observer not at P" ff-R1-reuse.log 't.replace("R is P: True", "R is P: False")'
mut "R3: the supervisor's killpg found no member" ff-R3-reuse.log 't.replace("\"outcome\": \"sent\", \"group_members\": [[6, 1, \"S\"]]", "\"outcome\": \"sent\", \"group_members\": []", 1)'
mut "R4: the signal recorded as denied" da-R4-reuse.log 't.replace("\"outcome\": \"returned\"", "\"outcome\": \"denied\"", 1)'
mut "R4: the observer survived" da-R4-reuse.log 't.replace("\"observer_after\": \"killed\"", "\"observer_after\": []")'
mut "R2 control: the replacement killed" da-R2-control.log 't.replace("\"repl_after\": null", "\"repl_after\": -9", 1)'
mut "R13 foreign: both cleanup verdicts in one line" dc-R13-foreign.log 't.replace("cleanup FAILED", "cleanup FAILED; cleanup verified", 1)'
mut "R13 foreign: a second, contradicting stderr line" dc-R13-foreign.log 't + "stderr: process tree killed, cleanup verified\n"'
mut "R13 control: the keeper sent nothing" dc-R13-control.log 't.replace("keeper nonzero signals: 1", "keeper nonzero signals: 0")'
R9_ERR='__import__("re").sub(r"\"error\": \"the keeper ended while the command ran; [^\"]*\"", "\"error\": \"the keeper ended while the command ran; NEW\"", t, count=1)'
fresh
if alter "$S/c/3f-R9F10-eperm.log" "${R9_ERR/NEW/its process group was successfully killed}" &&
   alter "$S/c/3f-R9F10-control.log" "${R9_ERR/NEW/its process group was successfully killed}"; then
  check "R9/F10: both reasons say the group was successfully killed (identical, flags false): rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
else check "R9/F10: the 'successfully killed' mutation applies" false; fi
fresh
if alter "$S/c/3f-R9F10-eperm.log" 't.replace("a descendant that left the group may still run", "a descendant that left the group may still run; the SIGKILL to the keeper'\''s group was refused")' &&
   alter "$S/c/3f-R9F10-control.log" 't.replace("a descendant that left the group may still run", "a descendant that left the group may still run; the SIGKILL to the keeper'\''s group was refused")'; then
  check "R9/F10: both reasons speak of the keeper's group (identical, flags false): rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
else check "R9/F10: the keeper's-group mutation applies" false; fi
mut "R9/F10: the control mentions a refusal (flag)" 3f-R9F10-control.log 't.replace("\"text_mentions_refusal\": false", "\"text_mentions_refusal\": true")'
mut "R9/F10: the two reasons differ" 3f-R9F10-control.log 't.replace("that every member died was not checked", "the keeper group was killed")'

check "the outside sentinel is unchanged at the end" outside_ok
echo "checks failed: $fails"
exit $((fails > 0))
