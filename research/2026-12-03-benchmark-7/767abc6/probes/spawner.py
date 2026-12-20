"""H1 variants C and D: the command starts zleader.py as a background child (DEVNULL streams, same process group),
waits until that child is in the state the case needs, and exits 0 without waiting for it.

usage: spawner.py DIR MODE ZLEADER
"""
import os
import subprocess
import sys
import time

d, mode, zleader = sys.argv[1], sys.argv[2], sys.argv[3]
p = subprocess.Popen([sys.executable, zleader, d, mode], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def state(pid):
    try:
        st = open(f"/proc/{pid}/stat").read()
        return st[st.rindex(")") + 2]
    except OSError:
        return None


deadline = time.monotonic() + 10
ok = False
while time.monotonic() < deadline:
    if os.path.exists(os.path.join(d, "z.pid")) and os.path.exists(os.path.join(d, "heartbeat")):
        if mode != "exit-main" or state(p.pid) == "Z":
            ok = True
            break
    time.sleep(0.02)
with open(os.path.join(d, "spawner.result"), "w") as f:
    f.write(f"{'ready' if ok else 'NOT READY'} child={p.pid} state={state(p.pid)}")
sys.exit(0)
