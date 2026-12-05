# Contract probes (break-test 3A, steps 2-4): Holdshort snapshot 01384eb, executor results

Hypotheses: the author's `hypotheses.md` (a fresh-context reviewer), run in the author's order. Nothing in `repo/` was
edited; the project is imported from `repo/tools` through `sys.path`. Everything that starts a process ran as pid 1 of a
disposable PID namespace (`unshare --user --map-root-user --pid --fork --kill-child --mount-proc`, except where noted),
so the kernel ended whatever a probe left when the namespace's pid 1 exited. No process was left afterwards (checked with
`ps`). TMPDIR was `tmp/` in this work directory throughout. Environment: Linux 6.18.44 x86_64, root, Python 3.13.18.

All commands below are run from this work directory:

```sh
cd probes && export TMPDIR=$PWD/../tmp
NS="timeout 120 unshare --user --map-root-user --pid --fork --kill-child --mount-proc"
```

The raw output of every run is in `probes/out_*.txt`.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command |
|---|---|---|---|---|---|---|---|
| H1 | host_execution.py:411 (also :375, :302; host_keeper.py:110-125) | every live descendant gets SIGTERM/SIGKILL; `_kill_all` SIGKILLs every descendant | 4: the leader thread's "Z" in /proc/<pid>/stat taken as the process's state | end to end, no seam; a real process whose main thread called `pthread_exit` while a worker thread writes a heartbeat. Variants: (i) the command on a timeout, (ii) a background child with `cleanup_on_exit`, (iii) the supervisor SIGKILLed. Control: the same program, the main thread sleeping. Also run against the base rebuilt from `change.diff` | supervisor = probe (pid 1, `he.run`); keeper = unmodified `host_keeper.py` ("plain") and a recording wrapper that then runs `host_keeper.main` unchanged ("rec"); (iii) a separate supervisor process, SIGKILLed | **REPRODUCED** (all three variants; regression against the base confirmed for (i) and (iii)) | `probes/h1_probe.py`, `probes/zleader.py`: `$NS python3 -I h1_probe.py {timeout,exit,death} {exit,sleep} {plain,rec}` |
| H2 | host_execution.py:434 (used by :692-701, :725-728) | no subreaper: the group gets SIGTERM/SIGKILL; "no member ... is left" | 4 and 6: `_group_has_members` counts a Z-leader process as no member | direct call, seam `he._subreaper = False` (with `/proc` the namespace's own); real Z-leader process; `os.killpg` recorded and still sent. Variants: `_terminate_posix` on the command, `_cleanup_after_exit` with the command's exit learned through `he._ExitWatch` (unreaped). Control: the leader sleeping | probe process (pid 1) in the keeper's role | **REPRODUCED** | `probes/h2_probe.py`: `$NS python3 -I h2_probe.py {timeout,exit} {exit,sleep}` |
| H3 | host_execution.py:920 (from :978-982, :989) | `finish` closes the report socket, both pidfds and the watch; `abort` contains an unexpected failure | 6, and a fallback not followed to its end: `finish` dereferences `run.out` (None) | seam: `he._Tail`'s second construction raises RuntimeError (as a failed `Thread.start`); descriptors of `/proc/self/fd` counted with the exception held and after it is dropped plus `gc.collect()`. Control 1: the same wrapper, nothing raised. Control 2: the same abort path once the readers exist (`he._supervise` raises) | supervisor = probe (pid 1, `he.run`); real keeper and command | **REPRODUCED** (the injected trigger; see (b) for what leaks) | `probes/h3_probe.py`: `$NS python3 -I h3_probe.py {raise,noraise,later}` |
| H4 | host_execution.py:488-498 with :468-470 | "unavailable": "nothing was signalled: without a pidfd for the command ..." | 6: any errno but ESRCH/EINVAL gives "unavailable", whose text says no pidfd exists | (1) seam: `he.signal.pidfd_send_signal` raises EPERM or ENOSYS when flags are given; (2) no injection: a real kernel EPERM, the call made from a forked child that dropped to uid/gid 65534 against a root-owned group, with the pidfd opened beforehand. Control: same wrapper passing through / same fork without the drop | probe process (supervisor role) calling `he._signal_command_group`; (2) its forked child at uid 65534 | **REPRODUCED** (injected and real EPERM) | `probes/h4_probe.py`: `$NS python3 -I h4_probe.py {eperm,enosys,pass}`; `probes/h4_real.py`: `timeout 60 unshare --pid --fork --kill-child --mount-proc python3 -I h4_real.py {drop,keep}` (real root, no user namespace, so that setresuid works) |
| H5 | host_execution.py:521-523 with :551, :683-684 | "nothing was signalled: the keeper had to reap the command ..."; the group gets SIGTERM, then SIGKILL, while unreaped | 5 and 6: on a POSIX neither Linux nor macOS, `_children_auto_reaped()` answers True, so `_owns_unreaped` is always False | **simulated on Linux**: `he.LINUX = False`, `sys.platform = "freebsd14"`, `he._subreaper = False`; unit (`_terminate_posix` on the probe's own child) and end to end (`he.run` with a keeper wrapper that applies the same simulation and sends no pidfd). Control: the same simulation with the SIGCHLD disposition taken as readable (`_children_auto_reaped` -> False). Also the rebuilt base under the same simulation | unit: probe process (pid 1) with the platform patched; e2e: supervisor probe process and the keeper process (`sim_keeper.py` running `host_keeper.main`), both with the platform patched. No FreeBSD process ran | **REPRODUCED** (simulated; the branch is pure Python and does not depend on the platform's kernel) | `probes/h5_probe.py`, `probes/sim_keeper.py`: `$NS python3 -I h5_probe.py {unit,e2e} {freebsd,readable}`; base: `PROBE_TOOLS=$PWD/../tmp/base/tools $NS python3 -I h5_base.py` |
| H6 | host_execution.py:330-338, :341-351 (used by :371-372, :407-408) | `_pidfds`: "Linux 5.3+, Python 3.9+, and no sandbox refusing them"; without pidfds, children are signalled by pid | 4/5: only `pidfd_open` is probed; a refused `pidfd_send_signal` disables every signal | (1) seam: `he.signal.pidfd_send_signal` raises ENOSYS/EPERM; (2) no injection: a real seccomp filter (installed in the probe, inherited by children) that returns ENOSYS or EPERM for syscall 424 only; (3) end to end `he.run` under the filter. Scenarios: a sleeping direct child; a setsid grandchild whose parent exited. Controls: R8 (`pidfd_open` refused) and a neutral pass-through wrapper; e2e without the filter | probe process (pid 1) in the keeper's role, as a subreaper; e2e: supervisor probe and the real keeper, both under the filter | **REPRODUCED** (injected and real seccomp refusal) | `probes/h6_probe.py`, `probes/seccomp_deny.py`: `$NS python3 -I h6_probe.py {child,setsid} {enosys,eperm,seccomp,seccomp-eperm,nopidfd,pass}`; `probes/h6_e2e.py`: `$NS python3 -I h6_e2e.py {seccomp,none}` |
| H7 | host_execution.py:719-720 (and :730-731) | exit_cleanup VERIFIED: "processes left running were killed, cleanup verified (...)" | 6 and 3: a pre-scan snapshot taken as covering the interval until the sweep | (a) Linux, two ways: the author's seam (`he._has_children` True on its first call, the background child already a zombie), and the precondition forced with an event (the wrapper on `he._descendants` releases the background child right after the pre-scan and waits until /proc shows it a zombie). Nonzero signals recorded. Control: the same wrapper, the child not released | probe process (pid 1) in the keeper's role, as a subreaper | **REPRODUCED** for (a) on Linux; (b) macOS not run (UNVERIFIED) | `probes/h7_probe.py`: `$NS python3 -I h7_probe.py {inject,interleave,control}` |
| H8 | host_keeper.py:89-92 with host_execution.py:823-825 | a refused registration (ESRCH) means the command "was exiting already: its status then needs a reap"; the keeper obeys CONTROL at any point | 5 and an unbounded fallback: `proc.wait()` with no timeout inside the keeper's only loop | **simulated on Linux**, as the author specified: a keeper wrapper with no subreaper, no pidfd and an exit-watch stub that says exited with status None for a live command; `he.run` with a timeout. Control: the same stub saying "exited" only once `waitid` (WNOWAIT) shows the real exit | keeper process (`h8_keeper.py` running `host_keeper.main`) with the macOS selection simulated; the supervisor (probe) unmodified Linux | **UNVERIFIED** (the code's response is shown; the precondition is an XNU behaviour nobody established) | `probes/h8_probe.py`, `probes/h8_keeper.py`: `$NS python3 -I h8_probe.py {refused,control}` |
| H9 | README.md:207 (module docstring :83-88) | `--cleanup-on-exit` on Linux: "nothing was left running, verified" or "processes left running were killed, cleanup verified" | 6 and 5: Linux with `/proc` another pid namespace's gives NOT_VERIFIED and sleeps a full grace period | end to end, no seam: `he.run([python3, -c, "print('done')"], 10)` with and without `cleanup_on_exit`, inside `unshare -rpf` without `--mount-proc`. Control: the same with `--mount-proc` | supervisor probe (pid 1) and the real keeper, in a pid namespace whose /proc is the parent's | **REPRODUCED** (against the README; the module docstring documents the outcome) | `probes/h9_probe.py`: `timeout 120 unshare --user --map-root-user --pid --fork --kill-child python3 -I h9_probe.py` (hypothesis); `$NS python3 -I h9_probe.py` (control) |

## (b) Observed failure lines, and the controls

### H1: REPRODUCED

(i) the command itself, timeout 2.0 s, grace 1.0 s (`h1_probe.py timeout exit plain`, `out_h1_plain.txt`):
```
"returncode": null, "timed_out": true, "cleanup": "failed", "cleanup_detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"
"after_stat_state": "Z", "after_task_states": {"5": "Z", "6": "S"}, "after_heartbeat": [40, 46, true]
```
The recording keeper (`... timeout exit rec`, `out_h1_timeout_rec.txt`) shows the operation ran and why: the keeper was a
subreaper with `/proc` its own (`"_become_subreaper", "result": true, "proc_ours": true`), and the keeper sent no
nonzero signal at all (`"signals_to_zleader": [], "signals_total": 0`).
Control (`timeout sleep`): `"returncode": -15, "cleanup": "verified"`, `"after_stat_state": null`, `"after_heartbeat": [20, 20, false]`;
recorded: one `pidfd_send_signal` with `"target_pid": 5, "sig": 15, "outcome": "ok"`.

(ii) a background child left after a normal exit, `cleanup_on_exit=True` (`h1_probe.py exit exit plain`):
```
"stdout": "left 6 state Z", "exit_cleanup": "failed", "exit_cleanup_detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"
"after_stat_state": "Z", "after_task_states": {"6": "Z", "7": "S"}, "after_heartbeat": [14, 20, true]
```
Control (`exit sleep`): `"exit_cleanup": "verified", "exit_cleanup_detail": "1 descendant(s) were left running"`, `"after_stat_state": null`, `"after_heartbeat": [4, 4, false]`.

(iii) the supervisor SIGKILLed (`h1_probe.py death exit rec`, `out_h1_death.txt`):
```
"_kill_all", "phase": "start" t=1796324533.30 ... "_kill_all", "phase": "end" t=1796324538.30   (5.0 s)
"signals_to_zleader": [], "signals_total": 0, "keeper_gone_after_s": 5.04
"after_task_states": {"6": "Z", "7": "S"}, "after_heartbeat": [60, 66, true], "after_zleader_parent": "1"
```
The same with the unmodified keeper (`death exit plain`): `"keeper_gone_after_s": 5.06`, `"after_task_states": {"6": "Z", "7": "S"}`, `"after_heartbeat": [60, 66, true]`.
Control (`death sleep rec`): `pidfd_send_signal` `"target_pid": 6, "sig": 9, "outcome": "ok"`, `"keeper_gone_after_s": 0.05`, `"after_stat_state": null`, heartbeat `[10, 10, false]`.

Regression (base rebuilt by `patch -R` of `change.diff` on `host_execution.py` and `host_keeper.py`, `out_h1_base.txt`):
base (i) with the same Z-leader command: `"returncode": -15, "cleanup": "verified"`, `"after_stat_state": null`, heartbeat `[19, 19, false]`;
base (iii): `"keeper_gone_after_s": 0.05`, `"after_stat_state": null`, heartbeat `[10, 10, false]`. The base's
`killpg` on the command's group reached it; the head signals nothing.

The precondition was observed directly, not assumed (`check_zleader.py`): `/proc/<pid>/stat` state `Z`, tasks
`{'13718': 'Z', '13719': 'S'}`, heartbeat growing, `waitid(P_PID, WEXITED|WNOHANG|WNOWAIT)` -> `None` (nothing to reap),
and `kill(pid, SIGKILL)` ended it (`rc -9`).

### H2: REPRODUCED

`h2_probe.py timeout exit` (`out_h2.txt`), the command itself the Z-leader, unreaped:
```
"owns_unreaped": true, "group_has_members": false,
"result": ["not-verified", "no member of the command's process group that the keeper can signal is left; a descendant that left the group cannot be seen: the keeper could not become a subreaper"],
"killpg_calls": [], "after": {"stat": "Z", "tasks": {"2": "Z", "3": "S"}, "heartbeat": [4, 10, true]}
```
`h2_probe.py exit exit`, the member left by a command whose exit `_ExitWatch` learned without a reap
(`"command_exited_unreaped": true`, `"zpgrp_is_command_group": true`):
```
"group_has_members": false,
"result": ["not-verified", "no member of the command's process group that the keeper can signal was left; ..."],
"killpg_calls": [], "after": {"stat": "Z", "tasks": {"3": "Z", "4": "S"}, "heartbeat": [4, 10, true]}
```
Controls (`timeout sleep`, `exit sleep`): `"killpg_calls": [[2, 15]]`, heartbeat `[4, 4, false]` in both; the exit
control's detail is "members of the command's process group were left and killed; ...".

### H3: REPRODUCED (with the trigger injected)

`h3_probe.py raise` (`out_h3.txt`):
```
"outcome": "OutcomeUnknown: an unexpected RuntimeError after the keeper started (can't start new thread (injected at the second _Tail)); the command may have run: ..."
"finish_raised": ["AttributeError: 'NoneType' object has no attribute 'join'"]
"new_fds_with_exception_held": {"3": "socket:[76146]", "4": "anon_inode:[pidfd]", "7": "pipe:[76149]", "9": "pipe:[76150]"}
"new_fds_after_gc": {"4": "anon_inode:[pidfd]"}, "keeper_pidfd_number": [4]
"keeper_in_proc": null, "reader_threads_alive": []
```
`finish` raised the AttributeError, and `abort` swallowed it. The keeper's pidfd (fd 4, from `_child_pidfd`) is never
closed, and it stays open after the exception is dropped and collected. The report socket and the keeper's two output
pipes stay open while the exception (whose traceback holds `run`) is held, and close only when it is collected. The
hypothesis's other two parts did not hold here: the keeper was reaped (no /proc entry), and no reader thread was left
running, because the keeper killed the command when its control pipe closed, so the pipe reached EOF.
Controls: `noraise`: `"returned: rc=-15 timed_out=True cleanup=verified"`, `"new_fds_with_exception_held": {}`;
`later` (the same abort path with readers in place): `OutcomeUnknown`, `"finish_raised": []`, `"new_fds_with_exception_held": {}`, `"new_fds_after_gc": {}`.

### H4: REPRODUCED

Injected (`h4_probe.py eperm`, `out_h4.txt`): `"pidfd_valid_names": ["2"], "command_pid": 2, "outcome": "unavailable", "text": "nothing was signalled: without a pidfd for the command, which the keeper sends with its pid where the system has pidfds (macOS has none), ..."`, `"command_alive_after": true` (the same for `enosys`).
Real kernel refusal, no injection (`h4_real.py drop`, `out_h4_real.txt`):
```
"uid": 65534, "outcome": "unavailable", "calls": [[9, 4, "PermissionError errno=1"]], "command_alive_after": true,
"text": "nothing was signalled: without a pidfd for the command, which the keeper sends with its pi..."
```
Controls: `pass`: `"outcome": "sent"`, `"command_alive_after": false`; `keep`: `"uid": 0, "outcome": "sent", "calls": [[9, 4, "ok"]]`, `"command_alive_after": false`.

### H5: REPRODUCED (simulated FreeBSD on Linux)

Unit (`h5_probe.py unit freebsd`, `out_h5.txt`):
```
"auto_reaped": true, "owns_unreaped": false,
"result": ["failed", "nothing was signalled: the keeper had to reap the command to learn its exit, so its process group id 2 may now be another group's, and what the command left may still run"],
"returncode_after": null, "unreaped_per_waitid": true, "stat_after": "S", "killpg_calls": []
```
End to end (`e2e freebsd`): `"cleanup": "failed", "cleanup_detail": "nothing was signalled: the keeper had to reap the command to learn its exit, ..."`, `"command_stat_after_run": "S"`; keeper log `"platform": "freebsd14", "LINUX": false, "auto_reaped": true`, and no `killpg`.
Control (`readable`, the same simulation, disposition readable): the group is signalled (`killpg` `[2, 15]` then `[2, 9]`;
e2e keeper `pgid 5, sig 15` then `sig 9`), and the command dies (unit `stat_after` `Z`, e2e `null`, `returncode -15`).
The control's FAILED detail ("process group 2 still has live members after SIGKILL") is a simulation artifact: the
non-Linux `_group_has_members` uses `killpg(pgid, 0)`, which Linux answers for a group whose only member is the
command's zombie.
Base under the same simulation (`out_h5_base.txt`): `"nonzero_killpg": [[2, 15]]`, `"result": ["not-verified", "the group is gone; ..."]`, `"command_stat_after": null`.

### H6: REPRODUCED

Real seccomp refusal of `pidfd_send_signal` only (`h6_probe.py child seccomp`, `out_h6_seccomp.txt`):
```
"pidfds": true, "kernel_errors": [38], "result": ["failed", "the keeper still has children after SIGKILL; the scan sees 1 live: 2"],
"elapsed": 2.02, "target_stat_after": "S", "calls_nonzero": []
```
`seccomp-eperm`: `"kernel_errors": [1]`, `"calls_nonzero": [["pidfd_send_signal", 9], ["pidfd_send_signal", 15]]` (attempted, refused), the same FAILED, `"target_stat_after": "S"`.
`setsid` scenario: the same with `"the scan sees 1 live: 3"`, `"target_stat_after": "S"`. Injected `enosys` and `eperm` give the same (`out_h6.txt`).
End to end (`h6_e2e.py seccomp`, `out_h6_e2e.txt`): `"cleanup": "failed", "detail": "the keeper still has children after SIGKILL; the scan sees 1 live: 5", "returncode": null, "command_stat_after_run": "S"`.
Controls: `nopidfd` (R8): `"pidfds": false, "result": ["verified", ""], "target_stat_after": null, "calls_nonzero": [["kill", 15]]`;
`pass`: `["verified", ""]`, `"target_stat_after": null`; `h6_e2e.py none`: `"cleanup": "verified", "returncode": -15, "command_stat_after_run": null`.

### H7: REPRODUCED for (a), Linux

The precondition forced with an event (`h7_probe.py interleave`, `out_h7.txt`):
```
"prescan_live": [3], "bg_state_after_prescan": "Z",
"result": ["verified", "1 descendant(s) were left running"],
"summary": "processes left running were killed, cleanup verified (1 descendant(s) were left running)",
"nonzero_signals_sent": []
```
The author's seam (`inject`): `["verified", "a descendant was ending as the check ran"]`, with the summary
"processes left running were killed, cleanup verified (...)" and `"nonzero_signals_sent": []`. Note that the injected
`_has_children() == True` is a kernel answer the real system would not give in that state; the `interleave` run injects
no state.
Control (`control`, the child not released): `"nonzero_signals_sent": [["pidfd_send_signal", 15]]`, the same summary, which is true there.

## (c) Limitations

- **Simulated platforms.** H5 (FreeBSD) and H8 (the macOS keeper) ran on Linux, with module attributes patched in the
  processes named in the table: the probe process, and the keeper wrappers `sim_keeper.py` / `h8_keeper.py`, which then
  run `host_keeper.main` unchanged. These were not runs on those systems. H5's failing branch is pure Python, decided
  before any OS call. H8's precondition is an XNU behaviour: whether `EVFILT_PROC` registration can return ESRCH, or post
  NOTE_EXIT without NOTE_EXITSTATUS, for a live child. Nothing here establishes it, so H8 stays UNVERIFIED. The
  experiment that would settle it: on macOS, register `NOTE_EXIT|NOTE_EXITSTATUS` immediately after `Popen` for
  `sh -c 'exec sleep 60'` thousands of times under load, and count ESRCH or early NOTE_EXIT while `kill(pid, 0)` shows
  the child alive. H7(b) (macOS) was not run.
- **Injected seams.** H3's trigger (a failed `Thread.start`) was injected. A real RLIMIT_NPROC or pids-cgroup trigger
  was not built, since only the second thread may fail and the host's root process count moves. H4 and H6 were also run
  with real kernel refusals (a privilege drop, a seccomp filter), so their branch selection is not only an injection.
  Whether real sandboxes allow `pidfd_open` while refusing `pidfd_send_signal` (H6), or whether the supervisor meets
  EPERM members (H4), decides likelihood and is *unverified*.
- **Root.** Permission effects were built explicitly where needed: H4's privilege drop ran as real root in a PID
  namespace without a user namespace.
- **Kernel.** 6.18 accepts `PIDFD_SIGNAL_PROCESS_GROUP`, so the pre-6.9 paths were not exercised. No hypothesis needed
  them.
- **Base.** The base was rebuilt by reverse-applying `change.diff` to `host_execution.py` and `host_keeper.py` only, in
  `tmp/base/tools` (it applied cleanly). The regression checks used those two modules alone.
- **No Fetchproof kit.** Kernel facts are what the probes observed on this kernel (H1's Z-leader state, waitid and kill
  behaviour; H6's seccomp refusal). Anything about other kernels, XNU or FreeBSD is *unverified*.
- **Single runs.** Each probe is deterministic by construction (events and /proc state, not sleeps alone) and was run
  once per mode. H1 ran under both the plain and the recording keeper, and H3 three times through its corrections.
  Nothing was repeated for flakiness, and the project's own suites were not run (the author ran them).
- **Probe defects corrected.** (1) H3's first run held the keeper's Popen in the probe, which kept its pipes open after
  GC. Fixed by keeping only the pid; the pidfd leak remained. (2) The first seccomp install failed with EFAULT, because
  ctypes truncated the pointer. Fixed with `c_void_p`; no result was read from the failed run. (3) The base run of
  `h1_probe.py` called `he._proc_is_ours`, which the base lacks. Made optional.

## Not from the author (not run as hypotheses)

- The non-Linux branch of `_group_has_members` (`host_execution.py:435-439`) asks `killpg(pgid, 0)` while the keeper
  holds the command's zombie unreaped. On a kernel whose `kill(2)` counts a zombie as a group member (Linux does, as the
  H5 control showed incidentally), `gone()` never turns true, and the cleanup reports FAILED "still has live members
  after SIGKILL" after the command died. The docstring relies on XNU skipping zombies. FreeBSD's behaviour is
  *unverified*. Seen only as a side effect of the H5 control; not probed.
