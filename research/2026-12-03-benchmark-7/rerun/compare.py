"""compare.py OLD_SUMMARY NEW_SUMMARY: whether every run of the historical rerun ended the same way in a new one.

Some probes report through their exit code (1: the failure was observed; 0: it was not), others through what they
print, so each run is checked by its exit code and, where the code does not carry the result, by the lines below in
its new log (NEW_SUMMARY's folder, <name>.log). Prints one line per run; exits 1 on any difference."""
import os
import re
import sys

MARKERS = {
    "da-R2-reuse": ['"signal_process_returned": true, "repl_after": -9'],
    "dc-R12-reuse": ['"reused": true', '"replacement_status": "ended -9"'],
    "dc-R12-control": ['"reused": false', '"replacement_status": "running"'],
    "dc-R13-foreign": ["cleanup FAILED", "'advancing': True"],
    "dc-R13-control": ["cleanup verified", "'advancing': False"],
    "3f-R9F10-eperm": ['"outcome": "denied"', '"text_mentions_refusal": false'],
    "3f-R9F10-control": ['"outcome": "pidfd-group"'],
    "01-R16-eperm": ['"outcome": "unavailable"', '"command_alive_after": true'],
    "01-R16-control": ['"outcome": "sent"', '"command_alive_after": false'],
    "01-R16-real": ['"uid": 65534', '"outcome": "unavailable"', '"command_alive_after": true'],
    "01-R16-realctl": ['"outcome": "sent"', '"command_alive_after": false'],
}


def codes(path):
    return dict(re.findall(r"^=== (\S+) rc=(\d+)$", open(path).read(), re.M))


old, new = codes(sys.argv[1]), codes(sys.argv[2])
logs = os.path.dirname(os.path.abspath(sys.argv[2]))
bad = 0
for name, rc in old.items():
    got = new.get(name)
    try:
        text = open(os.path.join(logs, f"{name}.log")).read()
    except OSError:
        text = ""
    missing = [m for m in MARKERS.get(name, []) if m not in text]
    same = got == rc and not missing
    bad += not same
    print(f"{'same' if same else 'DIFFERENT':9} {name:18} historical rc={rc} new rc={got}"
          + (f"; missing {missing}" if missing else ""))
print(f"{len(old) - bad} of {len(old)} runs ended as in the historical rerun")
sys.exit(1 if bad else 0)
