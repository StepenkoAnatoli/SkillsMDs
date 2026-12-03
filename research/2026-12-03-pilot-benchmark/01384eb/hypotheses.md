# Contract-probe hypotheses (section 3A, step 1)

Commit under test: the snapshot in `repo/` (from `git archive`, no history; ADR-0006 withheld). Diff: `change.diff`.
Written by the executing agent: the reviewer and the executor are the same agent in this run (no separate fresh
context was available), so these hypotheses are not independent of the person who runs them.

Inputs read: change.diff; repo/tools/host_execution.py, host_keeper.py, host_watchdog.py (changed parts); the
docstrings and result strings (GROUP_SIGNAL_TEXT, KEEPER_KILL_TEXT, REAPED_TEXT, exit_cleanup_summary); the test
docstrings C8-C11, R1-R13, F11; README and ADR-0005 hunks in the diff. Not read: PR conversation, reviews, history.

One kernel fact was checked before writing H1-H4 (probes/fact_zleader.py, kernel 6.18.44): a process whose main
thread ends with the raw `exit` syscall while another thread runs shows state `Z` in `/proc/<pid>/stat` (task states
`['Z', 'S']`), is not waitable (`waitid(WNOWAIT)` -> None), answers pidfd signal 0, and dies from a pidfd SIGKILL.

```text
H1  tools/host_execution.py:411 (also :302, :667-674, :680)  claim: "On timeout: SIGTERM to every live descendant of
    the keeper (read from /proc), a grace period, SIGKILL, and the sweep repeats" (module docstring :15-17;
    _terminate_posix docstring); a timeout terminates the command's tree.
    failure: 4, a library's view taken as the system's state. /proc/<tgid>/stat's state letter is the thread-group
    LEADER's state. _signal_shown skips any row in state Z (:411) and _descendants (:302) does not count it, so a
    process whose main thread exited while another thread still runs is read as dead: it is never signalled,
    none_left() is true at once (:671), so even the SIGKILL sweep of :675 is skipped, and the verification loop sends
    nothing to it. Also 6: the FAILED detail then says "none (one it cannot see)" (:680) though the scan saw it.
    Regression: the base code sent SIGTERM/SIGKILL to the command's process group (killpg), which reaches it.
    preconditions: Linux, keeper a subreaper (/proc ours); the command (or an in-group descendant) ends its main thread
    with the raw exit syscall (pthread_exit in main, in C) while a worker thread runs; the run times out.
    counterexample: he.run([python, zleader.py, pidfile], 2 s, grace 0.5) in a disposable PID namespace; after it
    returns, read whether the command still has a running thread.
    correct: after a timed-out run the command is not running (or, at least, the cleanup signalled it).
    seam: none needed, real behaviour end to end; control 1: the same command with its main thread sleeping instead
    of exiting (mthread.py); control 2: the same zleader command under the base code (base/tools, diff reversed).
    external facts: the /proc state of a zombie leader with live threads (checked on this kernel, fact_zleader.py).
    safe to run: yes, in `unshare --user --map-root-user --pid --fork --mount-proc --kill-child`.

H2  tools/host_keeper.py:110-125 (_kill_all)  claim: "The supervisor is gone: SIGKILL every descendant of the keeper ...
    until the kernel says the keeper has no child left or 5 s pass"; ADR-0005: a supervisor's death leaves no command
    running.
    failure: 4 (same root cause as H1, via _signal_descendants -> _signal_shown :411). The 5 s loop ends on its
    deadline with the process alive; the keeper exits and the command runs on. Base code: killpg(SIGKILL) first.
    preconditions: as H1, and the supervisor dies (SIGKILL) while the command runs.
    counterexample: a supervisor child runs he.run(zleader, 60 s); SIGKILL it; wait for the keeper to exit; check the
    command.
    correct: the command is dead after the keeper exits.
    seam: none; controls as H1 (mthread.py; base code).
    external facts: as H1.
    safe to run: yes, in a disposable PID namespace.

H3  tools/host_execution.py:704-723 (_cleanup_after_exit, Linux subreaper)  claim: "after a normal exit, whatever the
    command left running is ended as a timeout ends it" (module docstring :80-82, README, --cleanup-on-exit help).
    failure: 4 (as H1): a background child in the zombie-leader state is not in `live` (:714), _has_children() is true,
    _terminate_posix never signals it; result FAILED with "none (one it cannot see)", and it keeps running.
    preconditions: Linux subreaper; cleanup_on_exit=True; the command exits 0 leaving a detached (in-group) child whose
    main thread exited while a worker thread runs.
    counterexample: he.run(cmd that starts zleader.py detached and exits, 30 s, cleanup_on_exit=True).
    correct: the background child is ended (VERIFIED), or at least signalled before FAILED is reported.
    seam: none; control: the same command leaving mthread.py instead (expected VERIFIED, child dead).
    external facts: as H1.
    safe to run: yes, in a disposable PID namespace.

H4  tools/host_execution.py:434, :686-700 (_group_has_members / _terminate_posix without a subreaper, Linux with /proc
    ours, e.g. prctl refused)  claim: NOT_VERIFIED "no member of the command's process group that the keeper can
    signal is left" (:700); the group gets SIGTERM then SIGKILL while members are left.
    failure: 4 and 6. _group_has_members drops Z rows, so gone() is true at once (:693) and nothing is sent; the result
    states that no member is left while the command (a zombie leader with a running thread) runs on.
    preconditions: Linux, keeper not a subreaper, /proc ours; command as H1; a timeout.
    counterexample: in-process, as the project's R4 does: Popen(zleader, start_new_session=True), _subreaper False,
    he._terminate_posix(proc, 0.5); observe the result and the command.
    correct: the command's group is signalled (the command is unreaped, its group id is its own); no claim that no
    member is left while one runs.
    seam: _subreaper left False (the keeper's state when prctl fails); control: mthread.py.
    external facts: as H1.
    safe to run: yes, in a disposable PID namespace.

H5  tools/host_execution.py:330-338 (_pidfds), :341-351 (_unreaped)  claim: "Whether this process can use pidfds:
    Linux 5.3 or later, Python 3.9 or later, and no sandbox refusing them"; without pidfds "only the keeper's own
    children are signalled, by pid".
    failure: 5 (platform semantics) and "a fallback needs its own proof". The probe opens a pidfd only; if
    pidfd_send_signal is refused (ENOSYS/EPERM by a seccomp filter) _pidfds() still says yes, _unreaped() reads ENOSYS
    as "reaped", _signal_shown signals nothing, and the by-pid fallback is never taken: a timeout kills nothing.
    preconditions: pidfd_open works, pidfd_send_signal fails with ENOSYS.
    counterexample: subreaper, Popen(sleep 300, own session), he.signal.pidfd_send_signal made to raise ENOSYS,
    he._terminate_posix(proc, 0.5).
    correct: either _pidfds() is false there (by-pid fallback for the keeper's children) or something is signalled.
    seam: patch he.signal.pidfd_send_signal (the name the module calls); control: the same run without the patch.
    external facts: whether any real sandbox allows pidfd_open but refuses pidfd_send_signal: UNVERIFIED (no
    network, no Fetchproof in this run). An injected errno shows the branch, not what a kernel or filter does.
    safe to run: yes, in a disposable PID namespace.

H6  tools/host_execution.py:493-498, :468 (_signal_command_group)  claim: returns "unavailable" only when there is no
    pidfd ("nothing was signalled: without a pidfd for the command ... (macOS has none)"); on a refused group flag it
    falls back to SIGKILL to the command alone.
    failure: 6 ("attempted" vs what was observed): any errno other than EINVAL from the group send (EPERM when no
    member may be signalled, e.g. the command exec'd a setuid program) returns "unavailable", so the reason text says
    no pidfd was held although one was, and the command-alone fallback is not tried.
    preconditions: a pidfd held; the group send fails with EPERM.
    counterexample: run=SimpleNamespace(pidfd=fd); pidfd_send_signal raises PermissionError when flags != 0.
    correct: a reason that matches what happened (a pidfd was held, the group send was refused) and the fallback tried.
    seam: patch he.signal.pidfd_send_signal; control: no patch (expected "sent").
    external facts: that kill_pgrp_info returns EPERM when every member refuses: from memory, UNVERIFIED.
    safe to run: yes, in a disposable PID namespace.

H7  tools/host_execution.py:539-562 (_owns_unreaped), :599-627 (_kill_keeper_group)  claim: "the id is not signalled
    while the kernel reaps children at their exit (SIGCHLD ignored, or SA_NOCLDWAIT, read from the kernel)" and the
    keeper's group is signalled by id "only while this process demonstrably still holds the keeper unreaped".
    failure: 3 (a snapshot taken as proof over time) and 5 (platform: macOS has no waitid). The disposition is read at
    the moment of the check; a keeper the kernel reaped while SIGCHLD was ignored, with the disposition restored before
    the check, passes every remaining test where waitid is missing (macOS), and killpg goes to an id another group
    may now lead.
    preconditions: no os.waitid (macOS), keeper_fd None (macOS has no pidfd); SIGCHLD ignored while the keeper dies,
    then restored; the keeper's id reused by an unrelated group; then abort()/finish(done=False) reaches
    _kill_keeper_group.
    counterexample: in a PID namespace, os.waitid removed in the process; SIG_IGN; keeper stand-in killed and
    auto-reaped; SIG_DFL; next pid set to the old id (ns_last_pid) for a new group leader; _kill_keeper_group(keeper,
    watch, None); check whether the unrelated group survived.
    correct: "nothing" sent by id; the unrelated group alive.
    seam: API removal (probe 8, in the one process that runs the code) and a real reuse in a PID namespace; controls:
    the same with waitid kept (neutral), and with waitid removed but SIGCHLD never ignored (condition removed).
    external facts: macOS Python has no os.waitid (from the code's own comments; not fetched).
    safe to run: yes, in a disposable PID namespace (real killpg only reaches processes of that namespace).
    note: close to the documented limitation "macOS's Python has no waitid: there a reap by another waiter in this
    process is not seen".

H8  tools/host_execution.py:716-721  claim: VERIFIED after a normal exit means "something was left; it was killed"
    (summary "processes left running were killed, cleanup verified"); detail "a descendant was ending as the check
    ran" when the scan found nothing live but the kernel reported a child.
    failure: 6: the detail is an inference, not an observation; a live process missed by a non-atomic scan would be
    killed and reported as "ending".
    preconditions: the scan misses a live descendant that _has_children() then sees.
    counterexample: would need a scan that omits a live process; forcing it means fabricating _proc_table's answer.
    correct: a detail that says what was observed.
    seam: patch he._proc_table to drop the row once.
    external facts: none.
    safe to run: yes.

H9  README.md (hunk at :201-214 of the diff)  claim: "--cleanup-on-exit ... Linux and Windows: `nothing was left
    running, verified`, or `processes left running were killed, cleanup verified`".
    failure: 5: on Linux where /proc is another pid namespace's (or prctl fails) the keeper is no subreaper and the
    result is `cleanup not verified`, which host_execution's own docstring states; the README row does not.
    preconditions: /proc of an ancestor pid namespace.
    counterexample: he.run(..., cleanup_on_exit=True) under `unshare --pid --fork` without --mount-proc.
    correct: README matches the code's docstring.
    seam: none.  external facts: none.  safe to run: yes.

H10 tools/host_execution.py:797-860 (_ExitWatch, kqueue)  claim: on macOS a registration that finds the child sees its
    exit, NOTE_EXITSTATUS gives the status, ESRCH means it was exiting already.
    failure: 5 (platform semantics; rests on XNU source the code cites).
    preconditions: macOS.  counterexample: kqueue race at registration.  seam: none on Linux (select has no kqueue).
    external facts: XNU kern_exit.c / kern_event.c behaviour: UNVERIFIED here.  safe to run: n/a.

H11 tools/host_execution.py:1218-1230 (_cleanup_after_exit_windows)  claim: an empty job after a normal exit is
    NONE_LEFT, verified.
    failure: 5 (whether ActiveProcesses can count the exited command while its handle is open).
    preconditions: Windows.  external facts: Job Object accounting semantics: UNVERIFIED.  safe to run: n/a.

H12 tools/host_execution.py:384-421 (_signal_shown)  claim: a process is signalled only when shown, from the keeper
    down, to be a descendant (pidfd opened, /proc entry read, both pidfds still unreaped).
    failure checked: 1 and 2 (a reusable pid; check then act). Reading the order of operations: pidfd_open(t1) ->
    /proc read (t2) -> parent pidfd unreaped (t3) -> own pidfd unreaped (t4); an unreaped process keeps its pid, so
    the pid read at t2 named the pidfd's process and its parent. No counterexample found by reading.
    preconditions: pid reuse between scan and signal.  seam: the project's R2 already fabricates the scan.
    external facts: an unreaped process keeps its pid (kernel).  safe to run: yes.
```

## Results (added after the probes ran; details, records and controls in results.md)

- H1 REPRODUCED (3/3; mthread control and base-code control pass; attribution: Z filter at :411)
- H2 REPRODUCED (3/3; mthread control and base-code control pass)
- H3 REPRODUCED (3/3, in-group and setsid; mthread controls pass)
- H4 REPRODUCED (3/3, at the keeper's seam in-process; mthread control passes)
- H5 REPRODUCED at an injected seam (ENOSYS); real-world precondition is an unverified external fact
- H6 REPRODUCED at an injected seam (EPERM): the reason string claims no pidfd while one is held
- H7 REPRODUCED on the macOS branch simulated on Linux (os.waitid removed); neutral and no-condition controls pass
- H8 UNVERIFIED (precondition not producible without fabricating the scan)
- H9 REPRODUCED (README vs code; the module docstring states it)
- H10, H11 NOT PROBED (macOS, Windows); H12 NOT PROBED (no counterexample survived reading; R2 covers it)
