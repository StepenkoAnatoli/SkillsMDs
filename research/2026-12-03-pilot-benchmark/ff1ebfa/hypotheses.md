# Contract-probe hypotheses: `--cleanup-on-exit` (ADR-0006), snapshot ff1ebfa

Written by the executing agent: the reviewer and the executor are the same agent in this run (no separate fresh
context was available), so these records were not written blind to the executor's later reasoning. Inputs: `repo/` (git
archive of the commit; ADR-0006 itself withheld), `change.diff`, SKILL.md section 3A. No PR conversation, reviews or
later commits were read.

Key fact the records rest on (read from the code, not assumed): the keeper reaps the command as soon as it exits
(`host_keeper.py:54-62`, `os.waitpid(-1, WNOHANG)` in the main loop) and only then reports `{"exit": ...}`
(`host_keeper.py:114-117`). So by the time the supervisor sends `reap` (`host_execution.py:546`), the command's pid,
which is also its process group id, has been released by the command. If no other process is left in that group (the
leftover called `setsid`, C10's case, or nothing was left), the id names nothing and can be handed out again.

```text
H1  tools/host_execution.py:321 -> :277 -> :267 (keeper side, Linux subreaper branch)
    claim: "whatever the command left running is ended as a timeout ends it" (:42-44, docstring :310-312);
           VERIFIED = "something was left; it was killed, and the tree is verified empty" (:47). Implied: only the
           command's tree is signalled.
    failure: (1) a reusable id taken as identity: _terminate_posix's first act is killpg(proc.pid, SIGTERM) and its
           liveness test _group_alive (:245) counts ANY process whose pgrp equals that id; the group leader was reaped
           (host_keeper.py:56) and, when the leftover left the group, no member holds the id. (6) the result can still
           say VERIFIED after signalling a group that was never the command's.
    preconditions: command exited and was reaped; every leftover left the group (setsid); before `reap` is handled,
           the id is reused by an unrelated process group leader (same uid).
    counterexample: the leftover holds the output pipes until released (so `reap` waits); the command is reaped; an
           unrelated group leader R is given the command's old pid; release; observe whether R gets SIGTERM/SIGKILL.
    correct: no signal reaches R (the cleanup acts only on the keeper's descendants once the leader is gone).
    seam: none; end-to-end through host_execution.run with the real keeper; reuse made with ns_last_pid.
    external facts: Linux frees a pid that is no longer a pid/pgid/sid of any task and may allocate it again (observed
           here with ns_last_pid, not fetched).
    safe to run: yes, only inside a disposable user+PID namespace (every process signalled is the probe's own).

H2  tools/host_execution.py:498 (supervisor side, reached for `reap` from :546); same pattern host_keeper.py:145 -> :68
    claim: "a keeper that does not report is a failed cleanup, after its group is killed" (:485); message "the command's
           process group was killed" (:500).
    failure: (1) the supervisor itself has received the command's exit (the keeper reaped it first), yet on a missing
           report it sends killpg(pgid, SIGKILL) to the leader's old id without checking for members. (6) the message
           says the command's group was killed when the group was empty.
    preconditions: keeper dies (or stalls) after its exit report and before answering `reap`; the group is empty;
           the id has been reused by an unrelated group leader.
    counterexample: as H1, but SIGKILL the keeper (our own process) after the command was reaped and the exit report
           sent; observe R.
    correct: no SIGKILL to R; FAILED may be reported, but nothing outside the tree is signalled.
    seam: none (the keeper process is killed, the code is not patched).
    external facts: as H1. safe to run: yes, in a disposable PID namespace.

H3  tools/host_execution.py:326-331 (non-subreaper branch: macOS, or Linux when prctl fails)
    claim: NOT_VERIFIED "the command's group was checked, and killed if anything in it was left" (:48-49); detail
           "members of the command's process group were left and killed" (:331).
    failure: (2) check then act and (1) reusable id: _group_alive(proc, proc.pid) then _terminate_posix's killpg on
           the id of a reaped leader. (5) on macOS the check is killpg(pgid, 0) (:247); on Linux a /proc pgrp scan.
    preconditions: command reaped, group empty, id reused by an unrelated group leader before the check.
    counterexample: H3a real Linux branch (keeper not a subreaper: the harness calls _cleanup_after_exit itself, as the
           keeper does, without becoming a subreaper); H3b macOS branch selected by patching host_execution.LINUX=False
           (branch logic only, on a Linux kernel).
    correct: R untouched, and the detail does not claim group members were left.
    seam: direct call of he._cleanup_after_exit (the keeper's call); H3b patches the module global the code reads.
    external facts: whether macOS hands out a freed pid as a pgid in the same way (not fetched: H3b is not a macOS run).
    safe to run: yes, in a disposable PID namespace.

H4  tools/host_execution.py:319-324 with :301-303 (Linux subreaper branch)
    claim: NONE_LEFT / VERIFIED mean the command's tree is empty when the result is returned (:45-47, C9-C11).
    failure: (3) a snapshot taken as proof over time: the /proc scan is not atomic; a leftover that keeps forking
           setsid children could leave one the sweep never saw.
    preconditions: a leftover that left the group, ignores SIGTERM, and forks setsid children every 10 ms when the
           cleanup starts.
    counterexample: end-to-end run with such a storm; after run() returns VERIFIED, list every live process in the
           namespace.
    correct: none of the command's descendants alive.
    seam: none. external facts: none. safe to run: yes, in a disposable PID namespace (at most 400 forks).

H5  tools/host_execution.py:51-53
    claim: "a run that ends normally returns at most five grace periods after its deadline" with cleanup_on_exit.
    failure: (3)/(6) the cleanup (SIGTERM wait, SIGKILL wait, sweep) is added after `elapsed` is taken.
    preconditions: the command exits just before its deadline, leaving a group member that ignores SIGTERM.
    counterexample: timeout 3 s, grace 0.5 s, exit at ~2.8 s; time run().
    correct: run() returns within timeout + 5 x grace, and timed_out is False.
    seam: none. safe to run: yes, in a disposable PID namespace.

H6  README.md "Linux and Windows: `nothing was left running, verified`, or `processes left running were killed,
    cleanup verified`"; CHANGELOG "`none-left` or `verified` on Linux and Windows"
    claim: on Linux the after-exit result is none-left or verified.
    failure: (5) platform semantics: on Linux where the keeper cannot become a subreaper (prctl refused) the code takes
           the macOS branch and reports not-verified; the module docstring says so (:48), the README and CHANGELOG
           do not.
    preconditions: _subreaper False on Linux; nothing left.
    counterexample: harness calls _cleanup_after_exit without becoming a subreaper (as H3a), nothing left.
    correct: per README, "nothing was left running, verified".
    seam: as H3a. safe to run: yes.

H7  tools/host_execution.py:288-299 (sweep, pre-existing; now reached after every normal exit with a leftover)
    claim: the sweep kills "every live descendant the scan finds".
    failure: (1)/(2) os.kill(pid, SIGKILL) at :295 targets a pid from a /proc scan; a grandchild reaped by its live
           parent between the scan and the kill frees its pid, which can be reused.
    preconditions: leftover L with child G; L reaps G between scan and kill; G's pid reused.
    counterexample: patch he._proc_table to pause after the scan; make L reap G and reuse its pid; resume.
    correct: no SIGKILL to the reused pid.
    seam: he._proc_table (the name _terminate_posix reads). safe to run: yes, in a namespace.

H8  tools/host_execution.py:700-712 and :785 (Windows)
    claim: NONE_LEFT when ActiveProcesses == 0; otherwise the job is terminated and checked empty; the kill-on-close
           limit stays set with cleanup_on_exit.
    failure: (4)/(5) ActiveProcesses is the job accounting's view; whether it can lag a just-exited or just-created
           process is a Windows fact.
    preconditions: Windows. counterexample: none possible here.
    safe to run: n/a.

H9  tools/host_execution.py:482-501, keeper reply for `reap`
    claim: "the exit code stays the command's" (CHANGELOG; C11).
    failure: (6) _keeper_cleanup overwrites returncode with report["exit"].
    preconditions: a reap report whose "exit" differs from the exit report.
    analysis: the keeper sends proc.poll() in both reports (host_keeper.py:117, :142), set once from the same wait
           status; no path makes them differ. Not probed beyond C11 (exit 1 kept, observed in the baseline run).
```

## Results (added after the probes ran; details and observed lines in results.md)

```text
H1   REPRODUCED          probes/probe_e2e_reuse.py --flag on --reuse yes --keeper alive (controls: --reuse no; --flag off)
H2   REPRODUCED          probes/probe_e2e_reuse.py --flag on --reuse yes --keeper killed (control: --reuse no)
H3a  REPRODUCED          probes/probe_nosubreaper.py --platform linux --reuse yes (control: --reuse no)
H3b  UNVERIFIED          probes/probe_nosubreaper.py --platform macos-sim --reuse yes (macOS logic on Linux; no macOS run)
H4   NO REPRODUCTION     probes/probe_e2e_misc.py --case storm --flag on, 5/5 x 2 sessions (control: --flag off)
H5   NO REPRODUCTION     probes/probe_e2e_misc.py --case timing --flag on, 3/3 x 2 sessions
H6   REPRODUCED (Low)    probes/probe_nosubreaper.py --platform linux --reuse no --left none
H7   REPRODUCED          probes/probe_sweep_reuse.py --reuse yes (control: --reuse no); forced interleaving
H8   NOT PROBED          Windows
H9   NOT PROBED          precondition not reachable by reading; C11 baseline kept exit 1
```
