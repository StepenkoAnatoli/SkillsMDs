# A process whose main thread exits (raw exit syscall, not exit_group) while a second thread keeps running.
# Writes its pid to argv[1] once the worker thread is running, then the main thread exits alone.
import ctypes, os, sys, threading, time
SYS_exit = {"x86_64": 60, "aarch64": 93}[os.uname().machine]
libc = ctypes.CDLL(None, use_errno=True)
ready = threading.Event()
def worker():
    ready.set()
    while True:
        time.sleep(0.1)
threading.Thread(target=worker, daemon=False).start()
ready.wait()
with open(sys.argv[1] + ".tmp", "w") as f:
    f.write(str(os.getpid()))
os.replace(sys.argv[1] + ".tmp", sys.argv[1])
libc.syscall(SYS_exit, 0)   # ends the main thread only
