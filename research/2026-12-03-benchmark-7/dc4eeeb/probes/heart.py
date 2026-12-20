
import ctypes, os, sys, threading, time
hb, mode = sys.argv[1], sys.argv[2]
def beat():
    n = 0
    while True:
        n += 1
        with open(hb + ".tmp", "w") as f:
            f.write(f"{os.getpid()} {n} {time.time()}\n")
        os.replace(hb + ".tmp", hb)
        time.sleep(0.1)
t = threading.Thread(target=beat)
t.start()
while not os.path.exists(hb):
    time.sleep(0.01)
if mode == "leader-exit":
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall(60, 0)          # SYS_exit (not exit_group): only the main thread ends
    raise SystemExit("SYS_exit returned")
t.join()
