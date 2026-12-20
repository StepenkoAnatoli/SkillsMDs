"""H1's command: a process that keeps running in a non-daemon thread.

usage: zleader.py DIR MODE
MODE "exit-main": the main thread ends itself with the raw exit syscall (only that thread ends), so the process's
/proc/<pid>/stat shows its leader's state while the heartbeat thread keeps running.
MODE "control": the main thread sleeps; nothing else differs.
The heartbeat thread rewrites DIR/heartbeat every 0.1 s with a counter.
"""
import ctypes
import os
import sys
import threading
import time

d, mode = sys.argv[1], sys.argv[2]


def put(name, text):
    tmp = os.path.join(d, name + ".tmp")
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, os.path.join(d, name))


def beat():
    n = 0
    while True:
        n += 1
        put("heartbeat", str(n))
        time.sleep(0.1)


threading.Thread(target=beat, name="heartbeat").start()  # non-daemon
put("z.pid", str(os.getpid()))
if mode == "exit-main":
    SYS_exit = {"x86_64": 60, "aarch64": 93}[os.uname().machine]
    ctypes.CDLL(None).syscall(SYS_exit, 0)  # ends the calling (main) thread only; ctypes released the GIL first
    put("z.unreachable", "the main thread survived SYS_exit")
else:
    while True:
        time.sleep(60)
