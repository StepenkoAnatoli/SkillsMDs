#!/bin/bash
# check-tooling.sh HOLDSHORT_CLONE SCRATCH
#
# The negative checks of rerun-anywhere.sh and compare.py (GPT's review of PR #3, round 2). SCRATCH must not exist; the
# script writes only inside it. Each line says what was checked and PASS or FAIL; the exit code is 0 only if all pass.
# It runs no probe: every rerun-anywhere.sh call here is made to stop in its setup.
set -uo pipefail
HERE=$(cd -- "$(dirname -- "$0")" && pwd -P)
CLONE=$1; S=$2
[ -n "$S" ] && [ ! -e "$S" ] || { echo "SCRATCH must be a path that does not exist yet"; exit 2; }
mkdir -- "$S" || exit 2
fails=0
check() { # check DESCRIPTION CONDITION...: run the condition, print PASS or FAIL
  local what=$1; shift
  if "$@"; then echo "PASS  $what"; else echo "FAIL  $what"; fails=$((fails + 1)); fi
}
run() { # run NAME ARGS...: rerun-anywhere.sh with ARGS, its output in $S/NAME.out; prints its exit code
  local n=$1; shift
  "$HERE/rerun-anywhere.sh" "$@" > "$S/$n.out" 2>&1; echo $?
}

# 1. paths, before anything is written
rc=$(run badclone "$S/no-such-clone" "$S/root1")
check "a clone path that does not exist: exit 2, NEW_ROOT not created" test "$rc" = 2 -a ! -e "$S/root1"
rc=$(run emptyclone "" "$S/root2")
check "an empty clone path: exit 2, NEW_ROOT not created" test "$rc" = 2 -a ! -e "$S/root2"
rc=$(run badparent "$CLONE" "$S/no/such/parent/root3")
check "a NEW_ROOT whose parent does not exist: exit 2, nothing created" test "$rc" = 2 -a ! -e "$S/no"
rc=$(run emptyroot "$CLONE" "")
check "an empty NEW_ROOT: exit 2" test "$rc" = 2
mkdir -- "$S/exists" && echo keep > "$S/exists/marker"
rc=$(run exists "$CLONE" "$S/exists")
check "an existing NEW_ROOT: exit 2, its content unchanged" \
  test "$rc" = 2 -a "$(ls -A "$S/exists")" = marker -a "$(cat "$S/exists/marker")" = keep
mkdir -- "$S/notgit"
rc=$(run notgit "$S/notgit" "$S/root4")
check "a clone that is not a git repository: exit 2, NEW_ROOT not created" test "$rc" = 2 -a ! -e "$S/root4"
git init -q "$S/emptygit"
rc=$(run nocommits "$S/emptygit" "$S/root5")
check "a clone without the seven heads: exit 2 before any probe" test "$rc" = 2 -a ! -e "$S/root5/rerun/summary.txt"

# 2. setup failures stop the script before any probe runs
mkdir -- "$S/fakegit" && cat > "$S/fakegit/git" << 'EOF'
#!/bin/sh
[ "$3" = archive ] && exit 1
exec /usr/bin/git "$@"
EOF
chmod +x "$S/fakegit/git"
rc=$(PATH="$S/fakegit:$PATH" run archivefails "$CLONE" "$S/root6")
check "git archive fails: exit 2, no probe ran" test "$rc" = 2 -a ! -e "$S/root6/rerun/summary.txt"
mkdir -- "$S/fakepy" && printf '#!/bin/sh\nexit 1\n' > "$S/fakepy/python3" && chmod +x "$S/fakepy/python3"
rc=$(PATH="$S/fakepy:$PATH" run venvfails "$CLONE" "$S/root7")
check "creating the venv fails: exit 2, no probe ran, nothing written outside NEW_ROOT" \
  test "$rc" = 2 -a ! -e "$S/root7/rerun/summary.txt" -a ! -e "/_bt_shim.pth"
mkdir -- "$S/partial" && cp -R -- "$HERE/.." "$S/partial/bench" && rm -rf -- "$S/partial/bench/767abc6/probes"
"$S/partial/bench/rerun/rerun-anywhere.sh" "$CLONE" "$S/root8" > "$S/copyfails.out" 2>&1; rc=$?
check "a head's probes missing: exit 2, no probe ran" test "$rc" = 2 -a ! -e "$S/root8/rerun/summary.txt"

# 3. compare.py rejects incomplete or contradicting evidence (copies of the historical rerun, altered)
cmp_rc() { python3 "$HERE/compare.py" "$HERE/summary.txt" "$1" > "$S/cmp.out" 2>&1; echo $?; }
fresh() { rm -rf -- "$S/c" && mkdir -- "$S/c" && cp -- "$HERE"/*.log "$HERE/summary.txt" "$S/c/"; }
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
fresh; sed -i 's/^=== da-R4-reuse rc=1$/=== da-R4-reuse rc=0/' "$S/c/summary.txt"
check "an exit code that differs: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; sed -i 's/"replacement_status": "ended -9"/"replacement_status": "running"/' "$S/c/dc-R12-reuse.log"
check "a reuse log that records no harm (dc-R12): rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; sed -i 's/"text_mentions_refusal": false/"text_mentions_refusal": true/' "$S/c/3f-R9F10-control.log"
check "R9/F10: the control mentions a refusal: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
fresh; sed -i 's/that every member died was not checked/the keeper group was killed/' "$S/c/3f-R9F10-control.log"
check "R9/F10: the two reasons differ: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1

# 4. the historical evidence is what the run recorded (compare.py accepts it, and git shows it unchanged)
echo "checks failed: $fails"
exit $((fails > 0))
