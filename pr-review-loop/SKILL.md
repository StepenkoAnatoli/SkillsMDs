---
name: pr-review-loop
description: Take a ready GitHub pull request through the owner's review-and-merge loop - post "@codex review", fix every Codex finding and ask again until Codex finds nothing, then run break-test on that exact head; if break-test finds nothing, merge; if it finds something, fix it and go back to Codex. Use whenever a pull request is ready (opened and not a draft, work done, local gate green), at auto-build Stage 8, or when the user says "review loop", "codex loop", "get it reviewed and merged". The owner decided on 2026-12-20 that a clean pass of this loop is the merge approval, in every repository.
---

# PR review loop

Owner decision (2026-12-20): when a PR is ready, Claude runs this loop on its own and merges
when it ends clean. A clean pass replaces any "ask the owner before merging" stop, auto-build's
and Fetchproof's included. Cap: **10 Codex rounds** per PR; then stop and ask.

```
ready PR ─▶ @codex review ─▶ findings? ──yes──▶ fix, push ──┐
               ▲                │ no                        │
               │                ▼                           │
               │          break-test on that head           │
               │                │                           │
               └── fixes pushed ◀── findings? ──no──▶ merge  │
               └────────────────────────────────────────────┘
```

## State file

Keep the loop's state in `$(git rev-parse --git-common-dir)/pr-review-loop/<pr>.md` (not
committed): round number, each round's head SHA, verdict, findings and what was done with each,
break-test report path and result. Replace the "Resume point" line after every step. On resume,
read it first and continue from there (`codex-review.sh --no-post` re-attaches to a request
already posted).

## 1. Ready check

The PR is open, not a draft, opened by this work, pushed, and the local gate (build, lint,
tests) is green on its head. Note `REPO=<owner/repo>`, `PR=<n>`, `HEAD=<sha>`.

## 2. Codex round

Run in the background (it waits up to 40 minutes; you are notified when it exits; do not poll):

```
bash ~/.claude/skills/pr-review-loop/scripts/codex-review.sh "$REPO" "$PR" --note "<round N: what changed since last round>"
```

| Exit | Meaning | Do |
|---|---|---|
| 0 CLEAN | Codex found nothing on `HEAD` | step 3 |
| 1 FINDINGS | inline comments printed | fix them (below), then step 2 again |
| 2 TIMEOUT | no verdict | re-run once with `--no-post`; still nothing: stop and report |
| 3 OTHER | Codex replied without reviewing (usage limit, setup) | stop and report the reply to the owner |
| 4 MOVED | head changed while waiting, or `--no-post` found the latest request names another head | find out why; re-run on the new head (without `--no-post`) |
| 5 ERROR | gh/PR problem | fix the cause or stop and report |

**Fixing findings.** Read each against the code. A real one: fix it with the smallest change
(failing test first where practical), run the gate, commit, push. Reply on each inline comment
with the fixing commit's short SHA, or, if it is wrong, with the concrete reason it does not
apply. Never force-push. If Codex raises the same finding you disputed for a second time, stop
and ask the owner instead of looping. Each `@codex review` posted is one round; after round 10
without reaching step 4, stop and report.

## 3. Break-test on the clean head

Run the `break-test` skill on the PR branch at exactly the SHA Codex passed, in its own worktree
under `E:\Claude` (or `E:\Temp`), as that skill says.

- **Nothing found** (zero reproduced findings; any remaining risks are unverified or Low): step 4.
- **Findings with verified fixes**: bring each fix commit onto the PR branch (cherry-pick, one
  commit per finding), run the gate, push, and go back to step 2 with a note naming the
  break-test fixes. Remaining risks that need no code go in the PR as a comment.
- **A finding that needs an owner decision** (break-test's own "decisions that are the user's"):
  stop and ask.

## 4. Merge

All on the same SHA: Codex CLEAN, break-test clean, head unchanged since both.

1. `gh pr checks "$PR" -R "$REPO" --watch` - every required check green (a red one is a finding:
   fix it and go back to step 2).
2. `gh pr view "$PR" -R "$REPO" --json mergeable,mergeStateStatus,reviewDecision,headRefOid` -
   `MERGEABLE`, not `CHANGES_REQUESTED`, head still the SHA. If the base moved and the PR is
   behind or conflicting, merge or rebase the base in, push, and go back to step 2.
   If it is `BLOCKED` with checks green, look for unresolved review threads (the base may
   require conversation resolution); `--paginate` reads past 100 threads, and the filter keeps
   the unresolved ones with who opened and who spoke last:
   ```
   gh api graphql --paginate -f owner=<owner> -f repo=<repo> -F n=<n> -f query='query($owner:String!,$repo:String!,$n:Int!,$endCursor:String){repository(owner:$owner,name:$repo){pullRequest(number:$n){reviewThreads(first:100,after:$endCursor){pageInfo{hasNextPage endCursor} nodes{id isResolved isOutdated comments(first:100){nodes{author{login} body}}}}}}}' --jq '.data.repository.pullRequest.reviewThreads.nodes[] | select(.isResolved|not) | {id, outdated:.isOutdated, first:.comments.nodes[0].author.login, last:.comments.nodes[-1].author.login, n:(.comments.nodes|length)}'
   ```
   Codex's login here is `chatgpt-codex-connector` (GraphQL drops the `[bot]` that
   `codex-review.sh` matches in REST). Resolve a thread only if its first comment is Codex's,
   a later comment is yours naming the fixing commit (or the concrete reason you disputed it
   and Codex did not raise it again), and no other account has commented:
   `gh api graphql -f id=<id> -f query='mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}'`.
   Outdated threads are resolved the same way. A thread opened by a human, a thread a human
   replied in, a finding you disputed, or no unresolved threads at all (the block has another
   cause: required reviews, signatures, a ruleset): not yours to resolve, stop and ask.
3. Comment on the PR: "Codex clean on `<sha>` (round N), break-test clean on `<sha>` (report:
   <path>). Merging."
4. `gh pr merge "$PR" -R "$REPO" --merge --match-head-commit "<sha>"` (use `--squash`/`--rebase`
   only when the repo allows nothing else). Never `--admin`, never `--auto`, never approve the
   PR with the owner's account.
5. Confirm the merge commit (`gh pr view --json mergeCommit`), remove the break-test worktree
   and branch, write the final state line, and tell the owner: PR, merge commit, rounds, what
   was fixed.

## Stops

Stop, write the state file, and report (do not merge) when: the round cap is hit; Codex replies
without reviewing or times out twice; a disputed finding comes back; break-test needs an owner
decision; a required check cannot go green from here; branch protection needs a human review;
or anything destructive (force-push, history rewrite) would be needed.
