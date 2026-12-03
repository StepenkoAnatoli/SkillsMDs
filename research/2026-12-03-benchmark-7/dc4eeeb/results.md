# Contract probes, snapshot dc4eeeb: executor results (break-test 3A steps 2-4)

Hypotheses: `hypotheses.md` (a separate, fresh author). Executor: this agent. It ran only the author's hypotheses,
in the author's order. Environment: Linux 6.18.44 x86_64, Python 3.13.18 (`/usr/local/bin/python3`), uid 0, 4 CPUs.

`W` below is the work directory (`.../bench7/dc4eeeb/executor`). Every probe ran from `W` with `TMPDIR=$W/tmp`. Every
probe that starts processes ran inside a disposable PID namespace (`unshare ... --pid --fork`), so nothing a probe
started outlived it. `pgrep -af 'bench7/dc4eeeb/executor'` found no process left at the end. Real signals reached
only processes inside those namespaces. The base code for the regression comparisons (H1, H6) is
`$W/tmp/base`: a copy of `repo/` with `patch -R -p1 < change.diff` applied, which applied cleanly.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command (from `W`) |
|---|---|---|---|---|---|---|---|
| H1 | host_execution.py:254, :363, :501-505; host_keeper.py:115-124 | Linux: every live descendant is signalled, and the sweep repeats until the keeper has no child; when the supervisor dies, the tree dies with it | 4: `/proc` state "Z" taken as "not running". A process whose main thread exited while another thread runs shows "Z" but keeps running | Real behaviour. The command's main thread ends with raw `SYS_exit` (60) and a heartbeat thread keeps running. Liveness is read from the heartbeat file. `pidfd_send_signal`, `kill` and `killpg` are wrapped and still call the real function | (a)(b) the probe process as keeper (subreaper, in-process `he._terminate_posix` and `host_keeper._kill_all`); (c) the real watchdog, the real keeper and the command, end to end | **REPRODUCED**: (a) timeout path, (b) supervisor-death sweep and (c) end to end. The base code kills the process (regression) | `probes/h1_leader_exit.py`, `probes/heart.py`, `probes/h1_e2e.sh`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh -c "python3 -I probes/h1_leader_exit.py $W/repo/tools $W/tmp/h1 timeout leader-exit"` (also `killall leader-exit`; controls `timeout control` and `killall control`; base: `$W/tmp/base/tools`). End to end: `unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h1_e2e.sh $W leader-exit` (control: `control`) |
| H2 | host_execution.py:497-499 with :354-362, :491-495 | every live descendant gets SIGTERM, then SIGKILL after the grace period | 3: one top-down walk of one snapshot taken as covering the interval | Forced interleaving: `he._proc_stat`, when `_signal_shown` calls it for G, first waits (at most 3 s) until P, signalled by the walk itself, is "Z" or gone. Nonzero `pidfd_send_signal` targets and `waitpid` statuses are recorded. A natural-race variant runs without the wait | the probe process as keeper (subreaper, in-process `he._terminate_posix`), P and G | **REPRODUCED** with the forced interleaving. Natural race: 1 of 50 runs pinned to one CPU (cause not recorded in that run), 0 of 100 more pinned runs with the recorder, 0 of 50 on 4 CPUs | `probes/h2_term_walk.py`. `unshare --user --map-root-user --pid --fork --mount-proc -- python3 -I probes/h2_term_walk.py $W/repo/tools $W/tmp/h2 default force` (control: `ignore force`). Natural: `for i in $(seq 50); do taskset -c 0 unshare --user --map-root-user --pid --fork --mount-proc -- python3 -I probes/h2_term_walk.py $W/repo/tools $W/tmp/h2 default natural; done` |
| H3 | host_execution.py:382-383, used by :509-518 and :542-544 | NOT_VERIFIED means "no member of the command's process group that the keeper can signal is left" | 4 and 6: a running "Z" leader is not counted as a member, so nothing is signalled and the result says that nothing is left | Real behaviour (the H1 command). `he._subreaper = False`. `he.os.killpg` is recorded and still calls the real function. Liveness is read from the heartbeat | the probe process as keeper (no subreaper, in-process `_terminate_posix` and `_cleanup_after_exit`). `he._ExitWatch` was checked on the same command | **REPRODUCED** for the timeout path. The `_cleanup_after_exit` result was obtained by a direct call only: this command never reaches it in the real flow, because the exit watch never reports its exit (observed) | `probes/h3_nosubreaper_leader_exit.py`, `probes/h3_exitwatch.py`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh -c "python3 -I probes/h3_nosubreaper_leader_exit.py $W/repo/tools $W/tmp/h3 terminate leader-exit"` (also `exit leader-exit`; controls `terminate control` and `exit control`). `... python3 -I probes/h3_exitwatch.py $W/repo/tools $W/tmp/h3 leader-exit` |
| H4 | host_execution.py:725-727 (finish), :660-663 | the keeper's group is killed only while this process has not reaped the keeper | 1 and 4: `Popen.returncode is None` taken as "unreaped". With SIGCHLD ignored, the kernel reaps the keeper itself | The probe process sets SIGCHLD to SIG_IGN, then runs `he.run` with the suite's "keeper-killed" command. `he.os.killpg` is recorded (the /proc entry, the group's members and the caller) and the real call is made, inside the namespace only. Reuse: after `he._wait_unreaped` returns in `finish`, a helper sets `ns_last_pid` and forks a `setsid` sleeper | the probe process as supervisor (`he.run` in-process), the real keeper, and the command | **REPRODUCED**: a free id was signalled; with real reuse, an unrelated session leader was SIGKILLed | `probes/h4_sigchld_ign.py`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh -c "python3 -I probes/h4_sigchld_ign.py $W/repo/tools $W/tmp/h4 ign none"` (also `ign reuse`; controls `dfl none` and `dfl reuse`) |
| H5 | host_execution.py:864-875; README.md:203-213; CHANGELOG.md:5 | with `--cleanup-on-exit`, whatever a normally exiting command left is ended, `after the command exited — ...` is printed, and the exit code stays the command's | 6: what the flag covers versus what is reported | End to end through the watchdog CLI, no seam | the real watchdog, keeper, `sh` and `sleep` | **REPRODUCED** as a mismatch between the README and observed behaviour. The module docstring (:77) states the pipe condition. ADR-0006 was withheld, so intent was not checked | `probes/h5_bg_holds_pipe.sh`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h5_bg_holds_pipe.sh $W holds` (control: `devnull`) |
| H6a | host_execution.py:214-224 via host_keeper.py:176-178 and :192-195 | the keeper kills the tree on timeout and on the supervisor's death | 4 and 5: `/proc` is the only source; if `os.listdir("/proc")` fails, the keeper raises and signals nothing | Injection: a venv start-up shim (recipe) makes `os.listdir("/proc")` raise FileNotFoundError in the keeper only, and records the keeper's nonzero signals | the real watchdog, the keeper (start line: `keeper=True, listdir_fail=True`) and the command | **REPRODUCED** by injection. On supervisor death the keeper sent nothing and the command runs on. On a timeout, the supervisor's pidfd fallback killed the command's group (6.18), and FAILED was reported | `probes/h6_shim.py` (installed in `tmp/venv-h6`), `probes/h6_e2e.sh`, `probes/h6_death.sh`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h6_death.sh $W fail fail` (control: `ok ok`). `... sh probes/h6_e2e.sh $W listdirfail fail` |
| H6b | host_execution.py:214-256, :336-372 | the same claims | 5: `/proc` belongs to another pid namespace | Real namespace: `unshare --pid --fork` without `--mount-proc`. The recorder shim logs the keeper's signals | the real watchdog, the keeper (shim start line present) and the command | **REPRODUCED** on the timeout path and on supervisor death. The base code kills the command (regression) | `unshare --user --map-root-user --pid --fork -- sh probes/h6_e2e.sh $W foreignproc ok` (control: add `--mount-proc`, name `ownproc`). Base: prefix `TOOLS=$W/tmp/base/tools`. Death: `unshare --user --map-root-user --pid --fork -- sh probes/h6_death.sh $W foreign-death ok` |
| H6c | host_execution.py:355-365 | a process is signalled only when it is shown to be a descendant | 5: with a foreign `/proc`, a pid coincidence could signal a non-descendant | Passive record of every keeper `pidfd_send_signal` in the H6b runs | the same as H6b | **UNVERIFIED**: no nonzero signal was sent in those runs, and the coincidence was not forced | Experiment that would settle it: in a namespace without `--mount-proc`, set `ns_last_pid` so that a namespace process's pid equals the host pid of a host process whose parent's host pid equals the keeper's namespace pid, then record targets |
| H7 | host_execution.py:282-290, :293-303, :323-324, :364-367 | `_pidfds()` answers whether this process can use pidfds | 5 and 4: the probe never tries `pidfd_send_signal`, and EPERM is taken as "unreaped" | A **real seccomp filter** (`PR_SET_SECCOMP`, BPF returning EPERM for syscall 424) on the keeper process; also the injected `PermissionError` the author named | the probe process as keeper (subreaper, in-process `_terminate_posix`, `_signal_command_group`, `host_keeper._kill_all`) | **REPRODUCED** under a real kernel EPERM. Whether real sandbox profiles refuse only `pidfd_send_signal` is an external fact (unverified) | `probes/h7_pidfd_send_refused.py`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh -c "python3 -I probes/h7_pidfd_send_refused.py $W/repo/tools seccomp"` (also `inject`; controls `nopidfd` and `none`) |
| H8a | host_execution.py:445-447, :417-419 | "unavailable" = no pidfd for the command | 6: any OSError other than EINVAL is reported as "without a pidfd" | Injected EPERM on the flagged call, and a real EPERM: the sender at uid 65534, the command as root (real-root PID namespace) | the probe process as supervisor (`_signal_command_group` in-process) | **REPRODUCED**, injected and with a real kernel EPERM | `probes/h8_group_signal_text.py`. `unshare --user --map-root-user --pid --fork --mount-proc -- python3 -I probes/h8_group_signal_text.py $W/repo/tools a-inject` (control: `a-ctl`). `unshare --pid --fork --mount-proc -- python3 -I probes/h8_group_signal_text.py $W/repo/tools a-uid` |
| H8b | host_execution.py:441-442, :409-410 | "sent" = the group "was killed" | 6: "accepted" reported as "killed" | Real kernel: the leader at uid 65534, a member at root, the sender at uid 65534 | the probe process as supervisor | **REPRODUCED** | `unshare --pid --fork --mount-proc -- python3 -I probes/h8_group_signal_text.py $W/repo/tools b-uid` (control: `b-ctl`) |
| H8c | host_execution.py:744-748, :804-807 | the OutcomeUnknown message states what was done | 6: after `finish()` closed the pidfd, the text blames the absence of a pidfd | `he.Result` replaced by a class that raises; `he.run(["sleep","0.2"])` | the probe process as supervisor (in-process `he.run`), the real keeper, and `sleep` | **REPRODUCED** | `unshare --user --map-root-user --pid --fork --mount-proc -- python3 -I probes/h8_group_signal_text.py $W/repo/tools c` (control `c-ctl`: the exception raised before `finish`, through `_Tail.join`) |
| H9 | host_keeper.py:149-151; host_execution.py:633-640, :540-541, :115-116 | on macOS, the keeper reaps the command first only rarely | 5 and 3: the kqueue registration comes after Popen returns, so a fast command gets ESRCH | **Simulation only, on Linux.** A venv start-up shim in the keeper process only forces "no subreaper" and replaces `he._ExitWatch` with one that answers as an ESRCH registration does (available, exited, status None) | the real watchdog and the keeper (shim start line `keeper=True, mode=esrch`). macOS was not reached | **UNVERIFIED**: the branch's outcome was shown; its precondition (macOS timing) and its frequency cannot be established here | `probes/h9_shim.py` (in `tmp/venv-h9`), `probes/h9_e2e.sh`. `unshare --user --map-root-user --pid --fork --mount-proc -- sh probes/h9_e2e.sh $W esrch` (control: `watch-ok`). Settling experiment: on macOS, 50 runs of `host_watchdog.py --cleanup-on-exit --timeout 10 -- sh -c 'sleep 60 >/dev/null 2>&1 &'`, counting the `cleanup FAILED (nothing was signalled: the keeper had to reap ...)` lines and the surviving sleeps |

## (b) Observed failures and controls

**H1** (`[pidfd, 3, 0, 0]` means signal 0 through the pidfd of pid 3)
- Setup: `"state": "Z", "tasks": {"3": "Z", "4": "S"}, "poll": null`, heartbeat advancing.
- (a) The observed lines:

  ```
  "result": ["failed", "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"]
  "took_s": 1.01
  "signals": every recorded call was ["pidfd", 3, 0, 0]
  "after": {"state": "Z", ... "before": [3, 19, ...], "after": [3, 29, ...], "advancing": true}
  ```

  No nonzero signal reached pid 3, and the heartbeat advanced 10 beats in the second after the call returned.
- (b) `_kill_all`: `"took_s": 5.02, "signals": "245 calls, nonzero: []"`, heartbeat `[3, 58] -> [3, 68], "advancing": true`.
- (c) End to end:

  ```
  watchdog rc=2
  host_watchdog: blocked — wall-clock timeout: 3.0s >= 3s — cleanup FAILED (the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see))
  heartbeat after the watchdog returned: {'before': (9, 70, ...), 'after': (9, 80, ...), 'advancing': True}
  ```

- Controls:
  - Main thread kept (state S): `"result": ["verified", ""]`, `"signals": [["pidfd",3,0,0],["pidfd",3,15,0],["pidfd",3,0,0]]`, heartbeat stopped. `_kill_all`: `["pidfd", 3, 9, 0]`, process gone. End to end: `process tree killed, cleanup verified`, heartbeat not advancing.
  - The probe's cleanup used SIGKILL through the leader's pidfd. It ended the whole thread group (`"cleanup_rc": -9`, heartbeat stopped). So the signal the code skips works.
  - Base code, same condition: `"signals": [["killpg", 3, 15]], "result": ["verified", ""]`, heartbeat stopped. `_kill_all` gives `[["killpg", 3, 9]]`, heartbeat stopped. This is a regression.

**H2** (forced interleaving)
- Condition:

  ```
  "nonzero_signals": [[0.0, 2, 15], [1.026, 3, 9], [1.026, 3, 9]]
  "g_row_read_by_walk": ["S", 1, 2]
  "p_state_when_g_read": "Z"
  "G_got_TERM": false, "G_status": [-9], "result": ["verified", ""]
  ```

  The walk read G's row with ppid 1 (the keeper, re-parented) instead of P (2), so it skipped G. G received no SIGTERM and was SIGKILLed one full grace period (1.026 s) later. The result still says "verified".
- Neutral control (P ignores SIGTERM): `"g_row_read_by_walk": ["S", 2, 2]`, `"nonzero_signals": [[0.001, 2, 15], [3.01, 3, 15], [4.014, 2, 9]]`, `"G_got_TERM": true, "G_status": [0]`. The 3.01 s delay is the probe's bounded wait timing out.
- Natural race: 1 of 50 runs on one CPU gave `"nonzero_signals": [[0.0, 2, 15], [1.007, 3, 9], [1.008, 3, 9]], "G_got_TERM": false, "G_status": [-9]`; the skip reason was not recorded in that run. 0 of 100 later one-CPU runs with the row recorder hit it, and 0 of 50 on 4 CPUs.

**H3**
- Condition, timeout path:

  ```
  "before": {"state": "Z", "tasks": {"3": "Z", "4": "S"}, "poll": null, "group_has_members": false}
  "result": ["not-verified", "no member of the command's process group that the keeper can signal is left; a descendant that left the group cannot be seen: the keeper could not become a subreaper"]
  "killpg_calls": []
  "after": {... "advancing": true}
  ```

- `_cleanup_after_exit`, direct call: the same, with "...was left...", `"killpg_calls": []`, heartbeat advancing.
- Precondition check: `he._ExitWatch(c).poll()` gave `[false, false, false, false, false]` for the "Z" command. The keeper therefore never reports its exit, and a run reaches the timeout path, not the reap path.
- Controls:
  - Main thread kept: `"killpg_calls": [[3, 15, "S"]]`, the command dead, heartbeat stopped.
  - The probe's cleanup, `killpg(c.pid, SIGKILL)` while c is unreaped, ended the "Z" process (`"cleanup_rc": -9`, heartbeat stopped).

**H4**
- SIGCHLD ignored, no reuse:

  ```
  "killpg_calls": [{"pgid": 4, "sig": 9, "proc_entry_exists": false, "state": null, "group_members": [], "outcome": "ProcessLookupError"}]
  "replacement": {"keeper_pid": 4, "keeper_returncode_then": null, "keeper_state_then": null}
  ```

  `finish` sent SIGKILL to a group id that no process held.
- SIGCHLD ignored, real reuse:

  ```
  "replacement": {"keeper_pid": 4, "pid": 4, "reused": true, ...}
  "killpg_calls": [{"pgid": 4, "sig": 9, "proc_entry_exists": true, "state": "S", "group_members": [[4, "S"]], "caller": ["_signal_group:403", "finish:727", "_supervise:860"], "outcome": "returned"}]
  "replacement_status": "ended -9"
  ```

  An unrelated session leader that took the keeper's id was SIGKILLed by `finish` (line 727).
- Controls (SIG_DFL):
  - No reuse: `"proc_entry_exists": true, "state": "Z", "group_members": [[4, "Z"]]`, the keeper's own zombie.
  - Reuse: `"pid": 9, "reused": false`, `"replacement_status": "running"`.
- Precondition: observed that SIG_IGN for SIGCHLD survives execve into Python. `host_watchdog.py` makes no `signal.` call.

**H5**
- Condition, `sh -c 'sleep 30 & exit 0'`:

  ```
  watchdog rc=2 took=5.13s
  host_watchdog: blocked — wall-clock timeout: 5.0s >= 5s — process tree killed, cleanup verified
  history[-1]: {"outcome": "timeout", ...}
  ```

  No `after the command exited` line was printed.
- Control, `sh -c 'sleep 30 >/dev/null 2>&1 & exit 0'`:

  ```
  watchdog rc=0
  host_watchdog: after the command exited — processes left running were killed, cleanup verified (1 descendant(s) were left running)
  history "success"
  ```

- Extra: the same command without the flag also gives `rc=2`, a wall-clock timeout. The flag changes nothing for this shape.

**H6a** (injected listdir failure)
- Supervisor death: `keeper starts (pid, listdir_fail): [(8, True)]`, `keeper nonzero signals: []`, and `heartbeat 2 s after the supervisor died: ... 'advancing': True`.
- Control (no injection): `keeper nonzero signals: [('pidfd', 13, 9, 'returned')]`, heartbeat stopped.
- Timeout path with the injection: `cleanup FAILED (the keeper did not report its cleanup (FileNotFoundError(2, 'No such file or directory (injected)')); the command's process group 11 was killed through the command's pidfd ...)`. The keeper sent nothing, and the supervisor's 6.9+ fallback killed the command's group. Heartbeat stopped.

**H6b** (foreign /proc)
- Timeout path:

  ```
  watchdog rc=2
  cleanup FAILED (the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see))
  keeper nonzero signals: 0
  heartbeat after the watchdog returned: ... 'advancing': True
  ```

- Supervisor death: `keeper nonzero signals: []`, heartbeat advancing 2 s later.
- Controls:
  - With `--mount-proc`: `process tree killed, cleanup verified`, one SIGTERM through the command's pidfd (`fdinfo_pid` 12, caller `_signal_shown:365`), heartbeat stopped.
  - Base code with a foreign /proc: `process tree killed, cleanup verified`, `killpg` target 12 sig 15 (caller `_terminate_posix:254`), heartbeat stopped. This is a regression.

**H7** (real seccomp EPERM)
- Condition:

  ```
  "raw_pidfd_send_signal_self_0": "EPERM", "_pidfds()": true
  "terminate": ["failed", "the keeper still has children after SIGKILL; the scan sees 1 live: 3"], "child_alive_after_terminate": true
  "signal_command_group": "unavailable", "child_alive_after_fallback": true
  "kill_all_took_s": 5.01, "child_alive_after_kill_all": true
  ```

- The injected variant gives the same.
- Controls:
  - `nopidfd`: `"_pidfds()": false, "terminate": ["verified", ""], "child_rc": -15`.
  - `none`: `"terminate": ["verified", ""], "child_rc": -15`.

**H8a**
- Injected: `"outcome": "unavailable", "text": "nothing was signalled: without a pidfd for the command, ...", "pidfd_valid": true, "command_running": true`.
- Real EPERM (sender uid 65534, command root): `"outcome": "unavailable"`, the same text, `"leader_rc": null, "member_state": "S"`.
- Control: `"outcome": "sent"`, the command dead.

**H8b**
- Condition:

  ```
  "outcome": "sent", "text": "the command's process group 2 was killed through the command's pidfd, ..."
  "uids": {"leader": "65534", "member": "0"}, "leader_rc": -9, "member_state": "S"
  ```

  The member still runs.
- Control (both at uid 65534): `"member_state": "Z"`, the member killed.

**H8c**
- Condition:

  ```
  OutcomeUnknown: "an unexpected RuntimeError after the keeper started (Result construction failed (injected)); ... nothing was signalled: without a pidfd for the command, which the keeper sends with its pid where the system has pidfds (macOS has none), ..."
  ```

  This was on Linux with pidfds, after `finish()` had closed the pidfd.
- Control (exception before finish): `"... the command's process group 5 had no member left, ..."`. The pidfd was used, and no "without a pidfd" text appeared.

**H9** (UNVERIFIED; the simulated branch, for the record)
- `esrch`: `after the command exited — cleanup FAILED (nothing was signalled: the keeper had to reap the command to learn its exit, ...)`, `sleep processes left: ['10']`.
- Control `watch-ok`: `cleanup not verified (members of the command's process group were left and killed; ...)`, `sleep processes left: []`.

## (c) Limitations

- **Platforms.** macOS and Windows were not run. H9 was simulated on Linux. The keeper process, whose shim start line reads `keeper=True, mode=esrch`, ran with "no subreaper" forced and a replaced `_ExitWatch`. kqueue itself was not exercised, and nothing about macOS timing or frequency was measured.
- **Kernel version.** Linux 6.18 only. The before-6.9 branch was not run here.
- **Root.** The session is root. H8a and H8b's permission cases used a real-root PID namespace (`unshare --pid --fork --mount-proc`, no user namespace) and `setresuid(65534)`.
- **In-process probes.**
  - H1(a)(b), H2, H3, H7 and H8a/b called the keeper's or supervisor's functions in a probe process standing in for that process.
  - H1(c), H5, H6 and H9 ran the real watchdog, keeper and command.
  - In H6 and H9 the keeper was shown to load the shim by its start line.
  - H4 ran `he.run` in-process with the real keeper. It was not run through the watchdog CLI; the CLI makes no signal-disposition change of its own (grep).
- **Injections.** Injected errors show the branch a value selects, not what a kernel returns:
  - H6a: `os.listdir` raising.
  - H7: the `inject` variant.
  - H8a: the `a-inject` variant.
  - H8c: `Result` raising.
  - H3 and H6b: `_subreaper` set to False.
  - H7 and H8a also have real-kernel EPERM runs (seccomp; a uid difference).
- **External facts not verified** (no Fetchproof kit was used here; every external fact below is unverified):
  - whether real sandbox profiles allow `pidfd_open` and refuse `pidfd_send_signal` (H7);
  - whether hosts run the watchdog with SIGCHLD ignored (H4);
  - how common a foreign or absent `/proc` is (H6);
  - XNU's kqueue ESRCH timing (H9).

  These were observed here, on this kernel, by running them:
  - a "Z" leader with a live thread;
  - pidfd and group signals ending its thread group;
  - waitid not reporting it;
  - SIG_IGN surviving execve.
- **H2.** The forced variant delays the walk's read until P is dead; it does not change what the kernel does. The natural rate is low and was measured on this machine only: 1 of 150 single-CPU runs (cause unrecorded), 0 of 50 on 4 CPUs.
- **H3.** `_cleanup_after_exit` was called directly. With this command shape, the real keeper never sends "reap", because the exit watch does not report the exit.
- **H5.** ADR-0006 was withheld, so whether a pipe-holding child making the run a timeout is intended could not be checked. The finding is a README/CHANGELOG versus behaviour mismatch.
- **H6c.** Not forced: UNVERIFIED.
- **Base comparisons.** They used a base reconstructed by reverse-applying `change.diff` to the snapshot, not a checkout.

## Not from the author (noticed, not run)

- An H3-shaped case reachable through the real `reap` flow on Linux without a subreaper. The command exits normally, leaving a group member (not the command) whose main thread exited while another thread runs. The exit watch reports the command's exit. `_group_has_members` then counts neither the command's zombie nor the "Z" member, and `_cleanup_after_exit` would return NOT_VERIFIED "no member ... was left" while the member runs.
- With a subreaper, the same "Z" member shape after a normal exit with `--cleanup-on-exit` would give `_cleanup_after_exit`'s `live` empty but `_has_children()` true. It then goes to `_terminate_posix` and FAILED, as in H1.
