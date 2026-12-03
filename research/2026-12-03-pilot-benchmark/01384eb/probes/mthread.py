# Control for zleader.py: the same worker thread and pid file, but the main thread keeps running (sleeps).
import os, sys, threading, time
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
while True:
    time.sleep(1)
