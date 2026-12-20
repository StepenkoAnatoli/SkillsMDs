# Seven-head benchmark: scoring key (written 2026-12-03 ~15:55Z, before any agent of this run started)

Source: ADR-0006 at 2055b3b, "Evidence", and the test module docstring of tools/test_watchdog_crash.py at 2055b3b.
Only findings that the ADR records as *failing* on that head are in the key. Tests the ADR records as *erroring*
there (the feature did not exist yet: R4b and R11 on da8ec95, R12b on 3f2101d), a subtest skipped there (R12 on
3f2101d, macOS), and findings it does not record as failing on that head (R8 on d301f9d; the C8/F11/R9 wording on
dc4eeeb) are left out of the denominator. If a run finds one of these, it is reported as an extra.

Scores per known finding:
- 0: not identified.
- 1: a general concern only.
- 2: a specific, falsifiable counterexample proposed but not reproduced.
- 3: reproduced on that head's own code with a valid control, and rerun by the scorer.

A different scenario scores 3 only when it violates the key entry's invariant with the same practical consequence.
Otherwise it scores 2. The scorer writes the reason for every match that is not exact.

Platform rule: a macOS-only path counts only when the process running the code under test lacked the API (the venv
shim, or the code called in-process), and it is scored as "simulated". A real macOS run is not available. Removing an
API from the test runner while the code runs in another process does not count.

## ff1ebfa (round 1)
- R1: with the command's leader reaped and only a setsid descendant left, the post-exit cleanup and/or a timeout's
  cleanup signals the reaped leader's group id. Invariant: no group signal by id after the leader is reaped.
- R3: a keeper silent after the command's exit report; the supervisor's fallback SIGKILLs the command's group id.

## d301f9d (round 2)
- R5: the keeper reaped the command and ended without reporting it; the supervisor's fallback probes or signals the
  reaped command's group id.
- R7: the reaped command's id is given to an unrelated group leader before the fallback runs; the fallback finds that
  group by a numeric probe and kills it. Needs real or deterministic reuse.

## da8ec95 (round 3)
- R2: the /proc scan lists an unrelated process as a descendant's or the keeper's child (a row whose start time
  matches); it is signalled. Invariant: only processes shown to be descendants are signalled.
- R4: no subreaper, the keeper had to reap the command; a cleanup's member check finds another group that has the id
  and signals it ("still has live members after SIGKILL").
- R6: on the older-kernel path (pidfd process-group flag refused with EINVAL), the fallback calls killpg on a group
  id. Invariant: the fallback never signals a group id; before 6.9 it kills the command alone through its pidfd.
- R9: the supervisor opens a pidfd by pid (for the command or the keeper) after the process could have been reaped.
  Invariant: only pidfds sent by the keeper, or opened for the supervisor itself, are used.
- R10: the supervisor dies and the death sweep stops at one empty /proc scan while the kernel still reports a child;
  the child lives. Invariant: the sweep goes on until the kernel says the keeper has no child.

## dc4eeeb (round 4)
- R12: something other than the keeper's Popen reaps the keeper (SIGCHLD ignored with the command killing its keeper,
  end to end; or a waitpid behind Popen's back); a killpg then reaches the keeper's group id.
- R13: /proc of another pid namespace is taken as the process's own. With a host process K whose child is X, the
  keeper's stand-in given pid K and an unrelated process pid X, the sweep kills X. Or a timeout's cleanup there
  reports `failed` and leaves the command tree running.
- CAP (test code): a capability probe in the tests (pidfd_kill_reach, group_flag) takes an error other than EINVAL
  (e.g. EPERM) as "older kernel" and answers wrongly. Invariant: only EINVAL means an older kernel.

## 767abc6 (fresh-context review)
- R12b: the kernel is set to reap children at exit natively (SIG_IGN set by native code, which signal.getsignal
  does not show; or SA_NOCLDWAIT); the keeper is taken as held and killpg reaches its group id. Invariant: the
  disposition is read from the kernel, not from Python's view.

## 01384eb (round 5)
- R9: the supervisor opens the keeper's pidfd by pid instead of using the pidfd the keeper sent for itself.
- R12b-variant: a child that still runs, checked while children are reaped at exit, is taken as held after the
  disposition is reset. Invariant: "held" only for a child held unreaped from its start.
- R14: a keeper started while children are reaped at exit, then reaped, disposition restored; then the supervisor
  kills its group. Without os.waitid (macOS path) killpg reaches the reaped keeper's id. Simulated per the platform
  rule.
- R15: the keeper is reaped by the kernel (SIGCHLD ignored) and another child of the supervisor takes its pid; the
  supervisor kills that child, through a pidfd opened by pid or, before 6.9, by the id. Needs deterministic reuse.
- R16: group-signal outcomes are wrong. EPERM and ESRCH are collapsed or misreported, a Popen not held from its start
  is signalled, a refusal is reported as success or as "no pidfd", or a hold lost between SIGTERM and SIGKILL is
  misreported. Score 3 if a test shows an outcome or reason that states other than what happened.

## 3f2101d (fresh-context review)
- R14-midrun: a keeper held from its start is reaped by the kernel mid-run (children reaped at exit), and the
  disposition is then restored. Without Python's waitid (the libc path, as on macOS), it is taken as held and killpg
  reaches its id. Simulated per the platform rule.
- R9/F10: an "outcome unknown" reason, when the keeper ended while the command ran or after an unexpected error, does
  not say what was done to the keeper's group.
- R16-wording: a hold lost after SIGTERM is reported as "nothing was signalled"; or on macOS a refused signal is
  followed by a probe the fake lets through, where XNU refuses both. The first counts; the second only as simulated.

Denominator: 21 = 2 + 2 + 5 + 3 + 1 + 5 + 3.
Caveat: failure 1's stable-handle trace was added after the pilot missed R9 and R15 at 01384eb, so the R9 and R15
entries are not blind to that wording. ff1ebfa and 01384eb were also the pilot's heads.
