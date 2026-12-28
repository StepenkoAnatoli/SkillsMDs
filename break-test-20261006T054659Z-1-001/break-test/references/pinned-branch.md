# The pinned-branch setup

Where the environment restricts the session to a single branch, or permits no new one, start with `BT_BRANCH=THE_BRANCH sh SKILL/scripts/pin.sh start ...`, and run every probe and fix attempt in a temporary clone. Where the start says `BEHIND`, the checkout's branch lacks the head under test: ask the user to bring it up to date before a fix is put on it, and without an answer hand the fixes over as patches. Apply each fix that passed there to the current branch with the commands below, as its own commit with a message naming the finding: a patch, read first, refused where the user has changed one of its files, and committed alone, with no hook run. Do not squash fixes. Before reporting, run the full gate in a fresh clone of the branch. A fix can still behave differently in the checkout, but a test can write there (a fixture, a snapshot, a cache), so run the gate's steps that install and build nothing in the checkout only where the user has set it up and agrees to it, told that (by hand: the gate script and `fresh` stop there); otherwise say in the report that the checkout itself was not gated. Undo a fix that fails there with its reversed patch, as the recipe says.

## Fix application in the pinned-branch setup

Verify the fix in a clone, then make a patch of it, in the box, as each git command in a clone that is set up, and read it. Stage nothing in the clone before; where the fix puts a
directory in a file's place, or a file in a directory's, name what it removes first:

```sh
set -- scripts/x.mjs  # every file the fix adds, changes or deletes, from the top of the tree
git -C "$S/probe/clone" update-index --add --remove -- "$@" &&
  git -C "$S/probe/clone" diff-index --cached --binary --no-ext-diff HEAD -- "$@" > "$S/fix.patch" &&
  [ -s "$S/fix.patch" ] && cat "$S/fix.patch" || { echo "NO PATCH" >&2; false; }
```

With the commit's message in `$S/msg.txt`, `sh "$S/apply_fix.sh" FILE...`, with the same files and not in the box, commits that
patch on the branch `$B`, and applies it to the files of the checkout. The commit is made from the
patch, in an index of its own, so nothing the user has staged, or saves meanwhile, gets into it. It is refused, and
changes nothing, where the user has changed one of those files, staged or not: give them a copy of the patch with the
report instead, and take the fix out of the clone before the next one (`git -C "$S/probe/clone" reset -q --hard && git
-C "$S/probe/clone" clean -fdq`). Where git stops halfway (a file that cannot be written), what it wrote is removed,
what it deleted is put back, and what is still different is shown (a directory it made can stay). Ask the user not to
save one of those files, switch branches or commit there while it runs. If a branch is switched or a commit made all the
same, the commit is on `$B` or not made, never on
another branch, and the patch is taken back from the files, unless the branch that is out has it. The status says
whether the fix was committed.

Script: `scripts/apply_fix.sh`

Commit the fix in the clone too, in the box, so that the next patch holds the next fix alone: `git -C "$S/probe/clone" -c
core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=probe -c user.email=probe@localhost commit -q -F "$S/msg.txt"`. To undo a fix,
make its reverse the patch, `git -C "$CHECKOUT" diff-tree -p -R --binary --no-ext-diff COMMIT^ COMMIT > "$S/fix.patch"`,
with a message of its own, and run `apply_fix.sh` with its files again; undo it in the clone too,
with `git -C "$S/probe/clone" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=probe -c user.email=probe@localhost revert
--no-edit` of its commit there, so that the next fix is verified on what the branch has. Say in the report that the
user's hooks did not run on these commits, and that they are not signed.

Never run `git checkout -- <file>`, `stash`, `reset` or `clean` with the checkout as the working directory during the run.
