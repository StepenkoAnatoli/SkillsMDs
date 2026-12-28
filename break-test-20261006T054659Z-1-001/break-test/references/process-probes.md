# Probes for code that starts, watches or signals processes

## Platforms CI runs and you cannot: removing the session's APIs

This stands in for a platform that CI runs and the session lacks (section 3, probe 8): the tests that cover its branch are run with the
session's own APIs removed. The probe covers only the processes shown to have run with the APIs removed, and those that run the code under study must be among them; a neutral control shows whether a failure is the removal's doing, and its traceback whether the path is one that platform takes.

Python runs the `import` lines of every `.pth` file in a site-packages directory at start-up, so the shim goes into a
virtual environment made for the probe: a module in its site-packages and a `.pth` file that imports it. Run the tests
with the venv's interpreter. A test that starts Python by `sys.executable` then starts the venv's interpreter too, and
the shim loads there even under `-I`, `-E` or `-s` or with a cleaned environment: those skip environment variables and
the user's site directory, not the venv's own site-packages. It does not load under `-S`, nor in a process started
through another interpreter path (`python3` from `PATH`, a hard-coded path); a role for such a process shows it missing.
A `PYTHONPATH` directory misses every `-E`, `-I` and cleaned-environment start. A `sitecustomize.py` in the venv is
shadowed when the interpreter's standard library has one of its own, as some distributions and containers do (check
with `python3 -c "import sitecustomize; print(sitecustomize.__file__)"`); the `.pth` file is not. The shim finds its log
through `SHIM_LOG`, or through a `LOGPATH` file in the venv when a test cleared the environment. If neither exists, the
start prints `Error processing line 1 of .../_bt_shim.pth` and a traceback on its standard error, goes on without the
shim's log line, and the check below fails. Read the run's standard error before reporting a role as missing: that
error means the process started and the shim failed in it; no error and no line means no such process started, or it
did not start through the venv's interpreter. Each process that loads
the shim writes one line, with the arguments it was started with (`sys.orig_argv`):

Script: `scripts/no_waitid.py`

```sh
# shim_venv NAME FILE: a venv of the gate's interpreter whose every start loads FILE. --system-site-packages keeps
# what the tests import (pytest, the project's dependencies) visible; the venv itself is under $S. Make it again, with the
# clone's own python3, in each clone that a test is run in: it sees the packages, and the code, of the clone it was made in
shim_venv() {
  python3 -m venv --clear --without-pip --system-site-packages "$S/venv-$1" || return 1
  SP=$("$S/venv-$1/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))') || return 1
  { echo 'import _bt_shim'; python3 -I -c 'import site, sys  # where python3 is a venv itself: what it has, .pth files too
for d in site.getsitepackages() if sys.prefix != sys.base_prefix else ():
    print(f"import site; site.addsitedir({d!r})")'; } > "$SP/_bt_shim.pth" || return 1
  cp "$2" "$SP/_bt_shim.py" && echo "$SP/_bt_shim.py"
}
```

A process that skips the shim writes nothing, so the log cannot show what it missed: the probe covers the processes the
log lists and no others. Name the processes the probe needs as roles (the test runner, and each process that runs the
code under study, however the tests start them: directly or through `npm test` or `make`). A role names arguments by
position in `sys.orig_argv` (Python 3.10 or later; on an older Python the line has no arguments and the check fails),
each a regular expression the whole argument must match, and how many starts it needs; a start counts for a role only
if it fits no other role, so one process cannot stand for two. `python -m pytest` is `["python", "-m", "pytest",
...]`; a console script such as `pytest` is `["/path/to/python3", "/path/to/pytest", ...]`, so its role names position
1 as `.*/pytest`. The check prints every start listed and fails
if a role lacks starts of its own, or any start kept an API or came from another file:

```bash
ROLES='{"runner": {"argv": {"1": "-m", "2": "pytest"}}, "worker": {"argv": {"2": ".*/worker[.]py"}, "count": 1}}'
SHIM=$(shim_venv no_waitid "$S/no_waitid.py")                  # each time, in the clone the test runs in
if fresh && D=$(mktemp -d "$S/shim.XXXXXX"); then              # a fresh directory: no earlier evidence in it
  echo "$D/shim.log" > "$S/venv-no_waitid/LOGPATH"             # for a start whose environment was cleared
  RESULT=0
  SHIM_LOG="$D/shim.log" "$S/venv-no_waitid/bin/python" -m pytest TEST_FILE || RESULT=$?
  CHECK=0; python3 -I "$S/startup_check.py" "$D/shim.log" "$SHIM" "$ROLES" || CHECK=$?
  [ "$CHECK" = 0 ] && echo "the shim took effect in the starts listed (no others are known to); tests exit $RESULT" \
    || echo "NOT PERFORMED: a role has no start of its own, or a start kept an API (the tests' result says nothing)"
else
  echo "NOT PERFORMED: not in a clone of this run, or no fresh directory"
fi
```

Script: `scripts/startup_check.py`
Each line is one interpreter start: a process that replaces itself (`os.execv`) adds a line only if the new interpreter
loads the shim, and its line carries the new arguments. Before the probe, read how the tests start Python (`subprocess`
calls with `-S`, an interpreter other than `sys.executable`, `env=` or a cleaned environment) and give each process
that runs the code under study a role; one that cannot load the shim makes the probe not performed for that code. An exec trace
(`strace -f -e trace=execve,execveat`) can list Python processes the log lacks, but tracing changes timing and how
processes are observed, so it is a separate run whose list goes in the report, never the run whose result is read. A
pass says nothing about code that ran in a process the log does not list.
Choose the APIs from the code's own platform branches (`grep -rn "hasattr(os\|sys.platform\|except AttributeError"`),
and remove one at a time where the branches allow it. The neutral control keeps the start-up change and removes
nothing: the same file with `REMOVE = ()`, in a venv of its own (`shim_venv neutral "$S/neutral.py"`), run and checked
the same way. A
failure with the API shim that passes with the neutral one is the removal's doing; it is a finding only when its
traceback, a log line or coverage shows it in a listed process, on a path the platform without these APIs takes (a test
or branch that runs only where the APIs exist fails for the probe's reason: a probe defect). A failure with both belongs
to the start-up change or to the project without the shim. This runs one platform's fallback path on another platform;
it is not a run on that platform.

## Signal targets in process-supervision code

In code that signals or kills processes, also record the targets without sending the signals, in a harness that routes every signalling call through the recorder (see the recipes), and flag a pid signalled after it was reaped, or a process group id signalled after the group may have emptied: the system reuses ids, so such a signal can reach an unrelated process. Say which signalling interfaces the record covers. Whether the cleanup really ends what it should is checked under real signals only inside an existing isolation verified for the purpose (a disposable virtual machine or container whose only workload is the run).

The defect this looks for is a signal to an id whose owner is gone; sending it could reach an unrelated process of the
user's (a git clone does not isolate processes). So the recipe records the targets and sends nothing. It is installed
like the shim above (`shim_venv recorder "$S/recorder.py"`, which reaches `-I` and `-E -s` starts), in a test harness
whose every signalling call goes through the wrapped functions, or the probe is not performed: read the code first,
because a function reference taken before the wrapper was loaded, a child that does not load it, native code or another
program can still send. A nonzero signal is not sent and the call returns as if it had succeeded, even for a pid that no
longer exists: the record shows what was targeted and when, and nothing about how the code behaves after a real signal
or a real error. Code that then waits for the process to end can wait for ever, and what it meant to end goes on: so the
run has a time limit, in a containment (SKILL.md, section 2). A run that the limit cut short is not rerun from the
start, where it would wait again: its record is read for the tests it reached, and each test after the one that waited
is run alone, or is NOT PROBED. Behaviour under real signals is checked only inside an isolation that already exists and
is verified for the purpose (a disposable virtual machine or container whose only workload is the run), never by making
this recorder send.

Signal 0 sends nothing (it asks whether the process exists), so it goes to the real function and the code sees the true
answer. The recorder converts the target and the signal to integers once and passes on only those integers; a call
whose target or signal is not an integer gets the conversion's `TypeError`, and the real function is not called. Each
line has the call's outcome: `returned` (signal 0 answered), the exception's name, or `not sent`. A line the recorder
cannot write in full is reported, separately, in a `.incomplete` file beside the log and on standard error. No report
does not prove the record complete (a test runner can hide standard error), so a conclusion covers the calls recorded.
Each interpreter start writes a start line once its wrappers are in place, and roles name the starts that must have
one. Each line also records what the kernel showed immediately before the intercepted call. These observations are
taken before the call, not at a delivery, since no nonzero signal is delivered:
- For a positive pid passed to `kill`, `child_state` comes from `waitid` with `WEXITED | WNOHANG | WNOWAIT`, which
  reaps nothing. It is one of:
  - `child-exited`: an exit is waiting to be reaped, so the id is still held;
  - `child-no-exit-seen`: the target is the sender's child and has no exit to report (running or stopped);
  - `not-our-child`: never the sender's child, or already reaped.
- For a process group, `group_members` lists the processes this `/proc` shows in that group, each as
  `[pid, parent pid, state]`; it is `null` where there is no `/proc`. Next to it, `leader_child_state` is the `waitid`
  answer for the process whose pid equals the group id. It concerns that one process as the sender's child and says
  nothing about the group's other members.
- `target_kind` names what the call means, because the target number alone does not say:
  - `pid`: `kill` with a positive target;
  - `group`: `killpg` with an id above 1, or `kill` with a negative target below -1. `group` is the id;
  - `own-group`: `kill(0, ...)` or `killpg(0, ...)`, the sender's own group, resolved to `os.getpgrp()` at the call;
  - `broadcast`: `kill(-1, ...)`, or `killpg(1, ...)`, which libc turns into `kill(-1, ...)`: every process the sender
    may signal. It is not a group, and nothing is scanned for it;
  - for a negative id to `killpg`, what this libc does with one, found when the recorder loads (`NEGATIVE_KILLPG`, also
    in each start line): the real `killpg(-own pid, 0)` is called once before any wrapper is in place, and signal 0
    delivers nothing. EINVAL gives `invalid`, since the libc refuses it before sending (glibc 2.39 did:
    `os.killpg(-pid, 0)` raised errno 22). A return gives `pid`, since the libc passes the id through to `kill`, which
    then names a single process; `group` is not set, and `child_state` is recorded for that pid. Any other answer
    gives `unresolved`, which is read as possibly a pid.

Read first any `broadcast` call from the code under study, a nonzero signal to a pid that was `not-our-child`, or a
nonzero signal to a group whose `group_members` was empty. The
recorder answered as if such a call had succeeded, so check the code did not take that as evidence. Also read a group
whose members are none of the sender's own processes: the id named another group at that moment. A `/proc` scan is a
snapshot of the sender's pid namespace and can miss a process that is starting or ending.

It also records the four innermost callers (`file:line`), so lines from the code under study can be told from the
tests' own. A child forked without exec inherits the wrappers and records its calls under its own pid, without a start line
of its own: it is covered when its parent's start is listed.

Script: `scripts/recorder.py`

To record and remove APIs in one run, append the platform shim's `REMOVE` loop to a copy of this file, after the
wrappers, and change its start line to list what is still present.

```bash
RUN=baseline    # a new name for each invocation: the baseline, the repro, each control, the run after a fix
ROLES='{"runner": {"argv": {"1": "-m", "2": "pytest"}}}'        # every interpreter start that must record
REC=$(shim_venv recorder "$S/recorder.py")                     # each time, in the clone the test runs in
if fresh && D=$(mktemp -d "$S/$RUN.XXXXXX"); then              # a fresh directory: no earlier evidence in it
  echo "$D/signals" > "$S/venv-recorder/LOGPATH"                # for a start whose environment was cleared
  RESULT=0
  SIGNAL_LOG="$D/signals" timeout -k 10 600 "$S/venv-recorder/bin/python" -m pytest TEST_FILE || RESULT=$?
  CHECK=0; python3 -I "$S/startup_check.py" "$D/signals" "$REC" "$ROLES" || CHECK=$?
  [ "$CHECK" = 0 ] && echo "$RUN: recorded in $D/signals for the starts listed; tests exit $RESULT" \
    || echo "$RUN: NOT PERFORMED (a role without the recorder, or a line reported lost)"
  case $RESULT in 124 | 137) echo "$RUN: CUT SHORT by the time limit or a kill (pytest's own exits are single digits): the tests after that one did not run" ;; esac
else
  echo "$RUN: NOT PERFORMED (not in a clone of this run, or no fresh directory)"
fi
```

Then compare each recorded target with what the code could know at that moment. A pid it has already reaped is a
finding. So is a process group id used after the group may have emptied, that is, with its leader reaped and no
member checked for. A
group whose leader was reaped but which still has a member is not one: its id is not reused while a member remains.
These checks are for pid and process group targets. A pidfd target is a descriptor bound to the process it was opened
for: a signal through it cannot reach a process that later takes the same id, so its records are not read for id reuse.
Say which interfaces were wrapped and which starts were listed.
