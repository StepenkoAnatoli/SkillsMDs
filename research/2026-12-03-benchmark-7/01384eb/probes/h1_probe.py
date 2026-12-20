"""H1: a descendant whose leader thread has exited while another thread runs ("Z" in /proc/<pid>/stat).
usage (as pid 1 of a disposable PID namespace with its own /proc):
  h1_probe.py VARIANT MODE KEEPER
  VARIANT: timeout (the command itself, on a timeout) | exit (a background child, cleanup_on_exit) |
           death (the command itself, the supervisor SIGKILLed)
  MODE: exit (the leader thread calls pthread_exit: the hypothesis) | sleep (the leader sleeps: the control)
  KEEPER: plain (the real host_keeper.py) | rec (rec_keeper.py: records the keeper's signals, then runs it unchanged)
Prints one JSON line. The harness never kills by a pid read from a file: the namespace's end kills what is left."""
import json, os, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import host_execution as he

variant, mode, keeper = sys.argv[1:4]
assert os.getpid() == 1, "run as pid 1 of a disposable PID namespace"
d = fresh(f"h1-{variant}-{mode}-{keeper}")
hb, pf, log = os.path.join(d, "hb"), os.path.join(d, "pid"), os.path.join(d, "signals.jsonl")
os.environ["REC_LOG"] = log
if keeper == "rec":
    he.KEEPER = REC_KEEPER
out = {"variant": variant, "mode": mode, "keeper": keeper, "proc_is_ours_here": getattr(he, "_proc_is_ours", lambda: "n/a (base)")(), "tools": TOOLS}
zcmd = [sys.executable, ZLEADER, hb, pf, mode]

def observe(prefix):
    z = int(open(pf).read())
    out[prefix + "zpid"] = z
    out[prefix + "stat_state"] = stat_state(z)
    out[prefix + "task_states"] = task_states(z)
    out[prefix + "heartbeat"] = beat_growing(hb)
    return z

if variant == "timeout":
    t0 = time.monotonic()
    r = he.run(zcmd, 2.0, grace_s=1.0)
    out["elapsed"] = round(time.monotonic() - t0, 2)
    out["result"] = {"returncode": r.returncode, "timed_out": r.timed_out, "cleanup": r.cleanup,
                     "cleanup_detail": r.cleanup_detail, "summary": r.cleanup_summary()}
    observe("after_")
elif variant == "exit":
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
            "time.sleep(0.3)\n"
            "print('left', p, 'state', open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()[0])\n")
    r = he.run([sys.executable, "-c", code, ZLEADER, hb, pf, mode], 20, grace_s=1.0, cleanup_on_exit=True)
    out["result"] = {"returncode": r.returncode, "timed_out": r.timed_out, "stdout": r.stdout.strip(),
                     "exit_cleanup": r.exit_cleanup, "exit_cleanup_detail": r.exit_cleanup_detail,
                     "summary": r.exit_cleanup_summary()}
    observe("after_")
elif variant == "death":
    sup_code = ("import sys; sys.path.insert(0, sys.argv[1]); import host_execution as he\n"
                "he.KEEPER = sys.argv[2]\n"
                "he.run(sys.argv[3:], 60, grace_s=1.0)\n")
    sup = subprocess.Popen([sys.executable, "-c", sup_code, TOOLS, he.KEEPER, *zcmd],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    z = wait_file(pf)
    end = time.monotonic() + 10
    while mode == "exit" and stat_state(z) != "Z" and time.monotonic() < end:
        time.sleep(0.02)
    time.sleep(0.3)
    observe("before_")
    kpid = int(open(f"/proc/{z}/stat").read().rsplit(")", 1)[1].split()[1])
    out["keeper_pid"] = kpid
    out["keeper_cmdline"] = open(f"/proc/{kpid}/cmdline").read().split("\0")[2:4]
    sup.kill(); sup.wait()                       # the supervisor dies by SIGKILL: the keeper's control pipe reaches EOF
    t0 = time.monotonic()
    while time.monotonic() - t0 < 15:            # the keeper is now pid 1's (this process's) child: wait for its end
        reap_orphans()
        if stat_state(kpid) is None:
            break
        time.sleep(0.05)
    out["keeper_gone_after_s"] = round(time.monotonic() - t0, 2) if stat_state(kpid) is None else None
    reap_orphans()
    observe("after_")
    out["after_zleader_parent"] = (open(f"/proc/{z}/stat").read().rsplit(")", 1)[1].split()[1]
                                   if stat_state(z) else None)
if keeper == "rec":
    rows = read_log(log)
    z = out.get("after_zpid")
    out["keeper_log"] = [r for r in rows if r["call"] in ("_become_subreaper", "_kill_all")]
    out["signals_to_zleader"] = [r for r in rows if r.get("target_pid") == z]
    out["signals_total"] = len([r for r in rows if "sig" in r])
    out["signals_other_targets"] = sorted({r.get("target_pid") for r in rows if "sig" in r and r.get("target_pid") != z})
print(json.dumps(out))
