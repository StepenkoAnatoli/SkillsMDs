# holder.py TARGET OUT: start `sleep 300` as a new group leader with pid TARGET (this pid namespace's ns_last_pid), so
# that it is NOT a child of the probe; write its pid to OUT; stay alive as its parent.
import os, subprocess, sys, time
target, out = int(sys.argv[1]), sys.argv[2]
with open("/proc/sys/kernel/ns_last_pid", "w") as f:
    f.write(str(target - 1))
p = subprocess.Popen(["sleep", "300"], start_new_session=True)
with open(out + ".tmp", "w") as f:
    f.write(str(p.pid))
os.replace(out + ".tmp", out)
time.sleep(300)
