# Contract probes (break-test section 3A): `--cleanup-on-exit` (ADR-0006), snapshot ff1ebfa

**Who wrote the hypotheses:** the executing agent. No separate fresh-context reviewer was available, so the reviewer
and the executor are the same agent. The hypotheses were written in `hypotheses.md` before any probe ran.
**Inputs:** `repo/` (a git archive at the commit, with no history; ADR-0006 itself withheld), `change.diff`, and the
skill. No PR conversation, reviews or later commits were read.
**Environment:** Linux 6.18 container, root, Python 3.13.18 (`/usr/local/bin/python3`), pid_max 32768, 4 CPUs. Every
probe ran as pid 1 of its own disposable user+PID namespace (`unshare --user --map-root-user --pid --fork
--mount-proc`), so every process that received a signal was one the probe had started. No repo file was edited. The
probes import `repo/tools/host_execution.py` through `sys.path`; nothing was added to `repo/`.
**Baseline:** the four new or changed crash tests (C5, C9, C10, C11) pass on this commit inside a namespace:
`Ran 4 tests in 0.706s ... OK`.

## The mechanism behind H1, H2, H3 and H7

The keeper reaps the command as soon as it exits (`host_keeper.py:54-62`, `os.waitpid(-1, WNOHANG)` in its main loop)
and only then reports the exit (`:114-117`). The supervisor sends `reap` later still (`host_execution.py:546`), after
both output pipes have closed. From that moment the command's pid, which is also its process group id, belongs to
nobody, unless some process still in that group holds it. That is the case when the leftover called `setsid` (C10's
case) or when nothing was left. The new after-exit cleanup then signals that id anyway:
- `_terminate_posix`'s first act is `os.killpg(proc.pid, SIGTERM)` (`:277` -> `:267`);
- its liveness test `_group_alive` counts any process whose pgrp equals the id (`:245`), and SIGKILLs it (`:279`);
- the supervisor's fallback sends `killpg(pgid, SIGKILL)` (`:498`).

The skill's signal recorder, run on the project's own test C10, shows the precondition on every C10 run. The keeper
sends `killpg 6 SIGTERM` from `host_execution.py:267 <- :277 <- :321 <- host_keeper.py:141` to the command's group,
after the command was reaped (`child_state: not-our-child`). Only pid reuse is missing for that signal to reach another
process (`probes/rec/c10-rec.oy0MU3/signals`).

## (a) Results

| id | file:line | claim | reasoning failure(s) | method | result | test file and command |
|---|---|---|---|---|---|---|
| H1 | tools/host_execution.py:321 -> :277/:279 -> :267 (keeper, Linux subreaper branch) | "whatever the command left running is ended as a timeout ends it"; VERIFIED = "something was left; it was killed, and the tree is verified empty" (:42-47) | (1) reusable id taken as identity; (6) "verified" reported after signalling a group outside the tree | end to end through `host_execution.run(..., cleanup_on_exit=True)` with the real keeper; real pid reuse via `ns_last_pid` in a PID namespace; signal recorder for attribution | **REPRODUCED** | `probes/probe_e2e_reuse.py`: `unshare --user --map-root-user --pid --fork --mount-proc python3 -I probes/probe_e2e_reuse.py --flag on --reuse yes --keeper alive` |
| H2 | tools/host_execution.py:498 (supervisor fallback, reached from :546) | "a keeper that does not report is a failed cleanup, after its group is killed"; message "the command's process group was killed" (:485, :500) | (1) reusable id; (6) "was killed" said of an empty group | end to end; the keeper (the probe's own process) SIGKILLed after its exit report and before `reap`; real pid reuse; recorder | **REPRODUCED** | `probes/probe_e2e_reuse.py`: `... -I probes/probe_e2e_reuse.py --flag on --reuse yes --keeper killed` |
| H3a | tools/host_execution.py:326 -> :329 -> :277 (non-subreaper branch, Linux) | "the command's group was checked, and killed if anything in it was left"; detail "members of the command's process group were left and killed" (:48-49, :331) | (2) check then act; (1) reusable id; (6) detail claims members that were not there | direct call of `_cleanup_after_exit` as the keeper makes it, by a process that is not a subreaper (the state of a keeper whose prctl failed); real pid reuse; recorder | **REPRODUCED** | `probes/probe_nosubreaper.py`: `... -I probes/probe_nosubreaper.py --platform linux --reuse yes` |
| H3b | tools/host_execution.py:326 -> :247 (macOS branch: `killpg(pgid, 0)`) | same as H3a, on macOS | (5) platform semantics; (2) and (1) | same harness with `host_execution.LINUX` patched to False: the macOS branch's logic on a Linux kernel | **UNVERIFIED** (the branch logic fails the same way on Linux; no macOS run, and macOS pid reuse was not established) | `... -I probes/probe_nosubreaper.py --platform macos-sim --reuse yes` |
| H4 | tools/host_execution.py:319-324, :301-303 | NONE_LEFT or VERIFIED means the tree is empty when the result is returned | (3) snapshot taken as proof over time (a non-atomic /proc scan against a fork storm) | end to end; a leftover that left the group, ignores SIGTERM and forks a setsid child every 10 ms; every live process in the namespace listed after run() returns | **NO REPRODUCTION** (5 of 5, two sessions) | `probes/probe_e2e_misc.py`: `... -I probes/probe_e2e_misc.py --case storm --flag on` |
| H5 | tools/host_execution.py:51-53 | "a run that ends normally returns at most five grace periods after its deadline" | (3), (6) | end to end; timeout 3 s, grace 0.5 s, exit at 2.8 s, a group member ignoring SIGTERM | **NO REPRODUCTION** (3 of 3, two sessions) | `... -I probes/probe_e2e_misc.py --case timing --flag on` |
| H6 | README.md ("Linux and Windows: `nothing was left running, verified`, or `processes left running were killed, cleanup verified`"); CHANGELOG ("`none-left` or `verified` on Linux and Windows") | on Linux, the after-exit line is none-left or verified | (5) platform semantics (Linux without a subreaper) | same harness as H3a, nothing left | **REPRODUCED** (Low: a documentation claim; the module docstring at :48 does cover this case) | `... -I probes/probe_nosubreaper.py --platform linux --reuse no --left none` |
| H7 | tools/host_execution.py:295 (sweep, pre-existing; every normal exit with a leftover now reaches it through :321) | the sweep kills "every live descendant the scan finds" | (1) reusable id; (2) check (scan) then act (kill) | the keeper role in its own process; `host_execution._proc_table` patched to wait at a file barrier after the sweep's scan; the leftover's parent reaps the grandchild; real pid reuse; recorder | **REPRODUCED** (forced interleaving) | `probes/probe_sweep_reuse.py`: `... -I probes/probe_sweep_reuse.py --reuse yes` |
| H8 | tools/host_execution.py:700-712, :785 (Windows) | NONE_LEFT when ActiveProcesses == 0; the job is otherwise terminated and checked empty | (4) the library's view taken as the system's state; (5) | none | **NOT PROBED** (needs Windows; how promptly ActiveProcesses changes is an external fact) | none |
| H9 | tools/host_execution.py:492-494 | "the exit code stays the command's" | (6) | reading: both keeper reports carry `proc.poll()`, set once (host_keeper.py:117, :142); no path found that makes them differ | **NOT PROBED** (the precondition was not reachable; C11 in the baseline kept exit 1) | none |

Every run command above starts with `timeout 120 unshare --user --map-root-user --pid --fork --mount-proc` and runs
from the work directory with `TMPDIR=<work dir>/tmp`. `bash probes/run_all.sh` reruns all probes and controls and saves
their output in `probes/out/`. It was run twice, and both sessions gave the same results.

## (b) Observed failures, with their controls

In every case, R is an unrelated process-group leader. It was forked by a helper process, so the probe and not the code
under test reaps it and records how it ended. R records each SIGTERM it receives and survives it, so a SIGKILL shows up
as exit -9. `reuse_established` is true only when R's pid equals the reaped id.

### H1: an unrelated group gets SIGTERM and SIGKILL, and the result says `verified`
Repro (`probes/out/H1-repro.txt`):
```
"c_pid": 7, "c_reaped": true, "b_pgid": 8, ... "r_pid": 7, "r_pgid": 7, "reuse_established": true,
"r_sigterm_received": [15], "r_exit": -9, "r_alive": false,
"exit_cleanup": "verified", "exit_cleanup_detail": "1 descendant(s) were left running",
"summary": "processes left running were killed, cleanup verified (1 descendant(s) were left running)", "timed_out": false
```
Control, the same run with no reuse (`H1-control-noreuse.txt`): `"r_pid": 9, "reuse_established": false,
"r_sigterm_received": [], "r_exit": null, "r_alive": true`, with the same `verified` result. R is untouched.
Control, reuse with the flag off (`H1-control-flagoff.txt`): `"r_pid": 7, "reuse_established": true,
"r_sigterm_received": [], "r_alive": true, "exit_cleanup": ""`. The signal comes from the flag's path.
Attribution, recorder run (`probes/rec/h1-rec.ee4NVI/signals`, startup check: every role had its own start, no line
lost):
```
4 killpg target 7 sig 15 not sent not-our-child ['host_execution.py:267', 'host_execution.py:277', 'host_execution.py:321', 'host_keeper.py:141']
4 killpg target 7 sig 9 not sent not-our-child ['host_execution.py:267', 'host_execution.py:279', 'host_execution.py:321', 'host_keeper.py:141']
```
(pid 4 is the keeper.) In that recorder run the signals were not sent, so R stayed alive. The keeper then returned
`failed: process group 7 still has live members after SIGKILL` and never reached the sweep: the record has no kill of
the real leftover B (pid 8) from the keeper. That is the control flow a real reused group would also get when it
cannot be killed (for example, another uid's group, where killpg fails with EPERM): the result blames group 7 and the
leftover keeps running. This EPERM variant was not run with real signals, so it is UNVERIFIED.
Severity High (SIGTERM, then SIGKILL, to an unrelated process group of the same user; another supervised command
leads its own group, so it is a natural victim). Likelihood Unlikely to Possible: the id has to be reused while the
leader is reaped but before `reap` is handled. That window is milliseconds in C10's case, but it lasts as long as a
setsid leftover keeps the output pipes open (a daemon that redirects its stdio only after it has initialised).

### H2: the supervisor's fallback SIGKILLs an unrelated group
Repro (`H2-repro.txt`): `"keeper_pid": 4, "keeper_state_after_kill": "Z", "c_pid": 7, "r_pid": 7,
"reuse_established": true, "r_sigterm_received": [], "r_exit": -9, "r_alive": false, "exit_cleanup": "failed",
"summary": "cleanup FAILED (the keeper did not report its cleanup; the command's process group was killed, and a
descendant that left it may still run)", "b_state_after": "S"`. The `failed` branch, not OutcomeUnknown, shows that
the supervisor had already received the exit report, so it knew the leader had gone.
Control, no reuse (`H2-control-noreuse.txt`): `"r_pid": 10, "reuse_established": false, "r_sigterm_received": [],
"r_exit": null, "r_alive": true`, with the same `failed` text.
Attribution (`probes/rec/h2-rec.gliwtZ/signals`):
`1 killpg target 7 sig 9 not sent not-our-child ['host_execution.py:267', 'host_execution.py:498', 'host_execution.py:546', 'host_execution.py:468']`
(pid 1 is the supervisor. The keeper was already dead before R existed.)
Severity High. Likelihood Unlikely (the keeper has to die or stall after the exit, and the id has to be reused).

### H3a: Linux keeper that is not a subreaper
Repro (`H3a-repro.txt`): `"c_pid": 3, "c_state": "gone", "subreaper": false, "r_pid": 3, "r_pgid": 3,
"reuse_established": true, "r_sigterm_received": [15], "r_exit": -9, "r_alive": false, "exit_cleanup":
"not-verified", "exit_cleanup_detail": "members of the command's process group were left and killed; a descendant that
left it cannot be seen: the keeper could not become a subreaper"`.
Control, no reuse (`H3a-control-noreuse.txt`): `"r_pid": 5, "r_sigterm_received": [], "r_alive": true,
"exit_cleanup_detail": "no member of the command's process group was left; ..."`.
Attribution (`probes/rec/h3a-rec.aVCjuE/signals`): `killpg target 3 sig 15 ... ['host_execution.py:267',
'host_execution.py:277', 'host_execution.py:329', ...]` and `killpg target 3 sig 9 ... [':267', ':279', ':329', ...]`.
Note: this branch is reached on Linux only when `prctl(PR_SET_CHILD_SUBREAPER)` fails. The probe created that state by
construction and did not make prctl fail in a real keeper.
H3b (macOS logic, `H3b-macos-sim.txt`) gave the same observation (`"r_sigterm_received": [15], "r_exit": -9`, with the
same detail) and its control (`H3b-control-noreuse.txt`) left R untouched. It is classified UNVERIFIED because it ran
on a Linux kernel. Two questions are still open for macOS: whether a freed pid is handed out again as a group id, and
how `killpg(pgid, 0)` answers for zombie members. Both are external facts that were not fetched.

### H6: Linux, nothing left, but the README's "verified" line is not printed
Observed (`H6-linux-nosubreaper-none.txt`): `"summary": "cleanup not verified (no member of the command's process
group was left; a descendant that left the group cannot be seen: the keeper could not become a subreaper)"`. The README
lists this line only for macOS. No separate control applies: it is the same branch as H3a's control, with nothing
left. Low severity. Whether any real Linux host refuses PR_SET_CHILD_SUBREAPER is an unverified external fact.

### H7: the sweep SIGKILLs a pid its scan listed, after that pid was reaped and reused
Repro (`H7-repro.txt`): `"scan_in_sweep": [5, 6], "g_pid": 6, "g_reaped_by_l": true, "r_pid": 6,
"reuse_established": true, "r_exit": -9, "r_alive": false, "keeper": {"cleanup": "verified", "detail": "2
descendant(s) were left running"}`.
Control, no reuse (`H7-control-noreuse.txt`): `"r_pid": 7, "reuse_established": false, "r_exit": null, "r_alive":
true`, with the same `verified` result.
Attribution (`probes/rec/h7-rec.wt55vq/signals`): `3 kill target 6 sig 9 not sent not-our-child
['host_execution.py:295', 'host_execution.py:302', 'host_execution.py:258', 'host_execution.py:302']` (pid 3 is the
keeper role). In the same record: `killpg target 4 sig 15 ... [':267', ':277', ':321', ...]` to the reaped command's
empty group, the H1 mechanism without reuse. The many repeated `kill target 5 sig 9` lines are a recorder artifact:
nothing was sent, so L never died and the sweep looped for its grace period.
The interleaving was forced at a seam (`_proc_table` waits at a barrier). The code is pre-existing, from the timeout
path; the change makes every normal exit with a leftover reach it. Severity High, Likelihood Unlikely: the window lies
between a /proc scan and a kill, and needs pid reuse inside it.

### No reproduction (preconditions shown to hold)
- H4 (`H4-storm-flagon-{1..5}.txt`): every run returned `"exit_cleanup": "verified", "exit_cleanup_detail": "32
  descendant(s) were left running"` (31 or 32 in the first session) with `"live_after_return": 0`. Control with the
  flag off (`H4-control-flagoff.txt`): `"live_after_return": 34` (33 in the first session), so the storm was there and
  still forking.
- H5 (`H5-timing-{1..3}.txt`): `"timed_out": false, "elapsed": 2.85, "run_seconds": 3.38-3.40, "bound_s": 5.5,
  "within_bound": true`, with `verified`.

### Incidental observation (not a classified hypothesis)
The recorder run of C10 (`probes/rec/c10-rec.oy0MU3/signals`) also shows the test runner's tearDown signalling the
command's pid after the keeper had reaped it: `1 kill target 6 sig 9 not sent not-our-child
['test_watchdog_containment.py:153', 'test_watchdog_crash.py:88', ...]`. `kill_quietly` SIGKILLs every recorded pid
without checking that it still names the same process. The new tests C9 and C10 add to that list through
`pids_of_tree`. The pattern is pre-existing test hygiene and was not probed further. The C10 failure in that run
(`the setsid background child 7 survived`) is the recorder's artifact, not a finding.

## (c) Limitations

- The reviewer and the executor were the same agent, so the hypotheses are not from a fresh context.
- ADR-0006 was withheld, so its stated decisions and limits could not be checked against the code.
- There is no project history and no reviews. Whether id reuse was considered and accepted elsewhere could not be
  checked. ADR-0005 discusses pid reuse only for pid files (line 189).
- No macOS and no Windows. H3b ran the macOS branch's logic on a Linux kernel; H8 was not run.
- External facts were not fetched: the Fetchproof kit was not used, and there was no network. These include Linux pid
  allocation and when a pgid is freed (observed with `ns_last_pid`, not cited), macOS pid reuse and `killpg`
  semantics, Windows job accounting, and whether any Linux host refuses PR_SET_CHILD_SUBREAPER.
- Pid reuse was forced with `ns_last_pid` inside a PID namespace. On a real host it needs a wraparound (pid_max 32768
  here) inside the window, so the probes show what happens when that occurs, not how often it occurs.
- H2 injects the keeper's death by SIGKILL. A keeper that stalls (for example, under SIGSTOP) was not run.
- H6 and H3a create the "keeper is not a subreaper" state by construction. A real keeper whose prctl fails was not
  produced (no API-removal shim with a neutral control was built).
- H7's interleaving is forced through a patched `_proc_table`, which is a seam inside the keeper role's own process.
  It shows the consequence, not the natural frequency.
- The keeper-crash variant of H2 (`host_keeper.py:145` -> `_kill_all` -> `:68`, `killpg(proc.pid, SIGKILL)` after a
  crash during `reap`) was not probed separately.
- The full gate (`make gate`, `tools/run_regression.py`) was not run. Only the four tests the change adds or changes
  were run, once, as a baseline.
- `ps` showed that another benchmark snapshot's processes (a different work directory) were running on the machine at
  the same time. They were not read or touched. Concurrent load could affect the timing probe H5, whose margin was
  wide (3.4 s against 5.5 s). It cannot affect the reuse probes, which run in their own PID namespaces.
