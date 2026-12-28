# summarize.py REPORT [FAILED.txt [RAN.txt]]: REPORT is a test runner's JSON (vitest, jest) or JUnit XML (pytest --junitxml=FILE,
# gotestsum --junitfile FILE, and most others). Prints how many tests it names, passed and failed. Writes one name to a line,
# sorted: to FAILED.txt each test that failed, and "file (the file)" for a file that failed with no failed test (it did not
# load, or a hook failed); to RAN.txt each test that ran, passed or failed: a skipped one is not there. Run it in the top
# directory of the clone the tests ran in: files are named from there, so that two clones' sets compare. A newline in a
# name is written \n, and a backslash \\, so that no two names are written alike
import json, os, sys, xml.etree.ElementTree as ET
esc = lambda name: name.replace("\\", "\\\\").replace("\n", "\\n")
data, failed, ran = open(sys.argv[1], "rb").read(), [], []
if data.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] == b"<":
    cases = list(ET.fromstring(data).iter("testcase"))
    for c in cases:
        name, has = esc(f"{c.get('classname') or c.get('file') or ''}::{c.get('name')}"), {e.tag for e in c}
        if has & {"failure", "error"}: failed.append(name)
        if not has & {"skipped"} or has & {"failure", "error"}: ran.append(name)
    counts = len(cases), len(ran) - len(failed), len(failed)
else:
    f = json.loads(data.decode("utf-8-sig"))
    for t in f["testResults"]:
        fn, tests = os.path.relpath(t["name"]), {"failed": [], "passed": []}
        for a in t["assertionResults"]: tests.setdefault(a["status"], []).append(fn + "::" + esc(a["fullName"]))
        failed += tests["failed"] or [fn + " (the file)"] * (t["status"] == "failed")
        ran += tests["failed"] + tests["passed"]
    counts = f["numTotalTests"], f["numPassedTests"], f["numFailedTests"]
print(*counts)
for path, names in zip(sys.argv[2:4], (failed, ran)):
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as out: out.write("".join(n + "\n" for n in sorted(names)))
