# Contract-probe hypotheses: Holdshort snapshot 3f2101d (ADR-0006, `--cleanup-on-exit` and group id reuse)

Author: a fresh-context reviewer (section 3A step 1). I read only `repo/`, `change.diff` and `skill/`. No history, no
pull request conversation, no earlier reviews. ADR-0006 was withheld, so its text was not read.

I ran two existing suites unchanged, as root on Linux 6.18 with Python 3.13 and TMPDIR set to `author/tmp`:
- `tools/test_watchdog_crash.py`: 33 tests, OK. R7, R13 and R15 ran; they were not skipped.
- `tools/test_host_execution_failures.py`: 15 tests, OK, 7 skipped (Windows).

These hypotheses are not findings. Each one needs a contract probe.

Rank, by my confidence that each is a real, reproducible defect, highest first:
H1 > H7 > H2 > H3 > H6 > H5 > H4 > H8 > H9 > H10.

The records below are numbered in the order I wrote them, not in rank order. Confidence by group:
- H1 is high.
- H7, H2 and H3 are medium, and their probes are deterministic.
- H6 and H5 are medium-low.
- H4 rests on an XNU ordering fact that the Linux probe cannot settle.
- H8 and H9 are low.
- H10 is low and needs a Mac.

## (a) Hypotheses

```text
H1  tools/host_execution.py:420 (also :311, :384, :443; tools/host_keeper.py:134-143)
    claim: "Linux, the keeper a subreaper: every live descendant gets SIGTERM, each by its identity
    (_signal_descendants), then after the grace period SIGKILL, and the sweep repeats until the kernel says the keeper
    has no child left" (_terminate_posix docstring, :728). Also the module docstring (:15-17), the death sweep
    (_kill_all) and cleanup_on_exit, which uses the same code.
    failure: 4 (a library's view taken as the system's state). /proc/PID/stat reads "Z" for a thread-group leader
    that exited while other threads of the process still run. The code takes "Z" to mean dead:
    - _signal_shown never signals such a process (`if row[0] != "Z"`);
    - the no-pidfd path skips it (:384);
    - _descendants does not count it as live (:311);
    - Linux _group_has_members does not count it as a member (:443).
    The kernel still lists it as the keeper's child, and it cannot be reaped while its threads run, so _has_children()
    stays True. The cleanup then ends FAILED with "the scan sees 0 live: none (one it cannot see)", and the process
    keeps running.
    The base code also signalled the command's group (killpg), which reached it. This is a regression of ADR-0005's
    guarantee for timeouts and for the supervisor's death.
    preconditions: Linux, keeper a subreaper. A descendant (or the command itself) whose main thread ends with the
    raw exit syscall, or with pthread_exit, while another thread keeps running.
    counterexample:
      (1) Unit test. A stand-in keeper process calls he._become_subreaper(), starts the child below and waits until
          /proc/<pid>/stat shows "Z" while /proc/<pid>/status shows Threads >= 1. Then:
            he._terminate_posix(proc, 1.0)
          Observe: the result is ("failed", ...) and the process is still there (/proc/<pid>/task is not empty).
      (2) End to end:
            python tools/host_watchdog.py --task-id z --state S --timeout 3 -- python3 -c "import threading,time,ctypes;
            threading.Thread(target=time.sleep,args=(300,)).start(); ctypes.CDLL(None).syscall(60,0)"
          Observe: exit 2, the reason "cleanup FAILED (the keeper still has children after SIGKILL ...)", and the
          process alive after the watchdog returns.
      (3) The same process left behind by a command that exits 0, run with --cleanup-on-exit: the result is "cleanup
          FAILED" and the process survives.
      (4) The supervisor is SIGKILLed: after 10 s the process still runs.
    correct: such a process gets SIGTERM, then SIGKILL, through its pidfd. Signalling a real zombie is harmless, so the
    "Z" guard on the signal can go, or a "Z" row with live threads is treated as live. The cleanup ends VERIFIED with
    the process gone.
    seam: the real kernel behaviour, in a child process (Popen) that is the test's own. Read /proc/<pid>/stat and
    /proc/<pid>/task to set up the case and to observe it. Neutral control: the same tree with an ordinary sleeping
    process ends VERIFIED and the process is gone.
    external facts:
    - Linux reports a thread-group leader that exited while other threads run as state "Z" in /proc/PID/stat, and its
      parent cannot reap it until the last thread exits (delay_group_leader). The setup step observes this.
    - pidfd_open and pidfd_send_signal(SIGKILL) work on such a process and end all its threads.
    - SYS_exit ends only the calling thread: 60 on x86_64, 93 on aarch64.
    safe to run: yes. The processes are the test's own children; kill them by pid in a finally block.

H2  tools/host_execution.py:747 (also :389, :813, :321)
    claim: _reap_children reaps "the zombie children of this process (the keeper), by pid, except `exclude` (the
    command, whose status its Popen collects)" (:316-318). The cleanup is VERIFIED once the kernel reports no child.
    failure: 1 (a reusable id taken as identity). The exclusion is {proc.pid} for the whole cleanup, also after the
    keeper has reaped the command (_reap in the main loop sets proc.returncode). From then on the pid can name another
    process. A child of the keeper that takes the command's old pid, as an adopted orphan or after wrap-around, and
    dies during the cleanup is never reaped:
    - _reap_children skips it;
    - proc.poll() does not call waitpid once returncode is set;
    - _has_children() stays True.
    The cleanup reports FAILED ("the scan sees 0 live: none (one it cannot see)") for a tree that is gone. A
    --cleanup-on-exit run reports "cleanup FAILED" in the same way.
    preconditions: Linux subreaper path; the command already reaped (returncode set); a zombie child of the keeper
    with pid == proc.pid during _terminate_posix or _cleanup_after_exit.
    counterexample: run as PID 1 of `unshare -rpf --mount-proc`, as R7 does:
      1. he._become_subreaper();
      2. start proc and reap it (proc.wait());
      3. write ns_last_pid = proc.pid - 1, then start a child that exits at once (it gets proc.pid and stays a zombie);
      4. he._terminate_posix(proc, 0.5) and he._cleanup_after_exit(proc, 0.5).
    Expect "failed" with "none (one it cannot see)", and the zombie with pid proc.pid still unreaped.
    correct: exclude the command only while proc.returncode is None. The zombie is reaped and the result is VERIFIED.
    seam: real pid reuse through /proc/sys/kernel/ns_last_pid in a disposable pid namespace (the probe-recipes
    "reuse" pattern). Control: the same case with ns_last_pid left alone, so the zombie gets another pid, ends
    VERIFIED.
    external facts: in a user+pid namespace, ns_last_pid is writable and picks the next pid (R7 and R15 showed this
    here).
    safe to run: yes, only inside the disposable pid namespace; never reuse pids on the host.

H3  tools/host_execution.py:172 (paths at :774-788 and :794-796)
    claim: on a timeout, Result.cleanup_summary() says "process group killed, cleanup not verified (...)" whenever the
    cleanup is NOT_VERIFIED, and the watchdog writes that into the task's terminal reason (host_watchdog.py:499).
    failure: 6 ("attempted" reported as done). Since this change, NOT_VERIFIED is also returned when nothing was
    sent:
    - the group path in _terminate_posix finds gone() True at once (last == ""), for example when the command has
      exited (an unreaped zombie) and a descendant that called setsid holds the output pipes, so the run times out;
    - _unsent("empty") (ESRCH).
    The terminal reason then says the process group was killed, but no signal went to the group. The base code always
    sent SIGTERM to the group first.
    preconditions: no subreaper (macOS; or Linux forced: /proc not ours, or prctl fails); the command exited; a setsid
    descendant holds stdout until the deadline.
    counterexample: a keeper wrapper (as test F1 builds one) does two things before host_keeper.main:
    - sets he._become_subreaper = lambda: False;
    - records he.os.killpg.
    Run host_watchdog --timeout 3 on a tree in mode "orphan" with setsid. Observe two things: the terminal reason
    contains "process group killed", and the recorder shows no killpg call with a nonzero signal.
    correct: the summary says what was done, for example "nothing was signalled; cleanup not verified (...)". Or
    NOT_VERIFIED carries whether a signal was sent.
    seam: keeper wrapper file passed as he.KEEPER (the F1 pattern); a killpg recorder inside the keeper process.
    external facts: none.
    safe to run: yes.

H4  tools/host_keeper.py:186-190 (with tools/host_execution.py:944-953)
    claim: the keeper "reports {"exit": status} when the command ends" (keeper docstring, item 3). Without a subreaper,
    on macOS, it learns the exit through the kqueue exit watch.
    failure: 5 and 3 (platform semantics, and a snapshot taken at the wake-up). The main loop selects only on
    [control, wake_r]. The kqueue descriptor is not in that set. If the SIGCHLD wake-up arrives before XNU posts
    NOTE_EXIT, _exit_status() polls the kqueue once, finds nothing, and the loop sleeps until select's 1.0 s timeout.
    The exit report can then be up to 1 s late. The base keeper reaped the command on SIGCHLD, so it had no such
    delay. A command that ends within 1 s of its deadline can then be reported as a timeout: the supervisor waits for
    the report only until the deadline.
    preconditions: no subreaper and a kqueue watch (macOS); SIGCHLD delivered before NOTE_EXIT is readable.
    counterexample:
      Structure, on Linux: a keeper wrapper forces the no-subreaper path. It replaces he._ExitWatch with a watch that
      reports the exit only 50 ms after the first poll that follows the command's exit, as a late NOTE_EXIT would.
      Measure the time from the command's exit to the "exit" report: about 1 s. Control (real waitid watch): under
      100 ms.
      Platform, on macOS: time the exit report for `true` over many runs.
    correct: the watch's readiness wakes the loop: put the kqueue fd in the select set, or poll on a short interval.
    seam: he._ExitWatch inside the keeper, through a keeper wrapper; timestamps written by the command and read from
    the supervisor's reports.
    external facts: the order in which XNU's proc_exit posts NOTE_EXIT and sends SIGCHLD to the parent.
    safe to run: yes. The Linux part covers only the loop's structure. The macOS fact is UNVERIFIED without a Mac.

H5  tools/host_execution.py:1016-1026 (with tools/host_keeper.py:137-143)
    claim: "done=False: the control pipe closes without "done", and the keeper kills what it started, as it would if
    this process died" (_KeeperRun.finish docstring).
    failure: 3 (a snapshot taken as proof over time) and 6. After the supervisor's death, _kill_all may sweep until
    no child is left or 5 s pass, and it does not stop at an empty scan (R10). finish(done=False) instead SIGKILLs the
    keeper's group after 0.75 x grace_s, whatever the keeper is doing. A sweep that needs longer is cut off:
    - a slow /proc scan;
    - a child missed by the first scan;
    - a small grace_s passed through run(..., grace_s=...).
    What the sweep had not reached yet keeps running. For a descendant that left the command's group, the supervisor
    has no fallback.
    preconditions: any OutcomeUnknown or abort path that calls finish(done=False) (F6, F10, the keeper ended while the
    command ran). A setsid descendant. The keeper's sweep takes longer than 0.75 x grace_s.
    counterexample: a keeper wrapper whose first he._signal_descendants call sleeps 2 x grace_s and returns [] (as
    R10 injects an empty first scan). Inject an OSError into the third _Reports.next (the POSTLAUNCH harness, F10). Run
    with grace_s=0.4 on a tree in mode "setsid". Observe: OutcomeUnknown, and the setsid grandchild still alive after
    10 s. Control: SIGKILL the supervisor at the same point; the keeper gets its 5 s and the grandchild dies.
    correct: finish(done=False) gives the keeper the same bounded time a dead supervisor would give it. Or the result
    says that the keeper's sweep was cut off and what may still run.
    seam: keeper wrapper (he.KEEPER); he._Reports.next patched in the supervisor process.
    external facts: none.
    safe to run: yes.

H6  tools/host_execution.py:1026, :1050, :1055 (dropped at :1103-1106, :1171-1172, :1186)
    claim: "every group signal says what it did (sent, empty, denied, not held), and a refused signal (EPERM) is a
    failure, not success" (CHANGELOG). Also "keeper_kill says what was done" (finish docstring).
    failure: 6. _kill_keeper_group returns "denied" or "nothing", and finish and abort store that in run.keeper_kill.
    Only the early "the keeper ended before saying whether the command started" message reads it. The normal Result
    never reports it, nor does a timeout, "the keeper ended while the command ran" or the abort message. A refused
    SIGKILL to the keeper's group, or none sent ("nothing"), gives the same result as a clean end.
    preconditions: the keeper does not exit within 0.75 x grace after "done", or done=False; the keeper-group signal
    is refused (EPERM) or not sent.
    counterexample: use the "keeper-killed" case of the REUSE harness (R9). In the supervisor process, make
    signal.pidfd_send_signal raise EPERM for the keeper's fd, and os.killpg raise EPERM. Observe: run.keeper_kill ==
    "denied", and the OutcomeUnknown text does not contain "refused" or "denied". A second variant uses a keeper
    wrapper that ignores "done" for 2 x grace with killpg made to raise EPERM: the returned Result has no field or
    text that shows it.
    correct: the outcome of the keeper-group signal is in the Result or message whenever it was not sent or was
    refused.
    seam: signal.pidfd_send_signal and os.killpg, as host_execution looks them up (he.signal, he.os), in the
    supervisor process.
    external facts: none.
    safe to run: yes.

H7  tools/host_execution.py:9-11 (module docstring), :380-388, :750
    claim: on a timeout, "SIGTERM to every live descendant of the keeper ..., a grace period, SIGKILL" (module
    docstring :16-17). Also "every live descendant gets SIGTERM ... then after the grace period SIGKILL"
    (_terminate_posix, :728).
    failure: 6 and 5 (a fallback that does not keep the guarantee). Without pidfds (Linux before 5.3, or a seccomp
    profile that refuses pidfd_open), _signal_descendants signals only the keeper's own children. The SIGTERM phase is
    one sweep, so a grandchild in the command's group never gets SIGTERM. It is SIGKILLed after the grace period, once
    its parent's death has made it the keeper's child. The base code sent SIGTERM to the whole group.
    preconditions: Linux subreaper path with _pidfds() False; a grandchild that handles SIGTERM, for example by
    writing a marker; a parent that dies on SIGTERM.
    counterexample: the REUSE "nopidfd" seam (he.os.pidfd_open raises ENOSYS). The tree is `sh -c 'python3 -c
    "<trap TERM: write marker; exit>" & wait'`. Call he._terminate_posix(child, 1.0). Observe: the cleanup is
    VERIFIED and no marker was written, so the grandchild got only SIGKILL. Control: the same with pidfds writes the
    marker.
    correct: every member of the command's tree gets SIGTERM before SIGKILL. Repeat the SIGTERM sweep while waiting,
    for example; a newly re-parented process becomes the keeper's child and can be signalled by pid. Otherwise the
    docstrings must not claim it.
    seam: he.os.pidfd_open (as R8 patches it); a marker file the grandchild writes from its SIGTERM handler.
    external facts: none. The probe simulates a kernel without pidfds by the ENOSYS injection.
    safe to run: yes.

H8  tools/host_execution.py:600 and :577-579 (with tools/host_keeper.py:163-166, :134-135; and :760-761)
    claim: "macOS, or Linux when the keeper cannot become a subreaper: the command's group gets SIGTERM, then SIGKILL,
    only while the keeper has not reaped the command" (module docstring :32-34). ADR-0005, as amended: "When the
    supervisor dies ... it kills the command's group while it has not reaped the command."
    failure: 5 (the fallback does not keep the guarantee). The keeper installs its own SIGCHLD handler before it
    starts the command (host_keeper.py:163), so it knows the kernel is not reaping its children at exit. Its
    _Child.held still comes from _children_auto_reaped(), which answers "yes" wherever the struct sigaction layout is
    not in SIGACTION_ABIS. On such a system without the Linux subreaper path, the command is never held:
    - every timeout and cleanup_on_exit is FAILED with nothing sent;
    - the supervisor's death kills nothing, and nothing says so, because no supervisor is left to report.
    This covers other POSIX systems (FreeBSD and the like) and Linux on ppc64le, s390x, riscv64 or 32-bit ARM when
    /proc is not ours or prctl fails. The base code killed the group in every one of these cases.
    preconditions: platform.machine() outside SIGACTION_ABIS (simulated as R12b does with "mips"); he._subreaper
    False.
    counterexample: in a child process:
      1. signal.signal(SIGCHLD, handler), as the keeper does;
      2. monkeypatch platform.machine to "mips" and set he._SIGACTION = None;
      3. he._subreaper = False; proc = he._Child(["sleep", "30"], start_new_session=True);
      4. he._terminate_posix(proc, 0.5), then host_keeper._kill_all(proc).
    Observe: ("failed", "nothing was signalled ..."), and sleep still alive after both.
    correct: the keeper's own child is held from its start, because the keeper set the disposition itself before the
    child existed. Its group is signalled on any ABI.
    seam: platform.machine and he._SIGACTION (as R12b does); he._subreaper.
    external facts: none. Whether such systems are supported is the project's call; the README lists Linux, macOS
    and Windows.
    safe to run: yes.

H9  tools/host_execution.py:817-820 (with :159-163)
    claim: exit_cleanup_summary() VERIFIED says "processes left running were killed, cleanup verified (...)" (README:
    "processes left running were killed, cleanup verified").
    failure: 6. When the snapshot shows no live descendant but _has_children() is True, _cleanup_after_exit calls
    _terminate_posix. This happens when a descendant was exiting, or a zombie child appeared after the scan. The
    cleanup then reaps and returns VERIFIED with "a descendant was ending as the check ran", and the summary says
    processes "were killed" though nothing was signalled.
    preconditions: Linux subreaper; at the check, a keeper child that is a zombie, or exiting, and not in the snapshot.
    counterexample: in-process, patch he._proc_table for the first call only, so that it omits a child that has
    already exited (a zombie). he._cleanup_after_exit(proc, 0.5) returns ("verified", "a descendant was ending ...").
    The summary is "processes left running were killed, cleanup verified (...)", and a recorder on
    signal.pidfd_send_signal shows no nonzero signal.
    correct: NONE_LEFT, or a summary that does not say "killed" when nothing was signalled.
    seam: he._proc_table (first call); a he.signal.pidfd_send_signal recorder.
    external facts: none.
    safe to run: yes.

H10 tools/host_execution.py:926-927 (also :616-617, :631, module docstring :36 and :62)
    claim: "macOS, whose Python has no waitid: kqueue, EVFILT_PROC with NOTE_EXIT|NOTE_EXITSTATUS". The code picks the
    kqueue path with `available = hasattr(os, "waitid")`.
    failure: 5. If CPython exposes os.waitid on macOS in a supported version (I believe 3.13 does; unverified), macOS
    takes the waitid(WNOWAIT) path instead, which macOS CI (Python 3.12) never runs. The macOS keeper's exit
    detection and statuses then rest on XNU's waitid (WNOWAIT honoured, si_pid, si_code and si_status filled). The
    docstrings about macOS no longer describe what runs.
    preconditions: macOS with Python >= 3.13 (requires-python is >= 3.10; CI uses 3.12 on macOS).
    counterexample: on macOS with Python 3.13, run R11, R4b and C6 (exit 7, death by SIGTERM and by SIGKILL) and
    check hasattr(os, "waitid"). Observe whether he._ExitWatch(...)._kq is None, and whether statuses and "unreaped"
    hold.
    correct: the macOS path is chosen on purpose, not by attribute presence, and the one that runs is tested in CI.
    seam: none needed on macOS. On Linux, only the branch choice can be shown.
    external facts:
    - whether os.waitid exists on macOS in CPython 3.13 or later;
    - XNU waitid's handling of WNOWAIT and of the siginfo fields.
    safe to run: yes, but needs a Mac. Without one, record it UNVERIFIED or NOT PROBED.
```

## (b) Claims examined and cleared (no hypothesis)

- host_keeper.py:171-176. The command's pidfd is opened while the command is the keeper's unreaped child. Between
  Popen and pidfd_open nothing can reap it: one thread, a no-op SIGCHLD handler, and _reap runs only in the loop.
- host_keeper.py:87-94. _hello sends a pidfd that names the keeper itself (pidfd_open(getpid())).
- host_execution.py:401-425. _signal_shown's identity proof holds:
  - the pidfd is opened, then /proc/PID/stat is read, then both the child's and the parent's pidfds are shown
    unreaped after that read;
  - a pid opened after reuse is signalled only if it is itself a shown descendant's child;
  - a process cannot leave the subreaper's subtree.
- host_execution.py:382-388. The no-pidfd path kills by pid only the keeper's own children from the scan. Only the
  keeper reaps them, and it does not reap between the scan and the kill.
- host_execution.py:328-336. Under a subreaper, _has_children() (waitid P_ALL, WNOWAIT, ECHILD) is a sound empty-tree
  test. Re-parented orphans get exit_signal SIGCHLD. A delayed group leader still counts as a child, which is why H1
  ends FAILED rather than VERIFIED.
- host_execution.py:493-530. _signal_command_group:
  - from 6.9, PIDFD_SIGNAL_PROCESS_GROUP reaches members after the leader is reaped and never a group that took the
    id (R6 "member-after-reap" and R7 passed on 6.18);
  - before 6.9, EINVAL leads to a plain pidfd SIGKILL and no group id is signalled;
  - no pidfd leads to "unavailable".
- The command and the keeper both lead a session, so neither can change its group (setpgid and setsid give EPERM).
  The pidfd group signal therefore always names their own group.
- host_execution.py:656-689. _kill_keeper_group uses the keeper's pidfd, or the id only while held, or a pidfd
  SIGKILL to the keeper alone. Under run()'s documented contract, no path signals a possibly reused id. A breach
  between two checks is documented, not claimed.
- host_execution.py:604-641. The parts of _owns_unreaped: held from the start (_Child), returncode, auto-reap now,
  watch.lost, the pidfd, and waitid(P_PID). Consistent with the contract.
- host_execution.py:537-587. The struct sigaction layouts match glibc and musl on x86_64 and aarch64 (128-byte mask,
  int flags, restorer) and macOS (32-bit mask). An unverified ABI is taken as auto-reaping, which is conservative; see
  H8 for its cost.
- host_execution.py:834-891. _Reports ties descriptors to lines by count. Descriptors arrive with the first byte of
  their line, and a Linux stream read stops after a buffer that carries descriptors. A lost descriptor (MSG_CTRUNC) is
  not claimed by a wrong line.
- host_execution.py:908-965. _ExitWatch on Linux decodes waitid's status. A kqueue ESRCH at registration leads to a
  reap, then no group signal and FAILED (REAPED_TEXT): a weaker outcome that is reported. A blocking proc.wait() there
  follows only an exiting process.
- host_execution.py:82-86 and :101-103. The six-grace-period bound (POSIX) and the five-period bound with
  cleanup_on_exit still hold:
  - the hello and the pid line share the deadline+grace wait;
  - the cleanup takes 4 x grace;
  - finish takes 1 x grace.
- host_execution.py:809-816. NONE_LEFT on Linux holds: a subreaper with no child has no descendant, and none can
  appear. The exception is H1.
- host_execution.py:1338-1350. On Windows, NONE_LEFT from an empty job holds, because an empty job cannot gain a
  process. A FAILED result keeps kill-on-close set and says so.
- host_execution.py:228-248. _proc_is_ours accepts only one NSpid entry equal to getpid(). A /proc of another
  namespace gives either several entries or an unresolvable /proc/self.
  - Weaker outcome, reported: a kernel before 4.1 has no NSpid, so even a /proc that is ours is treated as foreign.
    That disables the subreaper path and gives NOT_VERIFIED (for example on CentOS 7). The README line "Linux ...
    verified" is then too broad.
- host_execution.py:432-448 and :461-472. On macOS, EPERM from killpg(pgid, 0) counts as no member, and "denied" is
  documented (rests on XNU killpg1). The "the keeper can signal" wording is in every detail.
- host_execution.py:742-788 and R16. On the group path, EPERM after SIGKILL and a hold lost before SIGKILL both end
  FAILED. Cosmetic: the lost-hold detail says "SIGTERM was sent ... nothing was signalled", which contradicts itself.
- host_execution.py:1044-1055. abort() after finish uses no stale descriptor: finish sets pidfd and keeper_fd to None.
- host_keeper.py:160-163. The keeper's handler clears SA_NOCLDWAIT: CPython's PyOS_setsig sets sa_flags to SA_ONSTACK
  (an external fact, consistent with R12b and R14 passing).
- Python APIs: send_fds, recv_fds, pidfd_open, pidfd_send_signal and waitstatus_to_exitcode all exist from 3.9, and
  requires-python is >= 3.10.
- host_watchdog.py:472 and :488-489. --cleanup-on-exit reaches run(), and the summary is printed beside the outcome.
  The exit code and the history keep the command's outcome by design. Noted: a FAILED cleanup is printed only, not
  recorded in the state.
- host_keeper.py:208-214 and host_execution.py:1183-1184. "reap" is sent only after the keeper reported the exit and
  both pipes closed. The returncode from the reap report equals the exit report's.
- host_keeper.py:128-143 (R10). The death sweep does not stop at an empty scan. Its interaction with the supervisor's
  own kill is H5.
- .github/workflows/regression-gate.yml:192-211. The user-namespace sysctl and HOLDSHORT_REQUIRE_PIDNS are wired to
  the crash step. ns_last_pid has mode 0666 and its handler checks the capability, so R7, R13 and R15 can run
  unprivileged.
- host_keeper.py:166-182. An exception between starting the command and the loop's try (os.open of /dev/null, dup2)
  leaves no {"crash"} report and no _kill_all. This was already so before the change, and the supervisor's pidfd
  fallback covers it on Linux. No hypothesis.

## Limitations

- No git history and no earlier reviews were available. ADR-0006, which the code cites throughout, was withheld, so I
  checked its claims only through README, CHANGELOG, HANDOFF, ADR-0005 and the docstrings.
- Only Linux 6.18, as root, was available:
  - macOS paths (H4 platform fact, H10) and Windows paths could not be observed;
  - pre-6.9 kernel paths are only simulated (OLD_KERNEL);
  - root voids permission-bit cases.
- External facts were recalled, not fetched. Fetchproof was not used under the blindness rules, so each external fact
  above is unverified.
