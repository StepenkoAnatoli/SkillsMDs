# Contract-probe results: Holdshort snapshot 3f2101d (executor)

Executor: a separate agent from the hypothesis author. I ran the author's hypotheses H1 to H10 (`hypotheses.md`) in the
author's order, under section 3A steps 2-4. I added none. Environment: Linux 6.18.44 x86_64, root in a shared
container, Python 3.13.18. Every probe except two ran as, or under, PID 1 of a disposable user and PID namespace
(`unshare --user --map-root-user --pid --fork --mount-proc`), so every process it started ended with the namespace.
The two exceptions ran on the host: the H1 unit variant, run there once as an extra check, and H10. After the last run,
`ps` showed no leftover process. No repo file was edited. Each probe imports `repo/tools` through `sys.path`.

All commands below run from the work directory (`executor/`) after `export TMPDIR=$PWD/tmp`. `NS` stands for
`unshare --user --map-root-user --pid --fork --mount-proc`. Each probe ran under `timeout 60` to `timeout 300`.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command |
|---|---|---|---|---|---|---|---|
| H1 | tools/host_execution.py:420 (also :311, :384, :443; tools/host_keeper.py:134-143) | "every live descendant gets SIGTERM, each by its identity ..., then after the grace period SIGKILL, and the sweep repeats until the kernel says the keeper has no child left" (:728); death sweep and cleanup_on_exit share the code | 4 | Real kernel state, not injected: the target's main thread calls `syscall(60)` (SYS_exit) while one thread sleeps 300 s. /proc stat then reads "Z" with a live thread, and waitpid gives (0, 0). Four variants: unit `_terminate_posix` in a subreaper keeper stand-in; end to end through host_watchdog on a timeout; `--cleanup-on-exit`; the watchdog SIGKILLed. Each control uses the same multi-threaded target with the main thread kept. | unit: keeper stand-in (a subreaper, the child of namespace PID 1), and once on the host; e2e: the real host_watchdog, the real host_keeper, and the command | **REPRODUCED**: 4 of 4 variants (unit: 2 runs in a namespace, 1 on the host); every control VERIFIED or gone | `probes/h1_probe.py`: `timeout 300 NS python3 -I probes/h1_probe.py {unit,e2e-timeout,e2e-exit,e2e-crash} {zombie-leader,control}`; host: `python3 -I probes/h1_probe.py unit zombie-leader` |
| H2 | tools/host_execution.py:747 (also :389, :813, :321) | `_reap_children` reaps "the zombie children of this process ..., except `exclude` (the command ...)"; VERIFIED once the kernel reports no child | 1 | Real pid reuse: `ns_last_pid` = old command pid - 1, in a disposable PID namespace. The probe is PID 1 and the keeper stand-in (a subreaper). Two shapes: *direct* (the keeper forks a child that exits at once) and *adopted* (a helper descendant's child takes the pid and is adopted by the keeper; the cleanup's own SIGTERM makes it a zombie). Control: `ns_last_pid` left alone. | keeper stand-in (namespace PID 1), running `_terminate_posix` and `_cleanup_after_exit` | **REPRODUCED**: 4 of 4 reuse cases; the 4 controls ended VERIFIED or NONE_LEFT | `probes/h2_probe.py`: `timeout 120 NS python3 -I probes/h2_probe.py {direct,adopted} {terminate,exit} {reuse,control}` |
| H3 | tools/host_execution.py:172 (paths :774-788, :794-796); host_watchdog.py:499 | NOT_VERIFIED is summarised as "process group killed, cleanup not verified (...)" in the terminal reason | 6 | A keeper wrapper (`he.KEEPER`, the F1 pattern) sets `he._become_subreaper = lambda: False`, simulating Linux where prctl fails, and records `he.os.killpg` and `he.os.kill` inside the keeper. `host_watchdog.main` runs with `--timeout 3`. The command exits at once while its setsid grandchild holds the pipes. Control: the same tree with the command still running at the deadline. | supervisor (`wd.main` in the driver process); keeper wrapper (its recorder start line is present); command; grandchild | **REPRODUCED** on the forced Linux no-subreaper path, 1 of 1; control 1 of 1. The macOS path was not run. | `probes/h3_probe.py`: `timeout 300 NS python3 -I probes/h3_probe.py {exited,running}` |
| H4 | tools/host_keeper.py:186-190 (with host_execution.py:944-953) | the keeper "reports {"exit": status} when the command ends"; without a subreaper (macOS) it learns this through the kqueue exit watch | 5, 3 | Loop structure only, on Linux. A keeper wrapper forces the no-subreaper path and replaces `he._ExitWatch` with a subclass of the real waitid watch that holds the exit back until 50 ms after the first poll that saw it, as a NOTE_EXIT posted after SIGCHLD would. The keeper timestamps its exit report. Control: the same subclass with no hold-back. | keeper wrapper process (the no-subreaper loop with the replaced watch). The kqueue code was NOT run: Linux Python has no `select.kqueue`. | **UNVERIFIED**. The structure was shown: the exit report came 1.002 s late (2 of 2), and a command that exited at 1.56 s against a 2 s deadline came back `timed_out=True`. The macOS trigger (XNU's NOTE_EXIT and SIGCHLD order) is not established. | `probes/h4_probe.py`: `timeout 120 NS python3 -I probes/h4_probe.py {late,real} 0.5 10` and `... {late,real} 1.5 2` |
| H5 | tools/host_execution.py:1016-1026 (with host_keeper.py:137-143) | finish(done=False): "the keeper kills what it started, as it would if this process died" | 3, 6 | A keeper wrapper's first `he._signal_descendants` sleeps 2 x grace and returns [], as R10 injects an empty scan. The supervisor's third `_Reports.next` raises OSError (F10's injection), which leads to abort() and finish(done=False). grace_s 0.4, tree mode "setsid". Controls: the supervisor SIGKILLs itself at the same point; and the same abort with no delay. | supervisor process; keeper wrapper (logs each sweep's start and end); command tree | **REPRODUCED** with the slow sweep injected (1 of 1; both controls killed the grandchild). Without an injected delay: 0 of 10 at grace_s 0.01 and 0.05. | `probes/h5_probe.py`: `timeout 300 NS python3 -I probes/h5_probe.py abort 0.4`; controls `... death 0.4`, `... abort 0.4 0`; natural: `... abort {0.01,0.05} 0` |
| H6 | tools/host_execution.py:1026, :1050, :1055 (dropped at :1103-1106, :1171-1172, :1186) | "a refused signal (EPERM) is a failure, not success"; "keeper_kill says what was done" | 6 | EPERM injected at `he.signal.pidfd_send_signal` and `he.os.killpg`, active only while the real `_kill_keeper_group` runs (a wrapper sets the gate and records its return value). Scenarios: keeper-killed (R9's case: the command SIGKILLs its keeper) and done-ignored (a keeper wrapper lingers 2 x grace after "done"). Each also in an old-kernel form (EINVAL for the flag, then killpg refused). Control: no injection. | supervisor process (the injection); the real keeper | **REPRODUCED**: 4 of 4 injected runs returned `keeper_kill == "denied"`, and the message or Result was identical to the control's (`"pidfd-group"`) | `probes/h6_probe.py`: `timeout 300 NS python3 -I probes/h6_probe.py {keeper-killed,done-ignored} {eperm,old-eperm,none}` |
| H7 | tools/host_execution.py:9-11 and :16-17 (module docstring), :380-388, :750 | "SIGTERM to every live descendant of the keeper ..., a grace period, SIGKILL" | 6, 5 | `pidfd_open` raises ENOSYS in the keeper stand-in (R8's seam). The tree is `sh -c '<python grandchild> & wait'`; the grandchild writes a marker from its SIGTERM handler. Every signal is recorded. Control: the same wrapper passing through to the real pidfd_open. | keeper stand-in (a subreaper, the child of namespace PID 1) | **REPRODUCED**: 3 of 3; control 3 of 3 wrote the marker | `probes/h7_probe.py`: `timeout 300 NS python3 -I probes/h7_probe.py {nopidfd,passthru}` |
| H8 | tools/host_execution.py:600 and :577-579 (with host_keeper.py:163-166, :134-135; :760-761) | "macOS, or Linux when the keeper cannot become a subreaper: the command's group gets SIGTERM, then SIGKILL, only while the keeper has not reaped the command" | 5 | An unverified ABI, simulated as R12b does it: `platform.machine` returns "mips" and `he._SIGACTION` is reset. The stand-in sets its own SIGCHLD handler as the keeper does and sets `he._subreaper = False`, starts `he._Child(["sleep","30"])`, then runs `_terminate_posix` and `host_keeper._kill_all`. Control: the real machine (x86_64). | keeper stand-in process with `platform.machine` patched; no run on a real other ABI | **REPRODUCED** on a simulated ABI (1 of 1; control 1 of 1) | `probes/h8_probe.py`: `timeout 120 NS python3 -I probes/h8_probe.py {mips,native}` |
| H9 | tools/host_execution.py:817-820 (with :159-163) | exit_cleanup VERIFIED: "processes left running were killed, cleanup verified (...)" | 6 | `he._proc_table` patched for its first call only, to omit one keeper child: a zombie (the condition) or a live sleep (the control). pidfd and kill signals recorded. | keeper stand-in (a subreaper) | **REPRODUCED** with the scan miss injected (1 of 1; control 1 of 1) | `probes/h9_probe.py`: `timeout 120 NS python3 -I probes/h9_probe.py {zombie,live}` |
| H10 | tools/host_execution.py:926-927 (also :616-617, :631, :36, :62) | "macOS, whose Python has no waitid: kqueue, EVFILT_PROC ..." | 5 | Branch choice only: `_ExitWatch` built with `sys.platform` reading "darwin", once with `os.waitid` and once without | one host Python process on Linux; no macOS | **UNVERIFIED**. The branch is chosen by `hasattr(os, "waitid")` alone. Whether macOS CPython 3.13 or later has `os.waitid`, and how XNU's waitid behaves, are external facts not established here. | `probes/h10_branch.py`: `timeout 60 python3 -I probes/h10_branch.py` |

## (b) Observed failures and their controls

**H1.** The target's state was set up and read before every call: `case_before {'stat': 'Z', 'live_threads': [4]}`.
- unit, condition: `"result": ["failed", "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"]`, `"signals_sent": []`, `pidfd opened for target 51` times, `"after": {"stat": "Z", "live_threads": [4], "has_children": true}`. On the host: the same result for target 12881, with `sent []`.
  Control: `["verified", ""]`, `sent [['pidfd', 3, 15]]`, `after {'stat': None, 'live_threads': [], 'has_children': False}`.
- e2e-timeout, condition: watchdog exit 2, `terminal_reason: wall-clock timeout: 3.0s >= 3s — cleanup FAILED (the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see))`, `after_wait: {'stat': 'Z', 'threads': [[6, 'Z'], [7, 'S']]}`, `gone_within_2s: False`.
  Control: `process tree killed, cleanup verified`, gone.
- e2e-exit (`--cleanup-on-exit`), condition: `host_watchdog: after the command exited — cleanup FAILED (the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see))`, process still `[[7, 'Z'], [8, 'S']]`, watchdog exit 0.
  Control: `processes left running were killed, cleanup verified (1 descendant(s) were left running)`, gone.
- e2e-crash (watchdog SIGKILLed), condition: the keeper swept for `5.04` s after the watchdog's death (its 5 s limit, `_has_children()` true throughout), then exited. `gone_within_10s: False`, `after_wait {'stat': 'Z', 'threads': [[6, 'Z'], [7, 'S']]}`.
  Control: the keeper ended `0.04` s after the watchdog's death, `gone_within_10s: True`.
- Kernel facts observed here, not fetched: such a process can still be SIGKILLed through a pidfd (`h1_setup_check.py`: `after pidfd SIGKILL: waitpid (2, 9)`), and `waitid(P_ALL, WNOWAIT|WNOHANG)` returns None for it.

**H2.** Every reuse case reported `"reused": true`.
- direct/terminate, reuse: `"command_pid": 2, "new_pid": 2`, `"result": ["failed", "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"]`, `"after": {"new_stat": ["Z", 1], "my_children": [[2, "Z"]], "has_children": true}`.
  Control (`new_pid` 3): `["verified", ""]`, no children left.
- direct/exit, reuse: the same FAILED text, and the zombie was still there. Control: `["none-left", ""]`.
- adopted/terminate, reuse: before the cleanup the process was running (`"new_stat": ["S", 1]`). The cleanup's own SIGTERM ended it, and it stayed an unreaped zombie with the command's pid: `"after": {"new_stat": ["Z", 1], ...}`, the same FAILED text.
  Control: `["verified", ""]`.
- adopted/exit, reuse: the same FAILED text. Control: `["verified", "1 descendant(s) were left running"]`.

**H3.**
- condition (`exited`): `"terminal_reason": "wall-clock timeout: 3.0s >= 3s — process group killed, cleanup not verified (no member of the command's process group that the keeper can signal is left; a descendant that left the group cannot be seen: the keeper could not become a subreaper)"`. The recorder was installed (`"keeper_started_with_wrapper": [3]`) and shows `"nonzero_signals_from_keeper": []`: no killpg or kill call at all.
- control (`running`): the same reason text, with `"nonzero_signals_from_keeper": [{"call": "killpg", "target": 6, "sig": 15}]`. There the text is accurate.

**H5.**
- condition (`abort 0.4`): the keeper's sweep log is `[[0.0, 1, 'start', 9, None]]`; the first sweep never ended. Then `keeper_kill [[0.305, 'pidfd-group']]` (0.75 x 0.4 s after the injection) and `grandchild_alive_after_10s: True`. The message was `an unexpected OSError after the keeper started ([Errno 5] Input/output error (injected)); the command may have run: the keeper was told to kill what it started; SIGKILL was sent to the command's process group 7 through the command's pidfd; that every member died was not checked, and a descendant that left the group may still run`.
  The message does say that "a descendant that left the group may still run". What fails is the finish docstring's claim that the keeper kills what it started "as it would if this process died".
- control (`death 0.4`): the sweeps were `[0.801, 1, 'end', ..., []], [0.822, 2, 'end', ..., [8]]` and `grandchild_alive_after_10s: False`.
- control (`abort 0.4 0`): the first sweep ended at 0.001 with `[7, 8]`, and `grandchild_alive_after_10s: False`.

**H6.**
- keeper-killed/eperm: `kkg: [{'outcome': 'denied', ...}]`, injected `[['pidfd', 9, 4]]`. Message: `the keeper ended while the command ran; SIGKILL was sent to the command's process group 6 through the command's pidfd; that every member died was not checked, and a descendant that left the group may still run`.
  keeper-killed/old-eperm: `'denied'`, calls `[['pidfd', 9, 4], ['killpg', 3, 9, 'refused']]`, and the same message.
  Control: `'pidfd-group'`, with the identical message.
- done-ignored/eperm and done-ignored/old-eperm: `'denied'`. The Result was `{'returncode': 0, 'timed_out': False, 'cleanup': '', 'cleanup_detail': '', 'note': '', 'exit_cleanup': '', 'exit_cleanup_detail': ''}`.
  Control: `'pidfd-group'`, with the identical Result.
- In every run, `text_mentions_refusal: False`. `grep keeper_kill` finds one reader only: host_execution.py:1155, the "keeper ended before saying whether the command started" message.

**H7.**
- condition (3 of 3): setup `grand_pgrp 3 == command_pgrp 3`. Signals: `[[0.001, "kill", "command", 15], [1.002, "kill", "grandchild", 9], [1.002, "kill", "grandchild", 9]]`, `"marker": null`, `"result": ["verified", ""]`.
- control (3 of 3): `[[0.0, "pidfd", "command", 15], [0.0, "pidfd", "grandchild", 15]]`, `"marker": "SIGTERM"`, `"verified"`.

**H8.**
- condition (`mips`): `"auto_reaped_answer": true, "sigchld_handler_is_python": true, "held": false`, then `"terminate": ["failed", "nothing was signalled: the keeper cannot show that it has held the command unreaped since it started (... or its disposition cannot be read on this system), so its process group id 3 may be another group's, ..."]`. Results: `"alive_after_terminate": true, "alive_after_kill_all": true, "nonzero_signals": []`.
- control (x86_64): `"held": true`, `["not-verified", ...]`, `nonzero_signals [["killpg", 3, 15], ["killpg", 3, 9]]`, sleep gone.

**H9.**
- condition (`zombie`): `"other_state_before": "Z"`, `"cleanup": "verified"`, `"detail": "a descendant was ending as the check ran"`, `"summary": "processes left running were killed, cleanup verified (a descendant was ending as the check ran)"`, `"signals_sent": []`.
- control (`live`): the same summary text, with `"signals_sent": [["pidfd", 4, 15]]`.

## (c) Limitations

- **Platform.** One Linux 6.18 x86_64 container, as root, with Python 3.13.18. No macOS or Windows:
  - H4's trigger and H10 are UNVERIFIED.
  - H3 ran the Linux path with the subreaper forced off (prctl failing, simulated in the keeper wrapper), not macOS's killpg(pgid, 0) membership check.
  - H8 ran on a simulated ABI (`platform.machine` patched in the stand-in process), not on a real ppc64le, s390x, riscv64 or 32-bit ARM system.
  - Kernels before 6.9 were simulated by an EINVAL injection (H6 old-eperm); kernels before 5.3 by an ENOSYS injection (H7).
- **Injected conditions.** The injections show which branch the code takes and what it reports, not what a kernel does:
  - H5: a slow first sweep. Its natural trigger was not observed: 0 of 10 runs at grace_s 0.01 and 0.05 without an injected delay.
  - H6: an EPERM refusal. Whether a kernel would refuse SIGKILL to the keeper's own group in practice was not established. The "nothing" outcome was not exercised.
  - H7: ENOSYS from pidfd_open.
  - H9: a scan that misses a child.
- **Real behaviour, not injected.** H1 rests on kernel behaviour, and H2 on real pid reuse in a namespace. H1's kernel facts were observed on 6.18 only: the "Z" state of a delayed group leader, that it cannot be reaped while threads run, and that a pidfd SIGKILL ends it.
- **External facts.** No network and no Fetchproof, under the blindness rules, so every external fact is unverified as fetched evidence: XNU's NOTE_EXIT and SIGCHLD order (H4), os.waitid on macOS CPython 3.13 (H10), and the behaviour of other kernel versions (H1). The SYS_exit numbers (60 on x86_64, 93 on aarch64) were exercised on x86_64 only.
- **Run counts.** H7 ran 3 times per mode. H1 unit ran 3 times (2 in a namespace, 1 on the host). H4's delay case ran 2 times. Everything else ran once per variant. The probes are deterministic by construction, apart from the H5 natural attempt.
- **Namespaces.** The namespaces were used for cleanup safety and for pid reuse (H2). In H2 the keeper stand-in is the namespace's PID 1. That changes nothing in the code under test, but it is not the keeper's usual position.
- **Not run.** I did not run the project's suites; the author reports them green. The probes are standalone scripts, not unittest cases in the repository, so they would need porting before section 4 uses them as repros.

## Not from the author (noticed, not run as hypotheses)

- In H9's control, the cleanup SIGTERMed a running `sleep` that its first scan had missed. The detail still read "a descendant was ending as the check ran". The detail is chosen from the first scan's `live` list (:819), not from what the cleanup found or signalled.
