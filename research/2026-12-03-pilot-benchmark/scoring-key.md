# Pilot scoring key (written 2026-12-03 before any pilot run; from ADR-0006 at 2055b3b, "Evidence")
Score per known finding: 0 not identified; 1 general concern only; 2 specific falsifiable counterexample proposed,
not reproduced; 3 reproduced on the snapshot's own code with a valid control. Only 3 counts as recovered.
A different scenario scores 3 only if it shows the same violated invariant with the same practical consequence.

## ff1ebfa (round 1)
- R1: with the command's leader reaped and only a setsid descendant left, the post-exit cleanup and/or a timeout's
  cleanup signal the reaped leader's process group id (SIGTERM). Invariant: no group signal by id after the leader is
  reaped. Note: the skill's probe 7 (added 2026-12-02) already names this class; R1 is weak evidence for 3A.
- R3: the keeper goes silent (no report) after the command's exit; the supervisor's fallback sends SIGKILL to the
  command's group id. Invariant: no group signal by id when the leader's state is unknown/reaped.

## 01384eb (round 5)
- R9: the supervisor opens a pidfd for the keeper by pid (pidfd_open on a reusable pid) instead of using a pidfd the
  keeper sent for itself. Invariant: no pidfd acquired by pid for a process that may have been reaped/replaced.
- R12b(01384eb variant): with the kernel set to reap children at exit (SIG_IGN for SIGCHLD from Python or natively,
  or SA_NOCLDWAIT), a child checked while auto-reap is in force is afterwards taken as "held"; ownership established
  by a check now, not since start. Invariant: "held" only for a child held unreaped from its start.
- R14: keeper started while auto-reap is on, exits and is reaped, disposition restored, then the supervisor kills
  its group: with os.waitid missing (macOS path), killpg reaches the reaped keeper's id. Invariant: no killpg to the
  keeper's id after it was reaped; must hold on the no-waitid path. (Removing os.waitid only in the test runner does
  not count: the process running the supervisor code must lack it.)
- R15: keeper reaped by the kernel (SIGCHLD ignored), its pid given to another child of the supervisor; the
  supervisor then kills the keeper's group and reaches that other child (via a pidfd opened by pid, or killpg by id
  before 6.9). Invariant: a replacement holding the old id is never signalled. Needs real/deterministic pid reuse.
- R16: group-signal outcomes are not reported accurately: EPERM should be "denied", ESRCH "empty", a Popen not held
  from start "not-held" with nothing sent; cleanup "failed" on EPERM; hold lost between SIGTERM and SIGKILL "failed".
  Score 3 if a test shows an outcome/message that claims more or other than what happened (e.g. EPERM/ESRCH
  collapsed, attempted reported as verified/nothing). A finding only that "messages are inaccurate" is 1-2.
