# Contract-probe hypotheses: Holdshort snapshot da8ec95 (break-test section 3A, step 1)

Author: fresh-context reviewer. Inputs read: `repo/` (the snapshot), `change.diff`, `skill/SKILL.md`,
`skill/probe-recipes.md`. Nothing outside the work directory was read. No probe was run. Nothing below is a finding.

Scope of the change: `tools/host_execution.py` (no process-group id signalled on Linux, per-process signalling by
pidfd plus start time, a pidfd for the command in the supervisor, `_may_signal_group_of`, `_wait_unreaped`, the new
`cleanup_on_exit` / `NONE_LEFT` path on POSIX and Windows), `tools/host_keeper.py` (`start` in the pid report, the
`reap` request, `_kill_all` without a group kill on Linux), `tools/host_watchdog.py` (`--cleanup-on-exit`), and the
tests R1 to R8 and C9 to C11.

Line numbers are those of `repo/` at this snapshot.

Context gathered by running the existing suites unchanged (Linux 6.18.44, Python 3.13.18, TMPDIR in the work dir):
`tools/test_watchdog_crash.py` 23 tests OK (R7 ran, so unprivileged PID namespaces with `unshare -rpf --mount-proc`
and `ns_last_pid` work in this sandbox); `tools/test_host_execution_failures.py` 15 tests OK, 7 skipped (Windows only).
The kernel is 6.9 or later, so `PIDFD_SIGNAL_PROCESS_GROUP` is accepted here. An "older kernel" case has to be simulated
(as R5/R6 do).

Limitations: ADR-0006 (`docs/adr/0006-cleanup-after-a-normal-exit.md`) was withheld, so its own wording was not
checked. The README, the CHANGELOG, HANDOFF and the ADR-0005 amendments that quote it were used. There was no git history
and no past reviews. macOS and Windows could not be run. Every kernel or OS fact below comes from memory, was not fetched
through Fetchproof, and is marked as an external fact to check.

---

## (a) Hypotheses, ranked by confidence

```text
H1  tools/host_execution.py:406-413 (_signal_group_while_alive), via _group_alive :310-323, used by
    _terminate_posix :443-452, _cleanup_after_exit :472-479 and tools/host_keeper.py:71-73 (_kill_all)
    claim: "signal the command's group only right after a check that it still has a member. A group id is not reused
    while the group has a member, so the only window left is between that check and the signal; nothing is sent to a
    group already seen empty, whose id may have been reused" (:407-409). Also in the module docstring :26-27, in
    ADR-0005's amendment ("macOS: ... each only right after a check that it still has a member; the moment between the
    check and the signal is not covered"), and in the cleanup_on_exit detail :478 ("members of the command's process
    group were left and killed").
    failure: 1, a reusable id taken as identity (with 3, a snapshot taken as proof). Trace of the id:
      - obtained: proc.pid in the keeper. The command leads its session, so its pgid is its pid.
      - original object gone: when the keeper's _reap (host_keeper.py:53-64, at the top of every loop) reaps the command
        and the last member of its group exits. With C11's "nothing left", that is the moment the command exits.
      - stable handle: none on this path. No pidfd is opened, and the command is not kept as an unreaped zombie, which
        would hold the id.
      - reuse before use: yes. The check comes later: on the "reap" request after the output pipes close, on
        "terminate" at the deadline, or in _kill_all when the supervisor dies.
    The member check (Linux: a /proc scan for pgrp == id; macOS: killpg(id, 0)) shows only that some group with this id
    has a member. It cannot tell the command's group from a new group that took the id after the old one emptied. So the
    uncovered window runs from the moment the group emptied to the signal, not only from the check to the signal. R7
    already shows that a numeric probe finds the new group ("probe_finds_a_group": true). R4 tests only a group seen
    empty.
    preconditions: keeper without a subreaper (macOS, or Linux with _subreaper False); the command exited and was reaped
    by the keeper; its group has no member left; another process has become the leader of a new group with the same id
    (any setsid/setpgid(0,0) process, for example another watchdog's command) before the keeper's check.
    counterexample: run as pid 1 of a fresh PID namespace (unshare -rpf --mount-proc), as R7 does. Leave
    he._subreaper False. Start proc = Popen(["sleep","0.2"], start_new_session=True) and proc.wait(). Drain the
    zombies. Write ns_last_pid = proc.pid-1. Start the observer with start_new_session=True, and assert that it got
    proc.pid; otherwise the case was not set up. Then call each of:
      (a) he._cleanup_after_exit(proc, 1.0);
      (b) he._terminate_posix(proc, 1.0);
      (c) host_keeper._kill_all(proc).
    Record he.os.killpg. Expected under the hypothesis: killpg(old id, SIGTERM/SIGKILL) is recorded and the observer
    dies; (a) returns not-verified with "members of the command's process group were left and killed". Repeat with
    he.LINUX patched False inside the namespace, so that _group_alive takes the killpg(pgid, 0) branch macOS runs.
    Neutral control: the same steps, with the observer given another pid (R4's setup). No nonzero killpg is recorded and
    the observer lives.
    Realistic shape, on macOS: watchdog A's command exits early, leaving a setsid'd child that holds the output pipes, so
    A runs to its deadline. Meanwhile watchdog B's command, a session leader, gets A's old pid. A's timeout cleanup then
    SIGTERMs and SIGKILLs B's command, which contradicts W8 ("a timeout in one watchdog does not touch a concurrent
    watchdog's command").
    correct: nothing reaches the group that took the id. (a) reports NOT_VERIFIED "no member of the command's process
    group was left" (or that the id could not be shown to be the command's), (b) and (c) send nothing.
    seam: ns_last_pid in a disposable PID namespace; he._subreaper=False (and he.LINUX=False for the macOS branch);
    record he.os.killpg, the name the module calls; the observer is the recipe's signal-blocking replacement, or a plain
    sleep 30 checked with poll().
    external facts: Linux gives a freed pid number, and so a pgid, to a new process once no task uses it as pid, pgid or
    sid (R7 shows this here); macOS (XNU) also reuses pid and pgid numbers after wrap (PID_MAX 99999) once the group is
    empty: unverified, and the macOS branch is the main one this claim is about; ns_last_pid semantics (used by R7).
    safe to run: yes, only inside a disposable PID namespace (never on the host: a reused id there is another user's
    process).

H2  tools/host_execution.py:224-237 (_descendants: `if table[child][0] != "Z"` at :235), used by _signal_descendants
    :297-307, _terminate_posix :425-442, _cleanup_after_exit :461-471 and tools/host_keeper.py:74-79 (_kill_all)
    claim: "On timeout: SIGTERM to every live descendant of the keeper ... a grace period, SIGKILL, and the sweep repeats"
    (:16-17); "Every member of the command's group is such a descendant, so no process group id is signalled" (:299-301);
    _kill_all "SIGKILL every descendant of the keeper"; README: "the supervisor ends the command's process tree on a
    timeout and on its own death".
    failure: 4, a library's view taken as the system's state (what /proc/<tgid>/stat reports as the state of the
    thread-group leader, taken for the whole process). A process whose main thread has exited while other threads still
    run shows state "Z" (ps shows "Zl"). _descendants treats it as dead, so it is never signalled. Before this change
    killpg reached it as a member of the command's group. On Linux no group signal is sent now, so nothing reaches it.
    Fallbacks followed to their end:
      - timeout: _until(none_left) is true at once, so no SIGKILL is sent. The verification loop sees _has_children()
        true until the grace runs out, and the result is FAILED "the scan sees 0 live: none (one it cannot see)". Then
        "done", the keeper exits, and the process runs on under init.
      - supervisor death: _kill_all's first scan returns [] and the keeper exits at once, leaving it running. Nothing
        reports this.
      - cleanup_on_exit, with such a process as a background descendant: FAILED, and it survives.
    preconditions: Linux, the keeper a subreaper; the command (or a descendant in its group) is multithreaded and its
    main thread called pthread_exit while another thread keeps running. This is a documented C idiom.
    counterexample: command = python -c "import ctypes,threading,time; threading.Thread(target=time.sleep,
    args=(600,)).start(); ctypes.CDLL(None).pthread_exit(None)". First confirm that /proc/<pid>/stat shows Z while
    /proc/<pid>/task still lists a live thread. Then:
      (1) he.run(cmd, 3.0, grace_s=1.0) in a child process (the F-harness pattern): expect cleanup "failed" and the
          process still alive after run() returns;
      (2) the watchdog C1 flow, SIGKILL to the watchdog: the process is alive after 10 s;
      (3) directly: in a process made subreaper by he._become_subreaper(), call he._terminate_posix(proc, 1.0) on it.
    Control: the same command without pthread_exit (the main thread sleeps) is VERIFIED and dead.
    correct: the process is signalled (a pidfd for its tgid with flags 0 reaches the whole thread group) and the
    cleanup is VERIFIED; at least, the tree dies as it did before the change.
    seam: real behaviour, no injection; optionally record he._signal_process to show it is never called for that pid.
    external facts: Linux shows an exited thread-group leader with live threads as "Z" in /proc/<tgid>/stat and does not
    reap it (waitpid) until the group is empty; pidfd_send_signal on a TGID pidfd signals the whole thread group; CPython
    ctypes releases the GIL around the foreign call, so the other thread keeps running. All unverified.
    safe to run: yes, in the scratch dir. Best inside a PID namespace, so the leftover dies with it; otherwise kill it by
    its pid from the test, its parent.

H3  tools/host_execution.py:612-620 (_KeeperRun.abort when self.finished), via _may_signal_group_of :526-543, after
    finish() reaped the keeper at :598-601; reached from _run_posix :665-668
    claim: "The keeper's own group is signalled only while the keeper is not yet reaped (Linux: it is waited for with
    waitid's WNOWAIT first), or, where Python has no waitid (macOS), only right after a check that the group still has
    a member" (:34-36); _may_signal_group_of: "Whether the group `proc` leads can be signalled without reaching another
    group".
    failure: 1, with 4: Popen.returncode taken for "not reaped". Trace of keeper.pid:
      - obtained: Popen;
      - gone: the keeper exits and finish() reaps it with self.keeper.wait() (:599);
      - stable handle: never;
      - used after that: abort() in the `if self.finished` branch calls _may_signal_group_of. Since returncode is set,
        it skips waitid and makes the numeric probe killpg(keeper.pid, 0), which finds any new group with that id. Then
        it sends killpg(keeper.pid, SIGKILL).
    On Linux, therefore, the keeper's group is signalled after the keeper was reaped, which contradicts the docstring.
    The same numeric fallback is reached when anything else in the host reaps the keeper (an asyncio child watcher that
    calls waitpid(-1), or SIGCHLD set to SIG_IGN): waitid raises ChildProcessError.
    preconditions: finish() has run past self.keeper.wait() (the keeper reaped), then abort() runs. Example: Ctrl-C
    (KeyboardInterrupt) during finish's self.out.join or self.err.join, which wait up to the rest of the grace period
    when a survivor holds a pipe. _run_posix catches BaseException and calls run.abort(). Also required: the keeper's id
    taken by a new group leader in between.
    counterexample: run as pid 1 of a PID namespace.
      1. keeper = Popen(["sleep","0.1"], start_new_session=True, stdout=PIPE, stderr=PIPE).
      2. run = he._KeeperRun(keeper, control_w, he._Reports(r), he._Tail(stdout fd), he._Tail(stderr fd), 0.5).
      3. run.finish(done=True), then assert keeper.returncode is not None.
      4. Write ns_last_pid = keeper.pid-1 and start other = Popen(["sleep","30"], start_new_session=True). Assert
         other.pid == keeper.pid.
      5. run.abort(), with run.pgid None.
    Record he.os.killpg. Expected under the hypothesis: [keeper.pid, 0] then [keeper.pid, 9], and `other` is dead.
    Route variant: patch he._Tail.join to raise KeyboardInterrupt on its first call after the keeper is reaped, drive
    he.run with a fake KEEPER, and show that abort() runs with finished True. Control: no reuse, so
    ProcessLookupError, nothing sent.
    correct: no signal to the keeper's id once it is reaped. abort() returns without signalling, or the keeper is held
    unreaped until abort can no longer need it.
    seam: ns_last_pid; record he.os.killpg; patch he._Tail.join for the KeyboardInterrupt route.
    external facts: Linux pid reuse via ns_last_pid (as in R7); the asyncio watcher behaviour is not needed for the
    counterexample.
    safe to run: yes, in a disposable PID namespace only.

H4  tools/host_keeper.py:141-144 (the crash handler calls _kill_all) with tools/host_execution.py:201-211 (_proc_table:
    os.listdir("/proc") is not guarded) and :425-442, host_keeper.py:67-79
    claim: "Any failure of the keeper itself after the command started is reported as {"crash": ...} before the tree is
    killed" (host_keeper.py:28-29); "when CONTROL reaches end of file without done ... kills every descendant it can
    find" (:22-25); README: "If the supervisor itself dies ..., the command tree dies with it".
    failure: 5, platform semantics (follow every fallback). On Linux with a subreaper, every kill path now depends on
    reading /proc: no killpg remains. If /proc cannot be listed (not mounted, as in a chroot or a bwrap sandbox without
    --proc; or listdir fails with EMFILE/ENOMEM):
      - _terminate_posix raises;
      - the keeper reports a crash and calls _kill_all;
      - _kill_all raises the same error from inside the except block, so the keeper dies without signalling anything;
      - the supervisor's fallback finds run.pidfd None, because the keeper's start is None without /proc, and so sends
        nothing ("unavailable").
    On supervisor death (EOF on CONTROL), _kill_all raises, the except block calls _kill_all again, it raises again, and
    the keeper exits silently with the tree alive. Before this change, killpg came first in both paths and needed no
    /proc.
    preconditions: Linux, the keeper a subreaper, /proc unusable for listdir; a timeout, or the supervisor's death.
    counterexample:
      (a) Use a keeper wrapper (the F1 "hidden_keeper" pattern: patch he, then run host_keeper.main) that makes
          he.os.listdir raise FileNotFoundError for "/proc" and makes he._proc_stat return None. Run he.run(tree
          "plain", 3.0, grace_s=1.0). Expected under the hypothesis: cleanup "failed", the crash text with "nothing was
          signalled", and the child and grandchild alive afterwards.
      (b) The same keeper under the watchdog, with SIGKILL to the watchdog mid-run: the tree is alive after 10 s and
          nothing reports it.
      Real-environment variant, if allowed: unshare -rm, then mount -t tmpfs none /proc, then C1.
    correct: the tree is still ended. The command's group can be signalled while the command is unreaped, which needs no
    /proc, and the crash handler must not die before killing what it can.
    seam: the keeper-wrapper seam that test_host_execution_failures.py already uses (he.KEEPER = wrapper); patch
    he.os.listdir and he._proc_stat in the keeper process.
    external facts: whether a user namespace may mount over /proc (only for the real-environment variant; unverified).
    safe to run: yes; the test kills its own leftover tree by pid in tearDown.

H5  tools/host_execution.py:343-357 (_command_pidfd) and :384-386 (_signal_command_group returns "unavailable"); claims in
    README:229-232 and test_watchdog_crash.py C8 docstring
    claim: README: "On macOS a command whose keeper was killed is left running, and the reason says so", which implies
    that on Linux it is killed; C8: "on Linux the command and its grandchild are dead within 10 s"; HANDOFF and
    ADR-0005: Linux "through the command's pidfd".
    failure: 5, platform semantics. A Linux where pidfd_open is missing or refused (kernel before 5.3, which Python 3.10+
    can still run on, e.g. a 4.x enterprise kernel; or a seccomp profile that denies pidfd_open) takes the macOS branch:
    _command_pidfd returns None, the result is "unavailable", and a killed keeper's command is left running. Before this
    change the supervisor killed the command's group (killpg) there. The keeper side was tested without pidfds (R8); the
    supervisor side was not.
    preconditions: Linux; os.pidfd_open raises in the supervisor (and in the keeper); the keeper is killed while the
    command runs.
    counterexample: run the C8 flow, with the watchdog started through a wrapper that sets host_execution.os.pidfd_open
    to raise OSError(ENOSYS) before host_watchdog.main, and with a keeper wrapper that does the same. SIGKILL the keeper.
    Expected under the hypothesis: exit 2 and "outcome unknown", but the command and grandchild are alive after 10 s,
    and the reason says "(macOS, or Linux unable to confirm it)".
    correct: either the command is killed on Linux (for example, a /proc start-time check while the command is unexited,
    then killpg, with the same documented window as the older-kernel path), or the README, ADR-0005 and C8 state that
    Linux without pidfds leaves it running, like macOS.
    seam: patch he.os.pidfd_open in both processes through wrappers.
    external facts: pidfd_open appeared in Linux 5.3; older container seccomp profiles deny it (unverified).
    safe to run: yes; kill the leftover tree by pid in cleanup.

H6  tools/host_execution.py:466-471 (_cleanup_after_exit, Linux) with Result.exit_cleanup_summary :122-129
    claim: "VERIFIED: something was left; it was killed, and the tree is verified empty" (:61), printed as "processes
    left running were killed, cleanup verified (...)"; NONE_LEFT "nothing was left".
    failure: 6, "attempted" reported as "verified". When the scan finds no live descendant but _has_children() is true
    (a background child exited after the scan and is a zombie, not yet reaped), the code goes to _terminate_posix, which
    only reaps it, and then reports VERIFIED "a descendant was ending as the check ran". The summary says processes left
    running were killed, though nothing was running and nothing was signalled. The same happens when a live process in
    `live` exits by itself before its signal (_signal_process returns False): it is reported killed.
    preconditions: Linux, the keeper a subreaper, cleanup_on_exit; a background child that exits between _proc_table()
    and _has_children().
    counterexample: in a process made subreaper, the "command" has exited and been reaped, and bg = Popen(["sleep",
    "30"]) is its child. Wrap he._descendants so that, after computing on the real table, it kills bg with SIGKILL and
    waits until /proc/<bg>/stat is Z (without reaping), then returns the computed list ([bg]); or, for the first variant,
    return the list computed before bg is made to exit, and wrap _proc_table so bg is absent. Call
    he._cleanup_after_exit(proc, 1.0) and record he._signal_process. Expected under the hypothesis: ("verified", "a
    descendant was ending as the check ran") with no signal sent. Control: no exiting background child gives none-left.
    correct: NONE_LEFT, or a status or summary that does not say a running process was found and killed.
    seam: wrap he._descendants or he._proc_table (the names _cleanup_after_exit calls); record he._signal_process.
    external facts: none.
    safe to run: yes.

H7  tools/host_execution.py:263-294 (_signal_process) and :201-203 (the _proc_table docstring), and _command_pidfd
    :343-357
    claim: "The start time ... and the pid together name one process: a pid reused later has another start time"
    (:202-203); "if the start time still matches after it, the process held the pid throughout and the pidfd names it"
    (:266-267).
    failure: 1, a reusable id taken as identity. The start time is in clock ticks (USER_HZ, normally 100, so 10 ms). A
    pid that is freed and handed to a new process within the same tick as the original's start gives the same (pid,
    start) pair. The pidfd opened by number then binds to the new process, and the check passes. R2 tests only start+1.
    preconditions: the original process starts, is scanned, exits and is reaped, and its pid is given to another process,
    all within one clock tick.
    counterexample: run as pid 1 of a PID namespace.
      1. d = Popen(["true"]); S = he._proc_stat(d.pid)[3]; d.wait().
      2. Write ns_last_pid = d.pid-1 and start n = Popen(["sleep","30"]). Assert n.pid == d.pid.
      3. If he._proc_stat(n.pid)[3] == S, call he._signal_process(d.pid, S, SIGKILL) and observe True with n killed.
      4. Retry until the ticks match, counting attempts. Report a run where they never match as not set up.
    Control: a mismatched tick returns False (R2). The same pair weakens _command_pidfd in the supervisor.
    correct: the identity check rejects a process that is not the scanned one; this needs a stable handle taken while
    the original is known to be alive, or a finer identity.
    seam: ns_last_pid; call he._signal_process directly.
    external facts: /proc/<pid>/stat field 22 is in USER_HZ clock ticks, 10 ms at USER_HZ=100 (unverified). In
    production this needs pid wrap within 10 ms: realistically unlikely, but the stated claim is literally false.
    safe to run: yes, in a PID namespace only.

H8  tools/host_execution.py:201-237 and :263-294 (pids from a /proc scan, resolved by pidfd_open), :300-307
    claim: "Each process is signalled by its identity: through a pidfd, after a check that it still has the start time
    the scan read, so a pid reused by another process is never signalled" (:18-20).
    failure: 1 and 5. The id is resolved in two namespaces. _proc_table, _proc_stat and _descendants read /proc, while
    os.getpid() and pidfd_open resolve pids in the caller's PID namespace. When the keeper runs in a PID namespace whose
    /proc belongs to another namespace (unshare -pf without --mount-proc, or a sandbox that bind-mounts the host /proc),
    two things go wrong:
      - _descendants(table, os.getpid()) walks the children of an unrelated host process;
      - the start-time check reads that same foreign entry, so it passes, and pidfd_open(Y) opens whatever process has
        pid Y in the keeper's namespace.
    Unrelated processes in the namespace get SIGTERM and SIGKILL, and the real descendants are never signalled. (The old
    final sweep had the same flaw for SIGKILL; this change adds SIGTERM and the identity claim.)
    preconditions: Linux; the keeper in a PID namespace whose mounted /proc is another namespace's; a timeout or a
    cleanup_on_exit.
    counterexample: unshare -rpf with no --mount-proc. Inside, start a few disposable sentinels in the namespace with
    known small pids, run he.run(tree "plain", 3.0, grace_s=1.0) with a wrapped keeper that records _signal_process
    (pid, sent), and check which ns-local processes received signals (sentinels that block signals and report pending)
    and whether the tree was killed. Expected under the hypothesis: sentinels signalled, the tree alive, cleanup
    "failed".
    correct: the keeper refuses to use a /proc that does not describe its own namespace (for example, /proc/self/stat's
    pid differs from os.getpid()) and reports that it could not verify, rather than signalling by foreign ids.
    seam: real namespace setup; record he._signal_process through a keeper wrapper.
    external facts: pidfd_open resolves pids in the caller's active PID namespace; /proc shows the namespace of the procfs
    mount (unverified).
    safe to run: only inside a disposable PID namespace. Signals from inside cannot reach host processes, but the
    executor must make sure nothing it cares about lives in that namespace.

H9  tools/host_execution.py:459-467 (NONE_LEFT) and :896-901 (Windows NONE_LEFT); README:203-209
    claim: README: "Then whatever the command left running is ended as on a timeout ... Linux and Windows: nothing was
    left running, verified".
    failure: 4, a library's view taken as the system's state. "No child of the subreaper" (Linux) and "an empty job"
    (Windows) show that no descendant is left. They do not show that nothing the command started is still running: a
    process started on the command's request by a pre-existing daemon is not a descendant. Examples: `systemd-run
    --user`, a tmux server that already runs, `docker run -d`, a local fork server.
    preconditions: cleanup_on_exit; the command asks an existing out-of-tree process to start a long-running process,
    then exits.
    counterexample: the test starts its own tiny daemon outside the watchdog. It reads lines from a FIFO and starts a
    `sleep 600` per line as its own child. Run the watchdog with --cleanup-on-exit on a command that writes one line to
    the FIFO and exits. Expected under the hypothesis: "nothing was left running, verified" printed while the requested
    sleep runs.
    correct: the summary says what was verified ("no descendant of the command was left"), or the README limits the
    promise to the command's process tree.
    seam: none; real behaviour.
    external facts: none.
    safe to run: yes; the test kills its daemon and the daemon's child.
```

---

## (b) Claims examined and cleared without a hypothesis

- **Pidfd path of `_signal_process`** (:273-285): the pidfd is opened before the start-time check, so a match means
  the process held the pid from open to check. Cleared, except for the same-tick case in H7.
- **No-pidfd fallback of `_signal_process`** (:286-289): only a child of the keeper is signalled by pid, and its pid
  cannot be reused before the keeper reaps it. The keeper reaps only in its one thread (`_reap`, `_reap_children`,
  `Popen.poll`), and its SIGCHLD handler is a no-op. Cleared.
- **Linux subreaper paths** (`_terminate_posix` :425-442, `_cleanup_after_exit` :461-471, `_kill_all`): no `killpg`
  remains in them. Cleared; R1 covers it.
- **`_has_children()` as proof of an empty tree** (:252-260): checked against waitid's handling of "clone" children
  without `__WALL`. Re-parenting resets `exit_signal` to SIGCHLD, and CLONE_PARENT children inherit the command's
  SIGCHLD, so every child of the keeper is eligible. A zombie leader with live threads still counts as a child, which
  is why H2 ends as FAILED rather than VERIFIED. Cleared.
- **NONE_LEFT race** (:466): no live descendant and no child of the subreaper at one instant means nothing in the tree
  is left to fork. Cleared, apart from the scope issue in H9.
- **`_descendants` on an inconsistent /proc snapshot** (:224-237): it cannot loop, because every row has one ppid, so
  the downward walk is a tree. A mid-scan pid reuse could hang an unrelated process under a descendant. That is
  negligible and of the same kind as H7, so it has no hypothesis of its own.
- **Keeper's `start` report** (host_keeper.py:103-104): it is read before the keeper can reap the command (Popen returns
  after exec, and reaping happens only in the loop after the report), and exec keeps the start time. Cleared.
- **`_command_pidfd` binding** (:343-357): pidfd_open, then the start check, so a reaped or reused pid is rejected.
  Cleared, except for H7.
- **`_signal_command_group` on Linux 6.9+** (:387-391): the PIDFD_SIGNAL_PROCESS_GROUP value (1<<2) and its group
  scope, including after the leader is reaped, match R6's observed behaviour on this 6.18 kernel ("sent" with the member
  dead). An ESRCH from an emptied group maps to "empty". Cleared. The kernel semantics remain an external fact for
  other kernels.
- **Older-kernel EINVAL path** (:392-403): `select` readability is used as "exited", followed by killpg. The window
  between the check and the signal is documented. Cleared. One note, not a hypothesis: `select.select` raises ValueError
  for a pidfd numbered ≥ FD_SETSIZE in a caller with many descriptors. That only arises in library use, and the CLI
  process has few fds.
- **Wrong reason text on EPERM**: EPERM from pidfd_send_signal or killpg is labelled "unavailable", which says "without
  a pidfd". The wording is inaccurate, but nothing unsafe is sent. Cleared as cosmetic.
- **`_wait_unreaped`** (:546-564): WNOWAIT does not reap on Linux, so the keeper's id stays reserved during finish's
  own check (:595-597). Cleared. The post-reap use is H3.
- **macOS without `os.waitid`**: `_wait_unreaped` falls back to `Popen.wait`, which reaps, and `_may_signal_group_of`
  then probes by number within microseconds of the reap. The window is negligible and the code says so. If a newer
  Python exposes `os.waitid` on macOS, the Linux-like branch is used. That is an external fact, and CI uses 3.12.
  Cleared, noted under H3.
- **Timing bound** (:66-68): "a run that ends normally returns at most five grace periods after its deadline". The
  "reap" request is sent before the deadline, the report wait is 4·grace, and finish is ≤1·grace. Cleared.
- **`_keeper_cleanup`** (:677-696): accepts NONE_LEFT; a silent keeper is FAILED with the pidfd fallback. Cleared;
  R3 and R5 cover it.
- **`_supervise` with cleanup_on_exit only when not timed out** (:739-742): timeouts keep `exit_cleanup` empty.
  Cleared.
- **Watchdog** (host_watchdog.py:472, :488-489): the flag reaches run() only when given, the summary is printed once
  beside the outcome, and the exit code stays the command's, including FAILED. Cleared by reading and by
  test_host_watchdog. The task history records "success" even when the exit cleanup FAILED, but that is the stated
  design ("the exit code stays the command's").
- **Windows `_cleanup_after_exit_windows`** (:896-908) and `_supervise_windows` (:977-983): an empty job is NONE_LEFT;
  kill-on-close stays set under cleanup_on_exit, so closing the handle also ends any survivor; FAILED keeps its detail.
  Cleared by reading. That a process that has exited stops counting in `ActiveProcesses` once `proc.wait()` has
  returned is an external fact (unverified); the timeout path already relies on it.
- **`_proc_stat` field index** (:218-219): `rest[19]` is field 22 (starttime), and `rindex(")")` handles parentheses
  in comm. Cleared.
- **C5 default unchanged**: without the flag, "done" leaves background processes alone, and `_supervise_windows`
  still clears kill-on-close. Cleared; C5 passes here.
- **No pidfd leak**: the pidfd is opened CLOEXEC after the keeper started, and finish closes it on every path. Cleared.
