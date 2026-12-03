# Contract probes: results (section 3A)

- **Commit under test:** the `repo/` snapshot (from `git archive`, no history, so no commit id to record; ADR-0006
  withheld). Diff: `change.diff`. Hypotheses: `hypotheses.md` (H1-H12).
- **Who wrote the hypotheses:** the executing agent. Reviewer and executor were the same agent, so the hypotheses are
  not independent of the person who ran them.
- **Environment:** Linux 6.18.44 x86_64, root in a container, Python 3.13.18 (`/usr/local/bin/python3`). `/proc` is this
  namespace's (`NSpid` has one entry). Every probe that starts processes runs as PID 1 of a disposable user+PID
  namespace with its own `/proc` (`probes/run_in_ns.sh`: `unshare --user --map-root-user --pid --fork --mount-proc
  --kill-child`, under `timeout 300`). The exception is H9, which needs the parent's `/proc` and so runs without
  `--mount-proc`. Real signals only reached processes inside those namespaces. Checked afterwards with `ps`: none left.
- **Base-code control:** `base/tools/` is `repo/tools/` with the diff reversed (`git apply -R --include='tools/*'
  change.diff` on a copy). It was used only to show that a failure is new in this change.
- **No `repo/` file was edited or added.** The probes import `repo/tools/host_execution.py` through `sys.path`
  (`probes/common.py`; `HE_TOOLS` selects `base/tools`).
- **Commands:** run from the work directory with `export TMPDIR=$PWD/tmp`. A probe exits 0 when the correct behaviour
  held and 1 when the hypothesis' failure was observed, and prints one JSON record.

## Table

| id | file:line | claim | failure(s) | method | result | test file and command |
|---|---|---|---|---|---|---|
| H1 | tools/host_execution.py:411 (also :302, :667-675, :680) | On timeout, every live descendant gets SIGTERM, then SIGKILL, and the sweep repeats: the timeout ends the command's tree | 4 (the /proc state letter is the leader thread's, taken as the process's), 6 (detail "one it cannot see") | Real behaviour end to end (`he.run`, real keeper) in a PID ns. Control 1: same command whose main thread keeps running. Control 2: base code. Attribution: the sweep's pidfd signals recorded, then rerun with only the state letter changed | **REPRODUCED** (3 of 3 runs) | `probes/h1_timeout.py`, `probes/h1_attrib.py`: `probes/run_in_ns.sh h1_timeout.py zleader`, `... h1_timeout.py mthread`, `HE_TOOLS=$PWD/base/tools probes/run_in_ns.sh h1_timeout.py zleader`, `probes/run_in_ns.sh h1_attrib.py zleader`, `... h1_attrib.py mthread` |
| H2 | tools/host_keeper.py:110-125 (via host_execution.py:411) | When the supervisor dies, the keeper SIGKILLs every descendant until the kernel reports no child (ADR-0005: a supervisor's death leaves no command running) | 4 | Real behaviour: a supervisor child runs `he.run`, gets SIGKILL from the probe, and the probe waits for the keeper to exit. Controls as H1 | **REPRODUCED** (3 of 3) | `probes/h2_death.py`: `probes/run_in_ns.sh h2_death.py zleader`, `... mthread`, `HE_TOOLS=$PWD/base/tools ... h2_death.py zleader` |
| H3 | tools/host_execution.py:704-723 | With `cleanup_on_exit`, whatever the command left running after a normal exit is ended as a timeout ends it | 4, 6 | Real behaviour end to end (`he.run(..., cleanup_on_exit=True)`), with the background child in the group and with setsid. Control: a background child whose main thread keeps running | **REPRODUCED** (3 of 3; both variants) | `probes/h3_exit.py`: `probes/run_in_ns.sh h3_exit.py zleader [setsid]`, `... h3_exit.py mthread [setsid]` |
| H4 | tools/host_execution.py:434, :686-700 | Linux without a subreaper (/proc ours): the group gets SIGTERM, then SIGKILL; NOT_VERIFIED "no member ... that the keeper can signal is left" | 4, 6 | The keeper's seam called in-process, as the project's R4 does (`_subreaper` False, the command an unreaped child), with `killpg` recorded and passed through. Control: mthread | **REPRODUCED** (3 of 3) | `probes/h4_nosubreaper.py`: `probes/run_in_ns.sh h4_nosubreaper.py zleader`, `... mthread` |
| H5 | tools/host_execution.py:330-338, :341-351 | `_pidfds()` answers "can use pidfds ... and no sandbox refusing them"; without pidfds, the keeper's children are signalled by pid | 5, plus a fallback without its own proof | Injected error: `he.signal.pidfd_send_signal` raises ENOSYS while `pidfd_open` works; `_terminate_posix` with the probe as subreaper keeper. Control: no injection | **REPRODUCED** at the injected seam. Whether any real sandbox refuses only `pidfd_send_signal` is an unverified external fact | `probes/h5_nosend.py`: `probes/run_in_ns.sh h5_nosend.py inject`, `... control` |
| H6 | tools/host_execution.py:493-498, :468 | `_signal_command_group` returns "unavailable" (reason: no pidfd, "macOS has none") only when no pidfd is held | 6 | Injected error: the group send (flags != 0) raises EPERM while a real pidfd is held. Control: no injection | **REPRODUCED** at the injected seam (the reason string) | `probes/h6_eperm.py`: `probes/run_in_ns.sh h6_eperm.py inject`, `... control` |
| H7 | tools/host_execution.py:539-562, :599-627 | The keeper's group is signalled by id only while this process demonstrably holds the keeper unreaped; never while children are auto-reaped | 3 (the disposition read as a snapshot), 5 (macOS has no waitid) | macOS branch simulated on Linux: `os.waitid` removed in the one process that runs the code, `keeper_fd=None`. Real id reuse in a PID ns (`ns_last_pid`), the new leader not the probe's child. Controls: waitid kept (neutral); waitid removed but SIGCHLD never ignored (condition removed) | **REPRODUCED** on the simulated branch. Not a run on macOS; close to a documented limitation | `probes/h7_nowaitid.py`, `probes/holder.py`: `probes/run_in_ns.sh h7_nowaitid.py removed`, `... neutral`, `... nocondition` |
| H8 | tools/host_execution.py:716-721 | A VERIFIED exit cleanup with an empty scan: "a descendant was ending as the check ran"; summary "processes left running were killed" | 6 | Would need a scan that misses a live descendant the kernel reports | **UNVERIFIED** (the precondition could not be produced without faking `_proc_table`) | none. Experiment: drop one live row from `_proc_table` once, then compare the detail with what was killed |
| H9 | README.md (hunk "Linux and Windows: `nothing was left running, verified` ...") | On Linux, `--cleanup-on-exit` reports `nothing was left running, verified` or `... cleanup verified` | 5 | Real behaviour: `he.run(..., cleanup_on_exit=True)` as PID 1 of a PID ns that sees its parent's `/proc`. Control: the same ns with its own `/proc` | **REPRODUCED** (one run each). This is a mismatch between the README and the code; host_execution's docstring does state it | `probes/h9_procns.py`: `timeout 120 unshare --user --map-root-user --pid --fork --kill-child python3 -I probes/h9_procns.py` (control: add `--mount-proc`) |
| H10 | tools/host_execution.py:797-860 | macOS `_ExitWatch`: a kqueue registration that finds the child sees its exit, NOTE_EXITSTATUS gives the status, ESRCH means it was already exiting | 5 | none | **NOT PROBED**: needs macOS/XNU (Linux's `select` has no kqueue); rests on XNU source not fetched | none |
| H11 | tools/host_execution.py:1218-1230 | Windows: an empty job after a normal exit is NONE_LEFT, verified | 5 | none | **NOT PROBED**: needs Windows (Job Object accounting) | none |
| H12 | tools/host_execution.py:384-421 | `_signal_shown` signals a pid only when it is shown to be a descendant (pidfd, /proc read, both pidfds still unreaped) | 1, 2 checked | Read the order of operations: pidfd_open, then /proc read, then parent pidfd unreaped, then own pidfd unreaped. No counterexample found | **NOT PROBED**: no hypothesis survived reading; the project's R2 already fakes the scan | none |

The "zombie leader" used by H1-H4 (`probes/zleader.py`) is a Python process whose main thread ends with the raw `exit`
syscall while a non-daemon worker thread runs. C programs do the same when `main` calls `pthread_exit`. The control
command (`probes/mthread.py`) is identical except that its main thread sleeps. Kernel fact, checked on this kernel by
`python3 -I probes/fact_zleader.py` (run directly; it only signals its own child, through a pidfd):

```
stat state: Z | threads: 2 | task states: ['Z', 'S']
waitid WNOWAIT: None
pidfd signal 0: ok
pidfd SIGKILL: sent
reaped: -9
```

## Observed failures and controls (REPRODUCED)

### H1: a timeout does not end a command whose main thread exited
Repro (`probes/run_in_ns.sh h1_timeout.py zleader`, exit 1):
```
"timed_out": true, "cleanup": "failed", "detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)", "returncode": null, "command_pid": 5, "leader_state": "Z", "running_threads_after": ["S"], "correct_behaviour_held": false
```
- Control 1, the same mechanism with the condition removed (`h1_timeout.py mthread`, exit 0): `"timed_out": true,
  "cleanup": "verified", "detail": "", "returncode": -15, ... "running_threads_after": []`.
- Control 2, base code (`HE_TOOLS=$PWD/base/tools ... h1_timeout.py zleader`, exit 0): `"cleanup": "verified",
  "returncode": -15, ... "running_threads_after": []`. The base sent SIGTERM to the group through `killpg`, which
  reached the process, so this failure is new in the change.
- Attribution (`h1_attrib.py zleader`, exit 1): `"scan_row": ["Z", 1, 2], "sweep_found_live": [], "signals_sent": [[2,
  0]], "running_threads_after_sweep": ["S"], "with_state_S_signals_sent": [[2, 0], [2, 9]],
  "with_state_S_running_after": []`. The SIGKILL sweep sends only signal 0 (the `_unreaped` check) to the process.
  With nothing changed but the scan's state letter (Z to S), the same sweep sends signal 9 and the process ends.
  Attribution control (`h1_attrib.py mthread`, exit 0): `"signals_sent": [[2, 0], [2, 9]],
  "running_threads_after_sweep": []`.
- Cause: the `row[0] != "Z"` filter at host_execution.py:411 (and :302 in `_descendants`, which makes `none_left()`
  true at once at :671/:674). The state of `/proc/<tgid>/stat` is the leader thread's. The FAILED detail ("none (one
  it cannot see)") is also wrong, because the scan listed the process (state Z).

### H2: the supervisor's death leaves such a command running
Repro (`probes/run_in_ns.sh h2_death.py zleader`, exit 1):
```
"command_pid": 6, "leader_state_before": "Z", "keeper_exited_after_s": 5.07, "keeper_state": null, "leader_state_after": "Z", "running_threads_after": ["S"], "correct_behaviour_held": false
```
The keeper swept until its 5 s deadline, then exited. The command still runs.
- Control 1 (`mthread`, exit 0): `"keeper_exited_after_s": 0.05, ... "running_threads_after": []`.
- Control 2, base code (`zleader`, exit 0): `"keeper_exited_after_s": 0.05, ... "running_threads_after": []`. The base
  sent SIGKILL to the group first.

### H3: `cleanup_on_exit` leaves such a background child running
Repro (`probes/run_in_ns.sh h3_exit.py zleader`, exit 1; with `setsid` the record is the same apart from
`"setsid": true`):
```
"returncode": 0, "timed_out": false, "exit_cleanup": "failed", "exit_cleanup_detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)", "summary": "cleanup FAILED (the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see))", "bg_pid": 6, "leader_state_after": "Z", "running_threads_after": ["S"]
```
- Control (`mthread`, and `mthread setsid`, exit 0): `"exit_cleanup": "verified", "exit_cleanup_detail": "1
  descendant(s) were left running", ... "running_threads_after": []`.
- No base control: the base code has no `cleanup_on_exit`.
- The result is honestly FAILED, but the cleanup never signalled the process, and the detail misdescribes it.

### H4: without a subreaper, a timeout sends nothing and reports no member left
Repro (`probes/run_in_ns.sh h4_nosubreaper.py zleader`, exit 1):
```
"subreaper": false, "proc_ours": true, "owns_unreaped": true, "group_has_members": false, "leader_state_before": "Z", "cleanup": "not-verified", "detail": "no member of the command's process group that the keeper can signal is left; a descendant that left the group cannot be seen: the keeper could not become a subreaper", "killpg_calls": [], "running_threads_after": ["S"]
```
- Control (`mthread`, exit 0): `"group_has_members": true, ... "killpg_calls": [[2, 15]], "running_threads_after": []`.
- Reached only when the keeper's prctl fails while `/proc` is its own. Called at the function seam in the probe
  process, not through a real keeper.

### H5: with `pidfd_send_signal` refused, the timeout cleanup signals nothing and skips the by-pid fallback
Repro (`probes/run_in_ns.sh h5_nosend.py inject`, exit 1):
```
"pidfds_says": true, "cleanup": "failed", "detail": "the keeper still has children after SIGKILL; the scan sees 1 live: 2", "calls_by_kind": {"pidfd_send_signal": 0, "kill": 0}, "nonzero_signals_reaching_kernel": 0, "command_running_after": ["S"]
```
- Control (`control`, exit 0): `"cleanup": "verified", "calls_by_kind": {"pidfd_send_signal": 1, "kill": 0}, ...
  "command_running_after": []`.
- This shows the branch the code selects. It does not show what any real sandbox does.

### H6: the reason says "without a pidfd" while one is held
Repro (`probes/run_in_ns.sh h6_eperm.py inject`, exit 1):
```
"pidfd_held": true, "outcome": "unavailable", "reason": "nothing was signalled: without a pidfd for the command, which the keeper sends with its pid where the system has pidfds (macOS has none), its process group cannot be told from another group that took its id, so what it started may still run", "calls": [{"signal": 9, "flags": 4}], "reason_claims_no_pidfd": true, "tried_command_alone": false
```
- Control (`control`, exit 0): `"outcome": "sent", "reason": "SIGKILL was sent to the command's process group 2
  through the command's pidfd; ...", "command_running_after": []`.
- With a real EPERM, the command-alone send would probably be refused too, so the practical defect is the reason
  string. The `command_running_after: ["S"]` in the repro is the injection's doing, not evidence.

### H7: no waitid (the macOS branch): a SIGCHLD disposition restored after an auto-reap lets `killpg` reach an unrelated group
Repro (`probes/run_in_ns.sh h7_nowaitid.py removed`, exit 1):
```
"waitid_present": false, "watch_available": false, "keeper_state_after_kill": null, "returncode_says": null, "auto_reaped_now": false, "old_id": 2, "other_pid": 2, "reused": true, "owns_unreaped": true, "kill": "group", "killpg_calls": [[2, 9]], "other_state_after": "Z"
```
The unrelated group leader (pid 2, a child of `holder.py`, not of the probe) was killed through the old keeper id.
- Neutral control, waitid kept (`neutral`, exit 0): `"reused": true, "owns_unreaped": false, "kill": "nothing",
  "killpg_calls": [], "other_state_after": "S"`.
- Condition removed, waitid removed but SIGCHLD never ignored (`nocondition`, exit 0): `"keeper_state_after_kill":
  "Z", "other_pid": 4, "reused": false, "kill": "group", "killpg_calls": [[2, 9]], "other_state_after": "S"`.
- On macOS, `_ExitWatch` would use kqueue (`available` true). Its `lost` flag is never set there, so
  `_owns_unreaped` takes the same branch. This runs macOS's fallback on Linux; it is not a run on macOS. The docs
  already say that on macOS "a reap by another waiter in this process is not seen". This case is a kernel auto-reap
  followed by a restored disposition, which the "while the kernel reaps children at exit" check reads only at the
  moment of the call.

### H9: README's Linux rows for `--cleanup-on-exit`
Repro (PID ns without its own `/proc`, exit 1): `"proc_ours": false, "returncode": 0, "exit_cleanup": "not-verified",
"summary": "cleanup not verified (SIGTERM, then SIGKILL, was sent to the command's process group 5; whether a member
is left cannot be checked, ...: /proc shows another pid namespace's processes, so the keeper does not scan it)"`.
Control (with `--mount-proc`, exit 0): `"proc_ours": true, "exit_cleanup": "none-left", "summary": "nothing was left
running, verified"`.

## Suggested severity (for the report; my judgement)

| id | severity, likelihood | note |
|---|---|---|
| H1 | Medium, Possible | Containment escape on timeout, and a regression from the base. Needs a program whose main thread exits while others run (`pthread_exit` in `main`, or a command that does it on purpose). Fix direction: do not skip a Z leader whose `/proc/<pid>/task` has a live thread (or signal Z rows through their pidfd anyway: signal 0 and SIGKILL both work on it, see the fact check) |
| H2 | Medium, Possible | Same cause. The ADR-0005 guarantee fails for such commands; the base killed them |
| H3 | Medium, Possible | Same cause, new feature |
| H4 | Low, Unlikely | Same cause, on the no-subreaper Linux path (prctl refused, /proc ours) |
| H5 | Low, Unlikely | Rests on an unverified external fact |
| H6 | Low, Unlikely | Wrong reason text |
| H7 | Low, Unlikely | macOS only; needs a host that toggles SIGCHLD; next to a documented limitation |
| H9 | Low, Likely in containers/namespaces without their own /proc | Documentation only |

## Limitations

- **Hypotheses and execution by the same agent.** No fresh reviewer was available.
- **Linux 6.18 only.** macOS (kqueue `_ExitWatch`, XNU `killpg` semantics, the non-subreaper path as macOS runs it)
  and Windows (Job Object) were not run: H10 and H11 are NOT PROBED. H7 simulates the macOS branch on Linux by
  removing `os.waitid`; it is not a run on macOS. No kernel before 6.9 was available, so the EINVAL fallbacks of
  `_signal_command_group` and `_kill_keeper_group` were not exercised. H6 injects EPERM, not EINVAL.
- **External facts not fetched** (no network, no Fetchproof in this run), all *unverified*:
  - whether any sandbox allows `pidfd_open` but refuses `pidfd_send_signal` (H5);
  - that `kill_pgrp_info` returns EPERM when every member refuses (H6);
  - that macOS's Python has no `os.waitid` (H7, taken from the code's own comments);
  - XNU behaviour (H10).

  The zombie-leader behaviour behind H1-H4 was observed on this kernel only (`fact_zleader.py`). How common
  `pthread_exit`-in-`main` programs are was not measured.
- **Processes reached.**
  - H1, H2, H3, H9: the real keeper (`repo/tools/host_keeper.py`, started by `he.run`), the command, and the supervisor
    (the probe, or the probe's child in H2).
  - H1-attribution, H4, H5, H6, H7: only the probe process, playing the keeper or the supervisor at the function seam
    (as the project's own R-tests do).
- **Root, inside user namespaces.** Permission-dependent behaviour (EPERM from a real setuid member) was not
  observable.
- **No gate.** The project's own suites (`tools/test_watchdog_crash.py` and others) were not run, so there is no
  baseline failure set for them. This was not asked for; each run would need containment, and only one suite may run
  at a time.
- **Containment.** PID namespaces with `--kill-child`, not a cgroup. After the runs, `ps` showed no leftover probe
  process.
- **Base reconstruction.** The base code comes from reversing `change.diff` on the snapshot, not from a fetched base
  commit. No history, PR conversation, reviews or the withheld ADR-0006 were read.
- **Repeats.** H1-H4 repros were run 3 times each, all failing (all controls passed in their single runs). H5, H6, H7
  and H9 were run once each, with their controls.
