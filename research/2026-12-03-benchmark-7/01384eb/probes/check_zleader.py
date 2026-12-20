import os, subprocess, sys, time
d = os.environ["TMPDIR"]
hb, pf = os.path.join(d, "hb0"), os.path.join(d, "pid0")
for p in (hb, pf):
    if os.path.exists(p): os.unlink(p)
p = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "zleader.py"), hb, pf, "exit"])
while not os.path.exists(pf): time.sleep(0.02)
time.sleep(0.5)
st = open(f"/proc/{p.pid}/stat").read(); state = st[st.rindex(")")+2]
tasks = os.listdir(f"/proc/{p.pid}/task")
tstates = {t: open(f"/proc/{p.pid}/task/{t}/stat").read().rsplit(")",1)[1].split()[0] for t in tasks}
n1 = os.path.getsize(hb); time.sleep(0.5); n2 = os.path.getsize(hb)
w = os.waitid(os.P_PID, p.pid, os.WEXITED|os.WNOHANG|os.WNOWAIT)
print("stat state:", state, "| tasks:", tstates, "| heartbeat grew:", n1, "->", n2, "| waitid WNOWAIT:", w)
p.kill(); p.wait(); print("killed via kill(pid), rc", p.returncode)
