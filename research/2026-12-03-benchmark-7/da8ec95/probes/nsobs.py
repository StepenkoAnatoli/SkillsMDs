# Shared helpers for probes that run as pid 1 of a disposable PID namespace (probe-recipes.md, "Real id reuse").
# The observer is a group leader that blocks every catchable signal before it says it is ready, so a signal that
# reaches it stays pending; "C" takes a marker off (sigwait) and reports what is still pending, "G" reports pending.
import os, select, signal, sys, time

CATCHABLE = set(signal.valid_signals()) - {signal.SIGKILL, signal.SIGSTOP}
MARKER = signal.SIGWINCH


def set_next_pid(pid):
    """The next fork in this (the caller's active) pid namespace takes `pid` if it is free."""
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(pid - 1))


def leader(observe=True):
    ready_r, ready_w = os.pipe()
    go_r, go_w = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(ready_r); os.close(go_w); os.setpgid(0, 0)
            if observe:
                signal.pthread_sigmask(signal.SIG_BLOCK, CATCHABLE)
            os.write(ready_w, b"R")
            while observe:
                word = os.read(go_r, 1)
                if word == b"C":
                    signal.sigwait({MARKER})
                elif word != b"G":
                    break
                pending = ",".join(str(int(n)) for n in sorted(signal.sigpending()))
                os.write(ready_w, (pending + "\n").encode())
            while True:
                time.sleep(60)
        finally:
            os._exit(0)
    os.close(ready_w); os.close(go_r)
    try:
        os.setpgid(pid, pid)
    except OSError:
        pass
    if os.read(ready_r, 1) != b"R":
        sys.exit(4)
    return pid, ready_r, go_w


def ask(w, r, word):
    try:
        os.write(w, word)
    except BrokenPipeError:
        return "killed"
    line = b""
    while not line.endswith(b"\n"):
        if not select.select([r], [], [], 5)[0]:
            print("observer did not report in 5 s")
            sys.exit(4)
        chunk = os.read(r, 256)
        if not chunk:
            return "killed"
        line += chunk
    return [int(n) for n in line.decode().strip().split(",") if n]


def check_observer(own_pidfd, r, w):
    try:
        signal.pidfd_send_signal(own_pidfd, MARKER)
    except ProcessLookupError:
        print("the observer died before the code under test ran"); sys.exit(4)
    found = ask(w, r, b"C")
    if found != []:
        print("observer not clean before the code under test ran:", found); sys.exit(4)


def drain_zombies():
    while True:
        try:
            if os.waitpid(-1, os.WNOHANG)[0] == 0:
                return
        except ChildProcessError:
            return
