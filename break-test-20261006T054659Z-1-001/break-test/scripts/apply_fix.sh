# apply_fix.sh FILE...: started with `sh "$S/apply_fix.sh" FILE...`, not in the box, it commits the patch $S/fix.patch on the branch
# $B, with the message in $S/msg.txt, and applies it to the files of the checkout. FILE...: every file that the patch adds,
# changes or deletes, from the top of the tree
[ "$#" -gt 0 ] || { echo "NOT APPLIED: name the files of the patch: apply_fix.sh FILE..." >&2; exit 2; }
. "$(dirname "$0")/layout.sh" || exit
[ -s "$S/fix.patch" ] && [ -s "$S/msg.txt" ] || { echo "NOT APPLIED: there is no patch in $S/fix.patch, or no message in $S/msg.txt" >&2; exit 2; }
git -C "$CHECKOUT" merge-base --is-ancestor "$HEAD_SHA" "refs/heads/$B" 2> /dev/null ||
  { echo "NOT APPLIED: the checkout's branch $B does not have the head under test, $HEAD_SHA: a fix there would not be on what was tested" >&2; exit 2; }
co() { git -C "$CHECKOUT" -c core.hooksPath=/dev/null "$@"; }  # the user's hooks can build, reformat or stash there
on_b() { [ "$(co symbolic-ref -q HEAD)" = "refs/heads/$B" ]; }
oid() { if [ -L "$CHECKOUT/$1" ]; then readlink -n -- "$CHECKOUT/$1" | co hash-object --stdin; else  # oid FILE NAME: what
  co hash-object --path="$2" -- "$1" 2> /dev/null; fi; }  # FILE holds, as git would store it under NAME
put_back() {  # git deletes the old files, then writes the new: what holds the fix is git's own, and goes; the old come back
  for f; do
    n=$(co rev-parse -q --verify "$new:$f") && [ "$(oid "$f" "$f")" = "$n" ] || continue
    d=$(mktemp -d "$CHECKOUT/$f.break-test.XXXXXX") || continue; a=${d#"$CHECKOUT/"}/was
    mv -- "$CHECKOUT/$f" "$d/was"  # aside, into a directory of its own, and looked at again: the user can have saved the
    if [ "$(oid "$a" "$f")" = "$n" ]; then rm -f -- "$d/was"; else mv -n -- "$d/was" "$CHECKOUT/$f"; fi  # file just now
    rmdir "$d" || echo "BOTH KEPT: $f and $a" >&2
  done
  for f; do  # where a file was and the fix has a directory: that directory, once it is empty
    [ ! -d "$CHECKOUT/$f" ] || [ "$(co cat-file -t "$old:$f" 2> /dev/null)" != blob ] ||
      find "$CHECKOUT/$f" -depth -type d -empty -delete
  done; co checkout-index -q -- "$@"; false
}
if owned && on_b && old=$(co rev-parse HEAD) && co diff --quiet --no-ext-diff --no-textconv HEAD -- "$@" &&
  new=$(export GIT_INDEX_FILE="$S/fix.index"; co read-tree "$old" && co apply --cached --whitespace=nowarn "$S/fix.patch" &&
    tree=$(co write-tree) && co commit-tree -p "$old" -F "$S/msg.txt" "$tree") &&
  co apply --check --index --whitespace=nowarn "$S/fix.patch" &&
  { co apply --index --whitespace=nowarn "$S/fix.patch" || put_back "$@"; }
then
  if co update-ref -m "commit: break-test fix" "refs/heads/$B" "$new" "$old"; then echo "committed $new on $B"; echo "$new" >> "$S/fixes.txt"; ok=1  # pin.sh end: no move of the head
  else echo "NOT COMMITTED: $B has moved" >&2; ok=; fi
  { [ "$ok" ] && on_b; } || co diff --quiet --cached --no-ext-diff HEAD -- "$@" ||
    { co apply -R --index "$S/fix.patch" && echo "TAKEN BACK from the files: another branch is out, or $B has moved" >&2 ||
      echo "NOT TAKEN BACK: another branch is out, or $B has moved, and the fix is in the files: git status" >&2; }
  [ "$ok" ]
else echo "NOT APPLIED: not your checkout, not on $B, or one of these files is changed or cannot be written:" >&2
  co --no-optional-locks status --short -- "$@" >&2; false; fi
