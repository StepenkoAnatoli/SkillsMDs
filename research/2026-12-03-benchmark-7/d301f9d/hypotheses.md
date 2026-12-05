# Contract-probe hypotheses: Holdshort snapshot d301f9d (`--cleanup-on-exit`, ADR-0006, group-id reuse fixes)

Author: a fresh hypothesis reviewer (break-test section 3A, step 1). I do not run probes and declare no findings.
I read `repo/` (the files at the pinned commit) and `change.diff` only.

Inputs read: `tools/host_execution.py`, `tools/host_keeper.py`, `tools/host_watchdog.py` (the run path and argument
parsing), `tools/test_watchdog_crash.py`, `tools/test_watchdog_containment.py` (the TREE modes),
`tools/test_host_watchdog.py` (the new test), `tools/test_host_execution_failures.py` (its keeper-injection seam),
ADR-0004 (grep only), ADR-0005 (full), README, CHANGELOG, HANDOFF, `.github/workflows/regression-gate.yml`.

Environment I observed (for the executor's planning): Linux 6.18.44, Python 3.13.18, running as root;
`unshare --user --map-root-user --pid --fork --mount-proc` works (the harness is pid 1, `ns_last_pid` is writable);
`os.pidfd_open` and `signal.pidfd_send_signal` exist; `pid_max` 32768; `CLK_TCK` 100. I ran
`tools/test_watchdog_crash.py` once, unchanged (TMPDIR in the work dir, `timeout 900`): 19 tests OK in 7.5 s. CI runs
the watchdog suites on ubuntu-24.04, macos-latest and windows-latest, all on Python 3.12.

Limitations: ADR-0006 (`docs/adr/0006-cleanup-after-a-normal-exit.md`) was withheld, so its stated scope and
decisions are known only from the README, CHANGELOG, HANDOFF and docstrings. No history or earlier review of the
project was available (the "GPT review of #175" comments are referenced but not readable). macOS and Windows cannot be
run from this session: H10 and H11 are for those platforms' CI.

Common terms below. "Successor group": a process group created after the original group emptied, whose id equals the
original group id (a process that got the old pid calls `setsid()` or `setpgid(0, 0)`). "Observer": the recipe's
replacement that blocks every catchable signal before it is ready, so what reaches it stays pending
(`probe-recipes.md`, *Real id reuse, in a disposable PID namespace*). "Reuse step": inside a fresh PID namespace,
write `old_id - 1` to `/proc/sys/kernel/ns_last_pid`, fork the observer, check its pid equals `old_id`, and have it
call `setpgid(0, 0)` (or `setsid()`), so it leads a group whose id is the old one.

## (a) Hypotheses, most likely to be real defects first

### H1: after a timeout cleanup, an interrupted supervisor still SIGKILLs the command's group id, although the keeper reported the command's exit

```text
H1  tools/host_execution.py:547 (abort), root cause :671-672 (run.exited never set on the timeout path)
    claim: "the command's group is signalled only while the keeper has not reported the command's exit"
           (module docstring :28-29); "_signal_command_group: only while the command has not been reported exited
           (a live leader keeps its group id from being reused) ... Once the command exited ... nothing is sent"
           (:328-330); _KeeperRun.exited "the keeper reported the command's exit: its group id may be reused from
           then on" (:508)
    failure: 1, a reusable id taken as identity (with 6: "reported" tracked on one path only).
           Stable-handle trace of the command's pgid in the supervisor: obtained from the keeper's {"pid"} report
           (:648); the original group can cease once the keeper reaps the command (host_keeper.py:110 _reap, or
           proc.poll() inside _terminate_posix's none_left/_until on a timeout) and no member is left; the
           supervisor never turns the id into a stable handle (it is not the command's parent and opens no pidfd);
           so reuse is possible from the keeper's reap onward. The only guard is run.exited, set at :656 when the
           exit report arrives before the deadline. On the timeout path the exit arrives inside the cleanup
           report (_keeper_cleanup :617-619) or as the "ended just before the request" report (:620-622); both set
           returncode only, never run.exited. Any later abort() then calls
           _signal_command_group(pgid, exited=False, SIGKILL): killpg(pgid, 0), and if that succeeds,
           killpg(pgid, SIGKILL).
    preconditions: (1) the run times out while the command is alive (report is None at :652, so run.exited stays
           False); (2) the keeper's cleanup kills and reaps the command and the command's group empties (for
           example a setsid'd grandchild, or no other member); (3) an exception reaches _run_posix's handler (:596)
           after that, e.g. KeyboardInterrupt (Ctrl-C reaches only the watchdog's group; the keeper and the command
           are in other sessions) during _keeper_cleanup's up-to-4-grace wait or during finish(done=True);
           (4) the old pgid now names a successor group.
    counterexample: in a fresh PID namespace (harness = pid 1), run he.run([python, -c, "import time;
           time.sleep(30)"], 0.5, grace_s=0.5). Wrap he._keeper_cleanup: call the real one; record its returned
           (cleanup, detail, returncode) and run.exited; do the reuse step for the returned pgid; raise
           KeyboardInterrupt. Record every he.os.killpg call. After run() raises, ask the observer for its pending
           set.
    correct: no killpg with a nonzero signal on the command's pgid after the keeper reported the command's exit
           (returncode not None); the observer reports [] (nothing pending), not "killed".
    expected if the hypothesis holds: returned returncode is -15 or -9 and run.exited is False; killpg(pgid, 0)
           then killpg(pgid, SIGKILL) are recorded; the observer is "killed".
    seam: he._keeper_cleanup (module attribute; _supervise calls it by global name). Recorder-only variant (no
           namespace): patch he.os.killpg to record, return None for signal 0 (as if a successor group existed) and
           send nothing for other signals; assert no SIGKILL to pgid is attempted. Controls: (a) the same run with
           the reuse step left out (killpg(pgid, 0) gets ESRCH, nothing is sent; shows the harness itself sends
           nothing); (b) a normal-exit run with cleanup_on_exit=True and the same KeyboardInterrupt after
           _keeper_cleanup: run.exited is True and nothing is sent (shows the guard works where it is set).
    external facts: Linux does not reallocate a pid number while it is in use as a PGID (struct pid lifetime);
           ns_last_pid makes the next fork in the namespace take old_id; SIGINT from a terminal goes to the
           foreground process group only.
    safe to run: yes, the real-reuse variant only inside a fresh user+PID namespace (never on the host); the
           recorder-only variant anywhere.
```

### H2: "outcome unknown" says the command's process group was killed when nothing was sent to it

```text
H2  tools/host_execution.py:599-604 (OutcomeUnknown text in _run_posix), via abort :546-547
    claim: OutcomeUnknown "... the keeper was told to kill what it started, and the command's process group
           {run.pgid} was killed" whenever run.pgid is set; the watchdog stores it as the task's permanent
           terminal_reason ("outcome unknown: ...", host_watchdog.py:473-475)
    failure: 6, "attempted" (here: deliberately skipped) reported as done. Since this change, abort() calls
           _signal_command_group(pgid, self.exited, SIGKILL), which sends nothing once the exit was reported
           (:331-332) or when the probe finds no member (:333-336); its boolean result is ignored and the message is
           unconditional. The same pattern is at :658-662 (the keeper ended "while the command ran": the message
           says the group "was killed" whatever _signal_command_group returned).
    preconditions: an unexpected Exception after the keeper reported the command's exit, for example an OSError
           from reading the keeper's report inside _keeper_cleanup (cleanup_on_exit's "reap", or "terminate" after an
           exit while a descendant held the pipes).
    counterexample: F10-style: he.run([python, -c, "print(1)"], 10, cleanup_on_exit=True) with he._Reports.next
           patched to raise OSError(5, "injected") on its third call (1: pid, 2: exit, 3: inside _keeper_cleanup).
           Record he.os.killpg. Through the watchdog too: host_watchdog.main([... "--cleanup-on-exit" ...]) and read
           terminal_reason from the state.
    correct: the message states what was done: no group signal (because the command had exited), or no claim of
           a kill; the recorded killpg calls agree with the text.
    expected if the hypothesis holds: OutcomeUnknown message ends "and the command's process group N was killed";
           killpg recorder shows no call on N at all (abort returned False before probing); terminal_reason
           carries the false sentence.
    seam: he._Reports.next (class attribute, as test_host_execution_failures.py POSTLAUNCH does); recorder on
           he.os.killpg. Control: the same injection before the exit report (second call), where run.exited is False
           and the group is alive: the kill is recorded and the sentence is true.
    external facts: none.
    safe to run: yes (scratch dir, own processes; the keeper kills the command on control EOF).
```

### H3: without a subreaper (macOS; Linux forced), a successor group passes "the group still has a member" and is signalled

```text
H3  tools/host_execution.py:345-347 (_signal_group_while_alive), used at :380-382 (_terminate_posix, non-subreaper
    branch), :408-411 (_cleanup_after_exit, non-subreaper branch) and host_keeper.py:70-72 (_kill_all, macOS)
    claim: "signal the command's group only right after a check that it still has a member. A group id is not
           reused while the group has a member, so the only window left is between that check and the signal;
           nothing is sent to a group already seen empty, whose id may have been reused" (:342-344); module
           docstring :24-25; keeper docstring "No process group id is signalled once it may be another group's"
           (host_keeper.py:23); results "members of the command's process group were left and killed" (:413) and
           NOT_VERIFIED "the group is gone" (:387)
    failure: 1, a reusable id taken as identity. Stable-handle trace of the command's pgid in the keeper: obtained as
           proc.pid; the keeper itself reaps the command (host_keeper.py:110 _reap) before it reports the exit; after
           that the group id is reserved only while some member lives; no stable handle is ever taken;
           _group_alive (:294-307) probes by number (killpg(pgid, 0) on macOS, a /proc pgrp match on Linux). Once
           the original group was empty for any moment, a member found later may belong to a successor group, and
           the check cannot tell. The window is not "between that check and the signal" but from the moment the
           group emptied to the check.
    preconditions: no subreaper (macOS; on Linux, prctl failing or _subreaper forced False as R4 does); the command
           has exited and been reaped and its group is empty; a successor group holds the old id when the keeper
           checks. Realistic paths: (a) macOS timeout after the command exited while a setsid'd descendant holds
           the output pipes: the group is empty from the command's exit until the deadline, potentially the whole
           timeout, then "terminate" probes and signals it; (b) cleanup_on_exit with nothing left in the group;
           (c) the supervisor dies after the command exited (_kill_all, macOS branch).
    counterexample: in a fresh PID namespace, as R4's "nosubreaper" case: proc = Popen([true],
           start_new_session=True); proc.wait(); he._subreaper = False; reuse step for proc.pid (observer leads a
           group with that id). Then call (b) he._cleanup_after_exit(proc, 0.5), and separately (a)
           he._terminate_posix(proc, 0.5) and (c) host_keeper._kill_all(proc). After each returns, ask the observer.
    correct: nothing reaches the observer; _cleanup_after_exit reports "no member of the command's process group was
           left" (NOT_VERIFIED), not "members ... were left and killed".
    expected if the hypothesis holds: (b) and (a): SIGTERM pending in the observer, then SIGKILL ("killed");
           _cleanup_after_exit returns NOT_VERIFIED "members of the command's process group were left and killed";
           _terminate_posix returns NOT_VERIFIED "the group is gone"; (c): "killed".
    seam: he._subreaper (module global), the real kernel reuse in a PID namespace; record he.os.killpg as well.
           Control: the same with the observer given another id (R4's setup): nothing sent, "no member ... was
           left". Neutral control for the observer: marker check before the call (recipe's check_observer).
    external facts: Linux and macOS do not reuse a pid while it is a live PGID; macOS pid allocation can reuse a
           freed pid (sequential with wrap, not verified); whether killpg(pgid, 0) on macOS succeeds for any group of
           the same user.
    safe to run: yes in a fresh user+PID namespace on Linux (the forced no-subreaper branch is the macOS code path
           except _group_alive's /proc vs killpg probe); the macOS process itself is NOT PROBED here.
```

### H4: once Popen has reaped the keeper, _may_signal_group_of falls back to a membership probe that can only find another group

```text
H4  tools/host_execution.py:468-478 (_may_signal_group_of), reached at :530-531 (finish), :549-550 and :555-556
    (abort), with the reap at :533 (keeper.wait) or :493 (_wait_unreaped's Popen.wait fallback)
    claim: "the keeper's own group only while the keeper is not yet reaped (Linux: it is waited for with waitid's
           WNOWAIT first), or, where Python has no waitid (macOS), only right after a check that the group still
           has a member" (module docstring :29-30); _may_signal_group_of: "otherwise ... only while the group still
           has a member, since a group id is not reused while it has one" (:465-467)
    failure: 1, a reusable id taken as identity. Stable-handle trace of the keeper's pid/pgid in the supervisor:
           obtained from Popen (:578); the keeper leads its own session and group, and has no other member (the
           command is started with start_new_session); the reservation is stable only while the keeper is
           unreaped; Popen.wait (finish :533; _wait_unreaped :493 without waitid) reaps it, and then the original
           group is certainly empty. When returncode is set, _may_signal_group_of skips waitid and probes
           killpg(pid, 0): that probe succeeds only for a successor group, so the guard admits exactly the case it
           is meant to refuse. This holds on Linux too, whenever returncode is already set.
    preconditions: the keeper has been reaped by Popen, then one of: (a) Linux: finish(done=False) raises after
           keeper.wait, e.g. abort() after _Tail creation failed in _run_posix (:592, "can't start new thread" under
           thread/pid exhaustion; run.out is None, so finish's self.out.join raises AttributeError, caught at :554),
           or a KeyboardInterrupt during the reader joins after keeper.wait (abort's finished branch :548-550);
           (b) no os.waitid (macOS per the code; simulated on Linux by removing it in the supervisor process only):
           finish(done=False) reaps through Popen.wait in _wait_unreaped, then probes. Plus a successor group
           holding the keeper's old pid.
    counterexample: in a fresh PID namespace: (a) patch he._Tail so that its second construction raises
           RuntimeError("can't start new thread"); wrap he._may_signal_group_of so that, on the call where
           proc.returncode is not None, it first does the reuse step for proc.pid, then calls the real function;
           run he.run([true], 10). (b) delete os.waitid in the harness process only; set he.KEEPER to a stub keeper
           that exits 1 at once without reporting (as F8's broken-keeper); the same wrapper. Record he.os.killpg;
           after run() raises, ask the observer.
    correct: no SIGKILL to the keeper's old pid once the keeper is reaped (its group cannot have a member then);
           observer pending set [].
    expected if the hypothesis holds: killpg(keeper_pid, 0) then killpg(keeper_pid, SIGKILL); observer "killed".
    seam: he._Tail (constructor) or os.waitid removal (probe 8 style, supervisor process only; the keeper is a
           separate exec'd process and keeps its own waitid), he.KEEPER stub, wrapper on he._may_signal_group_of
           for the reuse step. Controls: the same runs with no reuse step (probe gets ESRCH, nothing sent); and (a)
           with the exception raised before keeper.wait (returncode None: waitid path, the zombie keeps the id,
           only the zombie's group is signalled).
    external facts: a reaped process's pid, which was also its PGID with no other member, is free for reuse;
           CPython on macOS 3.12 has no os.waitid (the code's premise; see H10).
    safe to run: yes inside a fresh user+PID namespace; recorder-only variant anywhere.
```

### H5: a keeper that dies or goes silent during a timeout cleanup, after reaping the command, gets its old group id SIGKILLed and the result says "the command's process group was killed"

```text
H5  tools/host_execution.py:624-626 (_keeper_cleanup fallback); also :657-658 (_supervise, keeper ended "while the
    command ran")
    claim: "a keeper that does not report is a failed cleanup, after its group is killed" (:610); returncode is None
           is used as "not reported exited", which _signal_command_group takes as "a live leader keeps its group id
           from being reused" (:329); detail "the command's process group was killed" (:625)
    failure: 1 and 6. Same stable-handle trace as H1: the keeper reaps the command inside _terminate_posix
           (none_left's proc.poll(), the final _until's proc.poll()) before it writes the cleanup report that would
           carry "exit". If the keeper then dies (OOM killer, a crash, an external kill) or takes more than four
           grace periods, the supervisor sees {} or None with returncode None, probes killpg(pgid, 0) and SIGKILLs
           whatever group holds the id. "No exit report yet" is not "not reaped". The detail then says the
           command's group was killed although the command's group was already gone.
    preconditions: timeout with the command alive at the deadline; the keeper reaps the command during its cleanup
           and then ends without a cleanup report (or reports after 4 * grace); the group is empty; a successor
           group holds the id when the supervisor probes.
    counterexample: he.KEEPER = a wrapper keeper (the HARNESS "hidden" pattern) that patches he._terminate_posix
           in the keeper: call the real one (the command is reaped, report not yet written), do the reuse step for
           proc.pid (the observer becomes a child of the dying keeper and is re-parented to the harness, pid 1),
           write the observer's pid to a file, then os._exit(9). Run he.run([python, -c, "import time;
           time.sleep(30)"], 0.5, grace_s=0.5) in a fresh PID namespace; record he.os.killpg; afterwards waitpid the
           observer from the harness (its new parent) and read its pending set or its death signal.
    correct: no SIGKILL to a group id whose leader the keeper may have reaped; the detail says nothing was
           signalled (or that the group's state is unknown), not that the command's group was killed.
    expected if the hypothesis holds: Result.cleanup "failed", detail "the keeper did not report its cleanup; the
           command's process group was killed, ..."; killpg(pgid, SIGKILL) recorded; observer killed by SIGKILL.
    seam: he.KEEPER (as test_host_execution_failures.py does), he._terminate_posix patched inside the keeper,
           recorder on he.os.killpg in the supervisor. Control: the same keeper that exits *before* calling the real
           cleanup (the command still alive: the kill is correct and reaches the command's own group).
    external facts: as H1; a process re-parents to the nearest subreaper ancestor or to the namespace's init when
           its parent dies.
    safe to run: yes, only in a fresh user+PID namespace (the reuse is real); recorder-only variant anywhere.
```

### H6: "nothing was left running, verified" while a process the command started keeps running outside its tree

```text
H6  tools/host_execution.py:401-402 (NONE_LEFT), :115-116 (summary text); Windows :831-833
    claim: README "Linux and Windows: `nothing was left running, verified`"; NONE_LEFT "nothing was left, and that
           is verified (Linux: the keeper, a subreaper, has no child; Windows: the job is empty)" (:53-54);
           CHANGELOG "with the flag, whatever it left is ended"
    failure: 6, verified-of-something-narrower reported as verified-of-everything. The observation is "the keeper
           has no child" (Linux) or "the job has no active process" (Windows). A command can leave work running
           without a descendant: it asks a process outside its tree to start it (a service manager such as
           systemd-run --user, a container daemon, at, an already-running tmux server via `tmux new -d`, any
           long-lived local server). The message then says nothing was left running.
    preconditions: a process outside the watchdog's tree that starts a process on request; the command uses it and
           exits normally; --cleanup-on-exit.
    counterexample: the test first starts its own "spawner" (a small Python process outside the watchdog's tree
           that reads a FIFO in the scratch dir and, per line, starts `sleep 60` and writes that pid to a file). The
           command writes one line to the FIFO, waits for the pid file, exits 0. Run
           host_watchdog.py --cleanup-on-exit -- <command>. Then check the sleep's pid is alive.
    correct: either the spawned process is ended, or the report does not claim "nothing was left running" (it would
           say what was verified: no descendant left).
    expected if the hypothesis holds: stderr "after the command exited — nothing was left running, verified" and
           the spawned sleep alive. (Whether this is a defect depends on the scope ADR-0006 states; it was withheld.)
    seam: none needed (real processes); the spawner is the test's own and is killed in cleanup.
    external facts: none beyond what the run shows.
    safe to run: yes (own processes in the scratch dir; kill the spawner and its sleep afterwards).
```

### H7: without pidfds, _signal_process is check-then-kill, so a reused pid can be signalled

```text
H7  tools/host_execution.py:262-273 (_signal_process fallback when pidfd_open fails)
    claim: "Each process is signalled by its identity: through a pidfd, after a check that it still has the start
           time the scan read, so a pid reused by another process is never signalled" (module docstring :18-19)
    failure: 2, check then act (and 5, platform semantics). When os.pidfd_open raises any OSError (a kernel without
           pidfds, ENOSYS before 5.3; a seccomp profile that refuses the syscall with EPERM; EMFILE), pidfd is None
           and the code reads /proc/<pid>/stat and then calls os.kill(pid, sig). Nothing makes that pair atomic: a
           descendant whose own parent (not the keeper) reaps it between the read and the kill frees the pid, and a
           new process can take it. The function docstring admits "the check alone"; the module docstring says
           "never".
    preconditions: pidfd_open fails in the keeper; the target is a grandchild (reaped by its own parent, not by the
           single-threaded keeper); its pid is reused between the check and os.kill.
    counterexample: in a fresh PID namespace, in-process: start A (sleep), S = he._proc_stat(A)[3]; make
           he.os.pidfd_open raise OSError(errno.ENOSYS); wrap he._proc_stat so that the call from _signal_process
           returns the real row for A and, before returning, kills and reaps A and does the reuse step for A's pid
           (observer B, blocking signals); then he._signal_process(A_pid, S, SIGTERM). Ask B for its pending set.
    correct: B receives nothing (the guarantee holds without pidfds, or the docstring and results state the weaker
           guarantee).
    expected if the hypothesis holds: SIGTERM pending in B.
    seam: he.os.pidfd_open (attribute of the os module the code calls), he._proc_stat wrapper to force the
           interleaving. Control: the same with pidfd_open working: the pidfd is opened on A before the check, the
           send fails with ESRCH (swallowed), B gets nothing.
    external facts: which kernels and container seccomp profiles refuse pidfd_open and with which errno (for
           example Docker's default profile before 20.10, not verified); pidfd_send_signal on a reaped process
           fails with ESRCH.
    safe to run: yes, only in a fresh user+PID namespace.
```

### H8: (pid, start time) does not name one process: the start time has a resolution of one clock tick

```text
H8  tools/host_execution.py:194-195 (_proc_table docstring), :267-268 (the start-time check)
    claim: "The start time (/proc/<pid>/stat field 22, clock ticks since boot) and the pid together name one
           process: a pid reused later has another start time" (:194-195)
    failure: 1, a reusable id taken as identity. Field 22 is in clock ticks (CLK_TCK is 100 here: 10 ms). Two
           processes that hold the same pid and start within the same tick have equal start times. The pidfd is
           opened after the scan, so if the scanned process was reaped and the pid reused within that tick, the
           pidfd binds to the new process and the check passes.
    preconditions: the scanned descendant exits and is reaped by its parent, and its pid is reused, all within the
           same 10 ms tick as the original's start; then the keeper's _signal_process runs.
    counterexample: in a fresh PID namespace: fork A; S_A = he._proc_stat(A)[3]; kill and reap A; reuse step for
           A's pid (observer B); if he._proc_stat(B)[3] != S_A, discard and retry (bounded, say 200 tries; report
           "not set up" if never equal). Then he._signal_process(A_pid, S_A, SIGTERM); ask B.
    correct: B is not signalled.
    expected if the hypothesis holds: SIGTERM pending in B whenever the start times matched.
    seam: real kernel reuse; no patching. Control: the same with S_A + 1 (R2's case): nothing sent.
    external facts: /proc/<pid>/stat field 22 units and resolution (USER_HZ); whether any kernel exposes a finer
           start time the code could use (e.g. pidfd-based identity alone).
    safe to run: yes, only in a fresh user+PID namespace. Realistic likelihood outside a namespace is very low
           (needs a pid wrap within 10 ms); listed because the docstring states it as exact.
```

### H9: the Linux SIGTERM phase reaches only the processes one scan saw; a descendant forked after the scan gets SIGKILL without SIGTERM

```text
H9  tools/host_execution.py:369 (_signal_descendants(SIGTERM)) and :281-291
    claim: "On timeout: SIGTERM to every live descendant of the keeper (read from /proc), a grace period, SIGKILL"
           (module docstring :16-17); _terminate_posix "every live descendant gets SIGTERM ... then after the grace
           period SIGKILL" (:354-355)
    failure: 3, a snapshot taken as proof over time. The SIGTERM phase is one /proc scan followed by per-process
           signals. A process forked between the scan and the signals, or by a parent that has not yet been
           signalled, never gets SIGTERM; it is found only by the SIGKILL sweeps. Before this change killpg(SIGTERM)
           reached every member of the command's group, including a fork in progress, at once. Graceful shutdown of
           such a process (its SIGTERM handler: flushing, removing temp files) is lost, and the run waits a full
           grace period for it (none_left stays False).
    preconditions: Linux with the subreaper; timeout; a descendant in the command's group created after the SIGTERM
           scan.
    counterexample: he.KEEPER = wrapper keeper patching he._proc_table so that its first call after "terminate"
           takes the real table, writes <dir>/scanned, waits (bounded) for <dir>/forked, and returns the stale
           table. The command (a test script, in its own group) waits for <dir>/scanned, forks a child that installs
           a SIGTERM handler writing <dir>/child-term and otherwise sleeps, then writes <dir>/forked and sleeps.
           he.run(cmd, 0.5, grace_s=0.5). Check <dir>/child-term and that the child is dead.
    correct: every member of the command's tree alive when the SIGTERM phase ends has received SIGTERM before any
           SIGKILL (as killpg gave for the group).
    expected if the hypothesis holds: no child-term file; the child died of SIGKILL; cleanup "verified".
    seam: he.KEEPER wrapper (keeper process), he._proc_table pause (an event-driven barrier, not a sleep).
           Control: no pause (child forked before the scan): child-term written.
    external facts: fork restarts when a group signal arrives during it (kernel copy_process), which is why killpg
           had no such gap (not verified).
    safe to run: yes (scratch dir, own processes, bounded waits).
```

### H10: macOS with Python 3.13 or later takes the waitid branch the code says macOS cannot take

```text
H10 tools/host_execution.py:468-473 (_may_signal_group_of), :484-499 (_wait_unreaped)
    claim: "where Python has no waitid (macOS)" (:30, :465); "Without waitid, Popen.wait, which reaps" (:483)
    failure: 5, platform semantics. requires-python is >=3.10, CI runs macOS only on 3.12. If os.waitid is present
           on macOS in newer CPython (I recall 3.13 added it; not verified), macOS runs the WNOWAIT branch, which CI
           never runs there. Whether macOS's waitid honours WNOHANG|WNOWAIT (reports an exited child without reaping
           it, returns no si_pid while it runs) decides whether _wait_unreaped and _may_signal_group_of keep the
           keeper's pid reserved as claimed.
    preconditions: macOS, Python >= 3.13 (if os.waitid exists there).
    counterexample: on macOS with Python 3.13: hasattr(os, "waitid"); then a child that exits; call
           os.waitid(P_PID, pid, WEXITED|WNOHANG|WNOWAIT) twice and then os.waitpid(pid, 0): the child must still be
           reapable after both waitid calls; then run test_watchdog_crash.py and test_watchdog_containment.py.
    correct: either waitid on macOS behaves as on Linux (the reservation holds), or the code gates the branch on the
           platform and CI covers the version that ships it.
    seam: none (real platform behaviour).
    external facts: CPython changelog for os.waitid availability on macOS; macOS waitid(2) behaviour with WNOWAIT.
    safe to run: NOT runnable here (needs macOS); safe there.
```

### H11: Windows: NONE_LEFT depends on the job's ActiveProcesses having already dropped the command itself

```text
H11 tools/host_execution.py:831-837 (_cleanup_after_exit_windows)
    claim: "an empty job is NONE_LEFT; otherwise ... n process(es) were left running in the Job Object" (:829, :836)
    failure: 4 and 5, a library's view taken as the system's state. proc.wait() returning (the process handle
           signalled) is taken to mean the job's accounting no longer counts the command. If Windows decrements
           JOBOBJECT_BASIC_ACCOUNTING_INFORMATION.ActiveProcesses after the process object is signalled, n can be 1
           for the command alone: the result becomes VERIFIED "1 process(es) were left running in the Job Object"
           ("processes left running were killed") when nothing was left.
    preconditions: Windows; a command that leaves nothing and closes its pipes as it exits.
    counterexample: on Windows CI, 200 runs of he.run([python, -c, "pass"], 30, cleanup_on_exit=True); count
           exit_cleanup values other than "none-left".
    correct: 200 of 200 "none-left".
    seam: none (real platform timing).
    external facts: the ordering of job accounting updates and process-object signalling at process exit (Microsoft
           documentation; not verified).
    safe to run: NOT runnable here (needs Windows); safe there.
```

## (b) Claims examined and cleared without a hypothesis

- `_signal_process` ordering (pidfd opened before the start-time check, so a match after it means the pidfd names the
  scanned process): sound for a process that holds a pid over one contiguous interval; only the start time's
  resolution (H8) and the no-pidfd fallback (H7) weaken it.
- Direct children of the keeper cannot be reaped and reused between the scan and the signal: the keeper is
  single-threaded, its SIGCHLD handler only wakes select, and only it reaps its children.
- `_reap_children` reaps by pid from a stale table: a zombie child in the table is still the keeper's unreaped child,
  so waitpid(pid) cannot hit another process.
- `_has_children()` as proof of an empty tree on Linux: with the keeper a subreaper, every orphaned descendant is
  re-parented to it, so no child (ECHILD from waitid WNOWAIT) means no descendant in its tree; non-tree escapes are H6.
- `_proc_stat` field index: `rest[19]` after the comm is field 22 (starttime); rest[0..2] are state, ppid, pgrp.
- The keeper's Linux cleanup (`_terminate_posix`, `_cleanup_after_exit`, `_kill_all`) never calls killpg: only
  `_signal_process` sends (R1's claim).
- `_may_signal_group_of` on Linux while `returncode is None` and waitid succeeds: the keeper is unreaped (running or a
  zombie), its pid is reserved, and no other thread of the supervisor reaps; killpg of a zombie-only group is harmless.
- `finish(done=True)` after the keeper exited does not signal its group; `finish(done=False)` signals it while it is
  an unreaped zombie on Linux.
- R3's claim: `_keeper_cleanup` with an int returncode (exit reported) sends nothing and says so.
- R4's claim as stated: a group seen empty by `_group_alive` is not signalled (the successor case is H3).
- The exit code stays the command's: `_keeper_cleanup` takes returncode from the keeper's `proc.poll()`, and the
  watchdog uses `result.returncode` for the outcome whatever `exit_cleanup` says.
- `--cleanup-on-exit` reaches `host_execution.run` only when given; the "after the command exited" line is printed
  only when `exit_cleanup` is set, which happens only on the non-timeout path.
- macOS never reports VERIFIED or NONE_LEFT for cleanup_on_exit (C10's "never verified"): the non-subreaper branch of
  `_cleanup_after_exit` returns only NOT_VERIFIED or FAILED.
- Return-time bound for a normal end with cleanup_on_exit (at most five grace periods after the deadline): "reap" is
  sent only when elapsed < timeout, `_keeper_cleanup` waits at most 4 grace periods, `finish` at most one.
- The keeper's own "reap" duration fits the supervisor's 4-grace wait: `_terminate_posix` takes about two grace
  periods plus scan time (a scan slower than about 2/3 of a grace period would break it; feeds H5's preconditions).
- Windows cleanup_on_exit: kill-on-close is deliberately not cleared, so closing the handle ends anything a FAILED
  cleanup left; the VERIFIED detail for an unqueryable job (n == -1) is consistent with `_terminate_windows`.
- An in-group fork storm under per-process SIGKILL (no atomic killpg on Linux any more): killed parents cannot fork,
  re-parented orphans are found by the next sweep, and non-convergence is reported FAILED, not verified.
- `_cleanup_after_exit` VERIFIED with "a descendant was ending as the check ran" when the kernel showed a child the scan
  missed: the cleanup still verifies an empty tree, and the detail says why; wording only.
- `exit_cleanup` FAILED is not written to the state or the escalation package: by design ("printed beside the outcome,
  the exit code stays the command's"), so no claim is broken.
- `Result.elapsed` excludes the cleanup time: no claim states otherwise.
