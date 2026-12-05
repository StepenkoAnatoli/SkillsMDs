"""A process whose main (leader) thread exits while another thread keeps running.
usage: zleader.py HEARTBEAT_PATH PIDFILE MODE   (MODE: "exit" = main thread pthread_exit; "sleep" = control, main sleeps)
The worker thread appends one byte to HEARTBEAT every 0.1 s and ends the process by itself after 40 s (os._exit),
so nothing it starts can outlive the probe for long."""
import ctypes, os, sys, threading, time
hb, pidfile, mode = sys.argv[1], sys.argv[2], sys.argv[3]
def beat():
    end = time.monotonic() + 40
    while time.monotonic() < end:
        with open(hb, "a") as f:
            f.write(".")
        time.sleep(0.1)
    os._exit(0)
threading.Thread(target=beat).start()
tmp = pidfile + ".tmp"
with open(tmp, "w") as f:
    f.write(str(os.getpid()))
os.replace(tmp, pidfile)
if mode == "exit":
    ctypes.CDLL(None).pthread_exit(None)   # the leader thread ends; the process keeps running in the worker
while True:
    time.sleep(1)
