# Break test: Holdshort PR #175 at 2055b3b

## Overview

- **What was tested.** Holdshort PR #175 (`claude/cleanup-on-exit`), after GPT's round-6 "Merge" verdict, as the owner's rule asks before a merge.
- **Stack.**
  - Python, standard library only (`pyproject.toml`: `dependencies = []`), supported from 3.10.
  - One Node test file, `hosts/claude-code/route.test.mjs`, with no packages.
- **CI.** GitHub Actions:
  - regression gate: Ubuntu 24.04, Python 3.12;
  - older-toolchain gate: Ubuntu 22.04, Python 3.10, a kernel before 6.9;
  - watchdog containment: Ubuntu 24.04, macOS and Windows.
- **Gate.** About 341–349 s per run:
  - `python tools/install_hooks.py`
  - `python tools/run_regression.py`
  - `HOLDSHORT_REQUIRE_PIDNS=1 python tools/test_watchdog_crash.py`
  - `node --test hosts/claude-code/route.test.mjs`
- **Environment.**
  - A Linux 6.18.44 container, running as root, with 4 CPUs.
  - Python 3.12.13 and 3.10.20 were installed for the run under the scratch directory. Python 3.13.18 was already present, as was Node 22.
  - These CI steps cannot run here: the macOS and Windows jobs, and a real kernel before 6.9. The suite simulates that kernel itself.
- **Baseline.** Three runs. All green, with identical empty failure sets:
  - 1613 regression tests run, 59 skipped;
  - 33 crash tests;
  - 175 Node tests.
- **Isolation.**
  - A throwaway clone at the pinned commit, outside the checkout. The owner's checkout was not touched.
  - Every run had a pids cgroup of its own. The cgroup was emptied and removed after each run.
  - One suite ran at a time, with one exception: two single-test reruns of F6 overlapped the start of the `ulimit -n 256` run (see Probes run).
- **Fixes.** None. Nothing in the PR's files needed one.
- **External facts.** The Fetchproof kit is not available in this session. No finding or recommendation here rests on an outside fact. The kernel and XNU facts the PR itself relies on are cited in ADR-0006's evidence section and were not re-established here.
- **Interruption.** A container restart interrupted the limits phase partway through its first run. That phase was rerun from the start.

**Provenance.**
- Head and base were read from the pull request at the start: head `2055b3be2c259ff3c0ed2fb7baff850a9cccc6be`, base `25d53087b8823266c9c20ad90aee0b433d464277`.
- Every run used the clone at that head.
- End check: **VERIFIED**. The pull request still points at the same head and base, and main is still `25d5308`, so the result also holds for the merge.

## Findings

Both findings come from tests outside the PR's files. Each is reproduced alone in a fresh temporary directory.

> **[F1] `tools/test_task_state_owner.py` leaves 26 temporary directories per run** (Low, Likely)
> Repro: `d=$(mktemp -d); TMPDIR=$d python3 tools/test_task_state_owner.py; ls "$d" | wc -l`
> Observed: `26` (`owner-0zc8z60j owner-3nbog6s8 …`), rc 0. The same 26 appeared after each full gate run.
> Likely cause: `tempfile.mkdtemp(prefix="owner-")` (line 63) with no cleanup.
> Action: not fixed in #175. A fix would move the head GPT approved, and the file is not part of the PR. Recommended as a separate change.

> **[F2] `hosts/claude-code/route.test.mjs` leaves about 573 temporary directories per run** (Low, Likely)
> Repro: `d=$(mktemp -d); TMPDIR=$d node --test hosts/claude-code/route.test.mjs; ls "$d" | wc -l`
> Observed: `573` (`sr-host-fixture-* sr-host-test-*`), rc 0.
> Likely cause: fixtures made from line 61 onwards are not removed.
> Action: as for F1.

## Probes aimed at the PR's code

The PR's risk is a signal that reaches an id that another process has taken since. Two probes were aimed at that. Both use a start-up hook placed in a scratch Python environment's own site-packages, which Python loads even under `-I` and `-E -s` (checked). The project starts its keeper with `-E -s`, so the keeper is covered. The recipe's `PYTHONPATH` method would have missed it.

**Signal record** (records every `kill`, `killpg` and `pidfd_send_signal` and sends no signal other than 0). It ran on the crash and failures suites, first as is and then with `waitid` and the pidfd calls removed (the macOS-like paths).

| Run | Calls from the supervisor and keeper | Flagged |
|---|---|---|
| crash, as is | 4414 pidfd (signal 0: 2542; 15: 19; 9: 1853) | 0 |
| failures, as is | 3 `killpg` 9 to the sender's unreaped child; 821 pidfd | 0 |
| crash, without `waitid` and pidfds | 40 `kill`, 2 `killpg`, all to the sender's running child | 0 |
| failures, without `waitid` and pidfds | 10 `kill`, 1 `killpg`, all to the sender's running child | 0 |

- A call is flagged when a `kill` or `killpg` from `host_execution`, `host_keeper` or `host_watchdog` targets anything but the sender's own unreaped child.
- A positive control confirmed the check works: a `killpg` to a reaped child is recorded as `not-our-child`.
- The two crash-suite records are partial. With no signal sent, some tests wait, so those runs reached their 900 s limit after 28 and 31 of the 33 tests.
- The failures suite's test outcomes under the recorder are not read: those tests need real signals.

**macOS's missing APIs removed** (`os.waitid`, then `os.waitid` and the pidfd calls), on all four watchdog suites.

The hook logged every role in every run: the runner, each `host_watchdog` or harness process, and 2–26 keeper starts. The neutral control (the same hook, nothing removed) passed all four suites. With the APIs removed, these tests failed:

| Suite | Without `waitid` | Without `waitid` and pidfds |
|---|---|---|
| containment | 3 | 3 |
| failures | 2 | 2 |
| crash | 11 | 26 |

Every failure is for the probe's reason, not a fault in a path a real platform takes:
- **Linux's subreaper path calls `os.waitid` directly.** That is `_has_children`, `tools/host_execution.py:333–341`, reached only under `LINUX and _subreaper`, from lines 826 and 892 and from `host_keeper.py:141`. Python on Linux always has `os.waitid`, so this is the `AttributeError` that 12 of the failures under each shim name.
- **Without `os.waitid`, Linux has no exit watch at all.** There is no kqueue on Linux, so the supervisor and keeper reap to learn an exit and signal no group afterwards. macOS has kqueue. The real macOS CI job on this head passed the same tests: F6, R4b, R11 and R14 are `ok` in its log. F6 run alone with its state kept shows the difference:
  - neutral: "SIGKILL was sent to its own process group";
  - without `waitid`: "nothing was sent to its own process group, which could not be signalled safely, but a command it started may still run". That is the honest degraded result.
- **Tests that check Linux's pidfd outcomes.** These are R5, R6, R7, R9, R12, R12b and R15, some through the test's own `signal.pidfd_send_signal` call. In every one the safety result held: `killpg: []`, and in R7 and R15 the unrelated process that took the id stayed alive.
- **R2 without pidfds.** The test feeds a fake `/proc` table that lists an unrelated process as the keeper's child. Without pidfds, `_signal_descendants` signals the keeper's own children by pid, trusting that table, so the unrelated process got SIGTERM. A real scan cannot produce that row: a process whose parent reads as the keeper is the keeper's unreaped child until the keeper reaps it, and the keeper does that only after the loop, in its one thread. This is the argument in that function's docstring. Not a finding.

## Probe defects

- **Temp folders after killed runs are not leaks.** Runs killed by their time limit (the two crash-suite recorder runs) or by the container restart left the temp folders their tests had not yet removed (`wd-crash-*`, `wd-reuse-*`, `wd-tree-*` and others). Every run that ended normally left none, apart from F1 and F2.

- **The shuffle runner** loaded the test module without the test file's folder on `sys.path`. `test_host_watchdog` then failed at import (`ModuleNotFoundError: No module named 'tools'`), with both seeds. Fixed by putting that folder first, as running the file directly does. The result: 38/38 OK with both seeds, and the other three suites unchanged.
- **The signal recorder** read its log path only from `SIGNAL_LOG`. A process that a test starts with its own environment (C6 does) would have failed in the hook and gone unrecorded. Fixed before the run by falling back to a path file in the environment's folder.
- **A process left after crash test c7 run alone was not a leak.** A keeper was listed after `Crash.test_c7_…` run by itself. Measured over 23 runs, the keeper exits on its own at most 0.21 s after the test returns: the test asserts that the descendant is dead, not that the keeper has gone. In full-suite runs nothing is left.

## Probes run

| Probe | Command (from the repository root) | Result |
|---|---|---|
| Clean checkout | fresh clone at the head, then the gate | Green once `tools/install_hooks.py` has run. Without it, `hook_wiring` fails as designed (README line 137 and the failure message give the step). |
| Baseline ×3 | gate | Green, identical empty failure sets, cgroups empty |
| Oldest CI Python | gate with Python 3.10.20 | Green: 1613 run, 59 skipped, crash 33, Node 175 |
| Another Python | gate with Python 3.13.18 | Green, same counts |
| Installed package | `uv pip install <checkout>` (non-editable) into a fresh environment, then `holdshort-watchdog` from outside the checkout | Normal exit rc 0. `--timeout 2 -- bash -c 'sleep 60 & sleep 60'` gives "process tree killed, cleanup verified", rc 2, and nothing left. Leaves `<state>.lock` and `<state>.blocked.json` beside the state file, by design. |
| Bare environment | `env -i PATH=/usr/bin:/bin HOME=/nonexistent python3 tools/<suite>.py` for the four watchdog suites; `run_regression.py` with Node on `PATH` | All green; regression 1613 run, 59 skipped |
| `LC_CTYPE` | `LC_CTYPE= …` and `LC_CTYPE=C.UTF-8 python3 tools/test_watchdog_crash.py` | 33/33 OK both |
| Random order | `shuffle.py` (all classes mixed), seeds 11 and 20261203, four watchdog suites | All OK, after the probe fix above |
| Each test alone | the 33 crash tests and 15 failures tests, one process each | All OK, nothing left in temp; c7 as above |
| Repeats | crash ×10, failures ×10, containment ×10, `test_host_watchdog` ×5 | 35/35 green, no process left, no temp leak |
| Signal record | as above | 0 flagged |
| APIs removed | as above | Failures for the probe's reason only; the neutral control is green |
| Timezone | `TZ=Pacific/Kiritimati python3 tools/run_regression.py`; `TZ=America/St_Johns LANG=de_DE.UTF-8 LC_ALL=de_DE.UTF-8 …` (that locale is not installed here) | Green, 1613 run, 59 skipped |
| C locale | `LANG=C LC_ALL=C python3 tools/run_regression.py` | Green, same counts |
| Line endings | clone with `core.autocrlf=true` (515 files with CRLF), gate | Green, same counts |
| No network | `unshare -rn`, loopback up, a `curl` to PyPI refused, then the gate | Green, same counts |
| Files open | `ulimit -n 256; python3 tools/run_regression.py` | Green: 1613 run, 59 skipped. It was rerun from the start after the restart. Its first minutes overlapped the two F6 reruns, which can only cause failures, and none occurred. |
| One CPU | `taskset -c 0 python3 tools/<suite>.py`, four watchdog suites | All OK (38, 12, 15 and 33 tests), nothing left |

## Not probed

- **Lockfile and install integrity, dependency health:** there are no dependencies and no lockfiles, and the Node test uses no packages.
- **Code generation and formatting:** the generators in `tools/` (for example `gen_live_fill_sheet.py`) were not run. None is in the PR's files. The gate's own docs-drift checks ran.
- **Permissions:** the run was as root, so permission bits are not enforced. This is void, not passed. Some committed scripts with a shebang lack the executable bit (for example `docs/hook_pre_commit.sh`, `hosts/cursor/route.py`). None is in the PR's files, and no failing command was shown, so this is not a finding.
- **macOS and Windows:** not available here. CI ran both on this head; the macOS log is the evidence used above. Removing the APIs on Linux is not a run on macOS.
- **A kernel before 6.9:** not available here. It is covered only by the suite's own simulation and by CI's Ubuntu 22.04 job.
- **Behaviour under real signals in the recorder runs:** never sent, by design.
- **A pids limit low enough to make forks fail:** not run.

## Summary

The build and the PR's own suites held under every condition tried. These include the oldest CI Python, no network, CRLF, bare and changed environments, random order, each test alone and 35 repeats. The signal record found no `kill` or `killpg` from the supervisor or keeper to anything but the sender's own unreaped child, also with macOS's missing APIs removed. Every failure with those APIs removed traces to Linux-only branches or a Linux without any exit watch, and the real macOS job passed the same tests on this head.

The only findings are two pre-existing Low temp-directory leaks in files the PR does not touch, recommended as a separate change. Nothing in #175 needs fixing.
