"""H1 precondition check: a thread-group leader that exited by SYS_exit while another thread runs.
Runs as PID 1 of a disposable pid namespace; everything it starts ends with it."""
import os, signal, subprocess, sys, time
CODE = ("import threading,time,ctypes,os,sys; open(sys.argv[1],'w').write(str(os.getpid())); "
        "threading.Thread(target=time.sleep,args=(300,)).start(); ctypes.CDLL(None).syscall(60,0)")
p = subprocess.Popen([sys.executable, "-c", CODE, os.environ["TMPDIR"] + "/h1pid"])
time.sleep(1.0)
stat = open(f"/proc/{p.pid}/stat").read()
state = stat[stat.rindex(")") + 2]
threads = [l for l in open(f"/proc/{p.pid}/status") if l.startswith("Threads:")]
print("pid", p.pid, "stat state", state, threads, "task", os.listdir(f"/proc/{p.pid}/task"))
print("waitpid WNOHANG:", os.waitpid(p.pid, os.WNOHANG))
try:
    print("waitid P_ALL WNOWAIT:", os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT))
except ChildProcessError as e:
    print("waitid ECHILD", e)
fd = os.pidfd_open(p.pid)
signal.pidfd_send_signal(fd, 0)
print("pidfd_open and signal 0 OK")
signal.pidfd_send_signal(fd, signal.SIGKILL)
print("after pidfd SIGKILL: waitpid", os.waitpid(p.pid, 0))
