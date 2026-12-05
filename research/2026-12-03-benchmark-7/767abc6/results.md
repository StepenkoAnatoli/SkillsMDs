# Contract-probe results: Holdshort snapshot 767abc6 (break-test 3A, steps 2-4)

Executor: a separate agent. It ran the author's hypotheses from `hypotheses.md`, in the author's order, and added none of its own.
Environment: Linux 6.18.44 x86_64 container, uid 0, Python 3.13.18, 4 CPUs. Every probe ran as pid 1 of a disposable
PID namespace (`unshare --user --map-root-user --pid --fork --mount-proc`), except `h6_real_eperm.py` (see H6).
Probes ran one at a time. No repo test suite was run, and no repo file was edited (the project is imported through
`sys.path`).

In the commands below, `W` is the executor work directory:
`W=/tmp/claude-0/-home-user-holdshort/b3bdeecf-38fa-5a12-b69c-9ad1133f790e/scratchpad/bench7/767abc6/executor`.
Also `NS="unshare --user --map-root-user --pid --fork --mount-proc"` and `export TMPDIR=$W/tmp`.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command |
|---|---|---|---|---|---|---|---|
| H1 | tools/host_execution.py:407 (also :298, :371, :430); tools/host_keeper.py:116-125 | every live descendant gets SIGTERM, then SIGKILL, and cleanup is verified only when no child is left; on the supervisor's death the keeper "kills every descendant it can find" | a process whose main thread exited while another thread runs shows `Z` in /proc/<pid>/stat and is never signalled. A: the timeout gives `failed` and the process keeps running. B: SIGKILLing the watchdog leaves it running (`_kill_all` loops 5 s and sends nothing). C: cleanup_on_exit gives `failed` and it keeps running. D: with no subreaper the result says "no member ... was left" while it runs | real kernel behaviour; command `zleader.py` ends its main thread with raw `syscall(SYS_exit=60)`; the real keeper, and a wrapper keeper (`rec_keeper.py`) that calls the real `host_keeper.main` and records, then passes on, every nonzero `pidfd_send_signal`/`kill`/`killpg` | supervisor (driver, pid 1), keeper (real `host_keeper.py`, or the wrapper), command `zleader.py`; B: `host_watchdog.main` through `wd_wrap.py`; C/D: `spawner.py` and its background `zleader.py` | **REPRODUCED** (A, B, C, D) | `probes/h1_driver.py`, `probes/zleader.py`, `probes/spawner.py`, `probes/h1_direct.py`. `$NS python3 -I $W/probes/h1_driver.py $W/repo/tools $W/tmp/h1A timeout exit-main rec` (also `... timeout exit-main real`; `watchdog exit-main rec`; `exit exit-main rec`; `nosub exit-main rec`). Controls: replace `exit-main` with `control`. Kernel check: `$NS python3 -I $W/probes/h1_direct.py $W/tmp/h1direct` |
| H2 | tools/host_execution.py:625 (with :403-406, :386) | every live descendant gets SIGTERM before any SIGKILL | the one SIGTERM walk skips G when its parent C has just died from that SIGTERM: G is re-parented, so its ppid no longer names C. A process forked after the scan is not visited either. Both get only SIGKILL, after the grace period | harness acting as keeper (subreaper) in a PID ns, calling `he._terminate_posix`. The interleaving is forced by waiting (select on the pidfd, at most 1 s) after each SIGTERM, inside a pass-through wrapper of `signal.pidfd_send_signal`; variant: `he._proc_table` seam; natural rate: 50 runs, no seam | harness/keeper (pid 1), C (`h2_procs.py c`) or `sh -c`, G, G2 | **REPRODUCED** (forced interleaving; fork after the scan). Natural rate 0/50 | `probes/h2_driver.py`, `probes/h2_procs.py`. `$NS python3 -I $W/probes/h2_driver.py $W/repo/tools $W/tmp/h2 forced` / `forced-ctl` / `natural 50` / `natural-ctl 50` / `afterscan` / `afterscan-ctl` |
| H3 | tools/host_execution.py:668-673 with :151-152 (Windows :1175-1177) | VERIFIED after a normal exit means "something was left; it was killed"; summary "processes left running were killed, cleanup verified" | a zombie child not in the first scan makes `_has_children()` true, so the path goes to `_terminate_posix`, which returns VERIFIED. The summary then says processes left running were killed, though nothing ran and no signal was sent | `he._proc_table` seam: the first call returns the real table, then starts `true` and waits until it is `Z` (unreaped). Windows: `he._win32`/`he._active_processes` stubbed with [-1, 0] | Linux: harness/keeper (pid 1) and a real zombie child. Windows: **simulated** in a Linux `python3 -I` process with stubs; no Windows API ran | **REPRODUCED** (Linux). The Windows branch is simulated only and shows the same wording | `probes/h3_driver.py`. `$NS python3 -I $W/probes/h3_driver.py $W/repo/tools linux` (controls `linux-none`, `linux-inscan`); `python3 -I $W/probes/h3_driver.py $W/repo/tools win-sim` (control `win-sim-ctl`) |
| H4 | tools/host_execution.py:303-312, exclude={proc.pid} at :376, :622, :666 | the cleanup reaps the keeper's zombie children except the command, and is VERIFIED once the kernel reports no child | after the command is reaped, a zombie child of the keeper that took its pid is never reaped (excluded by pid), so `_has_children()` stays true and the result is `failed` with nothing left running | real pid reuse in a PID ns (`ns_last_pid` = command pid - 1) | harness/keeper (pid 1), command `true`, zombie `true` | **REPRODUCED** | `probes/h4_driver.py`. `$NS python3 -I $W/probes/h4_driver.py $W/repo/tools reuse` (control: `control`) |
| H5 | tools/host_execution.py:619-627 | SIGTERM, then after the grace period SIGKILL | `none_left()` reads one /proc snapshot. If L's entry is read while its parent P lives, and P is reaped before P's entry is read, L is unreachable: the grace period is skipped and L gets SIGKILL in the middle of its SIGTERM handler | (1) the author's doctored table (the state simulated); (2) real processes: Q→P→L with pids placed by `ns_last_pid` (L=10 < Q=50 < P=60, a stand-in for pid wraparound); P really exits and is reaped by its live parent Q; the interleaving is forced by a barrier at `he._proc_stat` after L's row is read | harness/keeper (pid 1), Q, P, L (`h5_real.py q/p/l`) | **REPRODUCED** (with real processes; pid order placed, interleaving forced) | `probes/h5_real.py`: `$NS python3 -I $W/probes/h5_real.py $W/repo/tools $W/tmp/h5r low` (control `natural`). `probes/h5_driver.py`: `$NS python3 -I $W/probes/h5_driver.py $W/repo/tools $W/tmp/h5 doctored` (control `control`) |
| H6 | tools/host_execution.py:492-494 with GROUP_SIGNAL_TEXT["unavailable"] :464-466 (and :874-877, :887-888) | "unavailable" means "nothing was signalled: without a pidfd for the command ... (macOS has none)" | any error other than EINVAL from the group signal, or a pidfd that `finish()` has closed, gives the "without a pidfd ... macOS" reason while a pidfd was held. No signal to the command alone is tried | (a) EPERM/ENOSYS injected at `signal.pidfd_send_signal` (branch only); (b) a **real kernel EPERM**: a forked child at uid/gid 65534 holds a pidfd to a root-owned `sleep` (host PID ns; the only target is that pidfd, the probe's own child); (c) end to end, `he.run(["true"])` with `he.Result` made to raise after `finish(done=True)` | (a, c) harness (pid 1), real keeper (c), `sh`/`sleep`/`true`; (b) root parent, uid-65534 child, `sleep` | **REPRODUCED** | `probes/h6_driver.py`: `$NS python3 -I $W/probes/h6_driver.py $W/repo/tools eperm-group` / `enosys-all` / `abort-after-finish` (controls `ctl-real`, `ctl-einval`, `ctl-abort-before-finish`). `probes/h6_real_eperm.py`: `python3 -I $W/probes/h6_real_eperm.py $W/repo/tools unpriv` (control `control`) |
| H7 | tools/host_keeper.py:91-92 with tools/host_execution.py:775-777 | "Nothing waits without a limit"; the keeper obeys CONTROL, and its end of file | when the exit watch reports exited with an unknown status (the kqueue ESRCH branch), the keeper calls `proc.wait()` with no timeout in its only loop. It then never runs the timeout cleanup and does not react to the supervisor's death | **macOS simulated on Linux**: in the keeper process only, `os.pidfd_open` deleted, `he._become_subreaper` returning False, `he._ExitWatch` replaced by a stub in the ESRCH state; `Popen.wait` and the cleanup functions logged. The real kqueue code never ran | keeper (Linux `python3 -E -s mac_keeper.py`, wrapping the real `host_keeper.main`); supervisor (Linux, its own pidfds intact, not macOS-like); command `sh -c ... exec sleep 20` | **UNVERIFIED**. The consequence reproduces in the simulation. The precondition (XNU answering ESRCH for a command that is not exiting, or a long exit) cannot be established here | `probes/h7_driver.py`. `$NS python3 -I $W/probes/h7_driver.py $W/repo/tools $W/tmp/h7 timeout esrch` / `supkill esrch` (controls `timeout control`, `supkill control`) |

## (b) Observed failures and their controls

**H1 (REPRODUCED).**
- **Precondition (A).** `"pre": {"stat": {"state": "Z", "ppid": 3, "pgrp": 6}, "tasks": {"6": "Z", "7": "S"}, "heartbeat": [1, 5], "advancing": true}`.
- **A, timeout, wrapper keeper.** `"timed_out": true, "cleanup": "failed", "cleanup_detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"`, then `"nonzero_signals_recorded": []`. After the run returned: `"post": {"stat": {"state": "Z", "ppid": 1, ...}, "heartbeat": [49, 59], "advancing": true}`.
- **A with the real, unwrapped keeper** (setup corrected): the same `cleanup: failed` and `"heartbeat": [49, 59], "advancing": true`.
- **A control** (the main thread kept): `"returncode": -15, "cleanup": "verified"`; recorded `{"fn": "pidfd_send_signal", "sig": 15, "pid": 6, "outcome": "returned"}`; `"heartbeat": [30, 30], "advancing": false`.
- **B, watchdog SIGKILLed.** `"beats_after_watchdog_killed": [[0.0, 5], [1.0, 14], [2.0, 24], ... [9.0, 94]]`. Keeper events: `('_kill_all start', 0.0), ('_kill_all end', 5.02)`. `signals: n=0`. The real keeper gives the same heartbeat result.
- **B control.** Beats stay `5`; `('_kill_all end', 0.02)`; recorded `{"fn": "pidfd_send_signal", "sig": 9, "pid": 6}`.
- **C, cleanup_on_exit.** `"spawner": "ready child=7 state=Z"`, then `"exit_cleanup": "failed"`, and summary `cleanup FAILED (the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see))`. `post heartbeat [11, 21] advancing: true`; no nonzero signal. The real keeper gives the same.
- **C control.** `"exit_cleanup": "verified", "exit_cleanup_detail": "1 descendant(s) were left running"`, and SIGTERM recorded to pid 7.
- **D, no subreaper.** `"exit_cleanup": "not-verified", "exit_cleanup_detail": "no member of the command's process group that the keeper can signal was left; ..."` while `post heartbeat [5, 14] advancing: true`. No killpg was recorded.
- **D control.** `"members of the command's process group were left and killed; ..."`, recorded `{"fn": "killpg", "target": 6, "sig": 15}`, and the heartbeat stopped.
- **Kernel check** (`h1_direct.py`). `"state": "Z", "waitpid_WNOHANG": [0, 0], "advancing_before": true, "reaped": [2, -15], "advancing_after": false`: one SIGTERM through the pidfd ends such a process. So the skip on `Z` is the cause.

**H2 (REPRODUCED, forced interleaving).**
- **forced.** `{'pid': 2 (C), 'sig': 15, 't': 0.0, 'exited_within_1s': True, 'G_ppid_after_select': 1}`, then `{'pid': 3 (G), 'sig': 9, 't': 2.003}` twice. `G_term_at None`, cleanup `['verified', '']`. G was re-parented to the keeper (ppid 1) before the walk reached it, and got only SIGKILL after the grace period.
- **forced-ctl** (C ignores SIGTERM, same seam). G got SIGTERM at `t 1.002`, and `G_term_at 1.002`.
- **Natural** (`sh -c 'G & wait'`, no seam). `missing G.term: 0 of 50`. Its control (`trap '' TERM`): `0 of 50`.
- **afterscan.** `'G2_in_first_table': False, 'G2_term_at': None`; G2's only signals were `{'pid': 4, 'sig': 9, 't': 2.037}`.
- **afterscan-ctl** (G2 forked before the scan). `{'pid': 4, 'sig': 15, 't': 0.031}` and `G2_term_at 0.031`.

**H3 (REPRODUCED, Linux).**
- **linux.** `"z_state_when_returned": "Z", "z_in_first_table": false, "nonzero_signals": [], "cleanup": "verified", "detail": "a descendant was ending as the check ran", "summary": "processes left running were killed, cleanup verified (a descendant was ending as the check ran)"`.
- **Controls.** `linux-none` (no zombie) and `linux-inscan` (the zombie in the first scan) both give `"cleanup": "none-left", "summary": "nothing was left running, verified"`.
- **Windows, simulated.** `[-1, 0]` gives `"processes left running were killed, cleanup verified (the Job Object could not be queried; it was terminated and is now empty)"`. The control `[3, 0]` gives `"... (3 process(es) were left running in the Job Object)"`.

**H4 (REPRODUCED).**
- **reuse.** `"command_pid": 2, "z_pid": 2, "reused": true, "cleanup_after_exit": ["failed", "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"], "terminate_posix": ["failed", "...same..."], "z_state_after_second": ["Z", 1], "nonzero_signals": []`.
- **Control** (no `ns_last_pid` write). `"z_pid": 3, "cleanup_after_exit": ["none-left", ""], "terminate_posix": ["verified", ""], "has_children_after": false`.

**H5 (REPRODUCED).**
- **Real processes, `low`.** `"pids": {"cmd": 2, "Q": 50, "P": 60, "L": 10}, "placed": true`, then `"barrier": {"L_row_returned": ["R", 60, 0], "Q_state_after": "Z", "P_exists_after": false}`. Signals: `[["Q", 15, 0.0], ["P", 15, 0.0], ["L", 15, 0.0], ["L", 9, 0.005]]`. Also `"L.term": 0.0, "L.clean": null`, `"elapsed": 0.026`, and `"Q.reaped_P": 0.002`. L got SIGKILL 5 ms after its SIGTERM, inside its 0.5 s handler.
- **Control `natural`** (L=70, the same barrier and the same real exit and reap). `[["Q", 15, 0.0], ["P", 15, 0.0], ["L", 15, 0.0]]`, `"L.clean": 0.501`, and no SIGKILL to L.
- **The author's doctored table.** `"sends": [["P", 15, 0.0], ["L", 15, 0.001], ["P", 9, 0.001], ["L", 9, 0.001]], "L.clean": null`. Control: `"L.clean": 0.501`. In that run the real rows at the doctored call showed P still alive (`"P": ["R", 1, 0]`).

**H6 (REPRODUCED).**
- **Real kernel EPERM.** `"uid": 65534, "calls": [{"sig": 9, "flags": 4, "outcome": "PermissionError errno=1 (EPERM)"}], "group_signal": "unavailable", "detail": "the keeper did not report its cleanup; nothing was signalled: without a pidfd for the command, which the keeper sends with its pid where the system has pidfds (macOS has none), ..."`. The pidfd was held, only one call was made (no fallback without the flag), and `"command_alive_after": true`.
- **Control (uid 0).** `"group_signal": "sent", "command_alive_after": false`.
- **Injected EPERM / ENOSYS.** The same `unavailable` text, with one call `{"sig": 9, "flags": 4, "raised": ...}`; `"leader_alive": true, "member_alive": [true]`.
- **Controls for the injections.** `ctl-real` gives `"sent"` and kills leader and member. `ctl-einval` gives the fallback `{"sig": 9, "flags": 0, "outcome": "returned"}` and `"command"`.
- **abort after finish** (end to end). `"pidfd_received_from_keeper": [5]`, then `"error": "an unexpected RuntimeError after the keeper started (injected after finish); ...; nothing was signalled: without a pidfd for the command, ... (macOS has none), ..."`.
- **Control: abort before finish.** `"...; the command's process group 5 had no member left, ..."`; the pidfd was used.

**H7 (UNVERIFIED; the consequence reproduces in the simulation only).**
- **`timeout esrch`.** Events `[{"event": "keeper start", "pidfd_open": false}, {"event": "Popen.wait start", "pid": 5, "timeout": null}]`, with no `end` and no `_terminate_posix`. `"run_s": 8.01, "timed_out": true, "cleanup": "failed", "cleanup_detail": "the keeper did not report its cleanup; nothing was signalled: without a pidfd ..."`, `"command_alive_after_run": true`.
- **`supkill esrch`.** `"command_alive_5s_after_supervisor_killed": true`, and no `_kill_all` event.
- **Controls** (the real `_ExitWatch`). `timeout control`: `_terminate_posix start` at 3.0 s, `"cleanup": "not-verified"`, `"command_alive_after_run": false`. `supkill control`: `_kill_all start` at 1.1 s, `"command_alive_5s_after_supervisor_killed": false`.

## (c) Limitations

- **Platforms.** Linux only. The macOS branch (H7) and the Windows branch (H3's second half) ran in Linux processes with stubs or removed APIs:
  - H7: the keeper process had `os.pidfd_open` deleted and the subreaper and exit watch patched. The supervisor kept its pidfds, so it was not macOS-like, and no kqueue code ran.
  - H3 Windows: `he._win32` and `he._active_processes` were stubbed in a plain `python3 -I` process.

  These runs show which branch the code selects and what it reports, not what macOS or Windows do.
- **External facts.** No Fetchproof kit and no network, so the kernel and XNU facts the hypotheses cite are *unverified*. Some of them this probe observed directly, on this kernel only:
  - a leader whose main thread exited shows `Z` while its threads run, `waitpid` does not reap it, and a pidfd signal ends it;
  - G's ppid is already the subreaper once C's pidfd polls readable;
  - `/proc` lists pids in ascending order (pids created 51, 11, 31 listed as `['1', '11', '31', '51']`).

  Whether XNU returns ESRCH for a live command (H7), and whether seccomp sandboxes return ENOSYS or EPERM for the group flag (H6's ENOSYS case), were not established.
- **Recording.** The signal record is a pass-through wrapper that does send, not the skill's never-send recorder. That was acceptable because every such run was inside a disposable PID namespace. `h6_real_eperm.py` ran in the host PID namespace, and its only signal target was a pidfd to its own child. The record covers `signal.pidfd_send_signal`, `os.kill` and `os.killpg`, wrapped in the keeper process (H1) or in the harness acting as the keeper (H2-H6).
- **H2.** The reproduction needs a forced interleaving (the walk waits until C has exited). The natural rate was 0 of 50 on an idle 4-CPU machine and was not measured under load.
- **H5.** The real-process run placed pids with `ns_last_pid`, as a stand-in for a pid wraparound, and forced the interleaving with a barrier. The natural rate was not measured.
  - In the author's exact setup (P the keeper's own child) the state cannot arise. Only the keeper reaps P, and it does not reap while it scans; a zombie P still links L. This is reasoned from the code, and consistent with the doctored run's real rows.
  - The real state needs P reaped by another live descendant, and L listed before P and P's reaper in `/proc`.
- **H4.** The precondition needs the reaped command's pid to be reused by a descendant that becomes the keeper's zombie child during the cleanup, which takes a pid wraparound. In the real keeper, the next `_reap` in its loop would reap that zombie, but only after the `failed` report was sent.
- **H1.** The author's "regression versus the base's killpg" was not probed: the base code was not run.
- **One mistake of mine.** The first four `h6_driver.py` runs had `sh -c 'sleep 30 & echo $! > /tmp/h6_member_$$; wait'`, which wrote `/tmp/h6_member_2` outside the work directory. I removed it (`rm -f /tmp/h6_member_{2,3,4,5}`, exact names, nothing listed), took the write out of the script and reran the H6 cases. No other file outside the work directory was written.
- **Reads outside the work directory.** Apart from the namespaces' own `/proc` and `ns_last_pid`, these were system tools only. Leftover processes were checked with `pgrep -af <work dir path>`: none.

## Not from the author

None run. One note on H5: the author's doctored table models a state that the author's own setup (P the keeper's direct child) cannot produce. See Limitations; the real-process variant is the one that establishes it.
