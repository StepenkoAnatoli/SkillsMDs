# Contract-probe hypotheses: Holdshort snapshot 01384eb (break-test section 3A, step 1)

Author: a fresh-context hypothesis author. I read only `repo/`, `change.diff` and `skill/` in this work directory. I
had no pull-request conversation, no earlier reviews and no history. The withheld design document is ADR-0006
(`docs/adr/0006-cleanup-after-a-normal-exit.md`, linked from the README and the ADR index). These are hypotheses, not
findings. None has been reproduced.

Scope read: `tools/host_execution.py` (all), `tools/host_keeper.py` (all), the `host_watchdog.py` changes and its run
path, the whole diff, including the CI workflow, CHANGELOG, README, HANDOFF and the ADR-0005 amendment, and the test
docstrings and harnesses in `test_watchdog_crash.py` (C5 to C11, R1 to R13, REUSE), `test_host_execution_failures.py`
(F11, F13), `test_watchdog_containment.py` (TREE, `alive`, `pidfd_kill_reach`) and `test_host_watchdog.py`.

Behaviour observed (Linux 6.18, Python 3.13, running as root, TMPDIR in this work directory, one suite at a time):
- `timeout 900 python3 tools/test_watchdog_crash.py`: 30 tests OK, R7 and R13 included (pid namespaces worked).
- `timeout 900 python3 tools/test_host_execution_failures.py`: 15 tests, OK, 7 skipped (Windows only).
- This kernel accepts `PIDFD_SIGNAL_PROCESS_GROUP`, so the code paths for kernels before 6.9 ran only where the tests
  simulate them.

Limitations:
- No history or past reviews, and ADR-0006 was withheld.
- macOS and Windows cannot be run here.
- Running as root hides permission effects (EPERM cases).
- No Fetchproof kit was available. Every kernel, XNU or libc fact below is marked *unverified*.

Ranked by my confidence that the hypothesis reproduces as a real defect, highest first.

---

## (a) Hypotheses

```text
H1  tools/host_execution.py:411 (also :375, :302; used by :664-681, :710-721, host_keeper.py:110-125)
    claim: "On timeout: SIGTERM to every live descendant of the keeper (read from /proc), a grace period, SIGKILL,
           and the sweep repeats" (module docstring :16-17, _terminate_posix :654-656, ADR-0005 amendment "Every live
           descendant of the keeper is signalled through a pidfd"); and, on the supervisor's death, _kill_all
           "SIGKILL every descendant of the keeper".
    failure: 4 (a library's view taken as the system's state): the /proc stat state letter of the thread-group
           LEADER is taken as the state of the process. When the main thread of a process exits (pthread_exit in main,
           a common C idiom) and other threads keep running, /proc/<pid>/stat reports "Z", the leader cannot be reaped,
           and the process keeps running. _signal_shown signals only `row[0] != "Z"`, the no-pidfd path does the same
           (:375), and _descendants (:302) does not count the process as live. So it never gets SIGTERM or SIGKILL. A
           consequence of 6: the FAILED detail then reads "the scan sees 0 live: none (one it cannot see)", although
           the scan saw it and filtered it out.
           Regression: the base sent killpg(SIGTERM/SIGKILL) to the command's group, which reached such a process
           when it was the command itself or in the command's group. The new Linux path signals no group id.
    preconditions: Linux, the keeper a subreaper (/proc is its own namespace's), with or without pidfds; a descendant
           whose main thread has exited while another thread runs: (i) the command itself, on a timeout; (ii) a
           background member left after a normal exit, with --cleanup-on-exit; (iii) any descendant when the
           supervisor dies (C1-style SIGKILL of the watchdog).
    counterexample: (i) he.run([python3, -c, <start a non-daemon thread that appends to a heartbeat file every
           100 ms; then ctypes.CDLL(None).pthread_exit(None) on the main thread>], timeout 2.0, grace_s=1.0). Expected
           under the hypothesis: Result.cleanup == "failed" with "the scan sees 0 live", Result.returncode None, and
           the heartbeat still growing after run() returns. (ii) a command that starts that program as a background
           child (stdout/stderr to DEVNULL) and exits 0, with cleanup_on_exit=True: exit_cleanup == "failed" and the
           heartbeat continues. (iii) start host_watchdog on (i)'s program with a long timeout, SIGKILL the watchdog:
           the keeper's _kill_all runs its 5 s and exits, and the heartbeat continues.
           Liveness check: the heartbeat, or a live task under /proc/<pid>/task. Do not use the suites' alive(), which
           counts "Z" as dead and would hide the survivor.
    correct: such a process is signalled like any live descendant (a pidfd signal to a true zombie is harmless, so
           the "Z" filter is not needed for safety), and the cleanup is VERIFIED once it dies. At the least, FAILED
           names it.
    seam: none needed; run end to end. Control: the same program with the main thread sleeping instead of calling
           pthread_exit must be killed and VERIFIED. Record `he.signal.pidfd_send_signal`/`he.os.kill` targets if
           wanted.
    external facts: (unverified) Linux /proc/<tgid>/stat reports the leader task's state, "Z" after the leader
           thread exits while others run (fs/proc/array.c); such a leader is not reapable (delay_group_leader), so
           waitid(P_ALL, WNOWAIT) still lists the child; kill/pidfd_send_signal on that tgid delivers to the live
           threads. The probe can observe all three directly.
    safe to run: yes, in the scratch directory. The survivor must be ended by the harness: make the harness a
           subreaper (prctl 36) so orphans become its unreaped children, then kill them by pid while held, or through a
           pidfd opened while held. Never kill by a pid read later from a file.

H2  tools/host_execution.py:434 (used by :692-701 and :725-728)
    claim: _terminate_posix (no subreaper, /proc ours): "the command's group gets SIGTERM, then SIGKILL"; returns
           NOT_VERIFIED "no member of the command's process group that the keeper can signal is left";
           _cleanup_after_exit: "no member ... was left".
    failure: 4 (the same state-letter view as H1). _group_has_members counts only `row[0] != "Z"`. A command, or a
           member, whose leader thread has exited while threads run counts as no member. `gone()` is then True at
           once, nothing is signalled, and the result claims that no member is left. A 6 as well: NOT_VERIFIED says
           what was hoped, not what was observed.
    preconditions: Linux, keeper not a subreaper while /proc is its own (prctl(PR_SET_CHILD_SUBREAPER) refused, for
           example by seccomp); a group member whose main thread has exited while others run. On a timeout, that
           member can be the command itself.
    counterexample: in a child process, after confirming he._proc_is_ours(), set he._subreaper = False. Start H1's
           program with start_new_session=True as the harness's own (unreaped) child. Call he._terminate_posix(proc,
           1.0) and record he.os.killpg (still sending). Under the hypothesis: no killpg call, ("not-verified", "no
           member ... is left"), and the heartbeat continues. Exit variant: a command that leaves that program in its
           group and exits, with the command's exit read through he._ExitWatch (unreaped);
           he._cleanup_after_exit(proc, 1.0) gives "not-verified" with no signal.
    correct: the group is signalled while it has a running member, and "no member left" is said only when none runs.
    seam: he._subreaper (forced False); a he.os.killpg recorder.
    external facts: as H1 (unverified).
    safe to run: yes. The process is the harness's unreaped child, so killing it by pid afterwards is safe.

H3  tools/host_execution.py:920 (finish), reached from :978-982 and :989 (abort)
    claim: _KeeperRun is "the one way the run ends (finish)". finish closes the report socket, the command's pidfd,
           the keeper's pidfd ("closed by finish") and the exit watch. abort is "containment after an unexpected
           failure".
    failure: a fallback not followed to its end (step 1's last rule); nearest is 6. The failure was handled, but
           the cleanup it reports as done does not all happen. run.out and run.err are None until both _Tail objects
           exist. If anything raises between _KeeperRun(...) (:978) and the assignment at :982, abort() calls finish,
           and finish dereferences self.out (:920) and raises AttributeError. abort's `except Exception` swallows it
           and only kills the keeper's group again. The report socket, keeper_fd (a pidfd), the macOS kqueue and the
           keeper's stdout/stderr pipes are never closed, and the started reader thread is left running. The
           OutcomeUnknown that follows hides this.
    preconditions: the second _Tail's Thread.start() raises RuntimeError ("can't start new thread"; a pids cgroup
           limit or RLIMIT_NPROC), or KeyboardInterrupt lands between :980 and :982. A long-lived host that calls
           run() repeatedly accumulates the leaks.
    counterexample: patch he._Tail so that its second construction raises RuntimeError. Call he.run([...sleep...],
           5) and count /proc/self/fd before and after (and the pidfd, anon_inode:[pidfd], entries). Under the
           hypothesis: OutcomeUnknown is raised, and a socket and a pidfd descriptor remain open.
    correct: finish tolerates missing readers (or abort closes what exists), so no descriptor is left and the keeper
           is reaped.
    seam: he._Tail (patch the module attribute that _run_posix calls).
    external facts: none.
    safe to run: yes.

H4  tools/host_execution.py:488-498 with GROUP_SIGNAL_TEXT["unavailable"] :468-470 (also :504-505)
    claim: "unavailable": "nothing was signalled: without a pidfd for the command, which the keeper sends ... (macOS
           has none) ..."
    failure: 6 (the reason given is not what was observed). Any errno other than ESRCH and EINVAL from
           pidfd_send_signal with PIDFD_SIGNAL_PROCESS_GROUP (EPERM: every member is another user's; ENOSYS or EPERM
           from a seccomp filter) returns "unavailable". The text then says that no pidfd exists, although run.pidfd
           is a valid pidfd.
    preconditions: Linux 6.9+, a pidfd for the command, and the group signal refused with EPERM (members the
           supervisor may not signal, for example a setuid helper that set its real uid) or another non-EINVAL errno.
    counterexample: run = SimpleNamespace(pidfd=os.pidfd_open(child.pid), pgid=child.pid), with child a
           start_new_session sleep. Patch he.signal.pidfd_send_signal to raise PermissionError(EPERM, ...) when flags
           are given. Then he._signal_command_group(run, SIGKILL) returns "unavailable", and the formatted text says
           "without a pidfd for the command".
    correct: a distinct outcome ("refused": the group could not be signalled, and why), never "no pidfd".
    seam: he.signal.pidfd_send_signal. The real EPERM case cannot be built as root; that is why the injection is used.
    external facts: (unverified) kill_pgrp_info returns EPERM when no member may be signalled.
    safe to run: yes.

H5  tools/host_execution.py:521-523 with :551 and :683-684 (also :723-724, host_keeper.py:116-117)
    claim: REAPED_TEXT: "nothing was signalled: the keeper had to reap the command to learn its exit ..."; the module
           docstring: "POSIX ... the command's group gets SIGTERM, then SIGKILL, only while the keeper has not reaped
           the command".
    failure: 5 (platform semantics) and 6. On any POSIX that is neither Linux nor macOS (FreeBSD, OpenBSD, illumos),
           _children_auto_reaped() answers True ("where it cannot be read, the answer is yes"). _owns_unreaped is then
           always False. The keeper never signals the command's group: a timeout leaves the command running, so does
           the supervisor's death, and the reason given ("had to reap the command") is false, because the command is
           unreaped. The base killed the group there.
    preconditions: a POSIX other than Linux or macOS; a command that outlives its deadline.
    counterexample: in a child process on Linux: he.LINUX = False, he._subreaper = False, and sys.platform =
           "freebsd14". Start a start_new_session sleep 60 as the harness's child; record he.os.killpg. Then
           he._terminate_posix(proc, 0.5) returns ("failed", REAPED_TEXT) with proc.returncode None, no killpg call,
           and the child still running.
    correct: either the group is signalled while the command is shown unreaped (waitid exists on those systems), or
           the reason says that the kernel's SIGCHLD disposition could not be read. Never "had to reap".
    seam: he.LINUX, sys.platform (in a throwaway child process), and a he.os.killpg recorder.
    external facts: (unverified) the struct sigaction layout and SA_NOCLDWAIT value on those systems; whether the
           project supports them (the README names Linux, macOS and Windows, but the code and docstrings say POSIX).
    safe to run: yes.

H6  tools/host_execution.py:330-338 (_pidfds), :341-351 (_unreaped), used by :371-372 and :407-408
    claim: "_pidfds: Whether this process can use pidfds: Linux 5.3 or later, Python 3.9 or later, and no sandbox
           refusing them"; "Without pidfds, only the keeper's own children are signalled, by pid".
    failure: 4/5 (one probe taken as covering two APIs). _pidfds() probes only pidfd_open. If pidfd_send_signal is
           refused (ENOSYS or EPERM from a seccomp filter, or a kernel or emulator without it), _unreaped() answers
           False (ENOSYS) or True (EPERM) for every pidfd, and every pidfd_send_signal fails. The Linux sweep then
           signals nothing on any path. Every timeout and every cleanup-on-exit ends FAILED with the tree still
           running, although the by-pid fallback would have worked. The supervisor's fallback reports "unavailable"
           (H4's wrong text).
    preconditions: Linux, keeper a subreaper, pidfd_open allowed and pidfd_send_signal refused.
    counterexample: the R8 ("nopidfd") harness shape, but patch he.signal.pidfd_send_signal to raise
           OSError(ENOSYS) and leave os.pidfd_open working. he._terminate_posix(child, 1.0) on a sleeping child and on
           a setsid grandchild gives "failed", with both alive. Control: R8 itself (pidfd_open refused) gives
           "verified". Repeat with PermissionError(EPERM).
    correct: the probe covers pidfd_send_signal too, and its absence selects the by-pid path.
    seam: he.signal.pidfd_send_signal.
    external facts: (unverified) whether real sandboxes (Docker or systemd seccomp profiles, gVisor) allow
           pidfd_open while refusing pidfd_send_signal. This decides the likelihood, not the code's behaviour.
    safe to run: yes.

H7  tools/host_execution.py:719-720 (and :730-731)
    claim: exit_cleanup VERIFIED: "something was left; it was killed" (module docstring :85), printed as "processes
           left running were killed, cleanup verified (...)".
    failure: 6 ("attempted"/"hoped" reported as observed) and 3 (a snapshot taken as covering an interval). The
           Linux pre-scan finds no live descendant, but _has_children() is True: a child became a zombie after the
           scan, or a "Z" row was filtered (H1). _terminate_posix then reaps it and returns VERIFIED, and the summary
           says that processes left running were killed, although nothing was signalled. On macOS, `members` is True
           at the check, the member exits by itself before _terminate_posix, and the detail is still overwritten
           with "members ... were left and killed".
    preconditions: (a) Linux subreaper: a background descendant that exits between the scan and the
           _has_children() check; (b) macOS: a group member that exits between the two checks.
    counterexample: (a) in a subreaper harness, with a child that exits by itself, patch he._has_children to return
           True for its first call only, then the real one. he._cleanup_after_exit(proc, 1.0) returns ("verified", "a
           descendant was ending as the check ran"); no signal was recorded. Result(...,
           exit_cleanup="verified", ...).exit_cleanup_summary() starts "processes left running were killed".
    correct: a distinct outcome or detail ("nothing was left running; a child that had just exited was reaped"), and
           "killed" only when a signal was sent to something live.
    seam: he._has_children (first call); a recorder on he.signal.pidfd_send_signal / he.os.kill.
    external facts: none for (a). (b) needs macOS and is otherwise UNVERIFIED.
    safe to run: yes.

H8  host_keeper.py:89-92 with tools/host_execution.py:823-825 (and :837-841)
    claim: "a registration that does not [find the child] (ESRCH) means it was exiting already: its status then
           needs a reap (status None)"; the keeper "obeys CONTROL" at any point after the command started.
    failure: 5 (an error code given one meaning). Also a fallback not followed to its end: when the exit watch says
           exited with status None, _exit_status calls proc.wait() with no timeout, inside the keeper's only loop.
           If kqueue refuses the registration with ESRCH, or posts NOTE_EXIT without NOTE_EXITSTATUS, for a child
           that is still running, the keeper blocks. It then never answers "terminate" or "reap" and never reports the
           exit. The supervisor's fallback on macOS sends nothing ("unavailable"), and finish kills the keeper. The
           command runs past its deadline, reported only as a failed cleanup. Every macOS keeper takes this path, with
           or without --cleanup-on-exit.
    preconditions: macOS. EVFILT_PROC registration right after Popen returns fails with ESRCH (or reports NOTE_EXIT)
           while the child lives. Candidates: XNU's exec transition (the registration races the end of exec), or a
           command that execs again (`sh -c 'exec ...'`, bash's last-command exec).
    counterexample (code's branch selection, runnable on Linux): set he.KEEPER to a wrapper script that imports
           host_execution and host_keeper and sets he._become_subreaper = lambda: False. It replaces he._ExitWatch
           with a stub (available=True, exited=True, status=None, lost=False, poll()->True, close()->None), which is
           what a refused registration yields, and sets host_keeper._pidfd = lambda p: None (macOS has none). It then
           runs sys.exit(host_keeper.main(sys.argv[1:])). he.run([python3, -c, "import time; time.sleep(60)"], 2.0,
           grace_s=0.5) returns cleanup "failed" with "the keeper did not report its cleanup; nothing was signalled",
           and the command is still alive after the run. Control: a stub that reports exited only after the child
           really exits gives a normal timeout cleanup.
    correct: no unbounded wait in the control loop (bounded, or the reap deferred), and a refused registration
           never taken as proof of exit without a check (for example a non-blocking waitpid that returns 0 for a live
           child).
    seam: he.KEEPER (wrapper), he._ExitWatch, host_keeper._pidfd.
    external facts: (unverified, macOS only) whether XNU's filt_procattach can return ESRCH, or post NOTE_EXIT, for
           a live child (during or after exec, under load). The Linux run shows only the code's selection. The macOS
           question stays UNVERIFIED until it runs there.
    safe to run: yes, with the harness a subreaper so the command it leaves behind can be killed while held.

H9  README.md:207 (also the module docstring :83-84, CHANGELOG "none-left or verified on Linux and Windows")
    claim: with --cleanup-on-exit, "Linux and Windows: `nothing was left running, verified`, or `processes left
           running were killed, cleanup verified`".
    failure: 6 (a documented outcome that a supported Linux setup does not give) and 5. Where /proc is not the
           keeper's pid namespace's (a sandbox that unshares the pid namespace without remounting /proc), or
           /proc/self/status has no NSpid (kernels before 4.1, some emulated procfs), _proc_is_ours() is False. Every
           cleanup-on-exit then returns NOT_VERIFIED after SIGTERM, a full time.sleep(grace_s) (2 s) and SIGKILL to
           the command's group, even when nothing was left. Linux reports "not verified", and every flagged command
           takes about 2 s longer.
    preconditions: Linux, `unshare -rpf` without --mount-proc (R13's "inherited" prefix), --cleanup-on-exit.
    counterexample: inside `unshare -rpf`, time he.run([python3, -c, "print('done')"], 10, cleanup_on_exit=True)
           against the same call without the flag. The flagged call returns exit_cleanup "not-verified" (not
           "none-left") and is longer by at least GRACE_S.
    correct: the README names this Linux case (as the module docstring partly does), and nothing is slept when
           nothing can have been left.
    seam: none (end to end); the unshare prefix as in R13.
    external facts: none beyond NSpid semantics (unverified; R13 shows them on this kernel).
    safe to run: yes, where unprivileged user namespaces are allowed (they are here).
```

---

## (b) Claims examined and cleared (no hypothesis)

- `_signal_shown` identity chain (`host_execution.py:384-420`): the pidfd is opened before the /proc read, and both
  the child's and the parent's pidfds are shown unreaped after the read. The pid read in between therefore named the
  pidfd's process, and signals go only through pidfds. Cleared, apart from H1's "Z" filter.
- No-pidfd path (`:373-379`): only rows whose parent is the keeper are signalled, by pid. The single-threaded keeper
  is their only reaper, so a pid is not reused before the kill. Cleared.
- `_has_children()` (`:319-327`) as proof of an empty tree for a subreaper: orphans are reparented to the keeper
  (reparent_leader sets SIGCHLD as the exit signal), CLONE_PARENT children inherit the command's SIGCHLD, and traced
  children still count. Cleared (kernel facts unverified).
- `_signal_command_group` on 6.9+ (`:474-505`): the group signal walks the old struct pid's PGID list, and the number
  is not freed while members exist, so a group that later took the id is not reached; ESRCH means "empty". Before
  6.9, the command alone through its pidfd. Cleared (R6 and R7 pass here).
- `_child_pidfd` (`:577-596`): the pidfd is opened, then waitid with WNOWAIT, then the pidfd is shown unreaped, so it
  names the keeper unless another reaper in this process intervened (documented). Cleared.
- `_kill_keeper_group` (`:599-624`): every branch signals through the keeper's pidfd or by an id this process holds
  unreaped; any OSError on the group flag falls back safely. Cleared.
- `_owns_unreaped` + `_signal_group_unreaped` in the keeper: the keeper has one thread, is the only reaper, and its
  SIGCHLD has a handler (not SIG_IGN). Check-then-act is atomic by that invariant. Cleared.
- `_owns_unreaped` in the supervisor: an in-process reaper on another thread, and macOS's missing waitid, are
  documented limitations, not hypotheses. Cleared as documented.
- `_children_auto_reaped` struct offsets for glibc and musl (x86_64, aarch64, i386) and macOS (handler 8, mask 4,
  flags at 12; SA_NOCLDWAIT 0x2 and 0x20): cleared (R12b passes here). Other Linux architectures such as MIPS, where
  the flags come first and SA_NOCLDWAIT differs: not examined. Other POSIX systems: H5.
- `_proc_is_ours` NSpid semantics (procfs namespace level down to the process's own; /proc/self unresolvable when
  the process is invisible there gives OSError, so "not ours"): cleared (R13 passes here). A transient read failure
  is cached as "not ours"; judged unlikely at keeper start.
- The keeper opens the command's pidfd before anything can reap the command: no `_reap` runs between Popen and
  `_pidfd`, and the SIGCHLD handler is a no-op. Cleared.
- SCM_RIGHTS hand-off (`_report`, `_Reports.next`/`take_pidfd`): the descriptor rides with the pid line's first byte,
  is set non-inheritable on receipt, and any other descriptor is closed. EMFILE (MSG_CTRUNC) drops it into the
  "unavailable" path safely. Cleared.
- Time bounds: six grace periods after the deadline on a timeout (1 late first report + 4 for _keeper_cleanup + 1 for
  finish); five on a normal exit with cleanup_on_exit, since "reap" is sent only when not timed out (`elapsed >=
  timeout_s` excludes later starts). Cleared by trace.
- "reap" is sent only after the exit report, and _keeper_cleanup skips a late "exit" for "terminate". `exit_cleanup`
  and `cleanup` are mutually exclusive. Cleared.
- NONE_LEFT on Linux (an empty scan and no child per the kernel): cleared, except H1, where the result is FAILED and
  the process survives.
- macOS `_group_has_members` treats EPERM and ESRCH as "no member", with wording limited to "that the keeper can
  signal". Not contradicted; the XNU killpg1 behaviour is an external fact, covered by macOS CI (C11). Cleared
  (unverified here).
- macOS ESRCH at registration leads to a reap and then FAILED with REAPED_TEXT: a documented weaker outcome (cleared).
  The unbounded `proc.wait()` on that path is H8.
- `_terminate_posix` where /proc is another namespace's (`:685-691`): the command's zombie keeps the id, so SIGTERM,
  grace and SIGKILL to its group is safe, and NOT_VERIFIED says that nothing was checked. Cleared; the cost and the
  README gap are H9.
- `_ExitWatch` on Linux (`:845-854`): the status mapping (CLD_EXITED versus a signal) matches Popen; ECHILD sets
  `lost`. Cleared (R11 passes).
- `abort()` (`:933-944`): it signals the command only through its pidfd and closes control before waiting, so the
  keeper reads EOF. After finish, only the keeper's group, by pidfd or held id. Cleared, except H3.
- `_kill_all` 5 s sweep against finish(done=False) killing the keeper after three quarters of a grace period: the
  same in the base, so not introduced here. Cleared as not new.
- Windows `_cleanup_after_exit_windows`/`_supervise_windows`: an empty job gives NONE_LEFT; otherwise terminate and
  check; kill-on-close stays set with the flag. Cleared (not runnable here).
- host_watchdog: the flag reaches run() only when given, the summary is printed beside the outcome, and the exit code
  stays the command's even after a FAILED exit cleanup (decision C). Cleared (test_host_watchdog covers it).
- CI: the AppArmor sysctl is lifted only on the Linux runner of watchdog-containment, and HOLDSHORT_REQUIRE_PIDNS is
  set only there. The required gate job still skips R7 and R13. Consistent with the comments. Cleared (cannot be run
  here).
