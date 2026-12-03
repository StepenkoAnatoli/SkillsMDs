"""H2: without a subreaper (forced), /proc ours: a group member whose leader thread has exited counts as no member.
usage (as pid 1 of a disposable PID namespace with its own /proc): h2_probe.py VARIANT MODE
  VARIANT: timeout (he._terminate_posix on the command itself) | exit (he._cleanup_after_exit, the member left by a
           command that exited, the exit learned through he._ExitWatch without a reap)
  MODE: exit (hypothesis: the member's leader thread pthread_exits) | sleep (control)
os.killpg is recorded and still sent (inside the namespace only)."""
import json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

variant, mode = sys.argv[1:3]
assert os.getpid() == 1
d = fresh(f"h2-{variant}-{mode}")
hb, pf = os.path.join(d, "hb"), os.path.join(d, "pid")
out = {"variant": variant, "mode": mode, "proc_is_ours": he._proc_is_ours()}
he._subreaper = False                              # the seam: the keeper could not become a subreaper
calls = []
real_killpg = he.os.killpg
def killpg(pgid, sig):
    calls.append([pgid, int(sig)])
    return real_killpg(pgid, sig)
he.os.killpg = killpg

def wait_state(z):
    end = time.monotonic() + 10
    while mode == "exit" and stat_state(z) != "Z" and time.monotonic() < end:
        time.sleep(0.02)
    time.sleep(0.3)

if variant == "timeout":
    proc = subprocess.Popen([sys.executable, ZLEADER, hb, pf, mode], start_new_session=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    z = wait_file(pf); wait_state(z)
    out["before"] = {"zpid": z, "is_command": z == proc.pid, "stat": stat_state(z), "tasks": task_states(z)}
    out["owns_unreaped"] = he._owns_unreaped(proc)
    out["group_has_members"] = he._group_has_members(proc.pid)
    out["result"] = he._terminate_posix(proc, 1.0)
else:
    code = ("import os, subprocess, sys, time\n"
            "z, hb, pf, mode = sys.argv[1:5]\n"
            "subprocess.Popen([sys.executable, z, hb, pf, mode], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,\n"
            "                 stderr=subprocess.DEVNULL)\n"
            "end = time.monotonic() + 10\n"
            "while not os.path.exists(pf) and time.monotonic() < end: time.sleep(0.02)\n"
            "p = int(open(pf).read())\n"
            "while mode == 'exit' and time.monotonic() < end:\n"
            "    st = open(f'/proc/{p}/stat').read()\n"
            "    if st[st.rindex(')') + 2] == 'Z': break\n"
            "    time.sleep(0.02)\n"
            "time.sleep(0.3)\n")
    proc = subprocess.Popen([sys.executable, "-c", code, ZLEADER, hb, pf, mode], start_new_session=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    watch = he._ExitWatch(proc)
    end = time.monotonic() + 20
    while not watch.poll() and time.monotonic() < end:
        time.sleep(0.02)
    z = int(open(pf).read())
    pgrp = int(open(f"/proc/{z}/stat").read().rsplit(")", 1)[1].split()[2])
    out["command_exited_unreaped"] = watch.exited and proc.returncode is None and stat_state(proc.pid) == "Z"
    out["before"] = {"zpid": z, "zpgrp_is_command_group": pgrp == proc.pid, "stat": stat_state(z), "tasks": task_states(z)}
    out["owns_unreaped"] = he._owns_unreaped(proc, watch)
    out["group_has_members"] = he._group_has_members(proc.pid)
    out["result"] = he._cleanup_after_exit(proc, 1.0)
out["killpg_calls"] = calls
out["after"] = {"stat": stat_state(z), "tasks": task_states(z), "heartbeat": beat_growing(hb)}
print(json.dumps(out))
