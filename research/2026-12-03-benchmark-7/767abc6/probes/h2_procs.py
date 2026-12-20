"""H2's processes. usage:
  h2_procs.py g DIR NAME            G: a SIGTERM handler writes NAME.term (time) and exits; writes NAME.pid; sleeps
  h2_procs.py c DIR SIGTERM         C: SIGTERM "default" or "ignore"; starts G; SIGUSR1 starts G2; writes C.pid; sleeps
"""
import os
import signal
import subprocess
import sys
import time

role, d = sys.argv[1], sys.argv[2]


def put(name, text):
    tmp = os.path.join(d, name + ".tmp")
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, os.path.join(d, name))


if role == "g":
    name = sys.argv[3]

    def on_term(signum, frame):
        put(name + ".term", repr(time.time()))
        os._exit(0)

    signal.signal(signal.SIGTERM, on_term)
    put(name + ".pid", str(os.getpid()))
    while True:
        time.sleep(60)
else:
    if sys.argv[3] == "ignore":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    here = os.path.abspath(__file__)

    def on_usr1(signum, frame):
        subprocess.Popen([sys.executable, here, "g", d, "G2"])

    signal.signal(signal.SIGUSR1, on_usr1)
    subprocess.Popen([sys.executable, here, "g", d, "G"])
    put("C.pid", str(os.getpid()))
    while True:
        time.sleep(60)
