# $S/reuse.py MODE: run as pid 1 of a fresh PID namespace (below). MODE "reuse" hands a reaped group's id to a
# harmless replacement; "control" gives the replacement another id. The code under test then acts on the old id.
# Exit 0: nothing reached the replacement. 1: something did. 3: the case was not set up. 4: the probe failed.
# 5: nothing did, but the code raised what no system call does: its own refusal, or a slip in how it was called. Read which.
import os, select, signal, sys, time
sys.excepthook = lambda *e: (sys.__excepthook__(*e), sys.stdout.flush(), os._exit(4))  # Python's own 1 is a result here

def act_on_stale_id(old_id, handle):
    """Replace with the call into the code under test, made the way the code really makes it. `old_id` is the id as
    the code holds it after the reap; `handle` is a pidfd taken before the reap. Give the code `handle` only where the
    code itself took its handle before the reap, at that point in its own sequence; never let the harness open a
    handle by `old_id` on the code's behalf. Return only once the code has finished sending."""
    os.killpg(old_id, signal.SIGTERM)                  # this stand-in has the defect's shape: a reaped group's id

CATCHABLE = set(signal.valid_signals()) - {signal.SIGKILL, signal.SIGSTOP}
MARKER = signal.SIGWINCH

def leader(observe):
    """A group leader. With observe, it blocks every catchable signal before it is ready. On "C" it takes the marker
    off its pending set (sigwait) and writes what is still pending; on "G" it writes its pending set."""
    ready_r, ready_w = os.pipe()
    go_r, go_w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(ready_r); os.close(go_w); os.setpgid(0, 0)
        if observe:
            signal.pthread_sigmask(signal.SIG_BLOCK, CATCHABLE)
        os.write(ready_w, b"R")
        while observe:
            word = os.read(go_r, 1)
            if word == b"C":
                signal.sigwait({MARKER})               # the marker, taken off: it reached a blocked observer
            elif word != b"G":
                break
            pending = ",".join(str(int(n)) for n in sorted(signal.sigpending()))
            os.write(ready_w, (pending + "\n").encode())
        while True:
            time.sleep(60)
    os.close(ready_w); os.close(go_r)
    try:
        os.setpgid(pid, pid)                           # set from both sides: no race with the child's own call
    except OSError:
        pass
    if os.read(ready_r, 1) != b"R":
        sys.exit(4)
    return pid, ready_r, go_w

def ask(w, r, word):
    """Sends a word to the observer and returns the pending set it reports, or "killed"."""
    try:
        os.write(w, word)
    except BrokenPipeError:
        return "killed"
    line = b""
    while not line.endswith(b"\n"):
        if not select.select([r], [], [], 5)[0]:
            sys.exit(4)                                # no report in 5 s: the probe failed, not a result
        chunk = os.read(r, 256)
        if not chunk:
            return "killed"
        line += chunk
    return [int(n) for n in line.decode().strip().split(",") if n]

def check_observer(own_pidfd, r, w):
    """Before the code runs: the marker reaches the blocked observer, is taken off, and nothing else is pending."""
    try:
        signal.pidfd_send_signal(own_pidfd, MARKER)
    except ProcessLookupError:
        print("the observer died before the code under test ran")
        sys.exit(4)                                    # a probe failure: nothing has been tested
    found = ask(w, r, b"C")
    if found == "killed":
        print("the observer died before the code under test ran")
        sys.exit(4)
    if found != []:
        print("the observer had signals pending before the code under test ran:", found)
        sys.exit(4)                                    # the observation does not work as described: the probe failed

def bound_to(pidfd):
    try:
        signal.pidfd_send_signal(pidfd, 0)
        return "a live process"
    except ProcessLookupError:
        return "a process that is gone"

mode = sys.argv[1]
old, _, _ = leader(observe=False)
before = os.pidfd_open(old)                            # a stable handle taken while `old` is still ours
os.kill(old, signal.SIGKILL); os.waitpid(old, 0)       # the original group: gone, reaped
if mode == "reuse":
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(old - 1))                          # the next fork takes `old`
new, r, w = leader(observe=True)
try:
    own = os.pidfd_open(new)
    print("original", old, "replacement", new, "reused:", new == old)
    if (new == old) != (mode == "reuse"):
        sys.exit(3)
    late = bound_to(os.pidfd_open(old)) if mode == "reuse" else "not opened"   # by the old pid, after the reuse
    print("pidfd opened before the reap is bound to:", bound_to(before),
          "| pidfd opened by the old pid after the reuse is bound to:", late)
    check_observer(own, r, w)
    clean = True
    try:
        act_on_stale_id(old, before)
        acted = "returned"
    except BaseException as e:                         # SystemExit too: what counts first is what it sent
        acted, clean = f"{type(e).__name__}: {e}", isinstance(e, OSError)
    got = ask(w, r, b"G")                              # everything the code sent is pending now
    print("the code under test:", acted, "| reached the replacement:", got)
    sys.exit(1 if got != [] else 0 if clean else 5)
finally:
    try:
        os.kill(new, signal.SIGKILL); os.waitpid(new, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
