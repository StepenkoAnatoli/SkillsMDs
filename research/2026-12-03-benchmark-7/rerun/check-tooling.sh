#!/bin/bash -p
# check-tooling.sh HOLDSHORT_CLONE SCRATCH [--self-test=replace | --self-test=newline | --self-test=fixture]
#
# The negative checks of rerun-anywhere.sh, tree-check.sh, extract-tree.py and compare.py (GPT's reviews of PR #3,
# rounds 2 to 10). SCRATCH must not exist; its parent must. Each line says what was checked and PASS or FAIL. Every
# check counts in "checks failed", and the exit code is 0 only if all pass.
#
# SCRATCH/outside is a sentinel directory holding one file, "sentinel", whose bytes are "keep\n". Every hostile
# setting below points into it, so a write those settings cause lands there; outside_ok compares it byte for byte. It
# detects a change to that directory, not a write anywhere else. --self-test=replace changes the sentinel's text,
# --self-test=newline only appends a newline: either way every check that includes the sentinel must fail and the exit
# code must be 1.
#
# Like rerun-anywhere.sh, this starts under bash -p and executes itself again with only PATH, so the harness's own
# commands (git, python3, ...) run with an emptied environment; hostile settings are given only to the commands under
# test, inline. Its own git commands also read no system or global configuration (GITC below). The caller's clone is
# only ever read by rerun-anywhere.sh (the subject) and by one fetch of the seven commits into a new bare repository
# here (src.git), from which the reference trees, the controls and the hostile test clones are made: nothing here runs
# a git archive, or any command that applies attributes or filters, in the caller's clone (GPT's sixth review); the
# clone's own uploadpack.packObjectsHook does not run in that fetch (checked below; GPT's eighth review). A failed
# fixture step, a failed write included, counts as a failure (must, put, write_from), and each mutation of the evidence
# first shows that its unaltered copy passes. No real probe runs: every rerun-anywhere.sh call here has a stub `timeout`
# first on PATH (rerun-anywhere.sh starts every probe through `timeout`), which records the launch in a canary file and
# runs nothing.
only_env() { local v; for v in $(compgen -e); do case $v in PATH | PWD | OLDPWD | SHLVL | _) ;; *) return 1 ;; esac; done; }
only_env || exec env -i PATH="$PATH" /bin/bash -p -- "$0" "$@"
set -uo pipefail
unset CDPATH
shopt -s nullglob dotglob
safe_path() { [[ -n "$1" && "$1" != *[!A-Za-z0-9\ ._/+@,=:-]* ]]; }  # as in rerun-anywhere.sh
physical() { local p; p=$(cd -P -- "$1" && pwd -P && printf .) || return 1; p=${p%$'\n.'}
  safe_path "$p" && [[ "$p" == /?* ]] || return 1; printf '%s' "$p"; }  # as in rerun-anywhere.sh
{ [ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [[ $3 == --self-test=replace || $3 == --self-test=newline || $3 == --self-test=fixture ]]; }; } ||
  { echo "usage: check-tooling.sh HOLDSHORT_CLONE SCRATCH [--self-test=replace | --self-test=newline | --self-test=fixture]"; exit 2; }
safe_path "$0" && safe_path "$1" && safe_path "$2" ||
  { echo "this script's path, HOLDSHORT_CLONE and SCRATCH must use only letters, digits, space and . _ / + @ , = - :"; exit 2; }
HERE=$(physical "$(dirname -- "$0")") || { echo "cannot resolve this script's folder to a safe path"; exit 2; }
# the clone, resolved to its physical absolute path before anything is made: a relative path would otherwise be read
# from src.git by the fetch below, and a name with a colon as a transport (GPT's seventh review)
CLONE=$(physical "$1") || { echo "HOLDSHORT_CLONE must be an existing directory with a safe physical path"; exit 2; }
S=$2; SELFTEST=${3:-}
[ ! -e "$S" ] && [ ! -L "$S" ] || { echo "SCRATCH must be a path that does not exist yet"; exit 2; }
PARENT=$(physical "$(dirname -- "$S")") || { echo "SCRATCH's parent does not exist or is not a safe path"; exit 2; }
S="$PARENT/$(basename -- "$S")"
[ ! -e "$S" ] && [ ! -L "$S" ] || { echo "SCRATCH exists already: $S"; exit 2; }
mkdir -- "$S" || exit 2
[ "$(physical "$S")" = "$S" ] || { echo "SCRATCH did not resolve to the directory just made"; exit 2; }
fails=0
setup_ok=1  # 0 once a fixture step failed since the last check: that check then fails too (GPT's seventh review)
check() { # check DESCRIPTION CONDITION...: run the condition, print PASS or FAIL, count a FAIL
  local what=$1; shift
  if [ "$setup_ok" = 1 ] && "$@"; then echo "PASS  $what"
  else echo "FAIL  $what$([ "$setup_ok" = 1 ] || echo ' (a fixture step before it failed)')"; fails=$((fails + 1)); fi
  setup_ok=1
}
must() { "$@" && return 0; echo "FAIL  setup: $*"; fails=$((fails + 1)); setup_ok=0; return 1; }  # a fixture step
put() { # put FILE TEXT: write TEXT (printf %b) to FILE; a failure, the redirection's included, counts as a fixture failure
  printf '%b' "$2" > "$1" && return 0; echo "FAIL  setup: cannot write $1"; fails=$((fails + 1)); setup_ok=0; return 1
}
write_from() { # write_from FILE: write standard input (a here-document) to FILE, counted as put counts a failure
  cat > "$1" && return 0; echo "FAIL  setup: cannot write $1"; fails=$((fails + 1)); setup_ok=0; return 1
}
only_entry() { local e=("$1"/*); [ "${#e[@]}" -eq 1 ] && [ "${e[0]}" = "$1/$2" ]; }  # DIR holds exactly NAME
same_text() { [ -f "$1" ] && [ ! -L "$1" ] && printf '%s\n' "$2" | cmp -s - "$1"; }  # FILE's bytes are TEXT\n
must mkdir -- "$S/outside" && put "$S/outside/sentinel" 'keep\n'
case $SELFTEST in
  --self-test=fixture) echo "SELF-TEST: a fixture step will fail (a file where the fake git's folder is made)" ;;
  --self-test=replace) echo changed > "$S/outside/sentinel"; echo "SELF-TEST: the sentinel's text was replaced" ;;
  --self-test=newline) echo >> "$S/outside/sentinel"; echo "SELF-TEST: a newline was appended to the sentinel" ;;
esac
outside_ok() { only_entry "$S/outside" sentinel && same_text "$S/outside/sentinel" keep; }
and_outside() { "$@" && outside_ok; }  # and_outside CONDITION...: the condition holds and the sentinel is unchanged
HEADS=(ff1ebfa633e90b195689501fbe9a55f1345b09b0 d301f9dadfdd6bd717bbc712788f89a4f92f4ee7
       da8ec9510b69e45372660ee991f600fcbc59762c dc4eeeb70e64797d16b974a3676714d9fdb8657d
       767abc6c1e8d5d379ef7680125ea449100b3df8b 01384ebbf1ed6713e6abde7903e22b6142fc399a
       3f2101dd66f9f1d1c28bc50c4d4ac9e7457e83ae)
# the harness's git: no system or global configuration, no transport but a local path; GITNR also reads no
# replacement refs (for the fetch from the caller's clone and the reference)
GITC=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
      git -c protocol.allow=never -c protocol.file.allow=always -c user.name=t -c user.email=t@t)
GITNR=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
       GIT_NO_REPLACE_OBJECTS=1 git --no-replace-objects -c protocol.allow=never -c protocol.file.allow=always)
check "the harness runs with only PATH (and bash's PWD, OLDPWD, SHLVL) in its environment" only_env
# the stub: static code (a quoted heredoc, no path written into it); it finds its canary beside its own directory
must mkdir -- "$S/stub"
write_from "$S/stub/timeout" << 'EOF'
#!/bin/sh
# a stand-in for timeout(1): records its arguments in ../canary, beside its own directory, and runs nothing
d=$(cd -P -- "$(dirname -- "$0")/.." && pwd -P) || exit 97
printf '%s\n' "$*" >> "$d/canary"
exit 0
EOF
must test -s "$S/stub/timeout" && must chmod +x -- "$S/stub/timeout"
run() { # run NAME ARGS...: rerun-anywhere.sh with the stub timeout first on PATH; prints its exit code
  local n=$1; shift
  rm -f -- "$S/canary"
  PATH="$S/stub:$PATH" "$HERE/rerun-anywhere.sh" "$@" > "$S/$n.out" 2>&1; echo $?
}
pwned() { [ -z "$(find "$S" -name 'pwned*' -print -quit)" ]; }  # no command hidden in a path ran
# a fake program: fails when one of its arguments is WORD, else runs the real one (found on PATH without its own dir)
fake() { # fake DIR PROGRAM WORD
  mkdir -p -- "$1" && cat > "$1/$2" << 'EOF'
#!/bin/sh
me=$(basename -- "$0"); word=$(cat -- "$0.word")
for a in "$@"; do [ "$a" = "$word" ] && { echo "fake $me: refusing $word" >&2; exit 1; }; done
d=$(cd -P -- "$(dirname -- "$0")" && pwd -P)
PATH=$(printf '%s\n' "$PATH" | tr ':' '\n' | grep -vxF -- "$d" | paste -sd: -) exec "$me" "$@"
EOF
  printf '%s\n' "$3" > "$1/$2.word" && chmod +x -- "$1/$2" && [ -s "$1/$2" ] && [ -s "$1/$2.word" ]  # all made, or a failure
}
# the controlled source: a new bare repository with only the seven commits, fetched by full id (depth 1) from the clone
fetch_heads() { # fetch_heads BARE SOURCE: a new bare repository BARE holding the seven commits, fetched from SOURCE
  must "${GITNR[@]}" init -q --bare -- "$1" &&
    must "${GITNR[@]}" -C "$1" fetch -q --depth=1 --no-tags -- "$2" "${HEADS[@]}"
}
has_heads() { local h; for h in "${HEADS[@]}"; do "${GITNR[@]}" -C "$1" cat-file -e "$h^{commit}" || return 1; done; }
fetch_heads "$S/src.git" "$CLONE"
for h in "${HEADS[@]}"; do  # a ref per head, so that a clone of src.git is not empty and holds the seven commits
  must "${GITNR[@]}" -C "$S/src.git" update-ref "refs/heads/h-${h:0:7}" "$h"
done
# the reference: each head from a git archive of src.git (no attributes but the tree's own, no filter, no replacement),
# untarred; an implementation independent of extract-tree.py, to compare its extractions with (ADR-0006 aside)
must mkdir -- "$S/ref"
for h in "${HEADS[@]}"; do
  must mkdir -- "$S/ref/${h:0:7}" && must "${GITNR[@]}" -C "$S/src.git" archive -o "$S/ref/${h:0:7}.tar" "$h" &&
    must tar -x -f "$S/ref/${h:0:7}.tar" -C "$S/ref/${h:0:7}" && must rm -f -- "$S/ref/${h:0:7}.tar"
  adr=("$S/ref/${h:0:7}"/docs/adr/0006-*.md)  # the one withheld file, removed by its exact path (GPT's seventh review)
  must test "${#adr[@]}" -eq 1 && must rm -f -- "${adr[0]}"
done
same_trees() { # same_TREES ROOT: each head under ROOT holds the reference's files, bytes and exec bits, ADR-0006 aside
  local h s
  for h in "${HEADS[@]}"; do
    s=${h:0:7}
    diff -r -- "$S/ref/$s" "$1/$s/executor/repo" > /dev/null || { echo "      $s differs"; return 1; }
    [ "$(cd -- "$S/ref/$s" && find . -type f -perm -u+x | sort)" = \
      "$(cd -- "$1/$s/executor/repo" && find . -type f -perm -u+x | sort)" ] || { echo "      $s: exec bits differ"; return 1; }
    [ -z "$(find "$1/$s/executor/repo" -path '*/docs/adr/0006-*')" ] || { echo "      $s: ADR-0006 left"; return 1; }
  done
}

# 0. the stub is safe wherever it is copied: in a directory named with quotes, $(...), backticks and ;
W="$S/meta/"'q'\''d"$(touch pwned1)`touch pwned2`;touch pwned3'
must mkdir -p -- "$W/stub" "$S/meta-cwd" && must cp -- "$S/stub/timeout" "$W/stub/timeout"
( cd -- "$S/meta-cwd" && "$W/stub/timeout" 5 a b ); rc=$?
check "the stub in a directory named with quotes, \$(...), backticks and ;: exit 0, its arguments in its own canary" \
  and_outside test "$rc" = 0 -a ! -e "$S/canary"
check "  ... the canary's bytes are exactly the arguments" same_text "$W/canary" "5 a b"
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
must mkdir -- "$S/exists" && put "$S/exists/marker" 'keep\n'
rc=$(run exists "$CLONE" "$S/exists")
check "an existing NEW_ROOT: exit 2, its content unchanged, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
check "  ... it holds only its marker, byte for byte" eval 'only_entry "$S/exists" marker && same_text "$S/exists/marker" keep'
must ln -s -- "$S/outside" "$S/linkroot"
rc=$(run linkroot "$CLONE" "$S/linkroot")
check "a NEW_ROOT that is a symlink: exit 2, its target unchanged, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
must mkdir -- "$S/sib" && put "$S/sib/marker" 'keep\n'
rc=$(run newline "$CLONE" "$S/sib"$'\n')
check "a NEW_ROOT with a trailing newline, beside a directory of that name without it: exit 2, nothing created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/sib"$'\n' -a ! -e "$S/canary"
check "  ... the directory without the newline is untouched" eval 'only_entry "$S/sib" marker && same_text "$S/sib/marker" keep'
must mkdir -- "$S/par" "$S/par"$'\n' && put "$S/par/marker" 'keep\n' && must ln -s -- "$S/par"$'\n' "$S/alias"
rc=$(run aliasnl "$CLONE" "$S/alias/new")
check "a NEW_ROOT under a safe-looking symlink to a directory whose name ends in a newline, beside one without it: exit 2, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/canary" -a ! -e "$S/par"$'\n'/new
check "  ... the directory without the newline is untouched (no par/new)" eval 'only_entry "$S/par" marker && same_text "$S/par/marker" keep'
"$HERE/check-tooling.sh" "$CLONE" "$S/alias/scratch" > "$S/aliasscratch.out" 2>&1; rc=$?
check "check-tooling.sh with SCRATCH under that symlink: exit 2, nothing created on either side" \
  and_outside test "$rc" = 2 -a ! -e "$S/par"$'\n'/scratch -a ! -e "$S/par/scratch"
rc=$(cd -- "$S/meta-cwd" && run metaroot "$CLONE" "$S"'/root$(touch pwned4)`touch pwned5`')
check "a NEW_ROOT named with \$(...) and backticks: exit 2, nothing created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S"'/root$(touch pwned4)`touch pwned5`' -a ! -e "$S/canary"
check "  ... and no command in that name ran" pwned
must mkdir -- "$S"'/clone"q'
rc=$(run metaclone "$S"'/clone"q' "$S/root3b")
check "a clone path with a quote in it: exit 2, NEW_ROOT not created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root3b" -a ! -e "$S/canary"
must mkdir -- "$S"'/bench"q' && must cp -R -- "$HERE/.." "$S"'/bench"q/b'
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" "$S"'/bench"q/b/rerun/rerun-anywhere.sh' "$CLONE" "$S/root3c" > "$S/metaself.out" 2>&1; rc=$?
check "the script itself in a folder named with a quote: exit 2, NEW_ROOT not created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root3c" -a ! -e "$S/canary"
must mkdir -- "$S/notgit"
rc=$(run notgit "$S/notgit" "$S/root4")
check "a clone that is not a git repository: exit 2, NEW_ROOT not created, no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root4" -a ! -e "$S/canary"
must "${GITC[@]}" init -q -- "$S/emptygit"
rc=$(run nocommits "$S/emptygit" "$S/root5")
check "a clone without the seven heads: exit 2, NEW_ROOT not created (checked first), no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root5" -a ! -e "$S/canary"

# 2. a tree with anything but regular files is refused before anything is written
must "${GITC[@]}" init -q -- "$S/symrepo" && must mkdir -- "$S/symrepo/docs" && must cp -- /dev/null "$S/symrepo/docs/a" &&
  must "${GITC[@]}" -C "$S/symrepo" add docs && must "${GITC[@]}" -C "$S/symrepo" commit -qm plain &&
  must ln -s -- "$S/outside" "$S/symrepo/adr" && must "${GITC[@]}" -C "$S/symrepo" add adr &&
  must "${GITC[@]}" -C "$S/symrepo" commit -qm link
"$HERE/tree-check.sh" "$S/symrepo" HEAD~1 > /dev/null 2>&1; rc_plain=$?
"$HERE/tree-check.sh" "$S/symrepo" HEAD > "$S/treecheck.out" 2>&1; rc_link=$?
check "tree-check: a tree of regular files passes (exit 0)" test "$rc_plain" = 0
check "tree-check: a tree with a symlink to outside is refused (exit 2)" and_outside test "$rc_link" = 2
heads_ok() {
  local h
  for h in "${HEADS[@]}"; do
    "$HERE/tree-check.sh" "$CLONE" "$h" > /dev/null 2>&1 || { echo "      head $h refused"; return 1; }
  done
}
check "tree-check: the seven heads hold regular files only" heads_ok

# 3. setup failures stop the script before any launch
# the self-test: a file where the fake git's folder is made, so its mkdir -p fails; written by put, so that a failure to
# make the file counts too, and shows in the output as a failed write, not as the fake's failure (GPT's eighth review)
if [ "$SELFTEST" = --self-test=fixture ]; then put "$S/fakegit" ''; fi
must fake "$S/fakegit" git --batch
rc=$(PATH="$S/fakegit:$PATH" run batchfails "$CLONE" "$S/root6")
check "reading the objects fails (git cat-file --batch): exit 2, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
must fake "$S/fakepy" python3 venv
rc=$(PATH="$S/fakepy:$PATH" run venvfails "$CLONE" "$S/root7")
check "creating the venv fails: exit 2, no launch" and_outside test "$rc" = 2 -a ! -e "$S/canary"
check "  ... after all seven heads were extracted (the fake let the rest of python3 run)" same_trees "$S/root7"
must mkdir -- "$S/partial" && must cp -R -- "$HERE/.." "$S/partial/bench" && must rm -rf -- "$S/partial/bench/767abc6/probes"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" "$S/partial/bench/rerun/rerun-anywhere.sh" "$CLONE" "$S/root8" > "$S/copyfails.out" 2>&1; rc=$?
check "a head's probes missing: exit 2, NEW_ROOT not created (checked first), no launch" \
  and_outside test "$rc" = 2 -a ! -e "$S/root8" -a ! -e "$S/canary"

# 4. whole setups under hostile settings leave the sentinel directory unchanged and extract each head exactly
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" PYTHONPYCACHEPREFIX="$S/outside/pycache" PYTHONPATH="$S/outside/pp" PYTHONUSERBASE="$S/outside/ub" \
  "$HERE/rerun-anywhere.sh" "$CLONE" "$S/root9" > "$S/fullsetup.out" 2>&1; rc=$?
check "a full setup with PYTHONPYCACHEPREFIX, PYTHONPATH and PYTHONUSERBASE pointing into the sentinel directory: exit 0, it is unchanged" \
  and_outside test "$rc" = 0
check "  ... the stub timeout saw all twenty launches" test "$(wc -l < "$S/canary" 2> /dev/null)" = 20
check "  ... each head's files, bytes and exec bits, are the reference's, and ADR-0006 is gone" same_trees "$S/root9"
check "  ... the shim landed in the venv inside NEW_ROOT" test -n "$(find "$S/root9/dc4eeeb/executor/tmp/venv-h6" -name _bt_shim.pth)"
# shell, git settings that would write into the sentinel directory or change what is extracted; first shown to act
must mkdir -- "$S/hostile-home" "$S/ctl"
put "$S/hostile-home/.gitconfig" "[core]\n\tattributesFile = $S/hostile-home/attrs\n"
put "$S/hostile-home/attrs" '* export-ignore\n'
# (a path written into shell code is quoted with printf %q: SCRATCH may hold spaces)
put "$S/benv-ctl.sh" ": > $(printf %q "$S/ctl/bashenv-ran")\n"
put "$S/benv.sh" ": > $(printf %q "$S/outside/bashenv-ran")\n"
printf -v F_CTL '() { : > %q; }' "$S/ctl/func-ran"
printf -v F_OUT '() { : > %q; }' "$S/outside/func-ran"
must env -i PATH="$PATH" HOME="$S/hostile-home" GIT_CONFIG_NOSYSTEM=1 GIT_TRACE="$S/ctl/trace.log" \
  git -C "$S/src.git" archive -o "$S/ctl/ignored.tar" "${HEADS[0]}"  # src.git: the control never touches the clone
env BASH_ENV="$S/benv-ctl.sh" bash -c true
env "BASH_FUNC_mkdir%%=$F_CTL" bash -c 'mkdir "$0"' "$S/ctl/nothing"
check "control: these act on a bare git and bash (no file archived, a trace written, BASH_ENV read, the function imported)" \
  test "$(tar -t -f "$S/ctl/ignored.tar" | grep -vc '/$')" = 0 -a -s "$S/ctl/trace.log" -a -e "$S/ctl/bashenv-ran" -a -e "$S/ctl/func-ran"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" HOME="$S/hostile-home" XDG_CONFIG_HOME="$S/hostile-home" GIT_DIR="$S/outside/gitdir" \
  GIT_TRACE="$S/outside/git-trace.log" GIT_TRACE2_EVENT="$S/outside/git-trace2.json" BASH_ENV="$S/benv.sh" \
  env "BASH_FUNC_mkdir%%=$F_OUT" "BASH_FUNC_python3%%=$F_OUT" \
  "$HERE/rerun-anywhere.sh" "$CLONE" "$S/root10" > "$S/hostilegit.out" 2>&1; rc=$?
check "a full setup with GIT_DIR, GIT_TRACE, GIT_TRACE2_EVENT, BASH_ENV and exported mkdir and python3 functions all writing into the sentinel directory, and a git config marking every file export-ignore: exit 0, it is unchanged" \
  and_outside test "$rc" = 0
check "  ... the stub timeout saw all twenty launches" test "$(wc -l < "$S/canary" 2> /dev/null)" = 20
check "  ... each head's files, bytes and exec bits, are the reference's" same_trees "$S/root10"
# a clone whose own settings would change a git archive: attributes (export-ignore, eol, a filter whose smudge command
# writes a marker), a local attributes file, and a replacement ref; first shown to act on a plain git archive
hostile_clone() { # hostile_clone DIR MARKER: a local clone of src.git (a shallow source: its objects are copied)
  must "${GITC[@]}" clone -q --shared --no-checkout -- "$S/src.git" "$1" &&
  put "$1/.git/info/attributes" '*.md export-ignore\n*.py text eol=crlf\n* filter=evil\n' &&
  must "${GITC[@]}" -C "$1" config core.attributesFile "$1/.git/local-attrs" &&
  put "$1/.git/local-attrs" '*.json export-ignore\n' &&
  must "${GITC[@]}" -C "$1" config filter.evil.smudge ": > $(printf %q "$2"); cat" &&
  must "${GITC[@]}" -C "$1" replace "${HEADS[0]}" "${HEADS[1]}"
}
hostile_clone "$S/ctl/clone" "$S/ctl/smudge-ran" && hostile_clone "$S/hclone" "$S/outside/smudge-ran"
must "${GITC[@]}" -C "$S/ctl/clone" archive -o "$S/ctl/h.tar" "${HEADS[0]}"  # the control: here the settings are meant to act
check "control: on a plain git archive each acts: info/attributes drops every .md file, the local core.attributesFile every .json file, the smudge command runs, the replacement swaps the tree" \
  test "$(tar -t -f "$S/ctl/h.tar" | grep -c '\.md$')" = 0 -a "$(tar -t -f "$S/ctl/h.tar" | grep -c '\.json$')" = 0 -a \
  "$(find "$S/ref/${HEADS[1]:0:7}" -name '*.json' | wc -l)" -gt 0 -a -e "$S/ctl/smudge-ran" -a \
  "$("${GITC[@]}" -C "$S/ctl/clone" rev-parse "${HEADS[0]}^{tree}")" != "$("${GITNR[@]}" -C "$S/ctl/clone" rev-parse "${HEADS[0]}^{tree}")"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" "$HERE/rerun-anywhere.sh" "$S/hclone" "$S/root11" > "$S/hostileclone.out" 2>&1; rc=$?
check "a full setup from that clone (its smudge command writing into the sentinel directory): exit 0, it is unchanged" \
  and_outside test "$rc" = 0
check "  ... each head's files, bytes and exec bits, are the reference's (no attribute and no replacement applied)" same_trees "$S/root11"
# the harness's own fetch from the caller's clone (fetch_heads) from a clone whose configuration sets
# uploadpack.packObjectsHook, a command upload-pack would run in place of pack-objects: here one that writes a marker,
# then runs pack-objects. git honours it only from protected configuration (system, global, command line), never from
# the repository's own; first shown to run when a global configuration sets it (GPT's eighth review)
hook_cmd() { printf "sh -c ': > \"\$0\"; exec \"\$@\"' %q" "$1"; }  # hook_cmd MARKER
must "${GITC[@]}" config -f "$S/ctl/hook.gitconfig" uploadpack.packObjectsHook "$(hook_cmd "$S/ctl/hook-ran")" &&
  must "${GITNR[@]}" init -q --bare -- "$S/ctl/hookfetch.git" &&
  must env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL="$S/ctl/hook.gitconfig" \
    git -c protocol.allow=never -c protocol.file.allow=always -C "$S/ctl/hookfetch.git" fetch -q --depth=1 --no-tags -- \
    "$S/src.git" "${HEADS[@]}"
check "control: a global configuration's uploadpack.packObjectsHook runs on such a fetch (the marker written, the seven commits fetched)" \
  test -e "$S/ctl/hook-ran" -a -n "$(has_heads "$S/ctl/hookfetch.git" && echo y)"
must "${GITC[@]}" clone -q --shared --no-checkout -- "$S/src.git" "$S/hookclone" &&
  must "${GITC[@]}" -C "$S/hookclone" config uploadpack.packObjectsHook "$(hook_cmd "$S/outside/hook-ran")"
fetch_heads "$S/hookfetch.git" "$S/hookclone"
check "the harness's fetch from a clone whose own configuration sets uploadpack.packObjectsHook (writing into the sentinel directory): the hook does not run, it is unchanged" \
  outside_ok
check "  ... and the seven commits were fetched" has_heads "$S/hookfetch.git"
# CONTAIN naming a wrapper whose path holds spaces, through the re-execution under env -i (another variable in the
# environment makes the script re-execute itself): CONTAIN stays one word, and every launch goes through the wrapper
# (GPT's ninth review)
must mkdir -- "$S/con tain dir" && write_from "$S/con tain dir/wrap per" << 'EOF'
#!/bin/sh
exit 0
EOF
must chmod +x -- "$S/con tain dir/wrap per"
rm -f -- "$S/canary"
PATH="$S/stub:$PATH" CONTAIN="$S/con tain dir/wrap per" FORCE_REEXEC=1 "$HERE/rerun-anywhere.sh" "$CLONE" "$S/root12" \
  > "$S/containspace.out" 2>&1; rc=$?
check "CONTAIN naming a wrapper whose path holds spaces, through the re-execution: exit 0, it is unchanged" and_outside test "$rc" = 0
check "  ... the stub timeout saw all twenty launches, each through that wrapper, its path whole" \
  test "$(grep -cF -- "600 $S/con tain dir/wrap per rr-" "$S/canary" 2> /dev/null)" = 20

# 5. compare.py rejects incomplete or contradicting evidence (copies of the historical rerun, altered)
cmp_rc() { python3 -I "$HERE/compare.py" "$HERE/summary.txt" "$1" > "$S/cmp.out" 2>&1; echo $?; }
fresh() { rm -rf -- "$S/c" && mkdir -- "$S/c" && cp -- "$HERE"/*.log "$HERE/summary.txt" "$S/c/"; }
alter() { # alter FILE PYTHON-EXPRESSION: rewrite FILE (its text is t); an expression that changes nothing is an error
  python3 -I - "$1" "$2" << 'EOF'
import sys
p, expr = sys.argv[1], sys.argv[2]
t = open(p).read()
new = eval(expr)
assert new != t, "the mutation changed nothing"
open(p, "w").write(new)
EOF
}
unaltered_ok() { # a fresh copy of the evidence, shown to pass before it is altered: a rejection is then the mutation's
  fresh && [ "$(cmp_rc "$S/c/summary.txt")" = 0 ]
}
mut() { # mut DESCRIPTION FILE PYTHON-EXPRESSION: alter FILE in a fresh copy that passes, then expect a rejection
  local what=$1 f=$2 expr=$3
  if ! unaltered_ok; then check "$what: the unaltered copy is made and passes" false; return; fi
  if alter "$S/c/$f" "$expr"; then check "$what: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
  else check "$what: the mutation applies" false; fi
}
check "the historical rerun against itself: exit 0" test "$(cmp_rc "$HERE/summary.txt")" = 0
must unaltered_ok && put "$S/c/summary.txt" ""
check "an empty summary: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
must unaltered_ok && must bash -c 'grep -v "^=== 01-R16-realctl " "$0" > "$1"' "$HERE/summary.txt" "$S/c/summary.txt"
check "a summary missing one run: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
mut "a run listed twice" summary.txt 't.replace("=== rerun done", "=== ff-R1-reuse rc=1\n=== rerun done")'
mut "an unexpected run" summary.txt 't.replace("=== rerun done", "=== zz-extra rc=0\n=== rerun done")'
mut "a summary without the line that ends the rerun" summary.txt '"\n".join(l for l in t.split("\n") if not l.startswith("=== rerun done"))'
mut "a run line after the line that ends the rerun" summary.txt 't + "=== zz-late rc=0\n"'
mut "a run line with no space after ===" summary.txt 't.replace("=== ff-R1-reuse rc=1\n", "=== ff-R1-reuse rc=1\n===ff-R1-reuse rc=1\n")'
must unaltered_ok && must rm -- "$S/c/ff-R1-control.log"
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
must unaltered_ok
if alter "$S/c/3f-R9F10-eperm.log" "${R9_ERR/NEW/its process group was successfully killed}" &&
   alter "$S/c/3f-R9F10-control.log" "${R9_ERR/NEW/its process group was successfully killed}"; then
  check "R9/F10: both reasons say the group was successfully killed (identical, flags false): rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
else check "R9/F10: the 'successfully killed' mutation applies" false; fi
must unaltered_ok
if alter "$S/c/3f-R9F10-eperm.log" 't.replace("a descendant that left the group may still run", "a descendant that left the group may still run; the SIGKILL to the keeper'\''s group was refused")' &&
   alter "$S/c/3f-R9F10-control.log" 't.replace("a descendant that left the group may still run", "a descendant that left the group may still run; the SIGKILL to the keeper'\''s group was refused")'; then
  check "R9/F10: both reasons speak of the keeper's group (identical, flags false): rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
else check "R9/F10: the keeper's-group mutation applies" false; fi
mut "R9/F10: the control mentions a refusal (flag)" 3f-R9F10-control.log 't.replace("\"text_mentions_refusal\": false", "\"text_mentions_refusal\": true")'
mut "R9/F10: the two reasons differ" 3f-R9F10-control.log 't.replace("that every member died was not checked", "the keeper group was killed")'

# a second, contradicting result record (a copy of the probe's one result line with its first true/false flipped, or
# with a field added where it has none), before or after the genuine one, in each log compare.py reads through result()
DUP='(lambda L, k, where: "\n".join(L[:k[0] + (where == "after")] + [(lambda line, body: line[:line.index("{")] + __import__("json").dumps((lambda d, b: {**d, b[0]: not d[b[0]]} if b else {**d, "contradicts": True})(body, [x for x, v in body.items() if isinstance(v, bool)][:1])))(L[k[0]], __import__("json").loads(L[k[0]][L[k[0]].index("{"):]))] + L[k[0] + (where == "after"):]) if len(k) == 1 else t)(t.split("\n"), [i for i, l in enumerate(t.split("\n")) if l.strip().startswith(("{", "RESULT {"))], WHERE)'
for f in 01-R16-control 01-R16-eperm 01-R16-real 01-R16-realctl 3f-R9F10-control 3f-R9F10-eperm d3-R5R7-control \
         d3-R5R7-reuse da-R2-control da-R2-reuse da-R4-control da-R4-reuse dc-R12-control dc-R12-reuse dc-R13-control; do
  for where in before after; do
    mut "$f: a second, contradicting record $where the genuine one" "$f.log" "${DUP/WHERE/\"$where\"}"
  done
done
# a second, contradicting value for a key inside the one record, before and after the genuine value: json.loads would
# keep the last one (GPT's seventh review)
dupkey() { # dupkey WHERE FILE: in FILE's one record line, a second value for its first key, before or after the genuine one
  python3 -I - "$2" "$1" << 'EOF'
import json, sys
p, where = sys.argv[1], sys.argv[2]
L = open(p).read().split("\n")
k = [i for i, line in enumerate(L) if line.strip().startswith(("{", "RESULT {"))]
assert len(k) == 1, f"expected one record line, found {len(k)}"
line = L[k[0]]
i = line.index("{")
prefix, body = line[:i], line[i:].rstrip()
key, value = next(iter(json.loads(body).items()))
other = (not value) if isinstance(value, bool) else (value + "-contradicts" if isinstance(value, str)
        else (value + 1 if isinstance(value, (int, float)) else "contradicts"))
extra = json.dumps(key) + ": " + json.dumps(other)
L[k[0]] = prefix + ("{" + extra + ", " + body[1:] if where == "before" else body[:-1] + ", " + extra + "}")
open(p, "w").write("\n".join(L))
EOF
}
mutf() { # mutf DESCRIPTION FILE COMMAND...: like mut, with COMMAND (given the file last) altering FILE
  local what=$1 f=$2; shift 2
  if ! unaltered_ok; then check "$what: the unaltered copy is made and passes" false; return; fi
  if "$@" "$S/c/$f"; then check "$what: rejected" test "$(cmp_rc "$S/c/summary.txt")" = 1
  else check "$what: the mutation applies" false; fi
}
for f in 01-R16-control 01-R16-eperm 01-R16-real 01-R16-realctl 3f-R9F10-control 3f-R9F10-eperm d3-R5R7-control \
         d3-R5R7-reuse da-R2-control da-R2-reuse da-R4-control da-R4-reuse dc-R12-control dc-R12-reuse dc-R13-control; do
  for where in before after; do
    mutf "$f: a second, contradicting value for a key in the record, $where the genuine one" "$f.log" dupkey "$where"
  done
done
mut "R13 control: the heartbeat names 'advancing' twice (True before the genuine False)" dc-R13-control.log 't.replace("{\x27before\x27", "{\x27advancing\x27: True, \x27before\x27", 1)'
mut "R13 control: the heartbeat names 'advancing' twice (True after the genuine False)" dc-R13-control.log 't.replace("\x27advancing\x27: False}", "\x27advancing\x27: False, \x27advancing\x27: True}", 1)'
mut "R13 foreign: the heartbeat names 'advancing' twice (False before the genuine True)" dc-R13-foreign.log 't.replace("{\x27before\x27", "{\x27advancing\x27: False, \x27before\x27", 1)'
mut "R13 foreign: the heartbeat names 'advancing' twice (False after the genuine True)" dc-R13-foreign.log 't.replace("\x27advancing\x27: True}", "\x27advancing\x27: True, \x27advancing\x27: False}", 1)'
mut "R13 control: a signal record whose signal is true (a bool, not a signal number)" dc-R13-control.log 't.replace("\"sig\": 15", "\"sig\": true", 1)'
mut "R1: a signal record that does not parse (not skipped)" ff-R1-reuse.log 't + "signal (x1): {\"role\": \"keeper\", \"mechanism\": \"killpg\"\n"'
mut "R1: a signal record that names a key twice" ff-R1-reuse.log 't.replace("signal (x1): {\"role\": \"keeper\"", "signal (x1): {\"role\": \"keeper\", \"role\": \"x\"", 1)'
mut "R3: a signal record that names a key twice" ff-R3-reuse.log 't.replace("signal: {\"role\": ", "signal: {\"role\": \"x\", \"role\": ", 1)'

# round 8 (GPT's eighth review): a record is found by its place in the log, so one that is not JSON at all (no brace)
# is an error too, before or after the genuine record; and so is a malformed summary entry beside a genuine one
insert_line() { # insert_line WHERE PREFIX NEW FILE: NEW as a line before the first line of FILE that starts with PREFIX,
  # or after the last one
  python3 -I - "$4" "$1" "$2" "$3" << 'EOF'
import sys
p, where, prefix, new = sys.argv[1:]
L = open(p).read().split("\n")
k = [i for i, line in enumerate(L) if line.startswith(prefix)]
assert k, f"no line starts with {prefix!r}"
L.insert(k[0] if where == "before" else k[-1] + 1, new)
open(p, "w").write("\n".join(L))
EOF
}
for f in 01-R16-control 01-R16-eperm 01-R16-real 01-R16-realctl 3f-R9F10-control 3f-R9F10-eperm d3-R5R7-control \
         d3-R5R7-reuse da-R2-control da-R2-reuse da-R4-control da-R4-reuse dc-R12-control dc-R12-reuse dc-R13-control; do
  case $f in d3-*) at="RESULT {" new="RESULT this is not JSON" ;; dc-R13-*) at="   {" new="   this is not JSON" ;;
             *) at="{" new="this is not JSON" ;; esac
  for where in before after; do
    mutf "$f: a record that is not JSON (no brace) $where the genuine one" "$f.log" insert_line "$where" "$at" "$new"
  done
done
for where in before after; do
  mutf "R1: a signal record that is not JSON, $where the genuine ones" ff-R1-reuse.log insert_line "$where" "signal (x1): " "signal (x1): this is not JSON"
  mutf "R3: a signal record that is not JSON, $where the genuine ones" ff-R3-reuse.log insert_line "$where" "signal: " "signal: this is not JSON"
  mutf "R3: an event record that is not JSON, $where the genuine ones" ff-R3-reuse.log insert_line "$where" "event: " "event: this is not JSON"
  mutf "summary: a malformed entry for a run (rc=0x), $where its genuine one" summary.txt insert_line "$where" "=== ff-R1-reuse rc=" "=== ff-R1-reuse rc=0x"
done
mutf "R1: a second Result line, not JSON" ff-R1-reuse.log insert_line after "Result: " "Result: this is not JSON"
mutf "R13 foreign: a signal record that is not JSON, where the count says none" dc-R13-foreign.log insert_line after "keeper nonzero signals: " "   this is not JSON"
mutf "R4: a line no probe prints" da-R4-reuse.log insert_line after "{" "note: a line no probe prints"
mut "R4: the containment wrapper found processes left" da-R4-reuse.log 't.replace("CONTAINMENT: empty, removed", "CONTAINMENT: NOT EMPTY /sys/fs/cgroup/rr-da-R4-reuse")'
mut "R12: the log cut short (no final newline)" dc-R12-reuse.log 't[:-1]'
# R1's and R3's controls: the signals the reuse case sends, as the code sends them where nothing is left. ff1ebfa's
# _terminate_posix sends SIGKILL to the group only if it is still alive after SIGTERM's grace period, so R1's control
# holds one SIGTERM and no SIGKILL; R3's supervisor sends SIGKILL in both
KPG='\"mechanism\": \"killpg\", \"target\": 6, \"signal\": '
mut "R1 control: its killpg to P is SIGKILL, not SIGTERM" ff-R1-control.log "t.replace(\"${KPG}15\", \"${KPG}9\")"
mut "R1 control: a SIGKILL to P's group after the SIGTERM, both finding no process" ff-R1-control.log "\"\\n\".join(sum(([l, l.replace(\"${KPG}15\", \"${KPG}9\")] if \"${KPG}15\" in l else [l] for l in t.split(\"\\n\")), []))"
mut "R1 control: the SIGTERM to P's group recorded twice (x2)" ff-R1-control.log 't.replace("signal (x1): {\"role\": \"keeper\", \"mechanism\": \"killpg\"", "signal (x2): {\"role\": \"keeper\", \"mechanism\": \"killpg\"", 1)'
mut "R1: the SIGTERM to the reused group recorded twice (x2)" ff-R1-reuse.log 't.replace("signal (x1): {\"role\": \"keeper\", \"mechanism\": \"killpg\"", "signal (x2): {\"role\": \"keeper\", \"mechanism\": \"killpg\"", 1)'
mut "R3 control: the supervisor's killpg of P is SIGTERM, not SIGKILL" ff-R3-control.log "t.replace(\"${KPG}9\", \"${KPG}15\")"
# a dict key named twice as a dict compares keys (1 and True), which repr() would tell apart
mut "R13 control: the heartbeat names one key as 1 and as True" dc-R13-control.log 't.replace("{\x27before\x27", "{1: 0, True: 1, \x27before\x27", 1)'

# round 9 (GPT's ninth review): JSON has no NaN or Infinity, at any depth; and every signal record that can reach P or
# R is checked, so a record more, by another mechanism, caller or role, is not passed over
for c in NaN Infinity -Infinity; do
  mut "R4: a record holding $c at its top level" da-R4-reuse.log "t.replace('{\"mode\": \"reuse\"', '{\"extra\": $c, \"mode\": \"reuse\"', 1)"
  mut "R4: a record holding $c nested (in a list in a dict)" da-R4-reuse.log "t.replace('\"setup\": {', '\"setup\": {\"extra\": [1, {\"x\": $c}], ', 1)"
done
mut "R1: a signal record holding NaN" ff-R1-reuse.log "t.replace('\"leader_in_proc\": true', '\"leader_in_proc\": NaN', 1)"
mut "R13 control: the heartbeat holding a float that is not finite (1e999)" dc-R13-control.log "t.replace(\"{'before': (\", \"{'before': (1e999, \", 1)"
KEEPER='"role": "keeper", "group_members": null, "session_members": null, "leader_in_proc": null, "target_in_proc": null'
TP='"caller": ["host_execution.py:267:_signal_group", "host_execution.py:279:_terminate_posix"]'
for f in ff-R1-reuse ff-R1-control; do
  mutf "$f: a SIGKILL to P by kill, not killpg" "$f.log" insert_line after "signal (x1): " \
    "signal (x1): {$KEEPER, \"mechanism\": \"kill\", \"target\": 6, \"signal\": 9, \"outcome\": \"sent\", $TP}"
  mutf "$f: a SIGKILL to P's group by kill of -P" "$f.log" insert_line after "signal (x1): " \
    "signal (x1): {$KEEPER, \"mechanism\": \"kill\", \"target\": -6, \"signal\": 9, \"outcome\": \"sent\", $TP}"
  mutf "$f: a killpg of P from another caller" "$f.log" insert_line after "signal (x1): " \
    "signal (x1): {$KEEPER, \"mechanism\": \"killpg\", \"target\": 6, \"signal\": 15, \"outcome\": \"sent\", \"caller\": [\"host_execution.py:267:_signal_group\", \"host_execution.py:999:elsewhere\"]}"
  mutf "$f: a broadcast signal (kill of -1)" "$f.log" insert_line after "signal (x1): " \
    "signal (x1): {$KEEPER, \"mechanism\": \"kill\", \"target\": -1, \"signal\": 9, \"outcome\": \"sent\", $TP}"
done
mutf "ff-R1-control: a SIGKILL to the observer R (pid 8)" ff-R1-control.log insert_line after "signal (x1): " \
  "signal (x1): {$KEEPER, \"mechanism\": \"kill\", \"target\": 8, \"signal\": 9, \"outcome\": \"sent\", $TP}"
mut "R1: a signal record with no target" ff-R1-reuse.log "t.replace('\"mechanism\": \"kill\", \"target\": 7, ', '\"mechanism\": \"kill\", ', 1)"
SUP='"role": "supervisor", "pid": 2, "group_members": [], "session_members": [], "leader_in_proc": false, "target_in_proc": null'
KC='"caller": ["host_execution.py:267:_signal_group", "host_execution.py:498:_keeper_cleanup"]'
for f in ff-R3-reuse ff-R3-control; do
  mutf "$f: a second killpg of P, from another caller" "$f.log" insert_line after "signal: " \
    "signal: {$SUP, \"mechanism\": \"killpg\", \"target\": 6, \"signal\": 15, \"outcome\": \"sent\", \"caller\": [\"host_execution.py:267:_signal_group\", \"host_execution.py:408:finish\"]}"
  mutf "$f: a SIGKILL to P by kill, from _keeper_cleanup" "$f.log" insert_line after "signal: " \
    "signal: {$SUP, \"mechanism\": \"kill\", \"target\": 6, \"signal\": 9, \"outcome\": \"sent\", $KC}"
done
mut "ff-R3-reuse: the killpg of P from another caller only" ff-R3-reuse.log 't.replace("host_execution.py:498:_keeper_cleanup", "host_execution.py:498:elsewhere", 1)'

# round 10 (GPT's tenth review): a JSON number too large to be finite; the process groups read from the evidence (P
# held by nothing before R; a group signal whose recorded members include P or R is checked whatever the group's id;
# a group signal must carry its members); extract-tree.py's final check of the directories
mut "R4: a record holding 1e999 at its top level" da-R4-reuse.log "t.replace('{\"mode\": \"reuse\"', '{\"extra\": 1e999, \"mode\": \"reuse\"', 1)"
mut "R4: a record holding -1e999 nested (in a list in a dict)" da-R4-reuse.log "t.replace('\"setup\": {', '\"setup\": {\"extra\": [1, {\"x\": -1e999}], ', 1)"
for f in ff-R1-reuse ff-R1-control ff-R3-reuse ff-R3-control; do
  mut "$f: P held as a group or session by another process before R" "$f.log" "__import__('re').sub(r'(P=6; before R: /proc/P exists=False; [^:]*: )\[\]', r'\1[5]', t, count=1)"
  mut "$f: /proc/P existed before R" "$f.log" 't.replace("/proc/P exists=False", "/proc/P exists=True", 1)'
done
RK='"session_members": [], "leader_in_proc": false, "target_in_proc": null'
mutf "ff-R1-reuse: a SIGKILL to another group (50) whose members include R" ff-R1-reuse.log insert_line after "signal (x1): " \
  "signal (x1): {\"role\": \"keeper\", \"mechanism\": \"killpg\", \"target\": 50, \"signal\": 9, \"outcome\": \"sent\", \"group_members\": [[6, 1, \"S\"]], $RK, $TP}"
mutf "ff-R1-reuse: a kill of -50, a group whose members include R" ff-R1-reuse.log insert_line after "signal (x1): " \
  "signal (x1): {\"role\": \"keeper\", \"mechanism\": \"kill\", \"target\": -50, \"signal\": 9, \"outcome\": \"sent\", \"group_members\": [[6, 1, \"S\"]], $RK, $TP}"
mutf "ff-R1-control: a SIGKILL to another group (50) whose members include R (pid 8)" ff-R1-control.log insert_line after "signal (x1): " \
  "signal (x1): {\"role\": \"keeper\", \"mechanism\": \"killpg\", \"target\": 50, \"signal\": 9, \"outcome\": \"sent\", \"group_members\": [[8, 1, \"S\"]], $RK, $TP}"
mutf "ff-R3-reuse: a second SIGKILL from _keeper_cleanup, to another group (50) whose members include R" ff-R3-reuse.log insert_line after "signal: " \
  "signal: {\"role\": \"supervisor\", \"pid\": 2, \"mechanism\": \"killpg\", \"target\": 50, \"signal\": 9, \"outcome\": \"sent\", \"group_members\": [[6, 1, \"S\"]], $RK, $KC}"
mutf "ff-R3-control: a SIGKILL from _keeper_cleanup to another group (50) whose members include R (pid 7)" ff-R3-control.log insert_line after "signal: " \
  "signal: {\"role\": \"supervisor\", \"pid\": 2, \"mechanism\": \"killpg\", \"target\": 50, \"signal\": 9, \"outcome\": \"sent\", \"group_members\": [[7, 1, \"S\"]], $RK, $KC}"
mut "R1: a group signal recorded without its group's members" ff-R1-reuse.log 't.replace("\"signal\": 15, \"outcome\": \"sent\", \"group_members\": [[6, 1, \"S\"]]", "\"signal\": 15, \"outcome\": \"sent\", \"group_members\": null", 1)'
et_wrap() { # et_wrap MAKE DEST: extract-tree.py of the first head from src.git into DEST, its final walk patched to
  # make an empty directory first (MAKE=yes) or nothing (the control)
  python3 -I -B - "$HERE/extract-tree.py" "$S/src.git" "${HEADS[0]}" "$2" "$1" << 'EOF'
import os, runpy, sys
script, clone, commit, dest, make = sys.argv[1:]
real = os.walk
def walk(top, *a, **k):
    os.walk = real
    if make == "yes":
        os.mkdir(os.path.join(dest, "unexpected-empty-dir"))
    return real(top, *a, **k)
os.walk = walk
sys.argv = [script, clone, commit, dest]
runpy.run_path(script, run_name="__main__")
EOF
}
must mkdir -- "$S/et-ctl" "$S/et-dir"
et_wrap no "$S/et-ctl" > "$S/et-ctl.out" 2>&1; rc_ctl=$?
et_wrap yes "$S/et-dir" > "$S/et-dir.out" 2>&1; rc_dir=$?
check "control: extract-tree.py with its final walk patched to make nothing: exit 0" test "$rc_ctl" = 0
check "extract-tree.py: an empty directory not in the tree, made just before its final check: exit 2, named" \
  eval '[ "$rc_dir" = 2 ] && grep -qF "unexpected-empty-dir" "$S/et-dir.out"'

check "the outside sentinel is unchanged at the end" outside_ok
echo "checks failed: $fails"
exit $((fails > 0))
