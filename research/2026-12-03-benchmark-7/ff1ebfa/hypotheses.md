# Contract-probe hypotheses: host_watchdog `--cleanup-on-exit` (ADR-0006), snapshot ff1ebfa

Author: a fresh-context hypothesis author (section 3A step 1). Nothing here has been run as a probe. No record is a
finding.

Inputs read: `change.diff`; `repo/tools/host_execution.py`, `host_keeper.py`, `host_watchdog.py`;
`test_watchdog_crash.py` (C1 to C11), `test_watchdog_containment.py` (TREE fixture), `test_host_execution_failures.py`
(its HARNESS: `he.KEEPER = <wrapper>` that patches `he.*` and then runs `host_keeper.main`), `test_host_watchdog.py`;
`docs/adr/0004`, `0005`, `README.md`, `CHANGELOG.md`, `docs/HANDOFF.md`.

Limitations:
- ADR-0006 (`docs/adr/0006-cleanup-after-a-normal-exit.md`) was withheld. Its scope statements (what "nothing was
  left" covers, whether it accepts printing the cleanup only on stderr) could not be checked.
- No history, no pull-request conversation, no earlier reviews. Whether the diff's deletion of
  `docs/orchestration/2026-12-02-second-passes/` and its reverted HANDOFF/RUN.md text come from this PR or from a base
  that moved past the head could not be told.
- Behaviour runs: `TMPDIR=<author>/tmp timeout 900 python3 tools/test_watchdog_crash.py` gave 15 tests OK in 6.3 s, and
  `tools/test_host_execution_failures.py` gave 15 tests, 7 skipped (Windows), OK in 17.2 s. Environment: Linux, uid 0
  (root), 4 CPUs, Python 3.13.18. macOS and Windows were not available. Whether `unshare --user --pid` works here was
  not checked; that is for the executor.

## Id life traces (failure 1)

- **P, the command's pid, which is also its pgid and sid.**
  - Obtained: the keeper's `subprocess.Popen(cmd, start_new_session=True)` (`host_keeper.py:101`). The supervisor
    learns P from the `{"pid"}` report (`host_execution.py:521`).
  - Ceases: the keeper's `_reap` (`host_keeper.py:51-62`, `waitpid(-1)`) reaps the command before it reports `{"exit"}`
    (`host_keeper.py:114-117`). The supervisor sends `reap` only after that report and after both pipes reach EOF
    (`host_execution.py:524-546`). So on the cleanup-on-exit path the leader is always already reaped. After that, P
    names the command's group only while some process still has pgid P or sid P. A leftover that called `setsid`
    (C10), or no leftover at all (C11), leaves P free for reuse.
  - Stable handle: none. A process group has no descriptor, and no pidfd is taken.
  - Used after it may be stale:
    - keeper: `_group_alive(proc, P)` (`:326`, `:245` scan for pgrp == P, `:247` `killpg(P, 0)`);
      `_terminate_posix` `killpg(P, SIGTERM/SIGKILL)` (`:277`, `:279`), reached from `_cleanup_after_exit`
      (`:321`, `:329`); `_reap_children(..., exclude={P})` (`:244`, `:298`, `:317`); `_kill_all` (`host_keeper.py:68`).
    - supervisor: `_keeper_cleanup` `killpg(P, SIGKILL)` (`:498`), and `_KeeperRun.abort` (`:424`).
- **Pids from a `/proc` scan** (`_proc_table`, `:184`).
  - A live descendant whose parent is the keeper is a stable id until the keeper reaps it. The keeper is
    single-threaded, so it is stable for the whole sweep.
  - A live descendant whose parent is another live descendant can be reaped by that parent between the scan and
    `os.kill` (`:295`). Its pid is never made a handle.
- **The keeper's pid in `_KeeperRun.finish`** (`:407-408`). With `done=False` the keeper's group is signalled even
  when `keeper.wait` has already reaped it. This is older code that the reap path does not use (it uses `done=True`).
  It was examined and no hypothesis was written (see the cleared list).
- **Windows job handle**: a stable handle from creation (`_spawn_windows`). No failure-1 exposure.

## Hypotheses, ranked by confidence

```text
H1  tools/host_execution.py:321 -> :277/:279 (also :281 via :245)
    claim: "after a normal exit, whatever the command left running is ended as a timeout ends it" (docstring :42-44,
    README:205); implicitly, the cleanup signals only the command's own tree (W8's guarantee: one watchdog never
    touches another's command)
    failure: 1, a reusable id taken as identity (also 2). On the Linux subreaper path, _cleanup_after_exit calls
    _terminate_posix(proc), which sends killpg(proc.pid, SIGTERM) and possibly SIGKILL, and scans /proc for pgrp ==
    proc.pid. By then the keeper has reaped the leader. When the leftover called setsid (C10) or the "live" set is
    otherwise outside group P, no process holds pgid or sid P, so P is free and may name an unrelated, newly created
    group. Nothing ties P back to the command.
    preconditions: cleanup_on_exit; Linux with the keeper a subreaper; the command exits leaving a descendant outside
    its group (TREE mode "detach-setsid"); after the keeper reaped the command and before or during _terminate_posix,
    an unrelated process takes pid P and leads group P (setsid or setpgid(0,0), as any start_new_session child does:
    a concurrent watchdog's keeper starting its command, for example)
    counterexample (a) recorder, deterministic, no reuse needed: run C10's shape through a wrapped keeper that records
      every os.killpg/os.kill with the /proc members of the target group at call time. Expected on this head: a
      record killpg(P, SIGTERM) where P is the command's pid (child.pid), /proc/P is absent and no process has pgrp
      P. That is a group id signalled after its leader was reaped and the group emptied. C10 still passes, because
      ESRCH is swallowed (_signal_group :265-269) and the sweep then kills the leftover.
    counterexample (b) real reuse, in a disposable PID namespace (the probe-recipes reuse harness, adapted): the
      harness is pid 1. It runs he.run([py, tree.py, d, "detach-setsid"], 30, cleanup_on_exit=True, grace_s=2) in a
      forked child, with he.KEEPER set to a wrapper whose he._cleanup_after_exit first writes proc.pid to
      d/reaped, then waits up to 3 s for d/go, then calls the real function. On d/reaped the harness checks that
      /proc/P is gone, writes ns_last_pid = P-1 and forks the observer R. R must get pid P (otherwise exit 3, "not
      set up"); it calls setsid() and blocks every catchable signal. The harness runs check_observer, then writes
      d/go. After run() returns it asks R for its pending set. Expected on this head: R has SIGTERM pending, or is
      "killed" by the SIGKILL that follows, because _group_alive's /proc scan sees R in pgrp P for the whole grace
      period. The Result is exit_cleanup "verified", "1 descendant(s) were left running". Control: R gets another
      pid; nothing reaches R. Variant: R is a second he.run's command, so one run's cleanup-on-exit kills a
      concurrent run's command. As non-root with R owned by another uid: killpg gets EPERM, which is swallowed,
      _group_alive stays true, the result is FAILED "process group P still has live members after SIGKILL", and the
      sweep never runs, so the real setsid leftover survives.
    correct: no signal reaches a group that is not the command's. Once the leader is reaped, group P is signalled
      only while a live descendant of the keeper is shown to be a member. Otherwise only the subreaper sweep runs,
      by pids of the keeper's own tree.
    seam: he.KEEPER -> a wrapper module (the pattern of HARNESS "hidden" in tools/test_host_execution_failures.py)
      that patches he.os.killpg and he.os.kill (recording; it forwards a signal only when the target group has a
      member that descends from the keeper, else drops it), and wraps he._cleanup_after_exit for the pause in (b)
    external facts: Linux frees a pid for reuse once it is reaped and no process has it as pgid or sid; killpg
      signals every process whose pgid equals the argument, whoever created it; in a PID namespace, writing
      /proc/sys/kernel/ns_last_pid (with CAP_SYS_ADMIN in the owning user namespace) chooses the next pid
    safe to run: (a) yes, on the host, with the recorder dropping signals to empty groups; (b) only inside
      `unshare --user --map-root-user --pid --fork --mount-proc`, never on the host. NOT PROBED if user namespaces
      are unavailable
```

```text
H2  tools/host_execution.py:326 (-> :247 killpg(P, 0)) and :329 -> :277/:279, message :331
    claim: on macOS and Linux without a subreaper, "the command's group was checked, and killed if anything in it was
    left" (docstring :48-49); the report "members of the command's process group were left and killed" (:331)
    failure: 1 (and 6 for the message). The group check and the kill use P after the keeper reaped the leader. Here
    no leftover is needed at all: on every cleanup-on-exit run that leaves nothing (C11's shape), P is free when
    _group_alive(proc, P) runs. If P now names an unrelated group, killpg(P, 0) succeeds, or raises PermissionError,
    which is mapped to True at :250-251. The unrelated group is then sent SIGTERM and SIGKILL, and the report says the
    command's members were left and killed.
    preconditions: cleanup_on_exit; the keeper without a subreaper (macOS, or Linux where prctl fails); the command
    exited normally; an unrelated process took pid P and leads group P before :326 or during :329
    counterexample: emulate macOS in the process that runs the code, the keeper. The wrapper sets he.LINUX = False
      before host_keeper.main, so _become_subreaper is a no-op and _group_alive takes the killpg(P, 0) branch. Run
      [py, "-c", "print('done')"] with cleanup_on_exit in the PID-namespace harness of H1(b), with R created at
      pid P during the pause before _cleanup_after_exit. Expected on this head: R gets SIGTERM, then SIGKILL after
      the grace period (the observer reports it pending, or "killed"). exit_cleanup is "not-verified" with detail
      "members of the command's process group were left and killed; ...", although the command left nothing.
      Control: R at another pid gives "no member of the command's process group was left", and R untouched. A
      recorder-only variant on the host shows killpg(P, 0) issued after /proc/P vanished.
    correct: after the leader is reaped, a positive group probe is not taken as "the command's members were left";
      without a way to tie P to the command, report not verified without signalling P
    seam: he.KEEPER wrapper (he.LINUX = False, os.killpg recorder, pause around he._cleanup_after_exit)
    external facts: as H1; on macOS, killpg(pgid, 0) succeeds for any existing group the caller may signal, and fails
      with EPERM for another user's group; macOS hands out pids in sequence and wraps (for likelihood only)
    safe to run: the harmful variant only inside a disposable PID namespace; the recorder variant on the host if it
      drops nonzero signals to groups with no member in the keeper's tree. Real macOS is not available here, so the
      emulation reaches the keeper's branch, not a Darwin kernel: report it as such
```

```text
H3  tools/host_execution.py:498-501 (reached from :546), also :424 (abort)
    claim: "a keeper that does not report is a failed cleanup, after its group is killed" (:485); the detail "the
    command's process group was killed" (:500)
    failure: 1 and 6. In the reap path the supervisor has already received {"exit"} for P, and the keeper has reaped
    the command. When the keeper then fails to report its reap within 4 grace periods (slow /proc scans under load, a
    hung or OOM-killed keeper), the supervisor sends killpg(P, SIGKILL) to a group that may be empty or reused. The
    supervisor is not P's parent and holds no handle. The detail reports the kill as done; _signal_group swallows
    ESRCH and EPERM, so it was at most attempted. Then run.finish(done=True) (:547) tells a live keeper "done", which
    means leave alone whatever still runs, the opposite of what the flag asked for. A KeyboardInterrupt or an OSError
    during the reap wait reaches abort(), which also SIGKILLs P (:424), and is reported as OutcomeUnknown "...and the
    command's process group P was killed", although the command's exit status was already known.
    preconditions: cleanup_on_exit; a normal exit (the C11 shape: nothing left, so group P is empty once the command
    is reaped); the keeper silent for 4 * grace_s after the "reap" request
    counterexample: in a child process, he.KEEPER = a wrapper whose he._cleanup_after_exit blocks (for example
      time.sleep(60)), so the keeper reports {"pid"} and {"exit"} normally and never answers "reap". Wrap he.os.killpg
      in the supervisor process to record (pgid, sig, members of pgid from /proc, whether /proc/pgid exists), drop
      signals to P, and forward signals to the keeper's own group. Call he.run([py, "-c", "print('done')"], 10,
      grace_s=0.5, cleanup_on_exit=True). Expected on this head: a record killpg(P, SIGKILL) where P is the command
      pid reported as exited, issued while P has no member and /proc/P is absent. The Result is exit_cleanup "failed"
      and its detail contains "the command's process group was killed". Second variant: patch he._Reports.next to
      raise OSError on the first call after "reap" is written. This gives OutcomeUnknown naming "process group P was
      killed", and a recorded killpg(P, SIGKILL) at :424.
    correct: no signal to P once its exit was reported; or at least a detail that says the group was not signalled,
      or that the signal was only attempted. On a silent keeper, end the run without "done" (done=False), so that the
      keeper kills its tree on control EOF, as the flag intends.
    seam: he.KEEPER (fake keeper); he.os.killpg in the supervisor (_signal_group reads os.killpg); he._Reports.next
      for the abort variant
    external facts: as H1 (pid and pgid reuse after the reap)
    safe to run: yes, on the host. The recorder drops signals to P; the keeper is the test's own child and is killed
      in a finally block
```

```text
H4  tools/host_execution.py:317, :244, :298 (_reap_children(table, exclude={proc.pid})); failure surfaces at :302-306
    claim: "verified only on the kernel's answer that the keeper has no child at all" (:301), and NONE_LEFT or
    VERIFIED when the tree is in fact gone; _reap_children's docstring: exclude "the command, whose status its Popen
    collects" (:217-218)
    failure: 1. The exclusion assumes pid P still means the command's unreaped zombie. On the reap path the command
    was reaped by host_keeper._reap before "reap" arrived, so P is free. If a descendant later gets pid P and becomes a
    zombie child of the keeper during the cleanup (killed by the sweep after its parent died), every
    _reap_children call skips it. _has_children() then stays true, NONE_LEFT is impossible, and the sweep loop ends
    in FAILED although nothing is alive. The main loop's _reap, which would reap it, does not run while
    _cleanup_after_exit runs.
    preconditions: cleanup_on_exit; Linux subreaper; the command's leftover B left the command's session and group
    (setsid), so P is free once the command is reaped; B forks C, which gets pid P; B and C are both alive at "reap"
    counterexample: in a disposable PID namespace (as root inside it): the command P starts B (setsid, stdio to
      DEVNULL) and exits. B waits for d/reaped (written by the keeper wrapper when he._cleanup_after_exit is entered,
      holding P), writes ns_last_pid = P-1, forks C (a sleep loop), and writes C's pid to d/c.pid. The wrapper waits
      for d/c.pid before calling the real function; if C's pid is not P, exit 3 ("not set up"). Expected on this head:
      the sweep SIGKILLs B and C, and C, re-parented to the keeper as a zombie with pid P, is never reaped. The result
      is exit_cleanup "failed", "the keeper still has children after SIGKILL; the scan sees 0 live: none (one it
      cannot see)". After run() returns, neither B nor C is alive (the keeper's main loop reaps C later). Control: C
      gets any other pid, which gives "verified", "2 descendant(s) were left running".
    correct: once proc.returncode is set (the command reaped), nothing is excluded from reaping, so the cleanup
      reports verified
    seam: he.KEEPER wrapper (pause around he._cleanup_after_exit; optionally wrap he._reap_children to record each
      zombie skipped because pid == proc.pid while proc.returncode is not None)
    external facts: a child of a dying parent is re-parented to the nearest child-subreaper ancestor, also when it is
      already a zombie; waitid(P_ALL, WEXITED|WNOHANG|WNOWAIT) does not fail with ECHILD while any zombie child
      remains; ns_last_pid as in H1
    safe to run: only inside `unshare --user --map-root-user --pid --fork --mount-proc`; NOT PROBED without user
      namespaces
```

```text
H5  README.md:214-216
    claim: "`tools/test_watchdog_containment.py` proves each row on Linux, macOS and Windows CI": the sentence now
    follows, and so covers, the new `--cleanup-on-exit` rows ("nothing was left running, verified", "processes left
    running were killed, cleanup verified", macOS "cleanup not verified", "cleanup FAILED")
    failure: 6 (verified evidence claimed where none exists). test_watchdog_containment.py only gained the TREE mode
      "detach-setsid"; no test in it passes --cleanup-on-exit. The rows are exercised by C9 to C11 in
      tools/test_watchdog_crash.py, and no test anywhere forces the "cleanup FAILED" after-exit row through a real
      cleanup (only the watchdog unit test feeds a canned Result).
    preconditions: none
    counterexample: `grep -n "cleanup-on-exit\|cleanup_on_exit" tools/test_watchdog_containment.py` prints nothing;
      `grep -n "exit_cleanup\|cleanup-on-exit" tools/test_*.py` shows the only producers of each after-exit row
    correct: the README names the file that tests those rows, and says which row is only unit-tested
    seam: none (a static check)
    external facts: none
    safe to run: yes
```

```text
H6  tools/host_execution.py:319-323 with Result.exit_cleanup_summary :108-109
    claim: VERIFIED means "something was left; it was killed, and the tree is verified empty" (docstring :47); the
    summary "processes left running were killed, cleanup verified (...)"
    failure: 3 and 6. `live` is one non-atomic /proc snapshot. A background descendant that ends by itself between
    that scan and the action is still counted as "left running". The VERIFIED detail is then "N descendant(s) were
    left running", or, when the scan saw none but the kernel saw a zombie child, "a descendant was ending as the
    check ran", and the printed summary says processes were killed although the keeper killed nothing. The
    outcome actually observed was "it ended on its own and was reaped", which is NONE_LEFT's meaning.
    preconditions: cleanup_on_exit; Linux subreaper; a leftover B in the command's group (no setsid, so P stays
    reserved and H1 is not involved) that exits with status 0 just after the first scan in _cleanup_after_exit
    counterexample: the command starts B (stdio to DEVNULL), which waits for d/release and then exits 0. The keeper
      wrapper wraps he._proc_table: on the first call made inside he._cleanup_after_exit it takes the real table,
      then creates d/release and waits until /proc/B/stat shows state Z, then returns the table it took. It also
      wraps he.os.waitpid to record B's exit status as reaped, and he.os.kill/he.os.killpg to record what was sent.
      Expected on this head: exit_cleanup "verified", detail "1 descendant(s) were left running", and the watchdog
      line "processes left running were killed, cleanup verified (...)", while B's recorded status is 0 (not
      -SIGTERM or -SIGKILL) and it was already a zombie before the first signal. Control: no release, so B is still
      alive at the signal: verified, and B's status is -15.
    correct: a descendant that ended without being signalled is not reported as killed: NONE_LEFT, or a status that
      says it ended by itself
    seam: he.KEEPER wrapper (he._proc_table, he.os.waitpid, he.os.kill, he.os.killpg)
    external facts: /proc enumeration is not atomic; an orphan that exits is a zombie child of the subreaper until
      reaped
    safe to run: yes, on the host (all processes are the test's own; the signals go to the test's own group P, which B
      holds)
```

```text
H7  tools/host_execution.py:319-320 (NONE_LEFT), Result.exit_cleanup_summary :106-107, README:207, docstring :45-46
    claim: "nothing was left running, verified"
    failure: 4 (the tree view taken as the system's state) and 6. NONE_LEFT is the kernel's answer that the keeper
    has no child, a fact about the command's process tree. It is printed as "nothing was left running". Work the
    command starts through an already-running server (tmux with a live server, docker run -d, systemd-run --user, a
    reused build daemon; on Windows a WMI-created process) keeps running outside the tree, so the flag's promise
    "whatever the command left running is ended" is not met and the message claims otherwise.
    preconditions: cleanup_on_exit; a helper process started before the run, outside the watchdog's tree, that spawns
    a child on request
    counterexample: the test starts a spawner (it reads a FIFO and starts `sleep 60` as its own child, then writes the
      child's pid back). The command writes a request, waits for the pid, and exits 0. Expected on this head:
      exit_cleanup "none-left", watchdog line "after the command exited — nothing was left running, verified", while
      the sleep started at the command's request is alive. Control: the command starts `sleep 60 &` itself (C9 or
      C10 shape), which gives "processes left running were killed".
    correct: the wording is scoped to what was checked ("no descendant of the command is left"), or README and
      ADR-0006 state the limit
    seam: none needed (real processes); the observer is the spawner's child pid
    external facts: none essential (a process created by a server is that server's child); naming tmux or docker
      behaviour as a real-world case would be an external fact
    safe to run: yes (the helper and its child belong to the test and are killed in a finally block)
```

```text
H8  tools/host_execution.py:290-297 (sweep), reached on the reap path through :321 -> :302
    claim: the sweep "kill[s] every live descendant the scan finds" (:289), and only descendants
    failure: 1 and 2. The pids come from a /proc scan and are killed later by number. A descendant X whose parent D
    is another live descendant (not the keeper) can be reaped by D between the scan and os.kill(X, SIGKILL), for
    example D blocked in wait() as X exits, or D reaping just as it is SIGKILLed, and X's pid can be reused before
    the kill. The flaw is older than this change (the timeout path); the change sends every cleanup-on-exit run with
    a leftover through it.
    preconditions: cleanup_on_exit; Linux subreaper; a leftover D outside group P (setsid, so it survives the group
    signals and reaches the sweep) with a child X; X exits and D reaps it after the sweep's scan and before its kill;
    an unrelated process takes X's pid in that window
    counterexample: in a disposable PID namespace. The keeper wrapper wraps he._proc_table so that a call whose caller
      frame is named "sweep" pauses after the real scan until d/go. During the pause the harness makes X exit; D,
      looping on os.waitpid(-1, 0), reaps it. The harness then writes ns_last_pid = X-1, forks the observer R at pid
      X, checks it, and writes d/go. Expected on this head: os.kill(X, SIGKILL) from the sweep kills R (the observer
      reports "killed"). Control: R at another pid, untouched.
    correct: kill only by a stable reference, either pidfds opened during the scan and checked, or only the keeper's
      direct children (only the keeper can reap those), relying on re-parenting for the rest
    seam: he.KEEPER wrapper (he._proc_table pause keyed on the caller's frame name)
    external facts: a parent's wait can reap a child concurrently with a SIGKILL to that parent; pid reuse as in H1
    safe to run: only inside a disposable PID namespace
```

```text
H9  tools/host_execution.py:703-709 (Windows), Result.exit_cleanup_summary :108-109
    claim: VERIFIED means "something was left; it was killed" (:47); the detail "the Job Object could not be
    queried; it was terminated and is now empty"
    failure: 6. When the first QueryInformationJobObject fails (n == -1) and the termination is later verified, the
    status is VERIFIED, printed as "processes left running were killed, cleanup verified (the Job Object could not
    be queried; ...)". Whether anything was left is unknown, so the summary states as observed what was not.
    preconditions: Windows; cleanup_on_exit; the first _active_processes call fails and later ones succeed
    counterexample (branch selection, runnable on Linux): patch he._active_processes to return -1 and
      he._terminate_windows to return ("verified", ""); call he._cleanup_after_exit_windows(None, None, 0.1); then
      he.Result(0, "", "", 0, False, exit_cleanup=c, exit_cleanup_detail=d).exit_cleanup_summary(). Expected on this
      head: "processes left running were killed, cleanup verified (the Job Object could not be queried; it was
      terminated and is now empty)"
    correct: a status or summary that says the count was unknown, not that processes were left and killed
    seam: he._active_processes and he._terminate_windows (module attributes the function reads)
    external facts: whether QueryInformationJobObject can fail transiently and then succeed on a live job (Windows
      behaviour; unverified). The probe shows only which branch the code selects
    safe to run: yes (no Windows API is reached); real Windows is not available, so it is a branch test only
```

## Claims examined and cleared (no hypothesis)

- NONE_LEFT on Linux rests on `_has_children()` (`waitid` with WNOHANG|WNOWAIT, `:228-236`), an atomic kernel answer
  for the keeper's whole subtree, since the keeper is a subreaper with no other child. A scan miss cannot produce
  NONE_LEFT or VERIFIED. Its scope beyond the tree is H7.
- Descendants hidden from `/proc` (hidepid, another uid after setuid) do not yield a false VERIFIED or NONE_LEFT: the
  kernel check keeps the result FAILED (the F1 design carries over to `_cleanup_after_exit`).
- "reap" is sent only after `{"exit"}`, both pipes at EOF and elapsed < timeout (`:524-546`). `proc.returncode` is
  already set in the keeper, so `proc.poll()` in `_cleanup_after_exit` neither waits nor reaps.
- The exit code stays the command's: `returncode` comes from the keeper's report (the same value), and the watchdog
  uses `result.returncode` whatever `exit_cleanup` says (unit test with `failed` and rc 1).
- The bound "a normal run with the cleanup returns at most five grace periods after its deadline": the cleanup starts
  before the deadline, `_keeper_cleanup` waits at most 4 grace periods (`reports.next(until)`, `:488-490`, also on its
  `continue` branch), and `finish` takes at most 1. Windows: the cleanup takes at most 2 grace periods (`_until` plus
  `proc.wait`) after a pre-deadline exit, within "four".
- NONE_LEFT is returned only by `_cleanup_after_exit` and its Windows twin, so a timeout ("terminate") cannot yield it.
  `_keeper_cleanup` accepts it only as a cleanup value.
- macOS and Linux without a subreaper never report VERIFIED or NONE_LEFT: both return paths (`:326-332`) give
  NOT_VERIFIED or `_terminate_posix`'s NOT_VERIFIED/FAILED, and `_terminate_posix` cannot return VERIFIED without
  `LINUX and _subreaper` (`:283`). The pgid exposure there is H2.
- Windows NONE_LEFT: an empty job can gain no process afterwards (only a member can create one, and breakaway is not
  allowed). Kill-on-close stays set (`:785` skips the clear), so closing the handle ends stragglers. The handle is
  stable: no failure 1.
- Windows: `ActiveProcesses` no longer counts the command after `proc.wait()` returned. If it did, C11 on Windows CI
  would see "1 process(es) were left running". This rests on an external fact and on a platform this session lacks;
  examined, not hypothesized.
- Windows FAILED detail "the job is closed with kill-on-close still set": true on this path (never cleared; `run()`
  closes the handle at `:759`).
- The supervisor dies during "reap": the keeper finishes its cleanup, its report write fails quietly
  (`_report` catches OSError), and control EOF leads to `_kill_all`. `in_flight` stays set, so the next invocation
  stops as "supervisor interrupted".
- The keeper crashes during "reap": `{"crash"}` reaches `_keeper_cleanup` and becomes FAILED with the crash text. Its
  stale `killpg` is covered by H1 and H3.
- `Result` gains two trailing fields with defaults: positional callers (`Result(0, "ran\n", "", 0.1, False, note=...)`)
  are unchanged. No other caller of `host_execution.run` exists in the repository (hosts call the watchdog CLI).
- `--cleanup-on-exit` is `store_true` before `--`; `argparse.REMAINDER` is unaffected. Off by default, and passed
  through only when given (unit test: seen == [False, True, True]).
- The after-exit line is printed only when `exit_cleanup` is set: not on a timeout, not without the flag
  (`test_c5_has_no_cleanup_line_without_the_flag`).
- A leftover that keeps the output pipes turns the run into a timeout even with the flag. Documented ("after the
  command exited and both output pipes closed", `:51`), so not a defect.
- A forking ("storm") leftover during "reap": the same sweep loop as W4f, verified only when no child is left.
- `exit_cleanup` is not written to the state history or the package, and a FAILED exit cleanup with rc 0 exits 0 as
  "success". The CHANGELOG and README state this ("the exit code stays the command's", the watchdog prints it). It is
  a design choice whose rationale (ADR-0006) was withheld, so no hypothesis was written. A reviewer may still question
  it: ADR-0005 says hosts read the exit code and the package, so a host would never see the failure.
- Reaping zombies by pid from the table (`_reap_children`) is safe in itself: the keeper's zombie children keep their
  pids until the keeper, which is single-threaded, reaps them. Only the exclusion is suspect (H4).
- `_KeeperRun.finish(done=False)` signals `keeper.pid`'s group even after `keeper.wait` reaped it (`:404-408`). This is
  a failure-1 shape in older code that the reap path does not take (it calls `finish(done=True)`). Examined and left
  out of scope for this change.
- The `/proc` table and `os.getpid()` must be in the same PID namespace (`unshare --pid` without `--mount-proc` would
  break `_descendants`). This is an environmental assumption older than this change. Not hypothesized; the executor's
  namespace probes must use `--mount-proc`.
- New code runs on Python 3.10 (no API newer than `os.waitstatus_to_exitcode`, 3.9).
- `Result.cleanup`'s comment ("" when nothing had to be terminated) is now imprecise for runs whose exit cleanup killed
  something. Cosmetic.
- Not a runtime claim: the diff deletes `docs/orchestration/2026-12-02-second-passes/` and reverts HANDOFF/RUN.md text.
  Without history it is undetermined whether that is this PR's intent or a base that moved past the head (a merge
  hazard either way). Recorded as a limitation.
