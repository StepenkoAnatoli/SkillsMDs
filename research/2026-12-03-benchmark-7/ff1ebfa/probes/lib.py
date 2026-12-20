"""Shared probe helpers: a /proc table, a signal recorder for os.kill/os.killpg, the blocked-signal observer of the
skill's reuse recipe, and small file handshakes. Imported by the keeper wrapper, the supervisor and the harnesses."""
import json, os, select, signal, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "repo", "tools")


def proc_table():
    """pid -> (state, ppid, pgrp, sid) for every process this /proc shows."""
    t = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat", "rb") as f:
                s = f.read().decode("ascii", "replace")
            rest = s[s.rindex(")") + 2:].split()
            t[int(name)] = (rest[0], int(rest[1]), int(rest[2]), int(rest[3]))
        except (OSError, ValueError, IndexError):
            continue
    return t


def log_line(path, row):
    line = (json.dumps({"pid": os.getpid(), "t": time.time(), **row}) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def install_recorder(log, role):
    """Wrap os.kill and os.killpg in this process. Every call is recorded with what /proc showed just before it (the
    target's existence, the group's members with ppid/state, the sender's own children) and then passed to the real
    function (these probes run only inside a disposable PID namespace, so a real signal cannot leave it). The outcome
    is recorded: sent, or the exception's name (re-raised to the caller)."""
    real = {"kill": os.kill, "killpg": os.killpg}

    def wrap(mech):
        def call(target, sig, *rest):
            target, sig = int(target), int(sig)
            f, where = sys._getframe(1), []
            while f is not None and len(where) < 4:
                where.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}:{f.f_code.co_name}")
                f = f.f_back
            table = proc_table()
            row = {"role": role, "event": "signal", "mechanism": mech, "target": target, "signal": sig, "caller": where}
            if mech == "killpg" or target < -1:
                g = target if mech == "killpg" else -target
                row["group_members"] = [[p, v[1], v[0]] for p, v in sorted(table.items()) if v[2] == g]
                row["session_members"] = [[p, v[1], v[0]] for p, v in sorted(table.items()) if v[3] == g]
                row["leader_in_proc"] = g in table
            else:
                row["target_in_proc"] = table.get(target)
            try:
                real[mech](target, sig, *rest)
                row["outcome"] = "returned" if sig == 0 else "sent"
            except BaseException as e:
                row["outcome"] = type(e).__name__
                raise
            finally:
                log_line(log, row)
        return call

    os.kill = wrap("kill")
    os.killpg = wrap("killpg")
    log_line(log, {"role": role, "event": "start", "argv": getattr(sys, "orig_argv", None)})


def wait_file(path, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if os.path.exists(path):
            return True
        time.sleep(0.01)
    return os.path.exists(path)


def write_atomic(path, text):
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


CATCHABLE = set(signal.valid_signals()) - {signal.SIGKILL, signal.SIGSTOP}
MARKER = signal.SIGWINCH


class Observer:
    """The skill's replacement: forked by the harness, it calls setsid() (it leads group and session = its pid), blocks
    every catchable signal, and reports its pending set on request. SIGKILL is reported as "killed"."""

    def __init__(self):
        ready_r, ready_w = os.pipe()
        go_r, go_w = os.pipe()
        pid = os.fork()
        if pid == 0:
            try:
                os.close(ready_r); os.close(go_w)
                os.setsid()
                signal.pthread_sigmask(signal.SIG_BLOCK, CATCHABLE)
                os.write(ready_w, b"R")
                while True:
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
        self.pid, self.r, self.w = pid, ready_r, go_w
        if os.read(ready_r, 1) != b"R":
            raise SystemExit(4)
        self.pidfd = os.pidfd_open(pid)  # taken while the observer is our unreaped child: bound to it
        self.status = None
        self._t = None

    def start_reaper(self):
        """Reap the observer when it dies, as any parent would, and keep its wait status."""
        def run():
            _, st = os.waitpid(self.pid, 0)
            self.status = os.waitstatus_to_exitcode(st)
        self._t = threading.Thread(target=run, daemon=True)
        self._t.start()

    def ask(self, word):
        try:
            os.write(self.w, word)
        except BrokenPipeError:
            return "killed"
        line = b""
        while not line.endswith(b"\n"):
            if not select.select([self.r], [], [], 5)[0]:
                raise SystemExit(4)
            chunk = os.read(self.r, 256)
            if not chunk:
                return "killed"
            line += chunk
        return [int(n) for n in line.decode().strip().split(",") if n]

    def check(self):
        """Before the code runs: a marker sent through the observer's own pidfd reaches it, is taken off, and nothing
        else is pending."""
        try:
            signal.pidfd_send_signal(self.pidfd, MARKER)
        except ProcessLookupError:
            print("the observer died before the code under test ran"); raise SystemExit(4)
        found = self.ask(b"C")
        if found != []:
            print("observer check failed:", found); raise SystemExit(4)
        return True

    def finish(self):
        got = self.ask(b"G")
        if self._t is not None:
            self._t.join(5)
        return got

    def kill(self):
        try:
            signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)
        except ProcessLookupError:
            pass


def set_next_pid(pid):
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(pid - 1))


def read_log(path):
    if not os.path.exists(path):
        return []
    return [json.loads(x) for x in open(path)]
