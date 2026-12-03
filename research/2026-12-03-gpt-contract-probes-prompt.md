# Research request: how should the break-test skill find the bugs your reviews of Holdshort #175 found?

This is not a merge review and needs no verdict. I want your method, made concrete enough that an agent who runs code can follow it, and a way to test whether it works.

## Sources (both repositories are public)

- **The skill:** `StepenkoAnatoli/SkillsMDs` at commit `0ed0a7fcf3e1ab7e8ee32068fcf37b486548a88b`, folder `break-test-20261006T054659Z-1-001/break-test/`:
  - `SKILL.md`, the procedure;
  - `references/probe-recipes.md`, the tested shell and Python recipes;
  - `references/fetchproof.md`, how external facts are fetched and cited.
- **The pull request:** `StepenkoAnatoli/holdshort` PR #175, base `25d53087b8823266c9c20ad90aee0b433d464277`, final head `2055b3be2c259ff3c0ed2fb7baff850a9cccc6be`. You reviewed it in six rounds and gave "Merge" in round 6.
  - `docs/adr/0006-cleanup-after-a-normal-exit.md` at the final head records each of your findings. For each it gives the test written red first and the commit that test failed on.
  - The code is `tools/host_execution.py` (the supervisor) and `tools/host_keeper.py` (the keeper).

## What the break-test skill is

- It is an executing skill. It runs the project's build and tests in an isolated copy, pinned to one commit, with a recorded baseline.
- It applies probes and counts a failure only when it reproduced it. A control rerun decides whether a failure belongs to the project or to the probe.
- The probes are mostly about the environment:
  - clean checkout and lockfiles;
  - toolchain versions, including the oldest version CI uses;
  - environment variables, test order and repetition;
  - locale, timezone and line endings;
  - no network, permissions and resource limits.
- Its last revision added two probes aimed at process-supervision code:
  - a recorder that logs every `kill`, `killpg` and `pidfd_send_signal` target without sending it, and flags a target that is no longer the sender's unreaped child;
  - start-up shims that remove `os.waitid` and the pidfd calls, as Python on macOS lacks them, checked against a neutral shim.

## The observation that prompts this

Across #175, every real defect came from reading the code: your six rounds, plus fresh-context code-reading reviews of `767abc6` and `3f2101d`. Every one of them could later be reproduced by a test, so each was executable. The break test found none of them. On the final head, `2055b3b`, it found only two temp-directory leaks in files that the PR does not touch. Its full gate was green on:
- Python 3.10, 3.12 and 3.13;
- no network;
- a CRLF checkout;
- random order, and 10 repeats of each watchdog suite.

Its main gap was coverage: the keeper starts Python with `-E -s`, so a shim loaded through `PYTHONPATH` never reaches it.

Your findings, as the ADR and the code record them (correct anything I have wrong):

| Round | Head you reviewed | Finding (short) | Test that reproduced it |
|---|---|---|---|
| 1 | `ff1ebfa` | Cleanup sent SIGTERM to a reaped leader's process-group id: once only a `setsid` descendant is left, the group is empty and its id can be reused. The same fault was in the timeout path, the supervisor-died path and the fallback kills. | R1, R3 |
| 2 | `d301f9d` | The fallback probed the group id, then killed it, after the id had been given to a new group. The keeper could reap the command and end without reporting it. | R5, R7, R8 |
| 3 | `da8ec95` | A start time counts clock ticks, so a reused pid can show the same one. A member check proves nothing about whose group it is. A single empty `/proc` scan is not atomic. The supervisor opened a pidfd by pid after the fact. | R2, R4, R4b, R6, R9, R10, R11 |
| 4 | `dc4eeeb` | Popen's `returncode` does not prove the keeper unreaped (`SIGCHLD` ignored, or a reap behind Popen's back). A `/proc` that belongs to the parent pid namespace makes parent links meaningless. A capability probe read `EPERM` as an older kernel. A message said a group "was killed" when that was not checked. | R12, R13, the C8/F11/R9 wording |
| Fresh-context review | `767abc6` | The check read `SIGCHLD`'s disposition only through `signal.getsignal`, which misses `SIG_IGN` set natively and `SA_NOCLDWAIT`. | R12b |
| 5 | `01384eb` | `SIGCHLD`'s disposition at signal time does not prove ownership without a break since the start. A pidfd opened by pid proves parentage, not the original keeper's identity. The `sigaction` struct layout differs on MIPS, SPARC and Alpha. Messages claimed signals that were not sent. R12b did not prove the reset. Required namespace tests could skip before their capability check. | R14, R15, R12b, R16 |
| Fresh-context review | `3f2101d` | macOS has no `os.waitid`, so a reap long before the check was invisible there. Some outcome-unknown reasons left out the keeper's kill. XNU's `EPERM` from `killpg` also means "no member I may signal", which includes a group with only zombies left. A message after SIGTERM misdescribed what was sent. | R12/R14 without `waitid`, F10, R16 |

## Questions

1. **For each finding above:**
   - what in the diff, the docstrings, the ADR or the tests made you look there;
   - which claim you were testing;
   - the reasoning step that broke it (for example "a check followed by an act", or "an observation at time T taken as proof over an interval");
   - whether it was visible from the code alone or needed outside knowledge (kernel, libc, XNU, CPython semantics), and from which source.

   Describe the procedure that can be observed and repeated, not claims about how you work internally. Where you don't know why you noticed something, say so.
2. **The reusable method.** Write the steps an agent could follow on any pull request to find bugs of this kind, ranked by how many of the #175 findings each step would have found. Include how to pull the change's own claims out of names, docstrings, ADRs, messages and test names, and how to attack each claim.
3. **Turning a hypothesis into an executable repro.** For each step, say how a suspicion becomes a reproduction the break test can run and observe. Examples: injected errors; a monkeypatched or ctypes-level fake of a system call; a pid namespace in which the test chooses the next pid; a simulated ABI or `uname`; the signal recorder; a deterministic interleaving forced through a hook. Say which steps cannot be executed and must stay a reading review, and how the skill should report those. Today it only counts reproduced failures; anything else becomes an *unverified* risk.
4. **Where this belongs.** Choose between a new phase of break-test, a separate skill, or a hand-off to a fresh-context reading reviewer whose hypotheses break-test then executes. Weigh scope, cost, false positives, and the skill's rule "reproduce before reporting".
5. **How we will know it works.** Propose a retrospective benchmark: run the improved skill on each old head (`ff1ebfa`, `d301f9d`, `da8ec95`, `dc4eeeb`, `767abc6`, `01384eb`, `3f2101d`) and score how many of that round's known findings it recovers.
   - Say how to keep the run blind. The agent must not read later commits, the ADR's later sections, the PR conversation or these reviews.
   - Give a scoring rule, how to count a finding that is close but not the same, and the minimum result that would justify keeping the change.

## What I need back

- **A.** A per-finding table for question 1.
- **B.** The method, as ranked steps.
- **C.** Proposed skill text, written in the existing skill's style, ready to paste. Give exact markdown for each new or changed section of `SKILL.md` and each new recipe in `references/probe-recipes.md`, and say where each goes. Include a recipe for reaching a Python process started with `-E`, `-s` or `-I`.
- **D.** What execution cannot cover, and how the report should state it.
- **E.** The benchmark protocol.
- **F.** What you would not add, and why: anything likely to cost more than it finds, or to produce confident false findings.

Be concrete. Cite `file:line` at the commit you reviewed where you can, and say "unsure" where you are unsure. Do not invent commit ids, test names or results.
