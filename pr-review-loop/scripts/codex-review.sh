#!/usr/bin/env bash
# codex-review.sh - post "@codex review" on a GitHub PR and wait for Codex's verdict on the
# current head commit.
#
# Usage: codex-review.sh <owner/repo> <pr-number> [--note <text>] [--timeout <seconds>] [--no-post]
#   --note     extra text after "@codex review" (what changed since the last round)
#   --timeout  how long to wait for Codex (default 2400 = 40 min)
#   --no-post  do not post a new request; wait for a verdict on the head after the newest
#              existing "@codex review" comment (use when resuming)
#
# Exit codes:
#   0 CLEAN     Codex reviewed the head and found nothing ("Didn't find any major issues" naming the
#               head, its review-state comment, or a +1 on the request)
#   1 FINDINGS  Codex posted a review on the head; its inline comments are printed
#   2 TIMEOUT   no verdict in time
#   3 OTHER     Codex replied with something else (usage limit, setup error ...); body printed
#   4 MOVED     the PR head changed while waiting, or (--no-post) the latest request names another
#               head or none; post a new request on the current head
#   5 ERROR     bad arguments, gh missing / not authenticated, PR not open
set -u

BOT='chatgpt-codex-connector[bot]'
repo="${1:-}"; pr="${2:-}"; shift 2 2>/dev/null || true
note=""; timeout=2400; post=1
while [ $# -gt 0 ]; do
  case "$1" in
    # Checked here, before anything is posted: under set -u a missing value would exit 1 (= FINDINGS).
    --note) [ $# -ge 2 ] || { echo "--note needs a value" >&2; exit 5; }; note="$2"; shift 2 ;;
    --timeout) [ $# -ge 2 ] && [[ "$2" =~ ^(0|[1-9][0-9]*)$ ]] || { echo "--timeout needs whole seconds" >&2; exit 5; }
      timeout="$2"; shift 2 ;;
    --no-post) post=0; shift ;;
    *) echo "unknown argument: $1" >&2; exit 5 ;;
  esac
done
[ -n "$repo" ] && [ -n "$pr" ] || { echo "usage: codex-review.sh <owner/repo> <pr> [--note t] [--timeout s] [--no-post]" >&2; exit 5; }
command -v gh >/dev/null || { echo "gh not installed" >&2; exit 5; }

# gh api prints the error body (rate limit, 404, 5xx) on stdout when a call fails, --jq or not.
# Pass output on only when the call succeeded, so an error is never read as a review id or a +1.
api() { local out; out=$(gh api "$@") || return 1; [ -z "$out" ] || printf '%s\n' "$out"; }

state=$(gh pr view "$pr" -R "$repo" --json state,headRefOid --jq '.state + " " + .headRefOid') || exit 5
set -- $state
[ "$1" = "OPEN" ] || { echo "PR $repo#$pr is $1, not OPEN" >&2; exit 5; }
head="$2"; short="${head:0:10}"

if [ "$post" = 1 ]; then
  body="@codex review

Please review head \`$head\`."
  [ -n "$note" ] && body="$body

$note"
  req=$(gh api "repos/$repo/issues/$pr/comments" -f body="$body" --jq '(.id|tostring) + " " + .created_at') || exit 5
else
  reqs=$(api --paginate "repos/$repo/issues/$pr/comments" \
        --jq '.[] | select(.body|test("^@codex review")) | (.id|tostring) + " " + .created_at + " " + ((.body|capture("Please review head `(?<s>[0-9a-f]{40})`").s) // "none")') \
    || { echo "cannot read the PR's comments" >&2; exit 5; }
  req=$(printf '%s\n' "$reqs" | tail -n 1)
  [ -n "$req" ] || { echo "no existing @codex review comment" >&2; exit 5; }
  # A resumed request counts only for the head it named: an answer to it says nothing about a later push.
  req_head="${req##* }"
  if [ "$req_head" != "$head" ]; then
    echo "MOVED: the latest request was for head $req_head, the PR is at $head; post a new request" ; exit 4
  fi
  req="${req% *}"
fi
set -- $req
req_id="$1"; since="$2"
echo "request comment $req_id at $since for head $head"

deadline=$(( $(date +%s) + timeout ))
while :; do
  now_head=$(gh pr view "$pr" -R "$repo" --json headRefOid --jq .headRefOid 2>/dev/null || echo "$head")
  if [ "$now_head" != "$head" ]; then echo "MOVED: head is now $now_head (was $head)"; exit 4; fi

  # 1. A review on this head after the request = findings.
  rid=$(api --paginate "repos/$repo/pulls/$pr/reviews" --jq \
    ".[] | select(.user.login==\"$BOT\" and .commit_id==\"$head\" and .submitted_at > \"$since\") | .id" 2>/dev/null | tail -n 1)
  if [ -n "$rid" ]; then
    echo "FINDINGS: Codex review $rid on $head"
    api --paginate "repos/$repo/pulls/$pr/comments" --jq \
      ".[] | select(.pull_request_review_id==$rid and .user.login==\"$BOT\") | \"--- id=\(.id) \(.path):\(.line // .original_line)\n\(.body)\n\"" \
      || echo "(could not read the inline comments; open review $rid on the PR)"
    exit 1
  fi

  # 2. Issue comments by Codex after the request (the running summary comment is skipped by its marker:
  #    it is created right after the first request on a PR, so its date proves nothing).
  # The summary comment ("codex-pull-request-review-summary") is a live status board, created on
  # a PR's first review and edited after: read its state, never treat it as a reply.
  state=$(api --paginate "repos/$repo/issues/$pr/comments" --jq \
    ".[] | select(.user.login==\"$BOT\" and (.body|contains(\"codex-pull-request-review-summary\"))) | .body" 2>/dev/null \
    | grep -o 'codex-review-state:v1 {.*}' | head -n 1 | sed 's/^codex-review-state:v1 //')
  if [ -n "$state" ]; then
    # Compare inside Python: splitting printed fields on spaces let a value with a space in it
    # (or the string "False") stand in for has_any_findings false.
    verdict=$(printf '%s' "$state" | python3 -I -c "import json,sys; c=json.load(sys.stdin)['code_review']; print('clean' if c.get('commit_sha') == sys.argv[1] and c.get('status') == 'completed' and c.get('has_any_findings') is False else '')" "$head" 2>/dev/null)
    if [ "$verdict" = "clean" ]; then
      echo "CLEAN: Codex review state says no findings on $head (status completed)"; exit 0
    fi
  fi
  comments=$(api --paginate "repos/$repo/issues/$pr/comments" --jq \
    ".[] | select(.user.login==\"$BOT\" and .created_at > \"$since\" and (.body|contains(\"codex-pull-request-review-summary\")|not)) | .body + \"\n<<END>>\"" 2>/dev/null)
  if [ -n "$comments" ]; then
    # The receipt and the head's short SHA must be in the same comment, not anywhere in the batch.
    clean=$(api --paginate "repos/$repo/issues/$pr/comments" --jq \
      ".[] | select(.user.login==\"$BOT\" and .created_at > \"$since\" and (.body|contains(\"Didn't find any major issues\")) and (.body|ascii_downcase|contains(\"$short\"))) | .id" 2>/dev/null)
    if [ -n "$clean" ]; then
      echo "CLEAN: Codex found no major issues on $head"; exit 0
    fi
    if ! printf '%s' "$comments" | grep -q "Didn't find any major issues"; then
      echo "OTHER: Codex replied without a review:"; printf '%s\n' "$comments" | head -c 3000; exit 3
    fi
    # a clean receipt for a different commit: keep waiting
  fi

  # 3. A +1 reaction by Codex on the request comment = clean.
  plus=$(api "repos/$repo/issues/comments/$req_id/reactions" --jq \
    ".[] | select(.user.login==\"$BOT\" and .content==\"+1\") | .id" 2>/dev/null | head -n 1)
  if [ -n "$plus" ]; then echo "CLEAN: Codex reacted +1 on head $head"; exit 0; fi

  [ "$(date +%s)" -ge "$deadline" ] && { echo "TIMEOUT: no Codex verdict on $head after ${timeout}s"; exit 2; }
  sleep 45
done
