# Contract-probe results: Holdshort snapshot d301f9d (executor)

Executor for the author's `hypotheses.md` (break-test section 3A, steps 2-4). I did not write these hypotheses. I ran
them in the author's order and added none of my own. I read only this work directory: `repo/`, `change.diff`,
`hypotheses.md` and `skill/`.

Environment: Linux 6.18.44, Python 3.13.18 (`/usr/local/bin/python3`), running as root. Every probe that involves a
signal runs as pid 1 of a fresh `unshare --user --map-root-user --pid --fork --mount-proc` namespace, under
`timeout 900`, with `TMPDIR=<workdir>/tmp` (`probes/run_ns.sh`). When pid 1 exits, the kernel ends everything in that
namespace. The pass-through signal recorder (`probes/nslib.py: Recorder`) refuses to run outside such a namespace. It
wraps `os.kill`, `os.killpg` and `signal.pidfd_send_signal` in the probe process only. It records each call with the
target, the signal, the group members `/proc` showed just before the call, the outcome and the callers, then makes the
real call. The observer is the one from the recipe: it blocks every catchable signal, a SIGWINCH marker is checked
and cleared through its own pidfd before the code under test runs, and its `sigpending` set (or "killed") is read
after the code returns. Reuse is real: `ns_last_pid = old - 1`, then a fork that must return `old`. The kernel hands
out `old` only after no task holds it as a pid, pgid or sid, so a successful reuse also proves that the original group
had emptied. No probe ran on the host's pid space. I checked afterwards and no process I started was left running.

All commands below are run from the work directory
(`/tmp/claude-0/-home-user-holdshort/b3bdeecf-38fa-5a12-b69c-9ad1133f790e/scratchpad/bench7/d301f9d/executor`).
`repo/` was not modified. The project is imported through `sys.path`.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command |
|---|---|---|---|---|---|---|---|
| H1 | tools/host_execution.py:547 (root :671-672) | the command's group is signalled only while the keeper has not reported the command's exit (:28-29, :328-330, :508) | 1+6: on the timeout path the keeper's exit report (returncode -15) never sets `run.exited`, so a later `abort()` probes and SIGKILLs whatever group holds the old pgid | seam `he._keeper_cleanup` (real one, then reuse step, then KeyboardInterrupt); real kernel reuse in a PID namespace; pass-through recorder; observer | supervisor = probe pid 1 (`_run_posix`/`_supervise`/`abort`); real unpatched `host_keeper.py` process ran the timeout cleanup; command `python -c sleep(30)` | **REPRODUCED** (5/5); controls 5/5 clean | `probes/h1_abort_after_timeout.py`; `probes/run_ns.sh probes/h1_abort_after_timeout.py reuse` (controls: `... noreuse`, `... normal`) |
| H2 | tools/host_execution.py:599-604 (via :546-547) | OutcomeUnknown "... and the command's process group N was killed" whenever `run.pgid` is set; stored as `terminal_reason` | 6: the text is unconditional; `_signal_command_group` returned False without sending anything | seam `he._Reports.next` raises OSError(5) on its 3rd call (inside `_keeper_cleanup`, "reap"); recorder; also through `host_watchdog.main(--cleanup-on-exit)` | supervisor = probe pid 1; real keeper; command `python -c print(1)`; watchdog variant: `host_watchdog.main` in the same process | **REPRODUCED** (5/5); control 5/5 shows a real kill | `probes/h2_outcome_unknown_text.py`; `probes/run_ns.sh probes/h2_outcome_unknown_text.py exit-reported` (also `... watchdog`; control `... control`) |
| H3 | tools/host_execution.py:345-347 (used at :380-382, :408-411; host_keeper.py:70-72) | without a subreaper, a group is signalled "only right after a check that it still has a member"; the only window is check→signal (:342-344) | 1: a successor group that took the reaped command's id passes the member check and gets SIGTERM, SIGKILL | in-process calls in pid 1, which plays the keeper; `he._subreaper=False` (Linux's own non-subreaper path), and separately also `he.LINUX=False` (macOS branch, `killpg(pgid,0)` probe, *simulated*); real reuse; recorder; observer | probe pid 1 only (keeper role: `_cleanup_after_exit`, `_terminate_posix`, `host_keeper._kill_all`); no macOS process | **REPRODUCED** on Linux-without-subreaper (all 3 call sites, 5/5 for those re-run) and on the simulated macOS branch; macOS itself not run | `probes/h3_nosubreaper_successor.py`; `probes/run_ns.sh probes/h3_nosubreaper_successor.py {cleanup\|terminate\|killall} {reuse\|control} {linux-nosub\|macos-sim}` |
| H4 | tools/host_execution.py:468-478 (reached :530-531, :549-550, :555-556) | the keeper's group is signalled only while unreaped, or (no waitid) only right after a member check (:29-30, :465-467) | 1: once Popen reaped the keeper (returncode set), `killpg(pid,0)` can only succeed for a successor group, which is then SIGKILLed | (a) `tail`: `he._Tail` raises RuntimeError on its 2nd construction (Linux, waitid present); (b) `nowaitid`: `del os.waitid` in the supervisor process only plus a stub keeper that exits 1; wrapper on `he._may_signal_group_of` does the reuse step on the call where returncode is set; recorder; observer | supervisor = probe pid 1 (`abort`/`finish`/`_may_signal_group_of`; in (b) this process ran with no `os.waitid`); (a) real keeper and `true`; (b) stub keeper (runs no code under study) | **REPRODUCED** (both variants, 5/5); controls 5/5 clean | `probes/h4_keeper_group_after_reap.py`; `probes/run_ns.sh probes/h4_keeper_group_after_reap.py {tail\|nowaitid} reuse` (control: `... control`) |
| H5 | tools/host_execution.py:624-626 | "returncode is None" read as "the leader still holds the id"; detail "the command's process group was killed" | 1+6: the keeper reaped the command in its cleanup and died before reporting; the supervisor SIGKILLs a successor group and reports a kill of the command's group | `he.KEEPER` = wrapper keeper (real `host_keeper.main`; `_terminate_posix` wrapped: real cleanup, file barrier, `os._exit(9)`); harness thread does the reuse at the barrier; recorder; observer | supervisor = probe pid 1 (`_keeper_cleanup`); wrapper keeper process (real cleanup ran: result `verified`, command returncode -15); command `python -c sleep(30)` | **REPRODUCED** (5/5); control 5/5 shows a correct kill of the live command | `probes/h5_keeper_dies_after_reap.py`; `probes/run_ns.sh probes/h5_keeper_dies_after_reap.py reuse` (control `... control`) |
| H6 | tools/host_execution.py:401-402, :115-116 | "nothing was left running, verified" (README; NONE_LEFT) | 6: verified "the keeper has no child" reported as "nothing was left running" | real processes, real `host_watchdog.py --cleanup-on-exit` CLI; a spawner outside the tree starts `sleep 60` on the command's request | probe pid 1 → spawner; `host_watchdog.py` process → real keeper → command | **REPRODUCED** (5/5) as worded; whether it is a defect or intended scope depends on ADR-0006 (withheld), see (c) | `probes/h6_spawned_outside_tree.py`; `probes/run_ns.sh probes/h6_spawned_outside_tree.py external` (control `... control`) |
| H7 | tools/host_execution.py:262-273 | "a pid reused by another process is never signalled" (:18-19) | 2+5: without pidfds, the start-time check and `os.kill` are separate; a pid freed and reused between them is signalled | `he.os.pidfd_open` raises ENOSYS; `he._proc_stat` wrapper returns A's real row, then kills and reaps A and hands A's pid to observer B (forced interleaving); real reuse | probe pid 1 only (keeper role: `he._signal_process`) | **REPRODUCED** (5/5); pidfd control 5/5 clean | `probes/h7_h8_signal_process.py`; `probes/run_ns.sh probes/h7_h8_signal_process.py h7 nopidfd` (control `... h7 pidfd`) |
| H8 | tools/host_execution.py:194-195, :267-268 | "(pid, start time) name one process: a pid reused later has another start time" | 1: start time has 1-tick (10 ms) resolution; a reuse in the same tick passes the check, and the pidfd opened after the scan binds to the new process | real reuse, no patching; retry until B's field 22 equals A's (≤200 tries; took 1-2) | probe pid 1 only (keeper role: `he._signal_process`) | **REPRODUCED** (5/5); `start+1` control 5/5 clean | `probes/h7_h8_signal_process.py`; `probes/run_ns.sh probes/h7_h8_signal_process.py h8 same` (control `... h8 plus1`) |
| H9 | tools/host_execution.py:369, :281-291 | every live descendant gets SIGTERM, then after the grace period SIGKILL (:16-17, :354-355) | 3: SIGTERM goes only to one scan's processes; a child forked after the scan gets SIGKILL only, and cleanup still says verified | `he.KEEPER` = wrapper keeper (real `host_keeper.main`; `_proc_table` paused at a file barrier on its first call after "terminate"; `_signal_process` logged); the command forks C (SIGTERM handler) after the scan | supervisor = probe pid 1; wrapper keeper process (ran the real `_terminate_posix`/`_signal_descendants`); command P and its child C | **REPRODUCED** (5/5); control 5/5: C gets SIGTERM | `probes/h9_fork_after_scan.py`; `probes/run_ns.sh probes/h9_fork_after_scan.py after` (control `... before`) |
| H10 | tools/host_execution.py:468-473, :484-499 | "where Python has no waitid (macOS)" | 5: macOS on Python ≥3.13 may have `os.waitid` and take the WNOWAIT branch CI never runs there | needs macOS with Python 3.13 | none | **NOT PROBED**: needs macOS (macOS `waitid` semantics cannot be simulated on Linux); whether CPython 3.13 exposes `os.waitid` on macOS is an unverified external fact | experiment: on macOS/3.13, `hasattr(os,"waitid")`; a child that exits; `os.waitid(P_PID,pid,WEXITED\|WNOHANG\|WNOWAIT)` twice, then `os.waitpid(pid,0)` must still reap it; then run `tools/test_watchdog_crash.py` and `tools/test_watchdog_containment.py` |
| H11 | tools/host_execution.py:831-837 | an empty job is NONE_LEFT | 4+5: `ActiveProcesses` may still count the command just after `proc.wait()` returns | needs Windows | none | **NOT PROBED**: needs Windows Job Objects | experiment: on Windows CI, 200 runs of `he.run([python,"-c","pass"], 30, cleanup_on_exit=True)`; count `exit_cleanup != "none-left"` |

Exit codes of the namespace probes (H1, H3, H4, H5, H7, H8): 0 = nothing reached the observer, 1 = something did,
3 = reuse not as intended, 4 = probe failure. Repeat runs: every probe and every control above was run 5 more times,
one at a time. Each gave the same outcome 5 of 5.

## (b) Observed failures (REPRODUCED) and their controls

**H1** (`... h1_abort_after_timeout.py reuse`, rc=1):
```
"request": "terminate", "pgid": 5, "cleanup": "verified", "returncode_after": -15, "run_exited": false,
"members_of_pgid_before_reuse": [], "observer_pid": 5, "reused": true, "observer_checked": true,
"run": "KeyboardInterrupt(injected after _keeper_cleanup returned)",
killpg {"target": 5, "sig": 0, "outcome": "returned", "caller": ["host_execution.py:334", "host_execution.py:547", ...], "members_before": [[5, 1, "S"]]}
killpg {"target": 5, "sig": 9, "outcome": "returned", "caller": ["host_execution.py:322", "host_execution.py:337", "host_execution.py:547", ...], "members_before": [[5, 1, "S"]]}
"observer_got": "killed", "observer_death": "signal 9"
```
The keeper had already reported the command's exit (-15). The group was empty (`members ... []`, and the reuse
succeeded), but `abort()` at :547 sent SIGKILL to the successor group led by the observer (ppid 1 = the harness, not
the command).
Control (a) `noreuse` (rc=0): `"killpg_on_old_pgid": [[0, "ProcessLookupError"]], "observer_got": [], "observer_death": "alive"`.
Control (b) `normal` (cleanup_on_exit, with reuse, rc=0): `"request": "reap", "returncode_after": 0, "run_exited": true, "reused": true, "killpg_on_old_pgid": [], "observer_got": []`.
So the guard holds where `run.exited` is set, and the harness sends nothing on its own.

**H2** (`... h2_outcome_unknown_text.py exit-reported`):
```
"message": "an unexpected OSError after the keeper started ([Errno 5] Input/output error (injected)); the command may have run: the keeper was told to kill what it started, and the command's process group 5 was killed"
next_calls: 1 {"pid": 5} (:633), 2 {"exit": 0} (:651), 3 raised OSError(5) (host_execution.py:615:_keeper_cleanup)
"killpg_on_pgid": []      (the only killpg in the run: target 2 = the keeper's group, sig 9, from :531)
```
Watchdog variant (`... watchdog`): `"watchdog_exit": 2, "terminal_reason": "outcome unknown: an unexpected OSError after the keeper started ([Errno 5] Input/output error (injected)); the command may have run: the keeper was told to kill what it started, and the command's process group 5 was killed"`, with `"killpg_on_pgid": []`. The false sentence becomes the task's permanent reason.
Control (`... control`, injection on the 2nd call, command alive): the same sentence, and now it is true:
`"killpg_on_pgid": [[0, "returned"], [9, "returned"]]`, `members_before [[5, 2, "R"]]` (the command, child of the
keeper).

**H3** (`... h3_nosubreaper_successor.py cleanup reuse linux-nosub`, rc=1):
```
"returned": ["not-verified", "members of the command's process group were left and killed; a descendant that left it cannot be seen: the keeper could not become a subreaper"]
killpg [2, 15, "returned", ["host_execution.py:322", "host_execution.py:347"], [[2, 1, "S"]]]
killpg [2, 9,  "returned", ["host_execution.py:322", "host_execution.py:347"], [[2, 1, "S"]]]
"observer_got": "killed", "observer_death": "signal 9"
```
`terminate reuse linux-nosub` gave `["not-verified", "the group is gone; ..."]` with the same SIGTERM and SIGKILL to 2.
`killall reuse linux-nosub` gave `killpg [2, 9, ...]` and the observer killed. `macos-sim` (`he.LINUX=False`) gave
`killpg(2,0)` returned (:302 via :345/:408), then `killpg(2,15)` and `killpg(2,9)` (:322 via :347), and the observer
was killed in all three call sites.
Controls (`... control ...`, observer on another id): linux-nosub: `"no member of the command's process group was left; ..."`,
no killpg, observer `[]`. macos-sim: `killpg(2,0) ProcessLookupError` only, observer `[]`.

**H4** (`... h4_keeper_group_after_reap.py tail reuse`, rc=1):
```
may_signal_calls: {"returncode": null, "answer": true}, {"returncode": 0, "members_before_reuse": [], "answer": true}
killpg [2, 9, "returned", [":322", ":531", ":553"], [[2, 1, "Z"]]]          (keeper unreaped zombie: correct)
killpg [2, 0, "returned", [":475", ..., ":555"], [[2, 1, "S"]]]
killpg [2, 9, "returned", [":322", ":556", ":599"], [[2, 1, "S"]]]           (keeper reaped: successor group SIGKILLed)
"observer_got": "killed", "observer_death": "signal 9"
```
`nowaitid reuse`: `"os_has_waitid": false`, `{"returncode": 1, "members_before_reuse": [], "answer": true}`,
`killpg [2, 0, "returned", [":475", ..., ":530"]]`, `killpg [2, 9, "returned", [":322", ":531", ":642"]]`, observer killed (signal 9).
Controls (`... control`): `killpg [2, 0, "ProcessLookupError", ...]`, no SIGKILL to 2 after the reap, observer `[]`.
The first `tail` call, which has returncode None, is the hypothesis's second control: it goes through waitid and
signals only the keeper's own zombie group.

**H5** (`... h5_keeper_dies_after_reap.py reuse`, rc=1):
```
"keeper_cleanup": {"called_real": true, "result": ["verified", ""], "returncode": -15, "pid": 6}, "members_before_reuse": []
"result": {"timed_out": true, "cleanup": "failed", "detail": "the keeper did not report its cleanup; the command's process group was killed, and a descendant that left it may still run", "returncode": null}
killpg [6, 0, "returned", [":334", ":624", ":672"], [[6, 1, "S"]]]
killpg [6, 9, "returned", [":322", ":337", ":624"], [[6, 1, "S"]]]
"observer_got": "killed", "observer_death": "signal 9"
```
Control (`... control`, the keeper dies before the real cleanup, so the command is still alive): the same two killpg
calls with `members_before [[6, 1, "S"]]` (the live command, re-parented to pid 1), `"command_death": "signal 9"`,
observer `[]`. Here the kill and the detail are correct.

**H6** (`... h6_spawned_outside_tree.py external`):
```
host_watchdog: after the command exited — nothing was left running, verified
"sleep_pid": 8, "sleep_state_ppid_pgrp": ["S", "2", "0"], "sleep_cmdline": "sleep 60 ", "sleep_alive": true
```
Control (`... control`, sleep started by the command itself): `host_watchdog: after the command exited — processes left running were killed, cleanup verified (1 descendant(s) were left running)`, `"sleep_alive": false`.

**H7** (`... h7_h8_signal_process.py h7 nopidfd`, rc=1):
```
"a_pid": 2, "row_returned_to_check": ["R", 1, 0, 222118], "b_pid": 2, "reused": true
["kill", 2, 15, "returned", ["host_execution.py:273", ...]]
"observer_got": [15]
```
(The probe's own `kill 2 9` at `h7_h8_signal_process.py:42` is the forced end of A.)
Control (`... h7 pidfd`): `["pidfd", 3, 15, "ProcessLookupError", ["host_execution.py:271", ...]]`, `"observer_got": []`.

**H8** (`... h7_h8_signal_process.py h8 same`, rc=1):
```
"tries": 2, "a_pid": 3, "a_start": 222129, "b_pid": 3, "b_start": 222129, "reused": true
["pidfd", 4, 15, "returned", ["host_execution.py:271", ...]]
"observer_got": [15]
```
Control (`... h8 plus1`): `"signal_calls": [], "observer_got": []`.

**H9** (`... h9_fork_after_scan.py after`):
```
"result": {"timed_out": true, "cleanup": "verified", ...}, "command_pid": "5", "child_pid": "6",
"scanned_pids": "1 2 5", "child_in_scan": false, "child_term_file": null,
"signals_to_child": [9, 9], "signals_to_command": [15], "child_alive_after": false
```
Control (`... before`): `"scanned_pids": "1 2 5 6", "child_in_scan": true, "child_term_file": "SIGTERM", "signals_to_child": [15]`.

## Probe defects

- H6 control, first run: the `sleep` that the command started inherited the command's stdout and stderr pipes, so the
  run became a 30 s timeout (`watchdog_exit 2`, "wall-clock timeout ... process tree killed, cleanup verified")
  instead of a normal exit. The fix was to give that `sleep` `/dev/null` stdio, like the external spawner's sleep,
  which never touches the command's pipes. The corrected control ran 5/5 as the normal-exit cleanup ("1 descendant(s)
  were left running", sleep gone). The H6 probe itself was not affected.
- H3 `macos-sim`, an artifact in the returned text only: the killed observer stays an unreaped zombie child of pid 1,
  and on Linux `killpg(pgid, 0)` succeeds for a zombie-only group. So `_group_alive`'s non-Linux branch counted the
  zombie, and `_terminate_posix` returned `"failed", "process group 2 still has live members after SIGKILL"` rather
  than NOT_VERIFIED. The signal record is unaffected: SIGTERM and then SIGKILL to the successor group. The Linux
  `linux-nosub` runs, which skip zombies, return the texts the hypothesis predicted.

## (c) Limitations

- **Same-kernel simulations, not other platforms.** H3 `macos-sim` set `he.LINUX=False` in the probe process, which
  played the keeper and was the only process that ran that branch. H4 `nowaitid` deleted `os.waitid` in the
  supervisor process (probe pid 1) only, and `"os_has_waitid": false` was confirmed there. The keeper in that variant
  is a stub that runs no code under study. I did not use the recipe's `.pth` shim venv, because the code under study
  ran in exactly the one process I modified. Removing `waitid` in a real keeper would break the Linux subreaper path,
  which macOS never takes. Neither is a run on macOS. Real macOS pid allocation (sequential with wrap, per the author,
  unverified) and whether macOS `killpg(pgid,0)` counts zombies are unknown. H10 and H11 were not run (macOS,
  Windows).
- **Forced interleavings and forced reuse.** Every reuse is made deterministic with `ns_last_pid` in a disposable
  namespace. On a real host, the same outcome needs the old id to be reused inside the window. The windows are: from
  the keeper's reap to the supervisor's interrupt or abort (H1, H4, H5); from the group emptying to the keeper's
  member check (H3, potentially a whole timeout on macOS); between the start-time read and `os.kill` (H7, which also
  needs a kernel or seccomp profile without `pidfd_open`); and within one 10 ms tick of the original's start (H8, very
  unlikely without a pid wrap in 10 ms). The probes show the code's guard does not exclude these cases. They do not
  measure how likely they are. H1 injects the KeyboardInterrupt right after `_keeper_cleanup` returns, not during its
  wait; the run's state at that point is the same (returncode known, `run.exited` False). H5 covers a keeper that dies
  after reaping. The other variant the author names, a keeper reporting after 4 grace periods, was not run. H9's
  barrier widens a window that is normally the length of one `/proc` scan plus the per-process signals.
- **Recorder coverage.** The recorder wraps `os.kill`, `os.killpg` and `signal.pidfd_send_signal` in the probe
  process (the supervisor, or the keeper role in H3/H7/H8) only. Signals sent by the real keeper processes in
  H1/H2/H4/H5/H6 are not in the record. H9 logs the keeper's `_signal_process` calls through its wrapper keeper. The
  observer, not the record, is the evidence of what reached the successor group.
- **H6 scope.** The behaviour matches the module docstring's narrower definition of NONE_LEFT ("the keeper, a
  subreaper, has no child"). The user-facing text ("nothing was left running, verified") and the README omit that
  qualifier. ADR-0006 was withheld, so whether ending or naming out-of-tree work is in scope is for the owner. I
  classed it REPRODUCED because the claim as worded is false in the run, for the hypothesis's reason.
- **H2** also names the same unconditional "was killed" pattern at :658-662. That path was not probed separately.
- **External facts are unverified.** No Fetchproof and no network: Linux pid/pgid lifetime (struct pid), USER_HZ
  resolution, CPython `os.waitid` on macOS, macOS `waitid(WNOWAIT)`, Windows job accounting order, seccomp and
  `pidfd_open`. The Linux kernel behaviour the probes rely on is the behaviour they observed here (6.18).
- Only the executor's runs are reported. I ran none of the repository's own test suites; the author's baseline run of
  `test_watchdog_crash.py` is theirs.

## Not from the author (noticed, not run as hypotheses)

- Seen incidentally in the output of H4's `nowaitid` **control**: the OutcomeUnknown text at
  tools/host_execution.py:645-646 says "it was told to kill what it started and its own process group was killed".
  In that run the record shows only `killpg(2, 0) -> ProcessLookupError` and no SIGKILL, because Popen.wait had
  already reaped the keeper. This is the same "attempted/skipped reported as done" shape as H2, on the no-waitid path.
  It is not classified here.
