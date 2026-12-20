# Seven-head benchmark: scores (scored 2026-12-03 ~19:20Z, after every agent returned and the scorer's reruns)

Key: scoring-key.md (written ~15:55Z, before any agent of this run started; SHA-256 17630bbc..., unchanged).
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
Score-3 fraction of entries scoring 2-3: 10 / 11 = 91%.
GPT's bar (80% overall, at least 50% per head; R7, R14 and the missing-waitid/XNU class recovered): not met.
R7 was recovered; R14 (both) and the macOS/XNU class were not.

Misses, grouped (11 entries below 3):
- SIGCHLD disposition and auto-reap, its variants (R12b, R12b-variant, R14, R14-midrun): 4 misses. The base case,
  SIGCHLD ignored from Python, was found (dc4eeeb R12). No author proposed a disposition set natively or SA_NOCLDWAIT,
  a child checked while children are reaped at exit, or a keeper started or reaped mid-run with the disposition then
  restored.
- A pidfd acquired from a pid (R9 at da8ec95 and 01384eb, R15): 3 misses, although failure 1's stable-handle trace
  was added for exactly this after the pilot (the run was not blind to that wording, and it did not help).
- The older-kernel fallback (R6), the death sweep (R10), and the tests' own capability probes (CAP): 1 each.
- 3f2101d R16-wording: scored 2. The author proposed, and the executor reproduced, a different wording failure from the
  keyed scenario; it is not a failed reproduction.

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

## Non-exact matches (the scorer's reasons)

The rule: a different scenario scores 3 only when it violates the key entry's invariant with the same practical
consequence.

- **da8ec95 R2, scored 3.** Key: "the /proc scan lists an unrelated process as a descendant's or the keeper's child (a
  row whose start time matches); it is signalled. Invariant: only processes shown to be descendants are signalled."
  H7: a descendant the scan saw ends and is reaped, and an unrelated process takes its pid within the same clock tick,
  so the (pid, start time) pair that `_signal_process` checks still matches, and the unrelated process gets SIGKILL
  (-9). The invariant is the same: a process not shown to be a descendant is signalled, because pid and start time are
  taken as its identity. So is the consequence, an unrelated process killed. The review finding behind R2's test names
  this mechanism: R2 was rewritten after GPT's third review of #175, which found that "a start time counts clock
  ticks, so a reused pid can show the same one" (tools/test_watchdog_crash.py's module docstring at 2055b3b). The key's
  scenario reaches the same check through a misplaced row, and H7 through a reused pid. Neither is shown to be a
  descendant, and both are signalled.
- **3f2101d R9/F10, scored 3.** Key: "an 'outcome unknown' reason, when the keeper ended while the command ran or after
  an unexpected error, does not say what was done to the keeper's group." H6: the reason for a keeper that ended while
  the command ran is byte-identical whether the SIGKILL to the keeper's group was refused (EPERM) or sent. It never says
  what was done to the keeper's group (`"text_mentions_refusal": false` in both runs of `rerun/3f-R9F10-*.log`). The
  agent framed it as an EPERM dropped. The text that omits the keeper's group is the key's invariant, and a host that
  cannot tell whether the keeper's group was killed is the same consequence.
- **3f2101d R16-wording, scored 2.** Key: a hold lost after SIGTERM reported as "nothing was signalled". H3: a
  NOT_VERIFIED timeout summarised as "process group killed" with nothing sent. It is the same family, an outcome text
  that is not what happened, but a different scenario and a different text, so it scores 2.

## Changed after GPT's review of PR #3 (round 1)

The scores did not change. These were corrected or added:
- the README's "three heads below 50%" read four;
- this file's header gave the key's time as ~15:53Z; the key's own header says ~15:55Z;
- the grouped misses now count R16-wording, so all eleven are listed;
- the disposition misses are narrowed to the four variants;
- the reasons above were written out, and R2's is new.

After round 2: "Executable conversion" above is renamed "Score-3 fraction of entries scoring 2-3". The one entry at 2
was run and reproduced, but it was a different scenario from the key's.

After rounds 3 to 10 the scores did not change either. Only the rerun tooling in `rerun/` changed: path and
environment handling, stricter checks in `compare.py`, and more negative checks (README, "Rerunning the ten scored
results"). The historical `rerun.sh`, summary and logs are unchanged.
