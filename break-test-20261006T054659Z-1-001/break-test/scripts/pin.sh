#!/bin/sh
# pin.sh start CHECKOUT [pr OWNER/REPO N | branch OWNER/REPO NAME]: reads the commit under test from its source, makes the run's
#   scratch directory, and puts there a copy of every script, layout.sh filled in, and provenance.txt. With no source: the
#   commit that CHECKOUT has checked out. In place of OWNER/REPO, branch takes an address (https://, HOST:PATH) or a full path.
#   BT_DIR: where the scratch directory goes (/var/tmp); BT_BRANCH: the branch the fixes go on (break-test/DATE)
#   BT_HOST: what stands before OWNER/REPO (https://github.com); ssh://git@github.com where only ssh reaches the repository
#   What it prints of the checkout (NOT TESTED, APART, BEHIND) is for the user
# pin.sh end: the copy in the scratch directory reads the source again, and records HEAD UNCHANGED, HEAD MOVED or HEAD NOT READ:
#   whether the result still belongs to that commit, nothing about the build
# Exit: 0; 1 the head moved; 3 it could not be read; 2 it could not be set up or recorded: provenance.txt, if there, says so
set -u
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR
export GIT_TERMINAL_PROMPT=0  # a repository that wants a login fails, and does not wait for one
here=$(CDPATH= cd "$(dirname "$0")" && pwd -P) || exit 2
nl='
'
die() { echo "pin.sh: $1" >&2; exit 2; }
sha() { case $1 in "" | *[!0123456789abcdef]*) false ;; *) [ "${#1}" = 40 ] || [ "${#1}" = 64 ] ;; esac; }
url() { case $1 in *:* | /*) printf '%s\n' "$1" ;; *) printf '%s/%s\n' "${BT_HOST:-https://github.com}" "$1" ;; esac; }
look() {  # look KIND WHERE NAME: the head, and for a pull request the base, as the source has them now; read, never typed
  case $1 in
  pr) gh api "repos/$2/pulls/$3" --jq '"\(.head.sha) \(.base.sha) \(.head.ref)"' ;;  # both from one response: one state of the pull request
  branch) lo=$(git ls-remote "$(url "$2")" "refs/heads/$3") && printf '%s\n' "${lo%%[!0123456789abcdef]*}" ;;  # not a fetch
  here) git --no-optional-locks -C "$2" rev-parse --verify -q "$3^{commit}" ;;  # in a clone: that has the checkout's copy
  esac
}
split() {  # split "HEAD BASE BRANCH": into new_head and new_base, each a commit's full name, and the branch that the head is on
  new_head=${1%% *} new_base= on=$NAME; [ "$KIND" != pr ] || { on=${1#* }; new_base=${on%% *}; on=${on#"$new_base"}; on=${on# }; }
  sha "$new_head" && { [ "$KIND" != pr ] || sha "$new_base"; }
}
hookless() { git -c core.hooksPath=/dev/null "$@"; }  # a hook that the user's git configuration names can be a file of the project's
has() { git -C "$1" cat-file -e "$2^{commit}" 2> /dev/null; }
status() {  # replaced whole, never left half-written
  printf 'head %s\nbase %s\nsource %s %s\ncheckout %s\nstatus %s\n' "$HEAD_SHA" "${BASE_SHA:-none}" "$KIND" "$NAME" "$CHECKOUT" "$1" > "$S/provenance.tmp" &&
    mv -f "$S/provenance.tmp" "$S/provenance.txt" && echo "$1" || die "$S/provenance.txt cannot be written"
}
case ${1-} in
start)
  CHECKOUT=$(CDPATH= cd "${2:?the checkout}" && pwd -P) && [ "$(git -C "$CHECKOUT" rev-parse --show-toplevel)" = "$CHECKOUT" ] ||
    die "$2 is not the top of a git checkout that this account may read"
  case $CHECKOUT in *"$nl"*) die "a newline in the checkout's path" ;; esac
  KIND=${3:-here} WHERE=${4-} NAME=${5-}
  case $#,$KIND in 2,here) WHERE=$CHECKOUT NAME=$(git -C "$CHECKOUT" symbolic-ref -q HEAD || echo HEAD) ;; 5,pr | 5,branch) ;;
  *) die "usage: pin.sh start CHECKOUT [pr OWNER/REPO N | branch OWNER/REPO NAME]" ;; esac
  [ "$KIND" != branch ] || WHERE=$(url "$WHERE")  # as a whole: the end is read in another shell, without this BT_HOST
  got=$(look "$KIND" "$WHERE" "$NAME") && split "$got" || die "the head could not be read from $KIND $WHERE $NAME: nothing was made"
  HEAD_SHA=$new_head BASE_SHA=$new_base
  S=$(mktemp -d "${BT_DIR:-/var/tmp}/bt.XXXXXX") && S=$(CDPATH= cd "$S" && pwd -P) || die "no scratch directory"  # new: no leftover
  # clone is used; short, since a socket's path under it has about 100 characters; closed to other accounts
  echo "head      $HEAD_SHA, from $KIND ${WHERE:+$WHERE }$NAME"
  echo "scratch   $S"  # now: a clone of a large repository can outlast the time that this command is given
  printf '%s\n' "$WHERE" > "$S/pin.where" || exit 2
  status "HEAD NOT READ AGAIN: the run has not ended" > /dev/null
  FROM=$CHECKOUT  # what the clones are made from; the host's clone where the checkout lacks a commit, or some of its files
  part=$(git -C "$CHECKOUT" config --get-regexp '^remote\..*\.promisor$')
  if [ "$KIND" = here ]; then
    [ -z "$part" ] || echo "PARTIAL: the checkout lacks older files. A clone of it fetches them, or fails" >&2
  elif [ -n "$part" ] || ! has "$CHECKOUT" "$HEAD_SHA" || { [ "$KIND" = pr ] && ! has "$CHECKOUT" "$BASE_SHA"; }; then
    if mkdir -p "$S/git-template/hooks" "$S/git-template/info" &&  # not the user's git template, as in mkclone
      hookless clone -q --origin origin --template="$S/git-template" "$(url "$WHERE")" "$S/clone" && cd "$S/clone" &&
      [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ]; then
      ref=refs/heads/$NAME; [ "$KIND" = branch ] || ref=refs/pull/$NAME/head  # works for a pull request from a fork too
      hookless fetch -q origin "$ref" && got=$(git rev-parse FETCH_HEAD) || die "$ref could not be fetched; the scratch directory is $S"
      [ "$got" = "$HEAD_SHA" ] || { status "HEAD MOVED: the fetched head is $got"; exit 1; }
      hookless checkout -q --detach "$HEAD_SHA" && [ "$(git rev-parse HEAD)" = "$HEAD_SHA" ] || die "the head could not be checked out in $S/clone"
      [ "$KIND" = branch ] || has . "$BASE_SHA" || hookless fetch -q origin "$BASE_SHA"  # a base that its branch has left
      FROM=$S/clone
    elif [ -n "$part" ] || ! has "$CHECKOUT" "$HEAD_SHA"; then
      die "no clone of $(url "$WHERE"), and the checkout lacks the head: where only ssh reaches it, BT_HOST=ssh://git@github.com. The scratch directory is $S"
    fi
    [ "$KIND" = branch ] || has "$FROM" "$BASE_SHA" ||
      echo "NO BASE: $BASE_SHA, the pull request's base, could not be fetched: the diff of the contract probes needs it" >&2
  fi
  B=${BT_BRANCH:-break-test/$(date +%F)}; [ -n "${BT_BRANCH-}" ] || ! git -C "$CHECKOUT" rev-parse -q --verify "refs/heads/$B" > /dev/null ||
    B=$B-$(date +%H%M)  # a run of this day has left one
  cp "$here"/*.sh "$here"/*.py "$S/" && chmod u+w "$S"/*.sh "$S"/*.py || die "the scripts could not be copied"  # an installed skill can be read-only
  q() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }
  BT_1="S=$(q "$S") CHECKOUT=$(q "$CHECKOUT")" BT_2="HEAD_SHA=$HEAD_SHA B=$(q "$B")" BT_3="FIX= FROM=$(q "$FROM")" \
    awk '/^S= CHECKOUT=;/ { print ENVIRON["BT_1"]; n++; next } /^HEAD_SHA=FULL_COMMIT_ID / { print ENVIRON["BT_2"]; n++; next }
      /^FIX= FROM=/ { print ENVIRON["BT_3"]; n++; next } { print } END { exit n != 3 }' "$here/layout.sh" > "$S/layout.sh" ||
    die "layout.sh could not be filled in; the scratch directory is $S"
  : > "$S/fixes.txt" && : > "$S/limits.md" || exit 2
  [ -z "$(git --no-optional-locks -C "$CHECKOUT" status --porcelain 2> /dev/null | head -n 1)" ] || echo "NOT TESTED: the checkout has uncommitted changes, and no clone gets them"
  out=$(git -C "$CHECKOUT" symbolic-ref -q HEAD || echo HEAD) known=; ! has "$CHECKOUT" "$HEAD_SHA" || known=$HEAD_SHA
  again="rm -rf $(q "$S"); ${BT_BRANCH:+BT_BRANCH=$(q "$B") }sh $(q "$here/pin.sh") start $(q "$CHECKOUT")"
  for tip in "$out" "refs/heads/$on"; do  # what is checked out, and the checkout's own branch of the name that the head has on the host
    [ "$KIND" != here ] && git -C "$CHECKOUT" rev-parse -q --verify "$tip^{commit}" > /dev/null || continue
    at=$(git -C "$CHECKOUT" rev-parse "$tip") && more=$(git -C "$CHECKOUT" rev-list --count "$at" --not --remotes $known) || continue
    [ "$more" != 0 ] || continue  # it is at this head or behind it, or all of it is on some branch of the host
    [ "$tip" = "$out" ] || again="$again branch $(q "$CHECKOUT") $(q "$on")"
    if [ "$known" ] && git -C "$CHECKOUT" merge-base --is-ancestor "$HEAD_SHA" "$at"; then
      echo "NOT TESTED: the checkout has $more commits of its own on top of this head, on ${tip#refs/heads/}. Ask which is meant; for the checkout's: $again"
    elif [ "$tip" = "refs/heads/$on" ] && ! git -C "$FROM" merge-base --is-ancestor "$at" "$HEAD_SHA" 2> /dev/null; then  # asked where the head is
      echo "APART: the checkout's branch $on has commits that this head lacks, and lacks some of its: amended or rebased, here or on the host. Ask which is meant; for the checkout's: $again"
    fi
    [ "$out" != "refs/heads/$on" ] || break
  done
  [ "$out" != "refs/heads/$B" ] || git -C "$CHECKOUT" merge-base --is-ancestor "$HEAD_SHA" "$out" 2> /dev/null ||
    echo "BEHIND: the checkout's branch $B does not have this head: no fix is put on it until it has. Ask the user to bring it up to date"
  echo "Begin every shell of the run with:   . $(q "$S/layout.sh")"
  ;;
end)
  S=$here; [ -f "$S/provenance.txt" ] && [ -f "$S/pin.where" ] || die "run the copy in the scratch directory: sh \"\$S/pin.sh\" end"
  WHERE=$(cat "$S/pin.where")
  while read -r k v; do case $k in head) HEAD_SHA=$v ;; base) BASE_SHA=$v ;; source) KIND=${v%% *} NAME=${v#* } ;; checkout) CHECKOUT=$v ;; esac; done < "$S/provenance.txt"
  got=$(look "$KIND" "$WHERE" "$NAME") && split "$got" || { status "HEAD NOT READ: the result is unverified"; exit 3; }
  [ "$new_base" = "${BASE_SHA#none}" ] || echo "The base has moved to $new_base: the result is not for the merge with it"
  if [ "$new_head" = "$HEAD_SHA" ]; then
    status "HEAD UNCHANGED"
  elif git -C "$CHECKOUT" merge-base --is-ancestor "$HEAD_SHA" "$new_head" 2> /dev/null &&  # a branch set back has lost that head
    [ -s "$S/fixes.txt" ] && ! git -C "$CHECKOUT" log --format=%H "$HEAD_SHA..$new_head" | grep -vxFf "$S/fixes.txt"; then  # pushed since, or not
    status "HEAD UNCHANGED, but for the run's own $(git -C "$CHECKOUT" rev-list --count "$HEAD_SHA..$new_head") fix commits"
  else status "HEAD MOVED to $new_head: the run is void for it"; exit 1; fi
  ;;
*) die "usage: pin.sh start CHECKOUT [pr OWNER/REPO N | branch OWNER/REPO NAME], or pin.sh end" ;;
esac
