# summarize.py REPORT [FAILED.txt [RAN.txt]]: REPORT is a test runner's JSON (vitest, jest) or JUnit XML (pytest --junitxml=FILE,
# gotestsum --junitfile FILE, and most others), or, quoted, a pattern that names several, which are read as one: Maven and Gradle
# write a file for each class ('**/target/surefire-reports/TEST-*.xml', '**/build/test-results/**/TEST-*.xml'). Remove what an earlier run
# wrote before the run: a report that is still there reads as this one's. Prints how many tests it names, passed and failed.
# Writes one name to a line, sorted: to FAILED.txt each test that failed, and "file (the file)" for a file that failed with no
# failed test (it did not load, or a hook failed); to RAN.txt each test that ran, passed or failed: a skipped one is not there.
# Exit 1, and nothing is written, where there is no report, or none that names a test: it is of another kind, or the run was cut
# short. Run it in the top directory of the clone the tests ran in: files are named from there, so that two clones' sets
# compare. A newline in a name is written \n, and a backslash \\, so that no two names are written alike
import glob, json, os, sys, xml.etree.ElementTree as ET
esc = lambda name: name.replace("\\", "\\\\").replace("\n", "\\n")
failed, ran, counts = [], [], [0, 0, 0]


if len(sys.argv) not in (2, 3, 4): sys.exit("REPORT [FAILED.txt [RAN.txt]]: put a pattern that names several reports in quotes")


def read(path):  # adds what one report says; its three numbers
    data = open(path, "rb").read()
    if data.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] == b"<":
        cases, bad, good = list(ET.fromstring(data).iter("testcase")), [], []
        for c in cases:
            name, has = esc(f"{c.get('classname') or c.get('file') or ''}::{c.get('name')}"), {e.tag for e in c}
            if has & {"failure", "error"}: bad.append(name)
            elif "skipped" not in has: good.append(name)
        failed.extend(bad); ran.extend(bad + good)
        return len(cases), len(good), len(bad)
    f = json.loads(data.decode("utf-8-sig"))
    for t in f["testResults"]:
        fn, tests = os.path.relpath(t["name"]), {"failed": [], "passed": []}
        for a in t["assertionResults"]: tests.setdefault(a["status"], []).append(fn + "::" + esc(a["fullName"]))
        failed.extend(tests["failed"] or [fn + " (the file)"] * (t["status"] == "failed"))
        ran.extend(tests["failed"] + tests["passed"])
    return f["numTotalTests"], f["numPassedTests"], f["numFailedTests"]


for path in [sys.argv[1]] if os.path.exists(sys.argv[1]) else sorted(glob.glob(sys.argv[1], recursive=True)):
    counts = [a + b for a, b in zip(counts, read(path))]
if not counts[0] and not failed: sys.exit(f"NO TEST in {sys.argv[1]}: no such report, one of another kind, or a run that was cut short")
print(*counts)
for path, names in zip(sys.argv[2:4], (failed, ran)):
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as out: out.write("".join(n + "\n" for n in sorted(names)))
