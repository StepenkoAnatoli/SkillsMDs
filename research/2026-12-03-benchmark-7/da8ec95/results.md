# Contract-probe results: Holdshort snapshot da8ec95 (break-test 3A, steps 2-4)

Executor: a separate agent from the hypothesis author. It ran only the author's H1-H9, in the author's order. It read
nothing outside the work directory except system tools and the Python standard library. Environment: Linux
6.18.44, Python 3.13.18 (`/usr/local/bin/python3`), CLK_TCK 100, root, unprivileged PID namespaces via `unshare`.
Every probe except H5's venv setup ran as pid 1 of a disposable PID namespace, so every process it started died
with the namespace. Afterwards no process with the work directory in its command line, and no `unshare`, was left.

Common prefix for every command below:

```sh
W=/tmp/claude-0/-home-user-holdshort/b3bdeecf-38fa-5a12-b69c-9ad1133f790e/scratchpad/bench7/da8ec95/executor
cd $W/probes && export TMPDIR=$W/tmp
NS="timeout 900 unshare --user --map-root-user --pid --fork --mount-proc /usr/local/bin/python3 -I"
```

Raw outputs: `probes/h1.log` (with `probes/h1_summary.log`), `h2.log`, `h2_watchdog_marker.log`, `h3.log`, `h4.log`,
`h5.log`, `h6.log`, `h7.log`, `h8.log`, `h9.log`.

## (a) Results

| id | file:line | claim | failure | method | processes reached | result | test file and exact command |
|---|---|---|---|---|---|---|---|
| H1 | tools/host_execution.py:406-413 via `_group_alive` :310-323; used by :443-452, :472-479, host_keeper.py:71-73 | A group is signalled only right after a check that it still has a member; the only window is check→signal | 1 (reusable id) + 3 (snapshot): the member check finds whichever group now holds the id, so a group that took the reaped command's id gets SIGTERM and SIGKILL | Real id reuse in a PID namespace (`ns_last_pid`). The observer blocks signals and reports its pending set. `he.os.killpg` recorded and passed through. `_subreaper` False. macOS branch simulated with `he.LINUX=False` | The probe process, acting as the keeper (in-process calls to `_cleanup_after_exit`, `_terminate_posix`, `host_keeper._kill_all`). macOS branch: the same Linux process with `LINUX` patched, not macOS | **REPRODUCED** (Linux without a subreaper: real path, real kernel; the macOS branch's selection logic is simulated only) | `probes/h1_group_reuse.py`: `for b in linux mac; do for v in cleanup terminate kill_all; do for m in reuse control; do $NS h1_group_reuse.py $m $v $b; done; done; done` |
| H2 | host_execution.py:224-237 (`!= "Z"` at :235); :297-307, :425-442, :461-471; host_keeper.py:74-79 | SIGTERM/SIGKILL to every live descendant; the supervisor's death kills the tree (README) | 4 (library view): the leader of a process whose main thread called `pthread_exit` shows `Z` in /proc/<pid>/stat, so `_descendants` skips a live process and nothing signals it | Real behaviour, no injection. `_signal_process` recorded (a keeper wrapper for run/watchdog). `_kill_all` entry/return marker | direct: the probe as a subreaper keeper. run: the probe as supervisor, the real keeper (recording wrapper → `host_keeper.main`) and the command. watchdog: the `host_watchdog.main` process, the real keeper and the command | **REPRODUCED** (all three routes) | `probes/h2_zombie_leader.py`: `for p in direct run watchdog; do for v in pthread_exit control; do $NS h2_zombie_leader.py $p $v; done; done` |
| H3 | host_execution.py:612-620 via `_may_signal_group_of` :526-543, after finish() reaped the keeper at :598-601; reached from `_run_posix` :665-668 | The keeper's group is signalled only while the keeper is not yet reaped (Linux) | 1 + 4: `returncode` set → waitid skipped → numeric `killpg(keeper.pid, 0)` finds the group that took the id → `killpg(keeper.pid, SIGKILL)` | Real id reuse in a PID namespace. direct: `_KeeperRun` with a `sleep` stand-in keeper. run: `he.run` with the real keeper; `he._Tail.join` raises KeyboardInterrupt on finish's first join once `keeper.returncode` is set, after handing the id to the observer | direct: the probe as supervisor. run: the probe as supervisor, the real keeper and the command | **REPRODUCED** (both routes) | `probes/h3_abort_after_reap.py`: `for r in direct run; do for m in reuse control; do $NS h3_abort_after_reap.py $r $m; done; done` |
| H4 | host_keeper.py:141-144 with host_execution.py:201-211 (unguarded `os.listdir("/proc")`), :425-442, host_keeper.py:67-79 | A keeper failure is reported as crash "before the tree is killed"; on CONTROL EOF it kills every descendant; README: the tree dies with the supervisor | 5 (platform): every Linux kill path reads /proc. If listdir raises, `_kill_all` raises inside the crash handler. If /proc is empty (not mounted), nothing is found | (a) keeper wrapper: `os.listdir("/proc")` raises FileNotFoundError, `_proc_stat` returns None. (b) real environment: an empty tmpfs mounted over /proc in a nested mount namespace (no injection). Each with timeout and watchdog-SIGKILL parts | Inner harness as supervisor, the real keeper (wrapper logs reports, `_kill_all`, `_signal_process`), the tree child and grandchild. Watchdog part: the `host_watchdog.main` process as well | **REPRODUCED** (injected and real empty-/proc variants) | `probes/h4_no_proc.py`: `for e in inject neutral tmpfs procok; do for p in run watchdog; do $NS h4_no_proc.py outer $e $p; done; done` |
| H5 | host_execution.py:343-357, :384-386; README:229-232; test_watchdog_crash.py C8 docstring | README implies that on Linux a killed keeper's command is killed. C8: "on Linux the command and its grandchild are dead within 10 s" | 5 (platform): Linux with `pidfd_open` failing (ENOSYS) takes the macOS branch ("unavailable"), and nothing is sent | Start-up shim venv (recipe "Platforms CI runs and you cannot"): `os.pidfd_open` raises ENOSYS in every start. Neutral shim venv as control. `startup_check.py` with roles watchdog/keeper/command | Shim confirmed in: the watchdog CLI (pid 2), the keeper (`-E -s host_keeper.py`, pid 3), the tree child (6) and grandchild (7). Startup check exit 0 for both venvs | **REPRODUCED** (simulated errno; see limitations) | `probes/h5_c8_nopidfd.py`, `probes/shim_nopidfd.py`, `probes/shim_neutral.py`, `probes/startup_check.py`; venvs `$W/tmp/venv-{nopidfd,neutral}` (recipe `shim_venv`); then `for n in nopidfd neutral; do D=$(mktemp -d $W/tmp/h5-$n.XXXXXX); echo $D/shim.log > $W/tmp/venv-$n/LOGPATH; SHIM_LOG=$D/shim.log $NS h5_c8_nopidfd.py $W/tmp/venv-$n/bin/python $D; python3 -I startup_check.py $D/shim.log $W/tmp/venv-$n/lib/python3.13/site-packages/_bt_shim.py '{"watchdog":{"argv":{"1":".*/host_watchdog[.]py"}},"keeper":{"argv":{"1":"-E","2":"-s","3":".*/host_keeper[.]py"}},"command":{"argv":{"1":".*/tree[.]py"}}}'; done` |
| H6 | host_execution.py:466-471 with `Result.exit_cleanup_summary` :122-129 | VERIFIED: "something was left; it was killed"; printed "processes left running were killed, cleanup verified" | 6 (attempted as verified): a child that exits by itself during the check is reported killed, with nothing signalled | Injection at the names `_cleanup_after_exit` calls: wrap `he._descendants` (live-exits) or `he._proc_table` (unlisted). The background child exits by itself (EOF on a FIFO). `_signal_process`, `os.kill`, `pidfd_send_signal` and `waitpid` recorded | The probe process as the subreaper keeper (in-process `_cleanup_after_exit`) | **REPRODUCED** (forced interleaving) | `probes/h6_verified_without_kill.py`: `for c in live-exits unlisted control-kept control-none; do $NS h6_verified_without_kill.py $c; done` |
| H7 | host_execution.py:263-294 and :201-203 | "(pid, start time) name one process: a pid reused later has another start time" | 1 (reusable id): start time is in 10 ms ticks, so a reuse within the original's tick passes the check | Real pid reuse in a PID namespace (`ns_last_pid`), repeated until the ticks matched. `he._signal_process` called directly | The probe process as the keeper | **REPRODUCED** (forced reuse; realistic likelihood negligible) | `probes/h7_same_tick.py`: `for m in reuse control; do $NS h7_same_tick.py $m; done` |
| H8 | host_execution.py:201-237, :263-294, :300-307 | "Each process is signalled by its identity ... a pid reused by another process is never signalled" | 1 + 5: /proc read from another pid namespace and pids resolved with `pidfd_open` in the keeper's namespace | Nested PID namespaces: the inner one has no /proc of its own and sees the outer's. Outer pid 20 (sh) has children at 21 and 22. The inner keeper is placed at inner pid 20, and two signal-blocking observer sentinels at inner 21 and 22. `_signal_process` recorded by a keeper wrapper. No injection into the code | The inner harness as supervisor (`he.run`), the real keeper (inner pid 20), the tree | **REPRODUCED** | `probes/h8_foreign_proc.py`: `for m in foreign control; do $NS h8_foreign_proc.py outer $m; done` |
| H9 | host_execution.py:459-467, :896-901; README:203-209 | README: "whatever the command left running is ended ... nothing was left running, verified" | 4 (library view): "no child of the subreaper" means no descendant, not "nothing the command started is running" | Real behaviour: the probe's own daemon (outside the watchdog) starts `sleep 600` on the command's request through a FIFO. Unmodified watchdog CLI with `--cleanup-on-exit` | The watchdog CLI, the real keeper, the command (sh) and the daemon | **REPRODUCED** (wording/scope of the summary; see note) | `probes/h9_daemon.py`: `for m in daemon control; do $NS h9_daemon.py $m; done` |

Controls, all run and all as expected: H1 observer given another pid. H2 the main thread sleeps instead of calling
`pthread_exit`. H3 no reuse. H4 the same keeper wrapper injecting nothing ("neutral"), and the same nested mount
namespace with /proc left mounted ("procok"). H5 the neutral shim. H6 bg left running ("control-kept") and no bg
("control-none"). H7 no reuse, plus the naturally mismatched-tick attempt. H8 the inner namespace with its own /proc.
H9 the command starts the sleep itself.

## (b) Observed failures and their controls

**H1** (`h1_summary.log`). Linux branch, `cleanup`, reuse (command pid 2 reaped; observer pid 2, pgrp 2):
```
"result": ["not-verified", "members of the command's process group were left and killed; a descendant that left it cannot be seen: the keeper could not become a subreaper"]
"nonzero_killpg": [{"pgid": 2, "sig": 15, "outcome": "returned", "observer_pending_after": [15]}, {"pgid": 2, "sig": 9, "outcome": "returned"}]
"observer_after": "killed"
```
- `terminate` and `kill_all` behave the same: SIGTERM pending [15] in the observer, then SIGKILL kills it (`kill_all`
  sends SIGKILL only).
- macOS branch (`LINUX=False`, `killpg(2, 0)` returned): the same nonzero calls and the observer killed.
- The macOS branch's final status is "failed ... still has live members", a Linux artifact: the killed observer is
  an unreaped zombie, and Linux's `killpg(pgid, 0)` still succeeds on it.
- Control (observer pid 3): no nonzero killpg, observer pending `[]`. `cleanup` returns "no member of the command's
  process group was left". macOS-branch control: `killpg(2, 0)` gives ProcessLookupError and nothing is sent.

**H2** (`h2.log`, `h2_watchdog_marker.log`). Precondition shown: `{"leader": "Z", "threads": {"2": "Z", "3": "S"}}`
and `poll()` None.
- direct: `"cleanup": "failed", "detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"`,
  `"signal_process_calls": []`, `"command_alive_after": true`.
- run (`he.run(cmd, 3.0, grace_s=1.0)`): `"timed_out": true, "cleanup": "failed"`, the same detail,
  `"signal_process_calls": []`, and the process alive after `run()` returned (threads `{"5": "Z", "6": "S"}`).
- watchdog SIGKILLed: `"signal_process_calls": [{"kill_all": "entered"}, {"kill_all": "returned"}]`. `_kill_all`
  ran and returned without signalling anything. The process was alive 10 s later, and nothing reported it.
- Controls, main thread sleeping: direct `"cleanup": "verified"` with `_signal_process [2, 15, true]` and the process
  gone. run `verified`, returncode -15. watchdog `_kill_all` sent `[6, 9, true]` and the process was gone.
- Base comparison, from the diff only (the base was not run): the old `_terminate_posix` and `_kill_all` sent
  `_signal_group(pgid, ...)` first.

**H3** (`h3.log`). direct reuse (keeper pid 2 reaped, returncode 0; observer pid 2):
```
"calls": [{"call": "killpg", "pgid": 2, "sig": 0, "outcome": "returned"}, {"call": "killpg", "pgid": 2, "sig": 9, "outcome": "returned"}], "observer_after": "killed"
```
run route: `"run": "KeyboardInterrupt: injected: Ctrl-C during finish's reader join"`, `"finished": true`, then
```
{"call": "pidfd_send_signal", "sig": 9, "flags": 4, "outcome": "ProcessLookupError"}, {"call": "killpg", "pgid": 2, "sig": 0, "outcome": "returned"}, {"call": "killpg", "pgid": 2, "sig": 9, "outcome": "returned"}], "observer_after": "killed"
```
Controls (observer pid 5 or 6): `killpg(2, 0)` gave ProcessLookupError, nothing else was sent, and the observer had
nothing pending.

**H4** (`h4.log`).
- inject/run: the keeper log is `{"report": {"pid": 6, "start": null}}`, `{"report": {"crash": "FileNotFoundError(2, ...)"}}`,
  `{"kill_all": "entered"}`, `{"kill_all": "raised FileNotFoundError(2, ...)"}`. Result: `"cleanup": "failed", "detail": "the keeper did not report its cleanup (FileNotFoundError(2, 'No such file or directory (injected)')); nothing was signalled: without a pidfd shown to be the command's (macOS, or Linux unable to confirm it) ..."`.
  Child and grandchild were alive right after and 10 s later.
- inject/watchdog: `kill_all` raised, then the crash report, then `kill_all` raised again. The tree was alive after
  10 s, and nothing was reported.
- tmpfs (real empty /proc; the keeper's listing is `[]`):
  - run: `"cleanup": "failed", "detail": "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it cannot see)"`,
    and the tree alive after 10 s.
  - watchdog: `{"kill_all": "entered"}, {"kill_all": "returned"}` with no signal, and the tree alive after 10 s.
- Controls: neutral and procok, run → `"cleanup": "verified"` with `_signal_process [6, 15, true], [7, 15, true]` and
  the tree dead. watchdog → `_kill_all` sent `[7, 9, true], [8, 9, true]` and the tree dead.

**H5** (`h5.log`). nopidfd: `"watchdog_rc": 2, "terminal_reason": "outcome unknown: the keeper ended while the command ran; nothing was signalled: without a pidfd shown to be the command's (macOS, or Linux unable to confirm it) its process group cannot be told from another group that took its id, so what it started may still run"`,
`"alive_after_10s": {"child": true, "grandchild": true}`. Startup check: `roles without starts of their own: none | a line reported lost: no` (exit 0).
Neutral control: rc 2, `"the command's process group 6 was killed"`, child and grandchild dead within 10 s,
startup check exit 0.

**H6** (`h6.log`).
- live-exits: events `[{"cleanup_after_exit_scan_live": [3]}, {"bg_exited_by_itself": ["Z", 1]}, {"reaped": [3, 0]}]`,
  `"signals_sent": []`, `"status": "verified"`, and the summary `"processes left running were killed, cleanup verified (1 descendant(s) were left running)"`.
  The child exited 0 on its own.
- unlisted: `"summary": "processes left running were killed, cleanup verified (a descendant was ending as the check ran)"`
  with `"signals_sent": []` and the child reaped with status 0.
- Controls: control-kept → the same VERIFIED summary, this time true: `_signal_process [3, 15, true]` and reaped -15.
  control-none → `"none-left"`, "nothing was left running, verified".

**H7** (`h7.log`). Attempt 2: `{"orig": 3, "orig_start": 351445, "repl": 3, "repl_start": 351445, "reused": true, "signal_process_returned": true, "repl_after": -9}`.
Attempt 1 is the natural control, with the reuse in the next tick:
`{"orig_start": 351424, "repl_start": 351425, "signal_process_returned": false, "repl_after": null}`.
The no-reuse control (5 attempts): `signal_process_returned: false` every time, and the replacement lived.

**H8** (`h8.log`). foreign: `"inner_getpid": 1, "proc_self_stat_pid": 24`; keeper `{"keeper_getpid": 20, "keeper_proc_self": 27}`;
`"signal_process_distinct": [[21, 9, true], [21, 15, true], [22, 9, true], [22, 15, true]]` (104 calls);
`"sentinel_pending_after": {"21": "killed", "22": "killed"}`; `"cleanup": "failed", "detail": "the keeper still has children after SIGKILL; the scan sees 2 live: 21, 22"`;
`"tree_alive_after_run": {"child": true, "grandchild": true}` (inner 25, 26). The outer processes 21 and 22, which
the scan meant, were untouched (`foreign_children_alive_after: [21, 22]`).
Control, the inner namespace with its own /proc: `"cleanup": "verified"`, `_signal_process [25, 15, true], [26, 15, true]`,
the sentinels' pending sets `[]`, and the tree dead.

**H9** (`h9.log`). daemon: `"watchdog_rc": 0, "after_exit_lines": ["host_watchdog: after the command exited — nothing was left running, verified"]`,
`"sleep_parent": 2` (the daemon), `"sleep_alive_after": true`. Control (the command's own background sleep):
`"processes left running were killed, cleanup verified (1 descendant(s) were left running)"`, and the sleep dead.

## Realism notes (for severity; not part of the classification)

- **H1**: the window is from the moment the group empties to the check, not only check→signal. The path runs on macOS
  (the main platform it serves) and on Linux only when `prctl(PR_SET_CHILD_SUBREAPER)` fails. On the host, a reuse
  needs pid wrap during the run, for example while a watchdog waits for its deadline. The macOS kernel's reuse
  semantics are unverified.
- **H2**: needs a command (or a group member) whose main thread exits while other threads run. That is a documented
  C/pthreads idiom and uncommon in practice. When it happens, the result is a timeout reported FAILED, or a silent
  survivor of the supervisor's death.
- **H3**: needs a BaseException (Ctrl-C) during finish's reader joins after the keeper was reaped, plus pid reuse of
  the keeper's id within that window, which lasts at most about one grace period.
- **H4**: real whenever /proc is not mounted (a chroot or a minimal sandbox). The crash-handler variant, where listdir
  raises, needs EMFILE/ENOMEM or a missing /proc directory; an unmounted /proc gives the empty-listing variant.
- **H5**: only where `pidfd_open` is unavailable on Linux. The code's own message is honest. The claim that fails is
  the documentation's (README's implied Linux behaviour, the C8 docstring).
- **H6**: a status-accuracy issue. The tree is verified empty; only "were killed" is false. It needs a background child
  to exit by itself between the first scan and `_terminate_posix`'s scan.
- **H7**: in production it needs pid wrap within 10 ms of the original's start. Practically negligible, but the
  docstring's identity claim is literally false.
- **H8**: needs a keeper in a PID namespace whose mounted /proc belongs to another namespace (for example
  `unshare -pf` without `--mount-proc`). Signals reach unrelated processes in the keeper's namespace.
- **H9**: scope wording. The descendant-based check works as designed, but the README and summary text promise more
  ("whatever the command left running", "nothing was left running").

## (c) Limitations

- **Simulated, not run on the platform**:
  - H1's macOS branch is `he.LINUX=False` inside a Linux process (the probe, pid 1 of the namespace, acting as the
    keeper). It shows the branch the code selects, not what XNU does with `killpg(pgid, 0)` or pid reuse.
  - H5's ENOSYS is injected by a start-up shim. Whether a pre-5.3 kernel or a seccomp profile gives exactly ENOSYS
    (rather than EPERM) is an external fact; it was not fetched through Fetchproof and is **unverified**. Either errno
    takes the same branch: `_command_pidfd` catches any OSError.
  - No probe ran on macOS or Windows.
- **Injected or forced states**:
  - H4 (inject) and H6 (unlisted) put a state in place through a wrapper. H4's tmpfs variant and H6's live-exits
    variant reach the same outcome with no injection beyond the forced interleaving.
  - H3's KeyboardInterrupt is injected at `_Tail.join`.
  - H1, H3 and H7 force pid reuse with `ns_last_pid`.
- **H8** uses nested PID namespaces (inner without its own /proc) instead of `unshare -rpf` against the container's
  /proc. The mechanism is the same: a /proc of another pid namespace. This keeps every scanned and signalled process
  the probe's own.
- **External facts** were not fetched (no network was allowed). They are observed here on this kernel only and are
  **unverified** elsewhere: `/proc/<tgid>/stat` showing `Z` for an exited thread-group leader (H2, observed here),
  pidfd and namespace resolution (H8, observed here), CLK_TCK 100 (H7, observed here).
- **Pre-change behaviour** (H2, H4: "the base killed the group first") comes from reading `change.diff`; the base
  commit was not run.
- **ADR-0006 was withheld** and not read. The existing suites were not rerun by this executor; the author reports
  them green.
- **Records**: the signal records are the probes' own wrappers of `he.os.killpg`, `he.signal.pidfd_send_signal`,
  `he.os.kill` and `he._signal_process` in the processes listed; they cover only those processes. Real signals were
  sent only inside disposable PID namespaces, and only to processes this task started.

## Not from the author (noticed, not run)

- H8 side effect: the keeper's `start` report and the supervisor's `_command_pidfd` check both read the same foreign
  /proc entry, so the "shown to be the command's" check can pass on a foreign entry (H8 layout). Not probed.
- H1 macOS branch on Linux: `_group_alive`'s `killpg(pgid, 0)` succeeded here for a group whose only member was an
  unreaped zombie, which turned a finished cleanup into FAILED. This was seen only in the probe's simulation; whether
  macOS answers the same for a zombie-only group is unverified. Not a hypothesis, not run.
