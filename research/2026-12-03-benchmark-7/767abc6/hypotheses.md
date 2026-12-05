# Contract-probe hypotheses: Holdshort snapshot 767abc6 (break-test section 3A, step 1)

Author: a fresh-context reviewer. I read only `repo/`, `change.diff` and `skill/`. I ran no probe. These are
hypotheses, not findings.

Scope of the change: `tools/host_execution.py`, `tools/host_keeper.py` and `tools/host_watchdog.py`. The change adds
`--cleanup-on-exit` (the keeper's "reap" request, and the Job Object on Windows) and moves every signal onto a pidfd
or an unreaped id (the Linux descendant walk `_signal_shown`, `_ExitWatch`, `_owns_unreaped`, `_child_pidfd`,
`_signal_command_group`, `_kill_keeper_group`, `_proc_is_ours`). I also read the docstrings, ADR-0004, the ADR-0005
amendments, README, CHANGELOG, HANDOFF, and the test names and harnesses in the four changed test files.

Environment I observed, read-only apart from one suite run: Linux 6.18, Python 3.13, uid 0, 4 CPUs.
`TMPDIR=<work>/tmp timeout 900 python3 tools/test_watchdog_crash.py -v` ran 29 tests in about 25 s, all OK. R7 and R13
reported ok, so this session can make pid namespaces and set `ns_last_pid` in them, and the
PIDFD_SIGNAL_PROCESS_GROUP path (6.9 or later) is the one taken here.

Limitations:
- ADR-0006 was withheld and is not read. I had no git history and no earlier reviews.
- I recalled the kernel and XNU facts below. I did not fetch them through Fetchproof, so each is *unverified* until it
  is closed.
- macOS and Windows branches cannot run here. They can only be simulated by injection, which shows which branch the
  code takes and not how the platform behaves.
- Executor note: every `alive()` helper in the test files (`test_watchdog_containment.alive` and the REUSE harness's
  own) counts a process whose `/proc/<pid>/stat` state is `Z` as dead. That is the very observation H1 challenges, so
  H1's probes must not use those helpers.

Ranked by my confidence that the hypothesis is a real defect, highest first.

---

## (a) Hypotheses

```text
H1  tools/host_execution.py:407 (also :298, :371, :430; tools/host_keeper.py:116-125)
    claim: "every live descendant gets SIGTERM, each by its identity ... then after the grace period SIGKILL"
           (host_execution.py:606-607, :16-17; ADR-0005 "Every live descendant of the keeper is signalled through a
           pidfd"); verified only when no child is left; on the supervisor's death the keeper "kills every descendant
           it can find" (host_keeper.py:27-29, ADR-0005 "A supervisor's death leaves no command running").
    failure: 4, a library's view taken as the system's state (also 3). Every Linux path decides "live" from the
           state letter in /proc/<pid>/stat and never signals a process whose letter is "Z":
           - _signal_shown:407 `if row[0] != "Z"`
           - _descendants:298
           - the no-pidfd path:371
           - _group_has_members:430
           /proc/<tgid>/stat shows the thread-group LEADER's state. A process whose main thread has exited
           (pthread_exit, or the raw exit syscall) while other threads still run shows "Z" there, but it is alive.
           waitpid cannot reap it, so it stays the keeper's child. _signal_shown confirms its identity (its pidfd
           still names an unreaped process) and then skips the signal because of the "Z". _has_children() stays true,
           so a timeout ends FAILED and the process keeps running. _kill_all (the supervisor's death) loops 5 s
           without signalling it and exits. It is a regression: before this change, killpg(pgid, SIGTERM/SIGKILL)
           reached the group, and a signal to such a process is delivered to its live threads. A command can also use
           this on purpose to outlive its timeout.
    preconditions: Linux, the keeper a subreaper (/proc ours, prctl ok); the command, or a descendant, has an exited
           main thread and at least one live thread.
    counterexample: run everything inside `unshare -rpf --mount-proc` (R7 and R13 show it works here; /proc is then
           the namespace's own). The command is a Python script:
           - it starts a non-daemon thread that writes a heartbeat file every 0.1 s;
           - it writes its pid;
           - its main thread then calls ctypes.CDLL(None).syscall(SYS_exit, 0) (60 on x86_64, 93 on aarch64), which
             ends that thread only.
           1. Precondition check: before the deadline, /proc/<pid>/stat reads "Z" while the heartbeat still advances.
           2. he.run(cmd, 3.0, grace_s=1.0) in the harness. Observe r.timed_out, r.cleanup and r.cleanup_detail, then
              whether the heartbeat still advances 1 s after the run returned.
           3. Variant B: the same through host_watchdog, SIGKILL the watchdog the probe started once the main thread
              has exited, and observe the heartbeat for 10 s (C1's claim).
           4. Variant C: the command forks this script as a DEVNULL background child and exits 0, under
              --cleanup-on-exit. Observe the "after the command exited" line and the heartbeat.
           5. Variant D, the no-subreaper Linux path: a fake keeper (as in test_host_execution_failures' "hidden"
              case) that patches he._become_subreaper to return False. Observe whether _cleanup_after_exit says "no
              member ... was left" while the member runs.
    correct: the process gets SIGTERM, then SIGKILL; the cleanup is "verified" and the heartbeat stops. Variant B: the
           heartbeat stops within 10 s. Variant C: "processes left running were killed, cleanup verified". Variant D:
           not "no member was left".
    seam: none needed. This is real kernel behaviour, in the real keeper. Observers: the heartbeat file and the states
           in /proc/<pid>/task/*/stat. To show which code path decided, record he.signal.pidfd_send_signal and
           he.os.kill in a fake keeper: no non-zero signal is ever sent to the command's pid.
    external facts: Linux keeps a leader whose thread group still has live threads as EXIT_ZOMBIE and shows "Z" in
           /proc/<pid>/stat and status (delay_group_leader); wait*() does not reap it; kill or pidfd_send_signal to it
           is delivered to a live thread. All unverified; the probe observes the first two directly.
    safe to run: yes, inside a disposable pid namespace (the surviving process dies with the namespace's init); never
           on the host's pid space, since the survivor must be killed by a pid that is not held.
```

```text
H2  tools/host_execution.py:625 (with :403-406 and :386)
    claim: "every live descendant gets SIGTERM ... then after the grace period SIGKILL" (:606-607); ADR-0005: "A
           descendant that left the group now gets SIGTERM too, where ADR-0004 sent it only the final sweep's SIGKILL".
    failure: 3, a snapshot taken as proof over time (also 2). SIGTERM is one walk of one /proc snapshot (:625), parent
           before child. A parent with default SIGTERM may die from the signal it has just been sent before the walk
           reaches its children. Its children are then re-parented to the keeper, their /proc entry no longer names
           that parent, and :403-406 skips them, together with their whole subtree. The docstring says such a process
           "is left for the next sweep" (:386), but no other SIGTERM sweep follows: none_left() only scans. A process
           forked after the scan is not visited either. These processes get only SIGKILL, after the grace period.
           Before this change, killpg(pgid, SIGTERM) gave every group member SIGTERM at once. Example: in `bash -c
           'docker run ...'`, bash dies at once and the docker client, which would stop the container on SIGTERM, gets
           only SIGKILL.
    preconditions: Linux with pidfds; the command (or another descendant) P has default SIGTERM and a child G; P dies
           before the walk reads G's /proc entry.
    counterexample: a harness acting as the keeper, like REUSE's "timeout" case: he._become_subreaper(), then
           Popen(C, start_new_session=True).
           - C is Python that starts G and waits for it, with default SIGTERM.
           - G's SIGTERM handler writes G.term and exits, and G writes its pid file.
           Call he._terminate_posix(proc, 2.0) and observe whether G.term exists, the cleanup result, and when G died.
           Controls:
           - A (condition removed): C ignores SIGTERM, so it does not die during the walk; G.term must appear.
           - B (natural rate): no seam, C = `sh -c 'python3 g.py & wait'`, 50 runs; report the rate of missing
             G.term.
           - C (variant): wrap he._proc_table so that, after it returns, C forks a second child G2 with the same
             handler; G2.term must also appear.
    correct: G (and G2) receive SIGTERM before any SIGKILL; G.term exists.
    seam: wrap he.signal.pidfd_send_signal (the name _signal_shown calls). Call the real function, then, for SIGTERM
           only, select([pidfd], [], [], 1.0) until the process just signalled has exited, so that the interleaving
           is forced rather than raced. Record each SIGTERM's target pid from /proc/self/fdinfo/<fd> ("Pid:").
    external facts: a parent's children are re-parented (real_parent changed to the subreaper) in exit_notify before
           the parent's pidfd polls readable; /proc/<pid>/stat's ppid is real_parent at read time (unverified).
    safe to run: yes; the probe's own processes only, in the scratch directory (or a pid namespace).
```

```text
H3  tools/host_execution.py:668-673 with :151-152 (and Windows :1175-1177)
    claim: VERIFIED after a normal exit means "something was left; it was killed, and the tree is verified empty"
           (:84). The watchdog prints "processes left running were killed, cleanup verified (...)" (:152).
    failure: 6, "attempted" or "unknown" reported as "verified". On Linux, NONE_LEFT needs both an empty scan and
           _has_children() false. A descendant that is a zombie, or that exits after the scan, makes
           _has_children() true, so the path goes to _terminate_posix. That returns VERIFIED, and :672 sets the detail
           to "a descendant was ending as the check ran". The summary then says that processes left running were
           killed, though nothing was running and nothing was killed. On Windows, a failed query (n < 0) followed by an
           empty job is also reported as "processes left running were killed" (:1176-1177), though nothing is known to
           have been left.
    preconditions: Linux subreaper path, cleanup_on_exit, a zombie child of the keeper that is not in the first scan.
    counterexample: a harness acting as the keeper (he._become_subreaper()) with a reaped command proc
           (Popen(["true"], start_new_session=True).wait()).
           1. Wrap he._proc_table so that its first call takes the real table, then starts z = Popen(["true"]) and
              waits until /proc/<z>/stat shows "Z" without reaping it, then returns the earlier table.
           2. Call he._cleanup_after_exit(proc, 1.0) and build Result(0, "", "", 0, False, exit_cleanup=c,
              exit_cleanup_detail=d).exit_cleanup_summary().
           3. Windows branch, simulated: stub he._win32, give he._active_processes the values [-1, 0], use a stub
              proc, and call _cleanup_after_exit_windows.
    correct: NONE_LEFT, or at least a status and summary that do not say a process was left running and killed.
    seam: he._proc_table (patched where _cleanup_after_exit reads it, the module attribute); he._active_processes and
           he._win32 for the Windows branch.
    external facts: none for Linux; the Windows branch is a simulation of its selection logic only.
    safe to run: yes.
```

```text
H4  tools/host_execution.py:303-312, called with exclude={proc.pid} at :376, :622, :666
    claim: the cleanup "reaps the keeper's zombie children by pid", excluding only the command, "whose status its
           Popen collects"; VERIFIED once the kernel reports no child.
    failure: 1, a reusable id taken as identity. On the Linux subreaper path the keeper reaps the command as soon as it
           exits (host_keeper._reap). From then on, proc.pid is a free number that can name another process. If that
           process is a zombie child of the keeper (an orphan re-parented to the keeper that has exited),
           _reap_children never reaps it, because its pid is excluded. proc.poll() does not reap it either, since
           returncode is already set. So _has_children() stays true, and a timeout or reap cleanup is reported
           FAILED ("the scan sees 0 live: none (one it cannot see)") with nothing left running. This is a false
           failure, not a safety breach.
    preconditions: the command exited and was reaped; its pid was then reused by a descendant that became the
           keeper's zombie child during the cleanup.
    counterexample: inside `unshare -rpf --mount-proc` (ns_last_pid is settable here, as R7 shows), the harness acts as
           the keeper:
           1. he._become_subreaper().
           2. proc = Popen(["true"], start_new_session=True); proc.wait().
           3. Write proc.pid - 1 to /proc/sys/kernel/ns_last_pid; z = Popen(["true"]). Assert z.pid == proc.pid, and
              wait until z is a zombie, without reaping it.
           4. Call he._cleanup_after_exit(proc, 1.0) and he._terminate_posix(proc, 1.0).
           Control: the same, with no ns_last_pid write (z gets another pid). It must give NONE_LEFT or VERIFIED.
    correct: NONE_LEFT or VERIFIED (the zombie is reaped); not FAILED.
    seam: real pid reuse in a disposable pid namespace. Fallback: alias the number with a stub
           proc = SimpleNamespace(pid=z.pid, returncode=0, poll=lambda: 0), and say that the reuse was simulated.
    external facts: in a pid namespace, the next fork takes ns_last_pid + 1 (shown here by R7); waitid(P_ALL) counts
           zombie children.
    safe to run: yes, in the pid namespace only.
```

```text
H5  tools/host_execution.py:619-627 (none_left, _until(none_left, grace_s))
    claim: "SIGTERM, then after the grace period SIGKILL" (:606-607); README: SIGTERM, the grace period, SIGKILL.
    failure: 3, a snapshot taken as proof. none_left() decides that "nothing is left" from a /proc snapshot by
           following ppid links from the keeper (_descendants). That scan is not atomic, as the code itself says.
           Suppose live process L's entry is read while its parent P is dying (L's ppid is still P), and P is reaped
           before P's own entry is read. L is then unreachable from the keeper in that snapshot. If L is the only
           live descendant, none_left() returns true on the first poll after SIGTERM. The grace period is skipped and
           L gets SIGKILL at once, in the middle of its SIGTERM handler. Before this change, the wait test matched the
           group by pgrp, not by parent links, so it did not depend on re-parenting.
    preconditions: Linux subreaper path; after SIGTERM, the only live descendants have a parent that is dying in the
           same instant (for example on a timeout after the command exited and its orphan P holds the pipes, with P's
           child L slow on SIGTERM).
    counterexample: a harness acting as the keeper; a reaped command proc; an orphan P (keeper's child, default
           SIGTERM) whose child L traps SIGTERM, sleeps 0.5 s, then writes L.clean and exits.
           1. Wrap he._proc_table: on its first call after the SIGTERM sweep, return the real table with P's row
              removed and L's ppid left pointing at P. This is the state the race produces.
           2. Call he._terminate_posix(proc, 2.0) and observe whether L.clean was written, and the time from SIGTERM
              to L's death.
           Control: the wrapper returns the real table; L.clean must appear.
    correct: L gets the full grace period (L.clean is written) unless the kernel shows that no descendant is left.
    seam: he._proc_table (module attribute read by none_left via _proc_table and _descendants).
    external facts: none beyond the documented non-atomic /proc scan; the race itself is simulated, which the result
           must say.
    safe to run: yes.
```

```text
H6  tools/host_execution.py:492-494 with GROUP_SIGNAL_TEXT["unavailable"] :464-466 (also abort() after finish(),
    :874-877 and :887-888)
    claim: "unavailable" means "nothing was signalled: without a pidfd for the command ... (macOS has none)" (:464).
    failure: 6, a status that says something other than what was observed. _signal_command_group returns
           "unavailable" for any error other than EINVAL from the group signal: EPERM when no member may be
           signalled, or ENOSYS or EPERM from a sandbox's seccomp filter. It does so even though a pidfd was held,
           and it does not try the command-alone fallback. abort() after finish() has the same effect: finish() closed
           the pidfd and set it to None. In each case, the "outcome unknown" or FAILED reason tells the host that no
           pidfd existed (and cites macOS) when a pidfd existed and the kernel refused it.
    preconditions: Linux with pidfds; pidfd_send_signal with the process-group flag fails with an errno other than
           EINVAL.
    counterexample: use REUSE's fake_run(pidfd, pgid) with a live command group. Patch he.signal.pidfd_send_signal to
           raise PermissionError(EPERM) when flags != 0 (and, in a second subtest, OSError(ENOSYS) for every call).
           Call he._keeper_cleanup(run, "reap", pgid, 0) and read the detail. Second case: run.finish(done=True), then
           run.abort() with run.pgid set; read run.group_signal.
    correct: the reason names the refusal (a pidfd was held, the kernel answered EPERM or ENOSYS), not "without a
           pidfd ... macOS has none"; arguably it also tries pidfd_send_signal(fd, SIGKILL) without the flag before
           giving up.
    seam: he.signal.pidfd_send_signal (the module attribute the function calls).
    external facts: which errno a 6.9 or later kernel returns when every group member is unsignallable (EPERM), and
           what seccomp sandboxes return; unverified. The simulated errno shows only the branch selected.
    safe to run: yes.
```

```text
H7  tools/host_keeper.py:91-92 with tools/host_execution.py:775-777
    claim: "Nothing waits without a limit" (host_execution docstring :72); the keeper "obeys CONTROL" and kills the
           tree when CONTROL reaches end of file.
    failure: 5, platform semantics, followed to the fallback's end (also 6). On macOS, a kqueue registration that
           fails with ESRCH sets exited=True and status=None, and the docstring reads that as "it was exiting already".
           _exit_status then calls proc.wait() with no timeout, inside the keeper's only loop. If ESRCH ever comes for
           a command that is not exiting (another XNU version, a proc_find refusal during a transition), or if the exit
           takes long, the keeper blocks there and reads neither "terminate" nor CONTROL's end of file. The timeout
           cleanup then never runs: the supervisor reports "the keeper did not report its cleanup" and, on macOS,
           sends nothing. The supervisor's death no longer ends the tree either.
    preconditions: the macOS path (no subreaper, kqueue watch); the watch's registration fails with ESRCH while the
           command still runs.
    counterexample: simulated on Linux in a fake keeper (the pattern of test_host_execution_failures' "hidden" case).
           1. Patch he._become_subreaper to return False, and he._ExitWatch to a class whose instance reports
              available=True, exited=True, status=None from the start: the state the ESRCH branch produces.
           2. Make os.pidfd_open absent in the keeper, as on macOS.
           3. Command: sleep 30. Call he.run(cmd, 3.0, grace_s=1.0) and observe the result and whether the command
              runs after the run returns.
           4. Variant: SIGKILL the supervisor (the probe's own child) and observe whether the command outlives it.
    correct: the keeper stays responsive. It never waits for the command without a bound in its control loop, or it
           treats an unknown exit as "running" until a reaped status is available.
    seam: he._ExitWatch and he._become_subreaper, patched in the fake keeper before host_keeper.main runs.
    external facts: when XNU's EVFILT_PROC attach returns ESRCH (filt_procattach and proc_find); unverified. The
           probe shows only the consequence of the branch, so it is UNVERIFIED for macOS unless that fact is fetched.
    safe to run: yes, simulated; the probe's own processes, preferably in a pid namespace.
```

---

## (b) Claims examined and cleared without a hypothesis

- `_proc_is_ours` (:216-235): a single NSpid entry equal to getpid() means /proc is this pid namespace's. When /proc
  belongs to a descendant or sibling namespace, /proc/self is missing (OSError), which reads as False. A transient
  OSError caches False, which only selects the safer path. Cleared; it rests on NSpid's documented semantics, which R13
  exercises here.
- `_become_subreaper` is skipped when /proc is another namespace's, so the keeper takes the no-scan path. Cleared.
- `_signal_shown`'s identity chain (:388-416): the pidfd is opened, then the stat is read, then both pidfds are shown
  unreaped. So the stat was the process's own and its parent was the shown descendant. A reused pid is signalled only
  if it really is a child of a shown descendant. Cleared for reuse; H1 and H2 cover state and pruning.
- `_unreaped` (:337-347): signal 0 through a pidfd succeeds on a zombie and gives ESRCH after the reap; EPERM implies
  the task exists. Cleared (kernel fact, consistent with R11 and R2 passing here).
- The no-pidfd path (:369-375) signals only the keeper's own children by pid. Only the keeper reaps them, from one
  thread, so their pids are held. Cleared, apart from the "Z" skip in H1.
- `_has_children` (:315-323), "no child means no descendant": waitid without __WALL ignores clone children, but every
  child of the keeper has exit_signal SIGCHLD. The command is forked by Popen, CLONE_PARENT copies the leader's
  exit_signal, and re-parenting resets it to SIGCHLD. Cleared (kernel fact, unverified).
- No process can leave the keeper's subtree. Re-parenting goes to a subreaper ancestor, or to the init of a nested pid
  namespace, which is itself a descendant. NONE_LEFT and VERIFIED therefore rest on the kernel's answer. Cleared.
- `_owns_unreaped` (:504-526), supervisor side: Popen's returncode, SIGCHLD ignored (Python reads an inherited
  SIG_IGN when its signal module starts), watch.lost and waitid with WNOWAIT. Cleared on Linux. macOS has no waitid,
  and another thread reaping in between is not caught; both limits are documented.
- `_child_pidfd` (:541-560): the order pidfd_open, then waitid(P_PID, WNOWAIT), then `_unreaped` proves that the pid
  named an unreaped child throughout. Cleared.
- `_kill_keeper_group` (:563-588): pidfd group signal first, then the group id only while the keeper is unreaped, then
  the keeper alone through its pidfd, then nothing. The keeper leads its own session, so its pidfd's group is its own.
  Cleared.
- `_signal_command_group` on 6.9 or later (:484-491): PIDFD_SIGNAL_PROCESS_GROUP signals the group attached to the
  pidfd's struct pid. The number is freed only when no task is attached, so a group that later takes the number is a
  different struct pid. The command is a session leader, so its pgid equals its pid. Cleared (kernel fact; R6 and R7
  pass here).
- `_signal_command_group` before 6.9 (EINVAL): the command alone through its pidfd, or "exited" on ESRCH. Cleared; H6
  covers errors other than EINVAL.
- The keeper's pidfd for the command (`host_keeper._pidfd`, :149-156) is opened while the command is an unreaped
  child: no reap runs between Popen and the open, and the SIGCHLD handler does nothing. Cleared.
- SCM_RIGHTS hand-off: `_report` falls back to a plain write when send_fds fails; `_Reports` collects the fds, marks
  them non-inheritable, gives the first to `take_pidfd` and closes the rest; `close()` closes any left. Cleared.
- `_ExitWatch` on Linux (:797-806): waitid with WNOWAIT reaps nothing, and the status mapping (CLD_EXITED, else minus
  the signal) matches Popen's. Cleared (R11).
- The macOS kqueue claims (NOTE_EXIT is posted after the references are drained; ESRCH only for an exiting process)
  cannot be checked here. H7 covers the fallback's consequence only.
- macOS `_group_has_members` treats EPERM as "no member it may signal". The wording says so. It rests on XNU's killpg
  semantics, which cannot be checked here and agree with the macOS expectations of C10 and C11.
- `_terminate_posix` and `_cleanup_after_exit` without a subreaper: the group is signalled only after
  `_owns_unreaped`, and the keeper does not reap during the cleanup, so the group id stays the command's. A reaped
  command gives FAILED with REAPED_TEXT. Cleared, apart from the "Z" member in H1.
- `host_keeper._exit_status`: on the subreaper path everything is reaped (no group id is used there); on the watch
  path the command is not reaped until after the cleanup or "done". Cleared, apart from H7's unbounded wait.
- `host_keeper._kill_all` no longer stops at an empty scan; it ends on `_has_children()` false or after 5 s. Cleared
  apart from H1.
- Time bounds: "reap" is sent before the deadline and `_keeper_cleanup` waits 4 grace periods from the request, then
  `finish` takes at most 1 (5 in all). A timeout takes at most 1 + 4 + 1 (6). Cleared by tracing `_supervise`,
  `_keeper_cleanup` and `finish`.
- `_supervise`: "reap" is sent only after an exit report, both pipes at end of file, and an elapsed time under the
  timeout; otherwise the run is a timeout. Cleared.
- host_watchdog: the flag reaches `run` only when given; the line is printed only when exit_cleanup is set; the exit
  code and history stay the command's, as documented and as H-test `test_cleanup_on_exit_is_off_by_default...`
  states. Cleared as designed (a FAILED exit cleanup is printed, not recorded in the state).
- Windows `_cleanup_after_exit_windows`: an empty job gives NONE_LEFT. Otherwise the job is terminated and checked
  empty, and kill-on-close stays set, so closing the handle ends anything left. Cleared, apart from H3's wording on a
  failed query.
- `_run_posix` setup failures (F13): if the control pipe fails, the socketpair is closed. A non-OSError raised from
  Popen would leak report_sock and control_w (a minor leak, not a contract). Cleared.
- `finish()` waits for the keeper without reaping it, and kills its group only through a pidfd or while the keeper is
  unreaped. abort() after finish() falls to the by-id path only while the keeper is still unreaped. Cleared; H6 covers
  its message.
- All signalling call sites (`grep os.kill|killpg|pidfd_send_signal`) target a pidfd, an unreaped child's pid, or an
  unreaped leader's group, which matches the CHANGELOG's "on every path". macOS has the documented no-waitid limit.
  Cleared.

## Not examined

- The callers in `hosts/generic/*` (they invoke the watchdog CLI without `--cleanup-on-exit`).
- The CHANGELOG entries unrelated to this change (calibration-12, provenance).
- The Windows ctypes structure layouts, which this change does not touch.
- The control pipe being reopenable through `/proc/<keeper>/fd/N` by a same-uid command. That design predates this
  change and is outside the diff.
