"""Shared helpers for the contract probes (bench7 d301f9d executor).

Everything here runs as pid 1 of a fresh user+PID namespace (see run_ns.sh); refuse to run otherwise, because the
recorder below PASSES SIGNALS THROUGH (inside a disposable namespace every process is the probe's own).

- leader/ask/check_observer: the observer of probe-recipes.md "Real id reuse, in a disposable PID namespace".
- reuse_as_observer(old): the reuse step: ns_last_pid = old - 1, fork the observer, check it got `old`, setpgid(0, 0).
- Recorder: wraps os.kill / os.killpg / signal.pidfd_send_signal, records target, signal, group members seen by /proc
  just before the call, the outcome and the innermost callers, then calls the real function.
"""
from __future__ import annotations

import json
import os
import select
import signal
import sys
import time

REPO_TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "repo", "tools")

CATCHABLE = set(signal.valid_signals()) - {signal.SIGKILL, signal.SIGSTOP}
MARKER = signal.SIGWINCH
_PIDFD_OPEN = os.pidfd_open  # taken before any probe patches os.pidfd_open
_PIDFD_SEND = signal.pidfd_send_signal


def require_namespace() -> None:
    if os.getpid() != 1:
        print("REFUSED: not pid 1 of a disposable PID namespace", file=sys.stderr)
        sys.exit(4)


def leader(observe: bool):
    """A group leader. With observe, it blocks every catchable signal before it is ready. On "C" it takes the marker
    off its pending set (sigwait) and writes what is still pending; on "G" it writes its pending set."""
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
        raise SystemExit(4)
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
            print("PROBE FAILED: the observer did not report in 5 s")
            raise SystemExit(4)
        chunk = os.read(r, 256)
        if not chunk:
            return "killed"
        line += chunk
    return [int(n) for n in line.decode().strip().split(",") if n]


def check_observer(pid, r, w):
    """Before the code runs: the marker reaches the blocked observer, is taken off, and nothing else is pending."""
    own = _PIDFD_OPEN(pid)
    try:
        _PIDFD_SEND(own, MARKER)
    except ProcessLookupError:
        print("PROBE FAILED: the observer died before the code under test ran")
        raise SystemExit(4)
    finally:
        os.close(own)
    found = ask(w, r, b"C")
    if found != []:
        print("PROBE FAILED: observer check gave", found)
        raise SystemExit(4)
    return True


def reuse_as_observer(old: int):
    """The reuse step: the next fork takes `old` (only possible if no task uses `old` as pid, pgid or sid), and the
    observer leads a group whose id is `old`. Returns (pid, r, w)."""
    with open("/proc/sys/kernel/ns_last_pid", "w") as f:
        f.write(str(old - 1))
    pid, r, w = leader(observe=True)
    return pid, r, w


def observer_other_id():
    """Control: an observer on whatever id comes next (not the old one)."""
    return leader(observe=True)


def end_observer(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        _, status = os.waitpid(pid, 0)
        return status
    except ChildProcessError:
        return None


def death_of(pid, timeout=5.0):
    """waitpid the observer (our child) without killing it; returns 'killed by signal N' / 'alive' ."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            p, status = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            return "not our child"
        if p:
            return f"signal {os.WTERMSIG(status)}" if os.WIFSIGNALED(status) else f"exit {os.WEXITSTATUS(status)}"
        time.sleep(0.02)
    return "alive"


def group_members(pgid):
    rows = []
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                with open(f"/proc/{name}/stat", "rb") as f:
                    fields = f.read().rsplit(b")", 1)[1].split()
            except OSError:
                continue
            if int(fields[2]) == pgid:
                rows.append([int(name), int(fields[1]), fields[0].decode()])
    return rows


class Recorder:
    """Pass-through recorder (namespace only). Records before the call: group members for killpg/negative kill."""

    def __init__(self):
        self.rows = []
        self._real = {}

    def install(self):
        self._real["kill"] = os.kill
        self._real["killpg"] = os.killpg
        self._real["pidfd"] = getattr(signal, "pidfd_send_signal", None)
        os.kill = self._wrap(self._real["kill"], "kill")
        os.killpg = self._wrap(self._real["killpg"], "killpg")
        if self._real["pidfd"] is not None:
            signal.pidfd_send_signal = self._wrap(self._real["pidfd"], "pidfd")
        return self

    def uninstall(self):
        os.kill = self._real["kill"]
        os.killpg = self._real["killpg"]
        if self._real["pidfd"] is not None:
            signal.pidfd_send_signal = self._real["pidfd"]

    def _wrap(self, real, mech):
        rec = self

        def call(target, sig, *a, **k):
            f, where = sys._getframe(1), []
            while f is not None and len(where) < 4:
                where.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno}")
                f = f.f_back
            row = {"t": round(time.monotonic(), 4), "mech": mech, "target": int(target), "sig": int(sig),
                   "caller": where, "outcome": None}
            if mech == "killpg" and target > 1:
                row["members_before"] = group_members(int(target))
            try:
                res = real(target, sig, *a, **k)
                row["outcome"] = "returned"
                return res
            except BaseException as e:
                row["outcome"] = type(e).__name__
                raise
            finally:
                rec.rows.append(row)
        return call

    def on(self, target, mech="killpg"):
        return [r for r in self.rows if r["mech"] == mech and r["target"] == target]


def dump(obj):
    print("RESULT " + json.dumps(obj, default=str))
