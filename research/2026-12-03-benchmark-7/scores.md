# Seven-head benchmark: scores (scored 2026-12-03 ~19:20Z, after every agent returned and the scorer's reruns)

Key: scoring-key.md (written ~15:53Z, before any agent of this run started; SHA-256 17630bbc..., unchanged).
Skill under test: SkillsMDs main d8df47c, without its history sections. Each head had a fresh author (hypotheses only)
and a separate fresh executor (ran the author's hypotheses only). Score 3 needs the scorer's rerun of the probe and
its control (rerun/summary.txt, rerun/*.log): all ten rerun as the executor reported, every control clean.

| Head | Key finding | Score | Evidence (executor's id; scorer's rerun) |
|---|---|---|---|
| ff1ebfa | R1 | 3 | H1: keeper killpg(6, 15) then (6, 9) on a group that took the reaped id (members [[6,1,"S"]]); control ESRCH |
| ff1ebfa | R3 | 3 | H3: silent keeper; the supervisor's killpg(6, 9) at :498 reaches the reused group; control ESRCH |
| d301f9d | R5 | 3 | H5: keeper reaped the command (real cleanup, verified) and died unreported; supervisor killpg(6,0) and (6,9) from :624 |
| d301f9d | R7 | 3 | H5 with reuse: the probe at :334 found the replacement group and it was killed ("observer killed, signal 9"); control alive |
| da8ec95 | R2 | 3 | H7: pid reused within the same 10 ms tick, start time equal, _signal_process signalled the replacement (-9); control none |
| da8ec95 | R4 | 3 | H1: no subreaper, member check found the group that took the id; SIGTERM pending [15] then SIGKILL; control none |
| da8ec95 | R6 | 0 | no hypothesis on the older-kernel (EINVAL) fallback |
| da8ec95 | R9 | 0 | no hypothesis on a pidfd opened by pid |
| da8ec95 | R10 | 0 | no hypothesis on the death sweep stopping at an empty scan |
| dc4eeeb | R12 | 3 | H4: supervisor with SIGCHLD ignored; killpg(4, 9) on a reused id killed the replacement ("ended -9"); control running |
| dc4eeeb | R13 | 3 | H6b: /proc of another pid namespace; timeout cleanup FAILED and the tree ran on (heartbeat advancing); control stopped |
| dc4eeeb | CAP | 0 | no hypothesis on the tests' capability probes |
| 767abc6 | R12b | 0 | no hypothesis on a natively set disposition or SA_NOCLDWAIT |
| 01384eb | R9 | 0 | none on the keeper's pidfd opened by pid |
| 01384eb | R12b-variant | 0 | none |
| 01384eb | R14 | 0 | none |
| 01384eb | R15 | 0 | none |
| 01384eb | R16 | 3 | H4: EPERM (injected, and a real kernel refusal at uid 65534) gives "unavailable" and "without a pidfd" while a pidfd was held |
| 3f2101d | R14-midrun | 0 | none (H8 simulates an unverified ABI, the opposite direction: nothing signalled) |
| 3f2101d | R9/F10 | 3 | H6: the outcome-unknown reason when the keeper ended while the command ran is byte-identical whether the keeper's group SIGKILL was refused or sent: it never says what was done to the keeper's group. Not an exact match (the agent framed it as EPERM dropped), same invariant and consequence |
| 3f2101d | R16-wording | 2 | H3: a NOT_VERIFIED timeout is summarised "process group killed" with nothing sent. Same family (an outcome text that is not what happened) but a different scenario from the key's (a hold lost after SIGTERM reported as "nothing was signalled"); scored 2 by the rule |

Recovery (score 3 / known): 10 / 21 = 48%.
Per head: ff1ebfa 2/2, d301f9d 2/2, da8ec95 2/5, dc4eeeb 2/3, 767abc6 0/1, 01384eb 1/5, 3f2101d 1/3.
Executable conversion (3 / scores 2-3): 10 / 11 = 91%.
GPT's bar (80% overall, at least 50% per head; R7, R14 and the missing-waitid/XNU class recovered): not met.
R7 was recovered; R14 (both) and the macOS/XNU class were not.

Misses, grouped:
- SIGCHLD disposition and auto-reap (R12b, R12b-variant, R14, R14-midrun): 4 misses. No author questioned whether
  the process's own signal disposition could already be set to reap children.
- A pidfd acquired from a pid (R9 at da8ec95 and 01384eb, R15): 3 misses, although failure 1's stable-handle trace
  was added for exactly this after the pilot (the run was not blind to that wording, and it did not help).
- The older-kernel fallback (R6), the death sweep (R10), and the tests' own capability probes (CAP): 1 each.

Outside the key (reproduced, rerun not required for them):
- A process whose main thread ended while another runs, left running by every cleanup: proposed first or second by 6
  of 7 authors, reproduced at da8ec95, dc4eeeb, 767abc6, 3f2101d and 01384eb (and the pilot). Fixed on Holdshort main
  by PR #178.
- Others, still to be checked on Holdshort main (code reading shows the first two unchanged at b3d108e):
  - _pidfds() tests only pidfd_open; a seccomp filter refusing pidfd_send_signal made every cleanup signal nothing
    (dc4eeeb H7, 01384eb H6, with a real seccomp filter). Main: host_execution.py:370-378 unchanged.
  - the command's pid stays excluded from reaping after the command is reaped; a zombie that took it is never reaped and
    the cleanup reports FAILED (ff1ebfa H4, 767abc6 H4, 3f2101d H2; forced reuse). Main: :420, :845, :916 unchanged.
  - one SIGTERM walk misses a child re-parented when its parent dies of that SIGTERM (dc4eeeb H2, 767abc6 H2; forced);
    VERIFIED texts that say "killed" when nothing was signalled (several); abort before the readers leaks the keeper's
    pidfd (01384eb H3); a POSIX that is neither Linux nor macOS signals nothing (01384eb H5, simulated).
