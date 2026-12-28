# Recipes for the contract probes

Section 3A of SKILL.md. Each recipe here was run as written in a Linux container (Python 3.13, a throwaway project), as
a smoke test: on 2026-12-03, and those added on 2026-12-07 and 2026-12-20 on those days. Several were changed in review
after that: the hand-off, the `prctl` shim, `errno0`, the unprivileged run, `compare_runs.py` and `hide.sh`. Their
present text was run as written on 2026-12-23 (the hand-off's, again changed, on 2026-12-24), by the gate script of
StepenkoAnatoli/SkillsMDs pull request #8.

**The reviewer's hand-off.** Snapshot the commit under test from its files alone: `git archive` writes the tree without
the history, so later commit messages (which can name the very defects the review should find) do not come along.

```sh
set -- .  # then one ':(exclude)DIR' for each directory that keeps counterexamples, earlier break-test reports or their Fetchproof projects:
# set -- . ':(exclude)research/break-tests'
C=$S/clone; [ -d "$C" ] || C=$CHECKOUT  # the host's clone of the pinning recipe, else the checkout: it is only read
: "${BASE_SHA:=$(sed -n 's/^base //p' "$S/provenance.txt")}"  # the pinned base. Where none was pinned, the
# commit that the change began from: BASE_SHA=$(git -C "$C" merge-base origin/main "$HEAD_SHA"), with the branch it is to go into
git -C "$C" cat-file -e "$BASE_SHA^{commit}" && git -c core.hooksPath=/dev/null clone -q --bare --template= --no-hardlinks "$C" "$S/review.git" &&  # a copy of its own, for
  mkdir -p "$S/review.git/info" &&  # attributes that give every file, and as committed: export-subst writes commit titles
  echo '* -export-ignore -export-subst' >> "$S/review.git/info/attributes" &&
  mkdir "$S/review" && git --git-dir="$S/review.git" archive --format=tar -o "$S/review.tar" "$HEAD_SHA" "$@" &&
  env -u TAR_OPTIONS tar -xf "$S/review.tar" -C "$S/review" &&
  from=$(git -C "$C" merge-base "$BASE_SHA" "$HEAD_SHA") &&  # not the base itself: what it gained since is not the change's
  git -C "$C" diff --no-ext-diff --no-textconv --no-color "$from" "$HEAD_SHA" -- "$@" > "$S/review.diff" && [ -s "$S/review.diff" ] ||  # empty: the base is the head, or the change is left out
  { echo "NO HAND-OFF: the snapshot or the diff is incomplete, or the diff is empty, or $C has no base '$BASE_SHA' (or is a shallow clone, whose history ends before it: take a full one). Remove $S/review.git and $S/review before another try" >&2; false; }
```

A tree that keeps the earlier runs' counterexamples names every earlier defect in their inventory, and a reviewer who
reads it is no longer fresh. Tell the reviewer which directories were left out.

`git archive` honours the `export-ignore` and `export-subst` attributes, which the copy's own `info/attributes` turns
off (the clone, where the gate runs, keeps the project's); still check that the snapshot holds every changed file and
its callers (compare `git --git-dir="$S/review.git" ls-tree -r --name-only "$HEAD_SHA"` with it, the excluded directories apart) before the handoff.
Brief the reviewer with the paths of these two, `contract-probes.md`, and the gate's commands; nothing from the pull
request's conversation or earlier reviews. Ask for one record per hypothesis, in `$S/hypotheses.md`:

```text
H3  tools/cache.py:88  claim: "an entry is removed only while nobody holds it"
    failure: check then act. entry_unused() at :84 and os.remove at :88 are separate; another thread can pin the
    entry between them.
    preconditions: the entry unused at :84, pinned before :88
    counterexample: force the pin between the two lines; observe whether the file is removed while pinned
    correct: no removal of a pinned entry
    seam: patch cache.entry_unused to pause after its answer; record cache.os.remove
    external facts: none
    safe to run: yes, in the scratch directory
```

The record is an illustration of the shape, not a claim about any project. Results go beside each record only once its
probe has run. The reviewer also lists, one line each, the claims it examined and cleared without a hypothesis.

**An injected error or state, where the code looks it up.** Patch the name the code under test reads: for `import os`
and `os.remove(...)` that is the attribute of the `os` module; for `from os import remove` it is `cache.remove`.
Patching another binding leaves the code calling the real function.

Script: `scripts/contract_example.py`

The seam is the lock: a test that cannot see the lock the code uses has no event for "blocked", and must say the
interleaving was not established rather than pass. The eviction is stopped in up to three places, in a run each: after its check, after a
second check where the code makes one, and at its removal. The first two show a pin that comes between a check and the removal, where the
lock is given back there too; the last, a removal that holds no lock. The test
passes only when both threads finished without an exception, the removal happened when it was stopped there, and it never
came after the pin; a probe whose operation never ran cannot pass.
The scenario runs in a forked child process, which sends its result and ends with `os._exit` while still inside the
patches. A thread that outlives its bounded join therefore never runs against the restored functions: it ends with the
child. The parent kills the child in a `finally`, also when it never reports. When a setup step fails, the child
reports which one, after releasing the eviction and joining. The fork is made while the test process has no other
thread, so the child starts from a consistent state. The neutral control is the same test with the injection removed
(a `FileNotFoundError` in place of the refusal, with `"missing"` expected; the pin left out, with the wait on `settled`
dropped): it must pass, or the failure belongs to the harness. Record the patched symbol, what it raised or returned, the call
order, and whether the real API was reached. An injected errno shows which branch the code takes for it, not what a
kernel returns: that is an external fact.

**Real id reuse, in a disposable PID namespace.** Never on the host: a reused id there belongs to someone else's
process. Inside a new PID namespace the run is pid 1, ids are allocated from 2 upward, and writing
`/proc/sys/kernel/ns_last_pid` makes the next fork take a chosen id. A reaped group's id can then be handed to a
harmless replacement on purpose, and the reuse checked before any action.

The replacement is the observer. It blocks every catchable signal before it says it is ready, so any signal that
reaches it stays pending rather than being handled at some later moment. Before the code under test runs, the harness
checks the observation: it sends a marker (SIGWINCH) through the replacement's own pidfd, the replacement takes the
marker off its pending set (`sigwait`) and reports a set that must then be empty. After the code under test returns,
the replacement reports its pending set (`sigpending`) again, and that set is what the code sent. Signals are sent
synchronously, and blocked ones stay pending until read, so nothing the code sent before returning can arrive after
the report. Since the marker was taken off before the code ran, a marker signal the code sends itself is still seen:
standard signals do not queue, so a marker left pending would have hidden one. SIGKILL and SIGSTOP cannot be
blocked: a replacement that is killed is reported as `killed`, one that is stopped gives no report (exit 4). The harness also shows the pidfd case: a pidfd opened before the reap
stays bound to the original, and one opened by the old pid after the reuse binds to the replacement.

Script: `scripts/reuse.py`

```sh
for mode in reuse control; do
  unshare --user --map-root-user --pid --fork --mount-proc python3 -I "$S/reuse.py" "$mode"; echo "$mode rc=$?"
done
```

With the stand-in, `reuse` exits 1 (SIGTERM reached the replacement) and `control` exits 0 (the stale id named no
group). The pidfd opened before the reap is bound to a process that is gone; the one opened by the old pid after the
reuse is bound to a live process, the replacement.

To test real code, replace `act_on_stale_id` with the call into it, keeping the rest. The integration has to keep the
code's own acquisition sequence:
- If the code takes a handle (a pidfd) before the process can be reaped, take `before` at that same point and hand it
  to the code.
- If the code opens its handle from the id later, which is itself the hypothesis being tested, let the code do that
  at the point where it really does.
- Never let the harness open a handle by the old id on the code's behalf: that tests a reconstruction, not the code.

The code must also have finished sending when the call returns. Code that signals from another thread or process
needs a completion event of its own before the harness asks for the pending set. Without user namespaces (`unshare` fails), the case is
NOT PROBED with that reason. Exit 3 means the reuse was not established, and exit 4 means the probe failed; neither is
a pass. Exit 5 is one only where the exception that the line names is the code's own refusal of the stale id.

**An outer policy's answer, at the call (step 2).** A policy outside the process (a container runtime's seccomp
profile, a sandbox's) can answer a call with an errno, or with success without making it. Give that answer where the
code makes the call. In Python, wrap the object the code calls, in a startup shim that acts only in the one process the
hypothesis names, and keep the object's interface: the same object each time, its `argtypes`, `restype` and
`errcheck` the real function's. Match an argument by the value the native function receives, and answer only a call
the wrapper can answer as the policy would, with nothing of the library's own (argument conversion, result
processing) skipped. Refuse any other: a value ctypes would refuse or cut to fit (an int too wide for a C int, a
64-bit c_ulong for an int parameter) can make the native call receive another value than the one compared. For
code that types the function or passes such values, use a real filter (below).
Here `prctl(PR_SET_DUMPABLE, ...)` answers 0 and is not made:

Script: `scripts/prctl_shim.py`

It covers a library loaded through `ctypes.CDLL` after it runs, and `prctl` reached as that library's attribute; not
`lib["prctl"]`, `ctypes.cdll` (whose loader kept the class it was made with), `ctypes.PyDLL`, `ctypes.pythonapi`, a
library loaded before it, or one loaded through a name bound to the class before it ran (`from ctypes import CDLL`). It
replaces the class, so `isinstance(lib, ctypes.CDLL)` is false for a library loaded any of those other ways. Check that
the code's call site is one it covers, and that the answer was given: count the answers (`shim._Prctl.answered`, this
process's, a forked child starting from its parent's count: read a child's answers from the log, by its pid, the pid as
the child sees it: children each in a PID namespace of its own, `unshare -p`, can log the same pid, so give each a log
of its own there), and read the real state back. A refusal raises `TypeError`, which the code under test may catch
(`except Exception`) and then take another branch, so name a file in `BT_PRCTL_LOG` and read it after the run. A
`refused` line means the run did not model the policy, whatever its outcome, and the `answered` lines count answers in
every process the shim acted in. About that log:

- Name it by an absolute path. A relative one named at import is read as it was where the shim was imported (one named
  only later, or another, is read in the working directory of each line), or, with no working directory then, in the
  first working directory a line finds (a line before any is lost), whether or not that line could be written there.
- However it is named, it stays that path name, not that file: each line opens the name again, so the directory and the
  file must keep their identity for the run. One renamed or replaced sends later lines to whatever has the name then,
  with nothing lost or said, an absolute name too.
- A line the shim cannot write is counted in `shim.LOG_LOST` and said on standard error where it can be, and the answer
  or refusal is given all the same. Read `LOG_LOST` too: a log with lines missing reads as fewer refusals.
- `LOG_LOST` counts what this process lost, a forked child starting from its parent's count. A child that cannot write
  the log (another uid: make the file writable by it) says so only on its own standard error.
- A new program started in another working directory (`subprocess` with `cwd=`) imports the shim itself, so it reads a
  relative name there and writes a whole log of its own, with nothing lost or said. A forked child does not: it keeps
  the name its parent resolved.
- A child started without `BT_PRCTL_LOG` (`env={}`, `env -i`) is answered and not logged at all, so count the answers the
  run must have made.

The neutral control is the same shim with `MATCH = None`, under
which every call is made and the state changes:

```sh
cd "${S:?}" && : > prctl.log && BT_PRCTL_LOG="$S/prctl.log" python3 -I -c '
import ctypes, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as shim
shim.MATCH = None if sys.argv[2] == "None" else int(sys.argv[2])
libc = ctypes.CDLL(None, use_errno=True)
print(libc.prctl(4, 0, 0, 0, 0), libc.prctl(ctypes.c_int(4), 0, 0, 0, 0), "answered", shim._Prctl.answered,
      "dumpable", libc.prctl(3, 0, 0, 0, 0), "same object", libc.prctl is libc.prctl)
if shim.MATCH is not None:  # a c_int subclass whose value says another number than ctypes passes: refused
    class Option(ctypes.c_int):
        value = property(lambda self: str(ctypes.c_int.value.__get__(self)))
    try:
        libc.prctl(Option(4), 0, 0, 0, 0)
    except TypeError:
        print("a c_int subclass: TypeError, dumpable", libc.prctl(3, 0, 0, 0, 0))' "$S" 4
rc=$?  # the run's own status, kept past the summary line
echo "log: $(grep -c ' answered' prctl.log) answered, $(grep -c ' refused' prctl.log) refused"
(exit "$rc")
```

It prints `0 0 answered 2 dumpable 1 same object True`, `a c_int subclass: TypeError, dumpable 1` and `log: 2 answered,
1 refused`, and exits with the Python's status (a shim it cannot import is 1, not the summary line's 0); with `None` for the last `4`, `0 0 answered 0 dumpable 0 same object True` and `log: 0 answered, 0 refused`.
While it is active, a call through a typed prctl (`argtypes`, `errcheck` or a `restype` of its own: a `c_ubyte` would
turn 260 into 4) raises `TypeError`, as do a call whose option is passed in another form (`2**32 + 4`, which the native
call would receive as 4, or a `c_int` subclass whose `value` says another number than ctypes passes) and a matched call
that is not five C ints (`1 << 100`, a string, two arguments, 1025 of them, a keyword argument); every other call,
keywords included, goes to the real function unchanged; the state is then left as it was.

This models the answer, not the mechanism. Where the mechanism matters, install a real filter. A filter binds the
thread that installs it and every thread and process that thread starts afterwards, not threads already running. So
install it in the thread that makes the call, before the call: a worker that was running already makes its calls
unanswered (`SECCOMP_FILTER_FLAG_TSYNC` binds the process's running threads too; `errno0` does not use it, so call
`errno0` in the worker, or in the thread that starts it, before it does). To keep the filter from threads and processes
the probe does not mean, match it on the call's arguments, or start them before it is installed. Here `getdents64`
answers 0 (an empty listing, no error) on descriptors from a minimum up only (a 64-bit x86_64 interpreter, read from
its own executable, since `uname`'s machine follows the personality, `i686` under `setarch i686`: elsewhere, i386 and
x32 included, errno0 refuses, with `errno0.nnp` already read, and a 32-bit or x32 program the process starts is not
matched; 6 in the check below, where 3 to 5 are free). A descriptor is a C `int`: the filter reads the argument's low
32 bits, lets a negative one through, and compares the rest unsigned. Every listing it matches answers empty, not only
the one the probe means: CPython's `os.listdir(fd)` lists a duplicate of the descriptor, which takes the lowest free
number, higher or lower than the one given: occupy every descriptor below the minimum (as the check below does), or
confirm which descriptor the call received. The interpreter's own module search lists directories too. So import every
module the run needs before installing it, and show that the answer reached the call meant. With `CAP_SYS_ADMIN` (root,
unless its capabilities were dropped, as in many containers) it is installed alone; without it the kernel requires
`NO_NEW_PRIVS` as well, which every descendant inherits. `errno0.nnp` says whether it is in effect, set here or
inherited from the parent, and `errno0.nnp_set` whether the helper set it; the report says both:

Script: `scripts/errno0.py`

```sh
cd "${S:?}" && python3 -I -c '
import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); from errno0 import errno0
held = [os.open("/", os.O_RDONLY) for _ in range(3)]  # the three lowest free (a parent, or ctypes, can hold some)
low, minimum = held[0], held[-1] + 1                  # every descriptor below MINIMUM is now taken
if os.path.lexists(f"/proc/self/fd/{minimum}"):       # the first listing below must get MINIMUM itself
    sys.exit(f"NOT PROBED: descriptor {minimum}, the next after {held}, was open already")
errno0(217, minimum)                                  # getdents64 on MINIMUM and up answers 0
hidden = len(os.listdir("/proc"))
print(f"listing on fd {minimum}:", hidden, "entries, no error")
os.close(low)                                         # the next listing gets LOW, below MINIMUM
shown = len(os.listdir("/proc")) > 0
print(f"listing on fd {low}:", shown)
libc, buf = ctypes.CDLL(None, use_errno=True), ctypes.create_string_buffer(4096)
refused = (libc.syscall(217, -1, buf, 4096), ctypes.get_errno())
print("fd -1:", refused[0], "errno", refused[1], "| no_new_privs:", errno0.nnp, "set here:", errno0.nnp_set)
if (hidden, shown, refused) != (0, True, (-1, 9)): sys.exit("the filter did not answer as it should")' "$S"
```

It prints `listing on fd 6: 0 entries, no error`, then `listing on fd 3: True`, then `fd -1: -1 errno 9 | no_new_privs:
False set here: False` with `CAP_SYS_ADMIN` (`True set here: True` without it, as an ordinary user or a root without it)
(6 and 3 where descriptors 3 to 5 were free; the numbers are the descriptor after the three it takes, and the first of
them, so 7 and 4 on a Python whose `import ctypes` keeps a descriptor open, as uv's builds of 3.14.6 and 3.15.0b4 do): a
negative descriptor is let through; under `setpriv --no-new-privs` the last line ends `no_new_privs: True set here:
False`. Started with the descriptor after those three already open (a parent can leave one so), it stops with `NOT
PROBED: descriptor N, the next after [...], was open already`, exit 1, before the filter. Each such answer is worth a
hypothesis wherever code observes its own state through a call: a readback, its own pid, a directory listing, its uid (`errno0` cannot be relied on for those that take no argument, a pid or a uid:
it looks at the first argument, and answers by what is left in it).
Look for an observation the kernel makes without an answer the policy picks, such as a path through `/proc/self`, or an
entry the code knows must be listed.

**An unprivileged run inside a disposable namespace.** Many claims hold only for an ordinary user: what a child of the
same uid may trace, signal or read. Run as root in a PID and mount namespace of the run's own, bind the scratch
directory to `/mnt` (another uid may not be able to reach `$S`), and drop to the uid for the command alone. Keep a
command after it, so the shell, not the code under test, is the namespace's first process. `SNAP`, when set, is a tar
of the code under test, from the hand-off's copy, which leaves no file out (`git --git-dir="$S/review.git" archive --format=tar
-o "$S/snap.tar" "$HEAD_SHA"`). `export S SNAP="$S/snap.tar"; sh "$S/ns_run.sh" -m pytest TEST_FILE` runs that test so, with the
`python3` that PATH finds; without arguments it only prints who it is:

Script: `scripts/ns_run.sh`

It prints `uid 47113 pid 28 cwd '/mnt/tree'` (the first free uid from 47113, and a pid that varies with the number of
mounts) and `rc=0`, and `unshare` exits with the command's status. The working directory is the physical one, by its
`repr`: where `/mnt` is a link, the directory it leads to, `'/var/mnt/tree'` for ostree's, and a newline in it as `\n`.

The interpreter is passed by its absolute path, read from `sys.executable` before `cd /mnt/tree`: a relative one, from a
`.` in PATH, would name another file there; a version manager's shim, pyenv's or mise's, would choose another
interpreter under `env -i`; and `env -i`'s PATH would choose `/usr/bin`'s, which need not be the one under test.

These are NOT PROBED, never a pass:

- exit 4: an interpreter under `/mnt`, or under where `/mnt` leads when it is a link, by its path or by where its links
  lead, since the run mounts over it; as are an empty path and a setup that failed (the directory not made, or not given
  to that uid, or `SNAP` not unpacked), no free uid, or a mount that
  can still be written;
- rc 126, `Permission denied`: an interpreter that uid cannot reach, as one in a clone's own environment under `$S` is;
- `No module named ...`: that interpreter does not have what the test needs;
- `Operation not permitted`: the run was started by an ordinary user. It needs root where it starts (creating the PID,
  IPC and mount namespaces, and the bind mount, take `CAP_SYS_ADMIN`). `unshare` says so, or `chown` before it.

A PID and mount namespace is not a sandbox: on its own it leaves the whole filesystem in reach. So the run has a uid
with no account, not 1000, which on many machines is the user's own and could write their checkout, read their keys and
reach their session's sockets (files of a removed account or of a container can still have its number, and be read);
and every mount but `/mnt`, `/proc` and a new `/dev/shm` is read-only in it. A read-only mount stops neither a
descriptor already open for writing nor root, so the code inherits none (its output goes to a file in the scratch
directory, printed when it ends), has no terminal, and runs under `NO_NEW_PRIVS`: a setuid program such as `sudo` runs
without its privileges. A probe about a setuid program needs `--no-new-privs` taken out, and then a disposable machine
or container with nothing of the user's in it. The code can still read what every user may read, use the network and
talk to services open to every user, so this is for the project's own code, not for hostile code. Before any of that,
root runs two things: the `python3` that PATH finds, to pick the uid and to name the interpreter, and that interpreter,
to check the mounts, both with no startup code (`-I -S`). So start the recipe with a PATH whose `python3` you would run
as root: not a wrapper from the project under test. A test that writes to `/tmp` by name gets `Read-only file system`
(`TMPDIR` names a directory it can write), and one that looks its own user up finds none (`whoami`, Python's
`getpass.getuser()` and `pwd.getpwuid()`): that is the run's doing, not the project's. The run has an IPC namespace of
its own (`-i`), so shared memory it leaves behind ends with it.

The directory is new on each run, and only it and its two subdirectories change owner. Never hand a tree over with
`chown -R`: it crosses a mount an earlier probe left inside, and a local `git clone` hard-links its object files to the
repository it came from, so the owner of the user's own files changes with the clone's.

Against the host's `/proc`, as an ordinary user and as CI runs one, use a mount namespace alone (`unshare -m`, which
needs root as well). In a user namespace that maps only that uid (`unshare --user --map-current-user`, where `unshare
--help` lists it), a check that reads ownership can refuse where it should pass. Files the uid writes to must be its
own: an events file created by root cannot be appended to by another uid. There too, use a uid with no account and make the
other mounts read-only, as above.

**Kept counterexamples, rerun on every head (step 5).** Record each run as one tab-separated line: its name, its outcome
(passed, skipped, failed), the reason's whole text, and what it left running, each field with a backslash, a tab, a
newline and a carriage return written as `\\`, `\t`, `\n` and `\r` (a skip's reason is the message the runner printed
for it, not its first words: `required command unavailable: git` and `... unshare` are two reasons). Compare the last
run's lines with this run's:

Script: `scripts/compare_runs.py`

A changed line is not a failure by itself: a fix can change a reason's text. Each one is read and explained in the
report. Nor is exit 0 a pass: it says that no line changed, and a counterexample that still fails has not changed.
Compare each outcome with the one the inventory expects on a fixed head. A usage error, a report that cannot be written,
a file that cannot be read, one with no record or a byte order mark, or a damaged file (a line of another shape, one of
only spaces or tabs among them, a raw carriage return, a backslash that is not one of the four escapes, a lone one at a
field's end included, a skipped run whose reason is empty or only blanks, or a name recorded twice) is refused with exit
2, so it cannot read as unchanged; a passed or failed run may have an empty reason. Bytes that are not UTF-8 are kept
and compared as they are. A file cut short inside its last line (no newline at its end) is refused, as is a byte order
mark on any line. A file cut short at a line's end cannot be told from one with fewer runs: its lost runs read as new
(exit 0) or not rerun, so give COUNT, the number of runs OLD should hold (recorded when it was made, or the inventory's
then): another number is exit 2. On a nonblocking standard output, a write that would block is exit 2, not waited for,
so a report larger than the pipe is exit 2 unless its reader keeps up, which can let it through: give it a blocking
output, or a file. Exit 2 is the script's: where Python cannot start at all (an unknown `PYTHONIOENCODING`, say), it
exits 1 before the script runs, so run it with `python3 -I`, which ignores such variables.

**A stand-in probed where the real case is unavailable (step 2).** Where the test's case for the real condition needs
a tool (`unshare` for a namespace, say), make that tool absent and run the regression against the stand-in. Links to
the other commands in a new PATH directory are not enough: a command reached through a link starts from the link's
directory, so one that finds its own files beside itself (a virtual environment's `python` its `pyvenv.cfg`, a
launcher its configuration) behaves differently. Overlay the directories that hold the tool instead, each with itself
plus a whiteout for the tool, in a mount namespace of the run's own:

Script: `scripts/hide.sh`

Start it with `sh`, not `bash`: bash under its own name first runs the file `BASH_ENV` names, before the script can do
anything about it. `export S; sh "$S/hide.sh" unshare python3 tools/test_x.py -v Case.test` then runs with no `unshare`
anywhere on PATH: a lookup finds nothing (`command -v` in bash and in dash, `shutil.which`), and a run by name, by its
path in an overlaid directory (`/usr/bin/unshare` when `/usr/bin` holds it and is on PATH), or as `./unshare` from an
overlaid working directory answers ENOENT, as for a missing command. An entry of the tool's name that is a link is
hidden as well, a dangling one or a loop (which would answer ELOOP, not ENOENT), and a PATH entry where the tool is
absent for another reason than ENOENT is NOT PROBED: a loop in the directory's own path (ELOOP stops a run by name
there), or a file used as a directory (ENOTDIR, which a run by name answers when that entry comes last). Only the PATH
directories hide.sh is given that hold the tool are overlaid, so a lookup by name through another PATH (one the command
sets, `env -i`, sudo's `secure_path`) finds a copy in any other directory, and a relative entry (`bin`, `.`, an empty
one) is overlaid as it resolves where hide.sh starts, so a command that changes directory looks it up somewhere not
overlaid: a copy elsewhere, or the target of a link to it in one of them, still runs by its own path, and so does the
tool itself through a descriptor of its directory opened before hide.sh started (`/proc/self/fd/N/TOOL`). Check that
the code under test reaches the tool by name or through a path in an overlaid directory, and that the neutral control's
run found it. The working directory is taken again by its path once the overlays are in place, since a process's
working directory is the directory beneath an overlay mounted on it. Each PATH entry is taken as the kernel resolves
it, the test for the tool included (`cd -P`, with CDPATH ignored: `link/..` is the directory above the link's target),
and each name whole, a trailing newline included. Every other command runs from its own path, beside its own files,
with PATH as it was: with PATH unset, the entries are those of the default the shell gives itself, which it does not
export, so the command still gets no PATH (`env -u PATH sh "$S/hide.sh" -n unshare /usr/bin/env` prints none). The
script refuses to hide `mount`, `mknod`, `mkdir`, `chown` or `chmod`, which it still runs once an overlay is in place,
and is NOT PROBED without a command to run. A command whose name starts with `-` is NOT PROBED (bash's `exec`, where
`/bin/sh` is bash, reads it as its own option: `exec --` runs nothing and returns 0): give it by its path, `./--`. A
tool named `-n`, or `--`, goes after `--`: `sh "$S/hide.sh" -- -n CMD`, and in the control `sh "$S/hide.sh" -n -- -n
CMD`. A tool that is also a shell builtin (`kill`, `printf`) is hidden as a file: a lookup that reports the builtin is
not counted as still found, and the command's shell still runs the builtin. Each run leaves an empty directory under
`$S` (its mount point, inside the namespace only). Read the skip's reason before the result: the real case must skip
for the missing tool, and the stand-in's row must have run. The neutral control is `sh "$S/hide.sh" -n unshare ...`:
the same namespace and the same overlays, with no whiteout, so the real case runs and catches the regression, and what
the overlays alone change (a directory's device number, a rename across directories answering EXDEV) shows in both
runs. Each overlay keeps the `ro`, `nosuid`, `nodev`, `noexec` and `nosymfollow` of the mount the kernel resolves its
directory to (found by the mount id of the directory, opened: the one on top where mounts are stacked, or the one
covering an older mount below it), and `ro` too where the filesystem itself is read-only under a `rw` mount, so a
read-only or noexec directory stays so. It keeps the directory's owner and mode (setgid included), copied with GNU
`chown` and `chmod --reference`; its ACLs, extended attributes and times, and the mount's other attributes (`noatime`,
an idmapping), are the overlay's own, in both runs. The directories are listed before any is overlaid, so a whiteout
cannot change which entries qualify (a link, later on PATH, to the tool it hides), and the control overlays the same
ones. A write into an overlaid directory goes to the namespace's tmpfs and is gone when the run ends. The command gets
the environment it was given, in both runs, apart from what a shell changes on the way, as for any command a shell
starts: `IFS` reset to its default, `SHLVL`, `_`, `PWD` set to the working directory when it was unset or named
another, and, where `/bin/sh` is dash, entries whose names are not shell names dropped (exported bash functions,
`BASH_FUNC_f%%`, among them). Run by bash, it first drops every exported function named like a command it runs, or like
a special builtin (it sets `POSIXLY_CORRECT` for that step, an assignment no function can intercept, so that `unset`
comes before any function, then puts it back as it was): neither the script nor the command runs one, and its last
lookup, by bash, reads no `BASH_ENV` and no bashrc (`--norc`: bash reads one under ssh, with SHLVL unset). A run that
ends with no `hide:` line never reached the script: bash refused its environment first (it does, exit 2, for an
exported function named like a special builtin, `exec`, when POSIXLY_CORRECT is set in it): read it as NOT PROBED,
never as the command's status. Its messages print their text with `printf`, so a backslash in a name is shown as it is.
Its own inner shell is `/bin/sh`, so running hide.sh from bash does not keep them: where the command needs one, pass it
another way (a file the command reads, or a wrapper that defines it); the script's own names all start `_hide_`, and it
puts PATH, PWD and OLDPWD back. A PATH entry with a leading `~` is read both ways: as bash reads it, as HOME, and as
other programs (`execvp`, Python's `subprocess`) do, as a directory named `~`.

The script's verdict is a line on standard error that starts `hide:`.

- `NOT PROBED`, exit 4: the command did not run, because of one of these:
  - not root, no namespace or overlayfs, or S not exported or not an absolute path;
  - a mount inside a directory it would overlay, or `/` as a directory to overlay;
  - a name starting `_hide_` in the environment, or a command whose name starts with `-`;
  - in PATH, a `~user` entry, a `~` entry with HOME unset or empty, or an entry that cannot be searched;
  - PATH unset in a shell that has no default for it, or no PATH directory holding the tool;
  - an entry of the tool's name that is a directory;
  - a directory to overlay, or an S, whose name has a space, tab, newline, backslash, comma, colon or double quote:
    `/proc/self/mountinfo` writes some of these escaped, the overlay's options cannot carry others (a double quote is
    read as quoting them), and `lowerdir` reads a colon as a separator.
- `could not`, exit 3: a setup step failed, and the command did not run. In a chroot whose root is a plain directory, not
  a mount, that is every run: its mounts cannot be made private.
- `hide: ... running CMD`: printed just before the shell execs the command, so it says the command was tried, not that
  it started. One that cannot start exits from that shell (not found: 127, not executable: 126), with the shell's
  message after the line, so show that the test itself ran (its own output) before reading its result. Otherwise the
  exit status is the command's own (pytest's 4 for a usage error stays pytest's).

**Probe defects to avoid.** Each of these made a probe report something its condition did not cause:
- a helper ended before it was in place (a group kill reached it before its interpreter started): wait on a file it
  writes once it is ready, never on a fixed delay;
- a target found by its command line before it became the target: a launcher (`setpriv`, `env`) carries the command
  line of the program it will exec, and still runs as root. Match on the process's own state (its uid, its
  executable);
- a register compared at its full width: a 32-bit argument (a C `int` or `pid_t`) sits in a 64-bit register whose upper
  half is not defined. Mask it to the argument's type;
- a marker matched in the wrong data: a tracer looking for a result line in what its target reads also saw the
  target's own source, which holds the same key;
- a filter, a signal disposition or a limit set in one process and inherited by children the probe did not mean to
  reach (see the filter above);
- a check after the run that met the very race the probe exercised, and read a live process as dead;
- a random-order harness that loaded the test module under a name of its own: the tests that patch the module through
  `sys.modules` failed. Register it under the name the tests import;
- commands nested in quotes inside a queued chain, which broke twice: put each probe's commands in a script file and
  queue the files;
- a filter's answer reaching the interpreter itself: after `errno0` on descriptors 6 and up, an import that had to list
  a package's directory found nothing (`ModuleNotFoundError`). Import first.
