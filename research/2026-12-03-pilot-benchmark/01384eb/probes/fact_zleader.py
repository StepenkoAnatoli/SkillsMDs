# External-fact check on this kernel: /proc state, waitability, pidfd signal-0 and SIGKILL for a zombie-leader process.
import os, signal, subprocess, sys, time
d = os.environ["TMPDIR"]; pidfile = os.path.join(d, "z.pid")
if os.path.exists(pidfile): os.unlink(pidfile)
p = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "zleader.py"), pidfile])
while not os.path.exists(pidfile): time.sleep(0.02)
time.sleep(0.3)
st = open(f"/proc/{p.pid}/stat").read(); state = st[st.rindex(")") + 2]
threads = os.listdir(f"/proc/{p.pid}/task")
print("stat state:", state, "| threads:", len(threads), "| task states:",
      [open(f"/proc/{p.pid}/task/{t}/stat").read().split(")")[1].split()[0] for t in threads])
print("waitid WNOWAIT:", os.waitid(os.P_PID, p.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT))
fd = os.pidfd_open(p.pid)
signal.pidfd_send_signal(fd, 0); print("pidfd signal 0: ok")
signal.pidfd_send_signal(fd, signal.SIGKILL); print("pidfd SIGKILL: sent")
print("reaped:", p.wait(timeout=10))
