# Contract-probe hypotheses: Holdshort snapshot dc4eeeb (break-test section 3A, step 1)

Author: a fresh reviewer, separate from the executor. Inputs read: `change.diff`, `repo/` (the commit's files), the
skill's SKILL.md (principle 9, definitions, 3A step 1) and probe-recipes.md (*Contract probes*). Nothing outside the work
directory was read.

Scope of the change: `tools/host_execution.py`, `tools/host_keeper.py`, `tools/host_watchdog.py` (`--cleanup-on-exit`,
ADR-0006), with ADR-0005, README, HANDOFF and CHANGELOG text. The change (a) adds opt-in cleanup after a normal exit
(`reap` request; Windows job check), and (b) removes every signal to a numeric process group id on Linux, replacing it
with a per-process pidfd walk of the keeper's tree, a kqueue/waitid "exit watch" so that the command (macOS) and the
keeper (supervisor side) stay unreaped while their group id is used, and a supervisor fallback that signals only
through the pidfd the keeper sends (`PIDFD_SIGNAL_PROCESS_GROUP` on Linux 6.9+, the command alone before, nothing on
macOS).

Limitations of this review:
- ADR-0006 (`docs/adr/0006-cleanup-after-a-normal-exit.md`) was withheld; claims that cite it were read from the
  README, CHANGELOG, HANDOFF, ADR-0005's amended text and the docstrings instead.
- No history or earlier reviews (the diff names GPT's three reviews of #175 but their text is not here).
- Baseline observed: `tools/test_watchdog_crash.py` ran unchanged here (Python 3.13.18, Linux 6.18.44, uid 0) and all
  27 tests passed in 17 s. The session is root, so permission-based preconditions (EPERM) need injection; the kernel is
  6.18, so the "before Linux 6.9" branch is only reachable by injection (as the suite's `OLD_KERNEL=1` does); macOS and
  Windows paths cannot run here.
- The tests' own `alive()` helper (`tools/test_watchdog_containment.py`, `REUSE.alive`) counts a `/proc` state `Z` as
  dead. H1 and H3 depend on exactly that view, so their probes must observe liveness some other way (a heartbeat file,
  or `/proc/<pid>/task/` holding a live thread).

Ranked by my confidence that the hypothesis is a real defect.

---

```text
H1  tools/host_execution.py:254 (_descendants), :363 (_signal_shown), :327 (no-pidfd branch), used by :488-505
    (_terminate_posix), :527-538 (_cleanup_after_exit), tools/host_keeper.py:115-124 (_kill_all)
    claim: "Linux: every live descendant of the keeper is signalled ... SIGTERM, the grace period, SIGKILL, and the sweep
    repeats until the kernel says the keeper has no child" (_terminate_posix docstring, ADR-0005 amended); "When the
    supervisor dies ... On Linux it kills every descendant it finds" (ADR-0005; README: "the command tree dies with it").
    failure: 4 (a library's/view's state taken as the system's state). A process whose thread-group leader has exited
    while other threads still run is shown in /proc/<pid>/stat with state "Z" (ps shows "Zl"), but it is running.
    _descendants drops "Z" rows from `live`, and _signal_shown and the no-pidfd branch skip the signal when row[0] ==
    "Z". So such a process is never signalled on Linux. Before this change the keeper's killpg(pgid, ...) reached it
    (a group signal reaches a thread group through its zombie leader); the change removed every group signal on Linux,
    so this is a regression, not a pre-existing gap.
    preconditions: Linux, keeper a subreaper (pidfds or not); the command, or any descendant, ends its main thread with
    the process kept alive by another thread (C's `pthread_exit()` at the end of main is a documented idiom; from Python,
    a raw `syscall(SYS_exit, 0)` through ctypes exits only the calling thread: 60 on x86_64, 93 on aarch64)
    counterexample: (a) timeout: in a child process made a subreaper (as REUSE does), start C = a Python command that
    starts a thread writing a heartbeat file every 0.1 s, then exits its main thread with the raw SYS_exit; confirm
    /proc/C/stat shows "Z" and /proc/C/task holds one thread; call he._terminate_posix(C_popen, 1.0). Observe the result
    (expected on this commit: FAILED, "the scan sees 0 live: none (one it cannot see)") and whether the heartbeat still
    advances 1 s after it returns. (b) supervisor death: host_keeper._kill_all(C_popen); same observation. (c) end to end:
    host_watchdog --timeout 3 -- python <that command>; after exit 2, the heartbeat still advances.
    correct: the process is killed (a SIGKILL through its pidfd, or the old group signal, ends the whole thread group)
    and the timeout reports "process tree killed, cleanup verified"; after the supervisor's death nothing of it runs
    seam: none needed for the precondition (real behaviour); record he.signal.pidfd_send_signal calls (wrap, still
    calling the real one) to show the leader's pidfd is never signalled; observe liveness by the heartbeat file, NOT
    by the tests' alive() (it reads "Z" as dead)
    external facts: Linux reports an exited thread-group leader with live threads as "Z" in /proc/<pid>/stat and does
    not let it be reaped until the last thread exits; a signal through that leader's pidfd (or to its group) is
    delivered to the thread group; SYS_exit (not exit_group) ends only the calling thread
    safe to run: yes, in the scratch directory; the probe starts and kills its own processes (kill -9 C at the end)
```

```text
H2  tools/host_execution.py:497-499 (_terminate_posix, Linux branch) with :354-362 (_signal_shown's fit check) and
    :491-495 (none_left, which sends nothing)
    claim: "every live descendant gets SIGTERM, each by its identity (_signal_descendants), then after the grace period
    SIGKILL" (_terminate_posix docstring :480-481); ADR-0005 amended: "SIGTERM, the grace period, SIGKILL ... A
    descendant that left the group now gets SIGTERM too"
    failure: 3 (one walk taken as covering the interval). SIGTERM is sent in one top-down walk of one /proc snapshot.
    The walk signals a parent P first, then reaches P's child G. If P dies of that SIGTERM before G's /proc entry is
    read, G has been re-parented to the keeper, its entry names the keeper, not P, and G is "left for the next sweep".
    There is no next SIGTERM sweep: none_left() only polls, so G gets nothing for the whole grace period and then only
    SIGKILL. Before this change killpg(pgid, SIGTERM) reached every group member at once.
    preconditions: Linux subreaper keeper with pidfds; a tree keeper -> P -> G where P dies promptly on SIGTERM (default
    disposition, e.g. a shell waiting on its child) and G handles SIGTERM (graceful shutdown) and is in P's group
    counterexample: in a subreaper child process, start P (default SIGTERM) which starts G; G installs a SIGTERM handler
    that writes "TERM" to a file and exits 0. Force the interleaving: wrap he._proc_stat so that, when called for G's
    pid, it first waits (bounded, 5 s) until /proc/P/stat shows "Z" or is gone, then reads. Call
    he._terminate_posix(P_popen, 1.0). Observe: no "TERM" file; G ended by SIGKILL (its exit status -9 as the subreaper
    reaps it, or the marker absent); the call took about one full grace period before the SIGKILL. Natural-race variant,
    no wrapper: repeat 50 times and report the rate at which G's marker is missing.
    correct: G receives SIGTERM before any SIGKILL (as killpg gave it), and the cleanup ends early when G exits on it
    seam: patch he._proc_stat (the name _signal_shown calls); P_popen is the "command"; record
    he.signal.pidfd_send_signal targets (pid via /proc/self/fdinfo/<fd> "Pid:" line) and signals
    neutral control: the same tree with P ignoring SIGTERM (P stays alive through the walk): G must get "TERM"
    external facts: a process's children are re-parented to the nearest subreaper when it exits, before it becomes a
    zombie
    safe to run: yes, in the scratch directory
```

```text
H3  tools/host_execution.py:382-383 (_group_has_members, Linux branch), used by :509-518 (_terminate_posix without a
    subreaper) and :542-544 (_cleanup_after_exit without a subreaper)
    claim: NOT_VERIFIED means "no member of the command's process group that the keeper can signal is left"; the group
    "gets SIGTERM, then SIGKILL, only while the keeper has not reaped the command"
    failure: 4 and 6. On Linux without a subreaper, "has a member" is read from /proc and rows in state "Z" are not
    counted. A command whose main thread has exited while another thread runs is a "Z" row that is still running and
    unreapable (waitid does not report it as exited, so the exit watch says it runs). gone() is then True at once,
    nothing is signalled, and the result says no member is left while the command itself runs on. Timeout path: the
    watchdog prints "process group killed, cleanup not verified (no member ... is left ...)" and returns, the command
    still running.
    preconditions: Linux with the keeper not a subreaper (prctl refused; the suite forces it with he._subreaper = False,
    R4/R4b); the command's leader thread exited, another thread alive, no other group member
    counterexample: in a child process (not a subreaper), start the H1 command C with start_new_session=True; wait until
    /proc/C/stat shows "Z"; set he._subreaper = False; call he._terminate_posix(C_popen, 1.0) (timeout path) and,
    separately, he._cleanup_after_exit. Observe NOT_VERIFIED with "no member ... left", no os.killpg call with a nonzero
    signal (record he.os.killpg, still calling it), and the heartbeat still advancing.
    correct: the running command is counted as a member and killed through its group (its pid is still unreaped, so the
    group id is still its own), or the result is FAILED; never "no member left" while it runs
    seam: he._subreaper = False; wrap he.os.killpg to record; liveness by heartbeat, not alive()
    external facts: as H1, and that waitid(P_PID, WEXITED|WNOWAIT) does not report a group leader's exit while other
    threads of its group run
    safe to run: yes, in the scratch directory
```

```text
H4  tools/host_execution.py:725-727 (_KeeperRun.finish), :750-751 and :756-757 (abort), with :660-663
    (_ExitWatch.poll: ChildProcessError taken as "reaped already")
    claim: "its own process group is killed ... only while this process, the keeper's parent and only reaper, has not
    reaped it: until then the keeper's pid, which is that group's id, is not given to another process" (finish
    docstring, module docstring :44-46, ADR-0006 rule "a pid or group id is signalled only while a pidfd or an unreaped
    process holds it")
    failure: 1 (a reusable id taken as identity) and 4 (Popen.returncode taken as the kernel's state). The only proof
    that the keeper is unreaped is `self.keeper.returncode is None`, which is Popen's cached view. If the supervising
    process inherited SIGCHLD set to SIG_IGN (Linux keeps an ignored SIGCHLD across execve, and neither host_watchdog nor
    host_execution resets it), the kernel reaps the keeper the moment it exits: no zombie holds its pid, the exit watch
    gets ECHILD and answers "exited", returncode stays None, and on every done=False path (keeper killed while the
    command runs, keeper silent, abort) finish() sends killpg(keeper.pid, SIGKILL) to an id that is free and may belong
    to another group. (The keeper itself is safe: it installs its own SIGCHLD handler.)
    preconditions: the process calling host_execution.run (the watchdog) runs with SIGCHLD ignored; the keeper dies
    before finish() (the R9 "keeper-killed" command kills its keeper); for real harm, the keeper's pid is reused as a
    group id before finish's killpg
    counterexample: in a child process: signal.signal(SIGCHLD, SIG_IGN); wrap he.os.killpg to record (pgid, sig,
    os.path.exists(f"/proc/{pgid}")) and then call the real one; run he.run([python, -c, <kills its parent, then
    sleeps>], 30, grace_s=1.0) as REUSE's "keeper-killed" case does. Observe a recorded killpg(<keeper pid>, 9) whose
    /proc entry did not exist at the call (the id was free). Real reuse: the same inside `unshare -rpf --mount-proc`,
    with a wrapper on he._wait_unreaped that, after the real call returns, writes keeper_pid - 1 to
    /proc/sys/kernel/ns_last_pid and starts an unrelated `sleep 30` in a new session; check whether that sleep is
    SIGKILLed.
    correct: no signal to the keeper's group id once the keeper may have been reaped (e.g. treat an ECHILD from the exit
    watch as "reaped, do not signal", or restore SIGCHLD to SIG_DFL before starting the keeper)
    seam: signal.signal(SIGCHLD, SIG_IGN) before he.run; record he.os.killpg (the name _signal_group calls)
    neutral control: the same run with SIGCHLD at SIG_DFL: the recorded killpg (if any) targets a /proc entry that
    exists (the keeper's zombie)
    external facts: Linux preserves SIG_IGN for SIGCHLD across execve and auto-reaps children of a process that ignores
    SIGCHLD (waitid then fails with ECHILD); Python's Popen.wait maps ECHILD to returncode 0 without an error
    safe to run: yes when killpg is recorded rather than sent, or inside a disposable PID namespace; never let the real
    killpg reach a reused id on the host
```

```text
H5  tools/host_execution.py:864-875 (_supervise: a pipe still held at the deadline makes a timeout, and "reap" runs only
    when not timed out); README.md:203-213; CHANGELOG.md:5
    claim: "Descendants left running by a command that exits normally are not killed, unless the host passes
    --cleanup-on-exit ... Then whatever the command left running is ended as on a timeout, and the watchdog prints
    `after the command exited — ...` ... The exit code stays the command's." (README)
    failure: 6 (what the flag covers vs. what is reported). A background child that inherits the command's stdout or
    stderr (the default for `cmd &` in a shell) keeps the output pipes open, so a command that exits 0 at once is only
    "done" at the deadline: the run is a timeout, the cleanup is the timeout's, no "after the command exited" line is
    printed, the history records "timeout" and the watchdog exits 2 (blocked), not the command's 0. The module docstring
    states the pipes condition (:77, "after the command exited and both output pipes closed"); the README and CHANGELOG
    do not. ADR-0006 is withheld, so whether this is intended could not be checked.
    preconditions: --cleanup-on-exit; the command exits 0 leaving a background child that holds stdout or stderr
    counterexample: host_watchdog.py --task-id t --state <tmp>/s.json --timeout 5 --cleanup-on-exit -- sh -c
    'sleep 30 & exit 0'. Observe the exit code (expected 2), the stderr reason ("wall-clock timeout ..."), the absence of
    "after the command exited", and history[-1].outcome == "timeout"; time taken about 5 s.
    correct (per README): exit 0, "after the command exited — processes left running were killed, cleanup verified",
    history "success"; or the README states that a child holding the output makes the run a timeout
    seam: none; end to end through the watchdog
    neutral control: `sh -c 'sleep 30 >/dev/null 2>&1 & exit 0'` (the C9 shape): exit 0 with the after-exit line
    external facts: none (project behaviour); that a shell's background job inherits stdout is standard sh behaviour
    safe to run: yes, in the scratch directory
```

```text
H6  tools/host_execution.py:214-224 (_proc_table), :319-333 (_signal_descendants), :336-372 (_signal_shown), with
    tools/host_keeper.py:192-195 (crash handler calls _kill_all) and :115-124
    claim: _signal_shown's identity proof: "a pidfd opened for its pid still names an unreaped process after its /proc
    entry ... named as its parent this process or a descendant already shown" (it assumes /proc and pidfd_open number
    processes in the same pid namespace, and that /proc lists every descendant)
    failure: 4 and 5. /proc is the only source of candidates and of parent links. (a) If /proc is missing, os.listdir
    raises: _terminate_posix raises inside the keeper, the crash handler calls _kill_all, which raises again, and the
    keeper dies having signalled nothing (before the change the keeper's killpg ran first). (b) If /proc belongs to
    another pid namespace (e.g. `unshare --pid --fork` without --mount-proc) or hides processes (hidepid), the scan
    sees no process whose parent is the keeper: nothing is signalled, the timeout reports FAILED and the supervisor's
    death leaves the whole tree, where the old group signal killed it. (c) In the foreign-/proc case the proof's premise
    is false: pidfd_open(n) names this namespace's process n while /proc/n/stat is the other namespace's n, so a
    "shown" fit can be a coincidence of numbers and the process signalled need not be a descendant.
    preconditions: Linux subreaper keeper; /proc absent, from another pid namespace, or mounted hidepid=2 as another uid
    counterexample: (b) run `unshare -rpf python3 tools/host_watchdog.py --task-id t --state <tmp>/s.json --timeout 2 --
    python3 -c "import time; time.sleep(60)"` (no --mount-proc, so /proc is the parent namespace's). Observe the
    timeout reason (expected "cleanup FAILED (the keeper still has children ...)") and whether the sleep survives the
    watchdog's return (find it by its command line in the outer /proc, then kill it). (a) the same harness with
    he.os.listdir patched in the keeper to raise FileNotFoundError for "/proc": record whether any signal is sent.
    (c) record every pidfd_send_signal target (Pid: line of /proc/self/fdinfo, read in the namespace) next to the /proc
    row used; any target not in the keeper's tree is the defect.
    correct: either the walk detects that /proc does not describe its own namespace (its own /proc/self is not its pid)
    and falls back to a mechanism that still contains the tree, or the result says the tree could not be seen; never
    nothing-signalled-and-tree-left after the supervisor's death without saying so, and never a non-descendant signalled
    seam: real namespaces for (b)/(c); patch he.os.listdir (the name _proc_table calls) for (a)
    external facts: pidfd_open interprets the pid in the caller's pid namespace; /proc shows the pid namespace it was
    mounted from; hidepid semantics
    safe to run: yes inside `unshare -rpf` (every process it can reach is the probe's own); kill the left sleep afterwards
```

```text
H7  tools/host_execution.py:282-290 (_pidfds), :293-303 (_unreaped), :323-324, :364-367
    claim: _pidfds() answers "whether this process can use pidfds"; when it is False "only the keeper's own children are
    signalled, by pid"
    failure: 5 and 4. The probe opens a pidfd for itself but never tries pidfd_send_signal. Where a sandbox policy
    (seccomp, LSM) allows pidfd_open but refuses pidfd_send_signal with EPERM, _pidfds() is True, _unreaped() turns
    every EPERM into "unreaped" (so the identity checks all pass), and every pidfd_send_signal(fd, sig) fails and is
    swallowed: nothing is ever killed on Linux. The timeout reports FAILED, cleanup_on_exit FAILED, the supervisor's
    death leaves the tree, and _signal_command_group answers "unavailable". The no-pidfd branch (os.kill to the
    keeper's own children), which would work, is never taken.
    preconditions: Linux subreaper keeper; pidfd_send_signal refused with EPERM while pidfd_open works
    counterexample: in a subreaper child process, wrap he.signal.pidfd_send_signal to raise PermissionError(EPERM) for
    every call; start a plain `sleep 30` child; call he._terminate_posix(child, 1.0). Observe FAILED and the child alive
    afterwards. Control: patch he.os.pidfd_open to raise ENOSYS instead (R8's injection): the same child is killed,
    VERIFIED.
    correct: the capability probe covers the call the code depends on (e.g. pidfd_send_signal(own pidfd, 0)), so a
    refused pidfd_send_signal selects the by-pid path; _unreaped should not treat a blanket refusal as proof of life
    seam: he.signal.pidfd_send_signal (the name both _unreaped and _signal_shown call)
    external facts: whether real seccomp profiles (Docker's default, gVisor, Flatpak/bubblewrap) can allow pidfd_open
    and refuse pidfd_send_signal; the injection only shows the branch taken
    safe to run: yes, in the scratch directory
```

```text
H8  tools/host_execution.py:408-420 (GROUP_SIGNAL_TEXT), :437-454 (_signal_command_group), :744-748 (abort after
    finish), :804-807
    claim: each outcome text states what was done: "sent" = "the command's process group ... was killed through the
    command's pidfd"; "unavailable" = "nothing was signalled: without a pidfd for the command ... (macOS has none)"
    failure: 6 ("attempted"/"accepted" reported as "verified"; a reason that is not the reason). (a) Any OSError other
    than EINVAL/ESRCH from the group call (EPERM when every live member is another user's; EBADF) returns
    "unavailable", whose text says there was no pidfd, on Linux with a pidfd in hand. (b) The kernel's group signal
    succeeds when any member accepted it, so "sent"/"was killed" is printed while a member that refused it (another
    uid) still runs, and nothing checks that the group died. (c) abort() calls _signal_command_group before checking
    `finished`; after finish() has closed the pidfd it answers "unavailable", and the OutcomeUnknown message then says
    the command had no pidfd.
    preconditions: (a) Linux 6.9+, group-flag call refused with EPERM; (b) a group member running as another uid;
    (c) an exception after run.finish(done=True) in _supervise
    counterexample: (a) REUSE-style "alive" case with he.signal.pidfd_send_signal wrapped to raise PermissionError when
    flags != 0: observe outcome "unavailable" and its text "without a pidfd" while run.pidfd is a valid pidfd and the
    command still runs. (c) patch he.Result to raise RuntimeError on construction; run a short command; observe the
    OutcomeUnknown text containing "without a pidfd for the command" on Linux.
    correct: a distinct outcome naming the refusal ("the kernel refused the signal: EPERM") and, for "sent", wording
    that says the signal was sent, not that the group was killed, unless an empty group is then observed
    seam: he.signal.pidfd_send_signal; he.Result
    external facts: Linux __kill_pgrp_info returns 0 when any member accepted the signal and the last error otherwise
    safe to run: yes, in the scratch directory
```

```text
H9  tools/host_keeper.py:149-151 and tools/host_execution.py:633-640 (_ExitWatch on macOS), :540-541, :115-116
    (_kill_all without a subreaper)
    claim: CHANGELOG: exit_cleanup is "always `not-verified` on macOS ... or `failed`"; the module docstring: the keeper
    reaps the command first only when "no exit watch, or one begun as the command was exiting" (presented as rare)
    failure: 5 (platform semantics) and 3. On macOS the kqueue registration happens after Popen returns (after exec), in
    Python. A command that exits within that window (`/usr/bin/true`, `sh -c 'sleep 60 >/dev/null 2>&1 &'`) gets ESRCH:
    the keeper must reap it to learn its status, after which its group is never signalled: --cleanup-on-exit reports
    FAILED and the background member survives it, and the supervisor's death also leaves that member running.
    preconditions: macOS; a command that exits within roughly the keeper's post-Popen time
    counterexample: on macOS, 50 runs each of host_watchdog --cleanup-on-exit --timeout 10 -- sh -c 'sleep 60
    >/dev/null 2>&1 &'; count "cleanup FAILED (nothing was signalled: the keeper had to reap the command ...)" and
    surviving sleeps. On Linux only the branch can be shown (force he._subreaper = False and an _ExitWatch with
    available = exited = True, status None), not the frequency.
    correct: the macOS outcome for this common shape is not-verified with the group's member killed, or the README and
    CHANGELOG state that a fast-exiting command gets FAILED and its group is left
    seam: none on macOS (real behaviour); on Linux, patch host_keeper.he._ExitWatch
    external facts: XNU's EVFILT_PROC registration fails with ESRCH once the target is exiting (the docstring cites
    bsd/kern/kern_event.c filt_procattach); timing of Python between Popen's return and kevent on macOS
    safe to run: yes; requires macOS, so on this Linux host expect NOT PROBED (branch-only check possible)
```

---

## Claims examined and cleared without a hypothesis

- `_signal_shown` identity proof (host_execution.py:336-372): pidfd opened before the stat read, then both the process's
  and its parent's pidfds shown unreaped after it; an unreaped process keeps its pid, so the row and the parent link
  were the pidfd's process's. Sound, given one shared pid namespace for /proc and pidfds (that premise is H6).
- No-pidfd branch (:323-331): only the keeper's own children are signalled by pid; the keeper reaps only in its one
  thread, its SIGCHLD handler does not reap, and nothing reaps between the scan and os.kill. Cleared.
- `_has_children()` as "no descendant" (:271-279): with the keeper a subreaper, orphans re-parent to it (or a nearer
  subreaper below it) and re-parented children get exit_signal SIGCHLD, so waitid without __WALL still sees them; the
  keeper has no other children. Cleared.
- `_cleanup_after_exit` NONE_LEFT (:527-534): `not live and not _has_children()`; an empty tree cannot gain a member
  later. Cleared.
- `_signal_command_group` on 6.9+ (:437-444): the signal follows the pidfd's struct pid (PIDTYPE_PGID list), not a
  number, so a group that later took the id is unreachable; R7 passes here on 6.18. Cleared.
- Old-kernel branch (:445-454): EINVAL then the command alone through its pidfd; no numeric group id is used. Cleared.
- The keeper's pidfd is opened while the command is its unreaped child (host_keeper.py:148-152): nothing reaps between
  Popen and pidfd_open. Cleared.
- The supervisor never opens a pidfd by pid (only `_Reports.take_pidfd`, :585-590); R9 checks it. Cleared.
- `_signal_group_unreaped` in the keeper (:457-466): `proc.returncode is None` is a sound "unreaped" proof there, since
  the keeper installs its own SIGCHLD handler and is the sole reaper (the supervisor-side analogue is H4).
- `_exit_status` / `_ExitWatch` (host_keeper.py:78-92, host_execution.py:644-668): waitid WNOWAIT reaps nothing; a
  watch that cannot read the status reaps and then no group is signalled (FAILED, stated). Cleared; R11 passes.
- `_Reports` descriptor handling (:561-596): first received fd is the pidfd, extras closed, rest closed on close().
  Cleared. Noted, not hypothesised: recv_fds does not use MSG_CMSG_CLOEXEC, so a fork in another supervisor thread
  between recvmsg and set_inheritable(False) could inherit the pidfd.
- F13 (:766-774): a failed control pipe closes both socketpair ends. Cleared.
- `_keeper_cleanup` (:810-829): four grace periods, then the pidfd fallback and FAILED. Cleared.
- Time bound "a run that ends normally returns at most five grace periods after its deadline" with `reap` (:77-79):
  reap starts before the deadline, ≤4 grace for the report, ≤1 for finish. Cleared.
- `_kill_all` (host_keeper.py:109-124) does not stop at an empty scan (R10). Cleared.
- `finish()` keeper-group kill gated on unreaped under a normal SIGCHLD disposition (:723-727). Cleared except H4.
- `_report` with fds (host_keeper.py:52-65): when SCM_RIGHTS fails the line goes without the fd and the supervisor says
  "unavailable". Cleared (minor: the dup'd fd leaks if socket(fileno=) raises).
- macOS `_group_has_members` EPERM-as-empty (:384-388): the result's wording is qualified ("that the keeper can
  signal"); rests on an XNU fact CI's macOS job exercises (C9-C11). Cleared.
- Windows `_cleanup_after_exit_windows` (:1029-1041): an empty job cannot gain processes; kill-on-close stays set so
  closing the handle ends any late one. Logic cleared; not runnable here.
- Watchdog (host_watchdog.py:368-373, :472, :488-489): flag passed only when given; summary printed beside the outcome;
  exit code stays the command's even when exit_cleanup is FAILED. Intended (CHANGELOG); noted that exit_cleanup is not
  written to the state's history.
- `Result.exit_cleanup_summary` VERIFIED with "a descendant was ending as the check ran" (:536-537) says "were killed"
  when nothing was: wording only.
- `_descendants` (:245-256) has no visited set: a cycle in one non-atomic snapshot would loop, but a cycle reachable
  from the keeper needs the keeper's recorded parent pid to be reused by one of its own descendants during a single
  scan. Examined, implausible; not hypothesised.
- `abort()` → `finish(done=False)` kills the keeper's group after 0.75 grace, possibly cutting `_kill_all`'s 5 s
  sweep short: unchanged from before this change; not hypothesised.
