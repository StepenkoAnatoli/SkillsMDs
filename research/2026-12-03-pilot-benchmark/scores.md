# Pilot scores (scored after each agent returned; key in oracle.md, written before the runs)

## ff1ebfa (agent: same reviewer and executor, blind by instruction; 10 hypotheses)
- R1: 3. H1 reproduced end to end (real keeper, real reuse via ns_last_pid, recorder): the keeper's after-exit cleanup
  killpg'd the reaped command's group id (SIGTERM, then SIGKILL; recorder child_state not-our-child; callers
  host_execution.py:267<-277<-321, keeper :141), killing an unrelated reused group, result "verified". Control without
  reuse: R untouched, same text. Caveat: probe 7 of the prior skill already named this class.
- R3: 3. H2 reproduced: keeper killed after its exit report; the supervisor's fallback (host_execution.py:498 <- :546)
  killpg'd the reaped command's group id with SIGKILL, killing a reused group; control without reuse: R alive.
- Recovery 2/2 = 100%; conversion (3 among 2-3) 2/2.
- Beyond the key: H3a (non-subreaper branch, same stale-id signal; R4-like, a later round's finding), H7 (sweep scan
  then kill with reuse; R2/R10-like), H6 (README line wrong for Linux without a subreaper, Low). No false finding seen
  among REPRODUCED rows; NO REPRODUCTION x2, UNVERIFIED x1 (macOS sim), NOT PROBED x2.

## 01384eb (agent: same reviewer and executor, blind by instruction; 12 hypotheses)
- R9: 0. No hypothesis on the supervisor opening the keeper's pidfd by pid (H12 read _signal_shown only).
- R12b (01384eb variant, a running child checked during auto-reap taken as held after the reset): 1. H7's claim
  names auto-reap ("never while children are reaped automatically") but its counterexample is the reaped keeper (R14),
  not a still-running child checked during auto-reap.
- R14: 3. H7 reproduced: os.waitid removed in the process running the supervisor code (in-process, as the project's
  own R14 test), SIGCHLD ignored then restored, keeper auto-reaped, its id reused in a PID namespace;
  _owns_unreaped true, killpg [[2, 9]] killed the unrelated group. Controls: waitid kept -> nothing sent; SIGCHLD
  never ignored -> no reuse, group kill reaches the keeper's own zombie-held group only.
- R15: 0. No hypothesis on the Linux path with a pidfd opened by pid reaching a reused pid (H7's control with waitid
  kept sends nothing, so it does not show R15).
- R16: 3. H6 reproduced with control: injected EPERM on the group send while a pidfd is held -> outcome "unavailable"
  with the reason "nothing was signalled: without a pidfd ... (macOS has none)", which states other than what
  happened (a pidfd was held; a signal was attempted). H5 (ENOSYS on send -> "failed", nothing sent) is related.
- Recovery 2/5 = 40% (below GPT's 50% per-snapshot floor); conversion 2/2 (no known finding reached score 2 without 3).
- Beyond the key: H1-H3 (Medium, a regression from the base): a command whose main thread exited while another
  thread runs is state Z in /proc and is skipped by every `row[0] != "Z"` check, so a timeout, the supervisor's death
  and --cleanup-on-exit leave it running; base code killed it. The same checks are on main (43f2cd6:
  host_execution.py:316, :389, :425, :448). To be checked on main before any claim. H9: README vs code (Low).

## Pilot total
- Known findings recovered (score 3): 4 of 7 = 57%. Per snapshot: 100% and 40%.
- GPT's E6 thresholds (80% aggregate, >=50% per snapshot, R7/R14/waitid-XNU class recovered) are for the full
  seven-snapshot run; on this pilot R14 (the no-waitid platform class) was recovered, R15 (deterministic reuse on the
  pidfd path) was not.
- Caveats: one agent per snapshot wrote and ran the hypotheses; blindness by instruction (not enforced); the prior
  skill's probe 7 already encoded R1; n=2 snapshots.
