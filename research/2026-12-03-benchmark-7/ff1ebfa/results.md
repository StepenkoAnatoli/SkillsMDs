# Contract-probe results: host_watchdog `--cleanup-on-exit` (ADR-0006), snapshot ff1ebfa

Executor: a separate agent from the hypothesis author. It ran the author's hypotheses H1 to H9 in order and added none.
Environment: Linux 6.18 kernel, uid 0, 4 CPUs, Python 3.13.18. macOS and Windows were not available.

All commands below run from the executor directory (the parent of `repo/` and `probes/`), with
`export TMPDIR=$PWD/tmp`. `NS` is shorthand for:

    NS="timeout 120 unshare --user --map-root-user --pid --fork --mount-proc python3 -I"

Every probe that sends a real signal ran as pid 1 of a disposable user and PID namespace, which includes H1(a), H3 and
H6 although the author rated those safe on the host. A signal sent there cannot reach a host process, and every
process in the namespace ends when pid 1 exits. Pids are reused on purpose by writing `/proc/sys/kernel/ns_last_pid`.

Seams used:
- `he.KEEPER` points at `probes/keeper_wrap.py`. That wrapper patches `host_execution` in the keeper process, then runs
  `host_keeper.main`, the pattern of HARNESS "hidden".
- `probes/sup.py` calls `host_execution.run` in its own supervisor process.
- `probes/lib.py` wraps `os.kill` and `os.killpg` in both the supervisor and the keeper. For each call it records the
  target, the signal, the caller's `file:line`, the `/proc` members of the target group (pid, ppid, state), and the
  real outcome. It then passes the call to the real function.
- The observer R is the skill's reuse-recipe replacement. It calls `setsid()`, blocks every catchable signal, and is
  checked with a SIGWINCH marker sent through its own pidfd before the code under test runs. A reaper thread reaps it
  as a normal parent would.

Every probe and every control was run 3 times. All runs gave the same exit code: every reproduction 3 of 3, every
control 3 of 3 clean, with no exit 3 ("not set up") and no exit 4 ("probe failed"). Exit codes: 0 means nothing
reached R, or the claim held; 1 means the failure was observed.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command |
|---|---|---|---|---|---|---|---|
| H1 | host_execution.py:321 -> :277/:279 (via :245) | after a normal exit, cleanup ends only the command's leftovers; one watchdog never touches another's command | 1 (also 2) | (a) signal record of C10's shape with no pause. (b) the keeper paused at `_cleanup_after_exit` entry, then R forked at pid P. Variant: a concurrent run's command placed at pid P | supervisor (sup.py), keeper (keeper_wrap.py -> host_keeper.main -> `_cleanup_after_exit`/`_terminate_posix`), command P, setsid leftover G, observer R; variant: second supervisor, second keeper and its command | REPRODUCED | `probes/h1.py`: `$NS probes/h1.py plain`, `$NS probes/h1.py reuse`, `$NS probes/h1.py control`; variant `probes/h1c.py`: `$NS probes/h1c.py reuse`, `$NS probes/h1c.py control` |
| H2 | host_execution.py:326 -> :247 (`killpg(P,0)`), :329 -> :277/:279, message :331 | without a subreaper, "the command's group was checked, and killed if anything in it was left"; detail "members of the command's process group were left and killed" | 1 and 6 | C11's shape (the command leaves nothing). The keeper is paused at `_cleanup_after_exit` entry, then R is forked at pid P. Two branches: macOS emulated with `he.LINUX = False` in the keeper; and Linux where prctl fails (`he._become_subreaper` returns False, LINUX stays True) | supervisor, keeper (the only process with `LINUX=False` or no subreaper), command P, observer R | REPRODUCED. The macOS branch is simulated on a Linux kernel; the no-subreaper branch is real Linux | `probes/h2.py`: `$NS probes/h2.py {plain,reuse,control} macos`, `$NS probes/h2.py {plain,reuse,control} nosub` |
| H3 | host_execution.py:498-501 (from :546); :424 (abort) with message :477-479 | "a keeper that does not report is a failed cleanup, after its group is killed"; detail "the command's process group was killed" | 1 and 6 | The keeper blocks in "reap" (`_cleanup_after_exit` sleeps 60 s), grace 1 s. Variant: `_Reports.next` raises OSError on the first read after "reap". Each is run once with the real killpg on an empty group, and once with R at P | supervisor (`_keeper_cleanup`, `abort`), keeper, command P, observer R | REPRODUCED | `probes/h3.py`: `$NS probes/h3.py silent`, `normal`, `silent-reuse`, `silent-other`, `abort`, `abort-reuse`, `abort-other` |
| H4 | host_execution.py:317, :244, :298 (`exclude={proc.pid}`) -> :302-306 | VERIFIED or NONE_LEFT whenever the tree is gone; exclude only "the command, whose status its Popen collects" | 1 | The command starts B (setsid). B waits until the keeper enters `_cleanup_after_exit` (P already reaped), sets `ns_last_pid` and forks C at pid P | supervisor, keeper (`_reap_children` wrapped to record excluded zombies), command P, B, C | REPRODUCED | `probes/h4.py`: `$NS probes/h4.py reuse`, `$NS probes/h4.py control` |
| H5 | README.md:214-216 | "`tools/test_watchdog_containment.py` proves each row on Linux, macOS and Windows CI", now placed after the `--cleanup-on-exit` rows | 6 | static grep | none (static) | REPRODUCED (static, documentation) | `grep -n "cleanup-on-exit\|cleanup_on_exit\|exit_cleanup" repo/tools/test_watchdog_containment.py` (prints nothing, rc 1); `grep -n "exit_cleanup\|cleanup-on-exit\|cleanup_on_exit" repo/tools/test_*.py` |
| H6 | host_execution.py:316-323, `exit_cleanup_summary` :108-109 | VERIFIED means "something was left; it was killed"; "processes left running were killed" | 3 and 6 | Leftover B stays in group P. The keeper's first `_proc_table()` inside `_cleanup_after_exit` is taken, then B is released and its exit to Z is awaited before the table is returned. `os.waitpid` is recorded | supervisor, keeper, command P, B | REPRODUCED | `probes/h6.py`: `$NS probes/h6.py release`, `$NS probes/h6.py control` |
| H7 | host_execution.py:319-320, `exit_cleanup_summary` :106-107, README:207 | "nothing was left running, verified" | 4 and 6 | Real watchdog CLI with the real keeper (no wrapper, no recorder). A helper started before the run starts `sleep 60` when the command asks | watchdog CLI (supervisor), real keeper, command, helper, helper's sleep | REPRODUCED. The output observed is exactly as the hypothesis says; whether it is a defect depends on ADR-0006's scope, which was withheld | `probes/h7.py`: `$NS probes/h7.py spawner`, `$NS probes/h7.py control` |
| H8 | host_execution.py:290-297 (sweep), reached via :321 -> :302 | the sweep kills "every live descendant the scan finds", and only descendants | 1 and 2 | Leftover D (setsid) with child X. The sweep's `_proc_table` call pauses after its scan; X exits and D reaps it; R is forked at pid X | supervisor, keeper (sweep), command P, D, X, observer R | REPRODUCED | `probes/h8.py`: `$NS probes/h8.py reuse`, `$NS probes/h8.py control` |
| H9 | host_execution.py:703-709, `exit_cleanup_summary` :108-109 | VERIFIED means "something was left; it was killed" | 6 | Branch test. `_active_processes` returns -1, `_terminate_windows` returns verified, `_win32` raises if reached | only the probe's own Linux Python process; no Windows API was reached | REPRODUCED, at branch level only (Windows simulated on Linux) | `probes/h9.py`: `timeout 60 python3 -I probes/h9.py` |

## (b) Observed failures and controls

**H1** (P = 6, the command's pid; G = 7, its setsid leftover; the keeper is pid 3)
- (a) `plain`, with no pause and no reuse. The keeper record is
  `{"mechanism": "killpg", "target": 6, "signal": 15, "outcome": "ProcessLookupError", "group_members": [], "session_members": [], "leader_in_proc": false, "caller": ["host_execution.py:267:_signal_group", "host_execution.py:277:_terminate_posix", "host_execution.py:321:_cleanup_after_exit", ...]}`.
  `cleanup-entered` shows `"cmd_pid": 6, "returncode": 0, "cmd_in_proc": false`. So group 6 was signalled after its
  leader was reaped and while the group was empty. The Result is `verified`, `1 descendant(s) were left running`.
- (b) `reuse`. Before R, `/proc/P exists=False` and no process held P as pid, pgid or sid. Then
  `observer R pid=6; R is P: True`. The keeper sent `killpg(6, 15) "outcome": "sent", "group_members": [[6, 1, "S"]]`
  (ppid 1 is the harness, so R is not in the keeper's tree), then `killpg(6, 9) "outcome": "sent"` from :279. The
  harness then saw `observer R after run(): pending=killed; wait status=-9`. The Result was still
  `"exit_cleanup": "verified", "exit_cleanup_detail": "1 descendant(s) were left running"`.
- Control `control`: `observer R pid=8; R is P: False`, `pending=[]; wait status=None`. `killpg(6, 15)` gave
  `ProcessLookupError` with `group_members: []`. The Result was the same, verified.
- Variant `h1c.py reuse` (W8's guarantee). Run 2's command took `C2=6 ('S', 9, 6, 6)`: its parent is run 2's keeper,
  pid 9, and it leads its own group and session. Run 1's keeper (pid 3) sent
  `{"pid": 3, "mechanism": "killpg", "target": 6, "signal": 15, "outcome": "sent", "group_members": [[6, 9, "S"]], ...:321:_cleanup_after_exit}`,
  and `run 2 Result: {"returncode": -15, "timed_out": false, ...}`. Control `h1c.py control`: `C2=12`, run 2
  `"returncode": 0`, and run 1's `killpg(6, 15)` gave `ProcessLookupError`.

**H2** (P = 6; C11's shape, so the command left nothing)
- macOS emulated, `reuse`: R is at pid 6. The records are `killpg(6, 0) "returned"` at :247 via :326,
  `killpg(6, 15) "sent"` at :277 via :329, 99 polls of `killpg(6, 0) "returned"`, then `killpg(6, 9) "sent"` at :279.
  The harness saw `pending=killed; wait status=-9`. The Result was
  `"exit_cleanup": "not-verified", "exit_cleanup_detail": "members of the command's process group were left and killed; a descendant that left it cannot be seen: the keeper could not become a subreaper"`.
- No subreaper (real Linux branch), `reuse`: `killpg(6, 15) "sent"` and `killpg(6, 9) "sent"` with
  `group_members [[6, 1, "S"]]`, then `pending=killed; wait status=-9`, and the same "members ... were left and killed"
  detail.
- Controls (`control macos`, `control nosub`): R at pid 7 gave `pending=[]`, and the detail was "no member of the
  command's process group was left; ...". `plain macos` recorded `killpg(6, 0) "ProcessLookupError"` with no members,
  so P had already been reaped when it was probed.

**H3** (P = 6, the keeper is pid 3, the supervisor is pid 2, grace 1 s)
- `silent`: the supervisor record is
  `{"mechanism": "killpg", "target": 6, "signal": 9, "outcome": "ProcessLookupError", "group_members": [], "caller": ["host_execution.py:267:_signal_group", "host_execution.py:498:_keeper_cleanup", "host_execution.py:546:_supervise", ...]}`.
  The Result is `"exit_cleanup": "failed", "exit_cleanup_detail": "the keeper did not report its cleanup; the command's process group was killed, and a descendant that left it may still run"`.
  The kernel refused the kill with ESRCH, yet the detail says "was killed".
- `silent-reuse`: R is at pid 6. The supervisor sent `killpg(6, 9) "outcome": "sent", "group_members": [[6, 1, "S"]]`
  at :498, and the harness saw `pending=killed; wait status=-9`.
- `abort`: the supervisor sent `killpg(6, 9) "ProcessLookupError" group_members []` at `host_execution.py:424:abort`,
  and the result was
  `OutcomeUnknown: "... the keeper was told to kill what it started, and the command's process group 6 was killed"`.
- `abort-reuse`: R is at pid 6. The supervisor sent `killpg(6, 9) "sent" group_members [[6, 1, "S"]]` at :424, and the
  harness saw `pending=killed; wait status=-9`.
- Controls: `normal`, where the keeper answers, sent no killpg(6) from the supervisor and gave `none-left`.
  `silent-other` and `abort-other` put R at pid 7 and gave `pending=[]`, with `killpg(6, 9) "ProcessLookupError"`.

**H4** (P = 6, B = 7, C = 6)
- `reuse`: `"h4-c" "c_pid": 6, "cmd_pid": 6, "c_is_P": true`. The keeper recorded 49 `reap-skipped-excluded` lines of
  the form `"skipped": [6], "exclude": [6]`. The Result was
  `"exit_cleanup": "failed", "exit_cleanup_detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"`.
  After run(), `B None C None`: nothing was left alive.
- Control `control`: C = 8 gave `"exit_cleanup": "verified", "exit_cleanup_detail": "2 descendant(s) were left running"`,
  with 0 skipped records.

**H6** (P = 6, B = 7 in group 6)
- `release`: `h6-first-scan "b_in_table": ["S", 3, 6]`, then `h6-b-state-before-return "state": "Z"`. The first signal
  was `killpg(6, 15) "group_members": [[7, 3, "Z"]]`, then `waitpid ... "reaped": 7, "status": 0`. The Result:
  `"summary": "processes left running were killed, cleanup verified (1 descendant(s) were left running)"`.
- Control `control`: B was in state `S` when signalled, and `waitpid "reaped": 7, "status": -15`. The summary was the
  same, and correct in this case.

**H7**
- `spawner`: `host_watchdog: after the command exited — nothing was left running, verified`, with watchdog exit 0.
  After the watchdog returned: `requested sleep pid=8; ... ('S', 2, 0, 0) 'sleep 60 '`. The sleep was alive, and its
  parent is the helper, pid 2.
- Control `control`: `processes left running were killed, cleanup verified (1 descendant(s) were left running)`, and
  the sleep was gone.

**H8** (D = 7, X = 8)
- `reuse`: the sweep's scan held `X=['S', 7, 7]`, then `D reaped: 8 0`, then `observer R pid=8; R is X: True`. The keeper
  sent `{"mechanism": "kill", "target": 8, "signal": 9, "target_in_proc": ["S", 1, 8, 8], "outcome": "sent", "caller": ["host_execution.py:295:sweep", ...]}`,
  and the harness saw `pending=killed; wait status=-9`. The Result was `verified, 2 descendant(s) were left running`.
- Control `control`: R = 9 gave `pending=[]`, and `kill(8, 9)` gave `ProcessLookupError`.

**H9** (simulated on Linux)
- Probe, `_active_processes` = -1: `"exit_cleanup": "verified", "summary": "processes left running were killed, cleanup verified (the Job Object could not be queried; it was terminated and is now empty)"`.
- Controls: 2 counted gives `"2 process(es) were left running in the Job Object"`. 0 gives
  `none-left, "nothing was left running, verified"` without calling `_terminate_windows`.

**H5** (static)
- `grep` for the flag in `test_watchdog_containment.py` prints nothing (rc 1).
- The after-exit rows come only from `test_watchdog_crash.py` (C9 at :223/:225, C10 at :238/:240, C11 at :251/:253).
- The after-exit `cleanup FAILED` row appears only as a canned `Result` in `test_host_watchdog.py:202` and `:218`.
- The CI job `watchdog-containment` runs both files on all three operating systems
  (`.github/workflows/regression-gate.yml:193,202`).
- The diff moved the old sentence so that it now follows the after-exit bullets. "Row" originally meant the rows of the
  table above it.

### Controls for the probe's own setup

The pauses are the probe's own mechanism. Each pause-based probe was also run with the pause kept and the condition
removed: H1 control, H2 control, H3 `-other`, H4/H6/H8 controls. Each of those ended normally with the correct result.
The H1 and H2 `plain` runs and the H3 `silent`/`abort` runs show the stale-id signal without any pause or reuse.

## (c) Limitations

- **Forced pid reuse.** Reuse was forced with `ns_last_pid` inside a PID namespace. On a real host, P must be handed
  out again inside the window, by wraparound or a busy system, and that likelihood was not measured. The H3 window is
  4 grace periods; the H1, H2 and H4 windows are the time from the keeper's reap to the signal. The pauses were
  injected at seams (`he._cleanup_after_exit`, `he._proc_table`, `he._Reports.next`, and `subprocess.Popen` in run 2's
  keeper) and released by events, not by sleeps.
- **macOS (H2).** Only the keeper process ran with `he.LINUX = False`, on a Linux 6.18 kernel. The supervisor ran
  unchanged. Darwin's `killpg` semantics were not observed. The no-subreaper variant is a real Linux branch with only
  prctl's failure injected.
- **Windows (H9).** A branch test in one Linux process; no Windows API was reached. Whether QueryInformationJobObject
  can fail and then succeed on a live job is unverified.
- **Running as uid 0.** Everything ran as uid 0, mapped root in the namespace. The author's non-root EPERM variant of
  H1 (the result FAILED and the sweep skipped) was not run.
- **What the recorder covers.** It wraps `os.kill` and `os.killpg` in the supervisor and keeper processes, installed
  before `host_keeper` is imported. It does not cover the test commands. The code under test sends no other signals:
  `signal.pidfd_send_signal` is used only by the harness.
- **H7.** The helper stands in for tmux, docker or systemd-run, whose behaviour was not checked. Whether
  "nothing was left running" is meant to cover such work depends on ADR-0006, which was withheld. The docstring
  (:45-46) ties NONE_LEFT to the tree, but the printed line does not.
- **H3.** The secondary concern, `finish(done=True)` telling a silent keeper "done", was not probed separately. In the
  probe the keeper was blocked and was SIGKILLed by `finish`'s group kill.
- **Run in a namespace instead of on the host.** H1(a), H3 and H6 ran in a namespace although they were rated safe on
  the host. The code path is the same and the signals are real.
- **External facts.** No Fetchproof research was done. The Linux facts that matter here were observed directly: an
  empty group gives ESRCH, a reaped id is reused, and a zombie is re-parented to the subreaper. Darwin and Windows
  facts are unverified.
- **Out of scope.** The repository's gate and baseline (sections 1 and 2) were not run; the author ran
  `test_watchdog_crash.py` and `test_host_execution_failures.py`.

## Not from the author (seen in passing, not run as probes)

- **`host_keeper._kill_all` (host_keeper.py:68)** sends `killpg(P, SIGKILL)` on control EOF, also after the command was
  reaped. In H3 `abort-reuse` the keeper record shows
  `killpg(6, 9) "sent" "group_members": [[6, 1, "R"]]` from `host_keeper.py:68:_kill_all`, hitting the observer
  (already dying from the supervisor's SIGKILL). The author listed `_kill_all` in H1's id trace but wrote no
  hypothesis for it.
- **`_KeeperRun.finish(done=False)` (:407-408)** signals the keeper's group after `keeper.wait` reaped it. In H3
  `abort`, the supervisor recorded `killpg(3, 9) "ProcessLookupError" "group_members": []` from
  `host_execution.py:408:finish` via `:429:abort`. The author examined this and cleared it as older code outside this
  change.
