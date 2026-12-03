# the recipe's reuse.py, as a smoke test that ns_last_pid works in this container
import os, signal, sys, time
def group_leader():
    pid = os.fork()
    if pid == 0:
        os.setpgid(0, 0); time.sleep(30); os._exit(0)
    os.setpgid(pid, pid)
    return pid
old = group_leader(); os.kill(old, signal.SIGKILL); os.waitpid(old, 0)
with open("/proc/sys/kernel/ns_last_pid", "w") as f:
    f.write(str(old - 1))
new = group_leader()
print("pid1:", os.getpid(), "original", old, "replacement", new, "reused:", new == old, "pgid:", os.getpgid(new))
os.kill(new, signal.SIGKILL); os.waitpid(new, 0)
sys.exit(0 if new == old else 3)
