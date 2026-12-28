# summarize.py <json> [out.txt]: prints totals, writes sorted "file::full test name" per failure,
# and "file (the file)" for one that failed with no failed test: it did not load, or a hook failed. Run it in the top
# directory of the clone the tests ran in: files are named from there, so that two clones' sets compare. A newline in a
# name is written \n, and a backslash \\, so that no two names are written alike
import json, os, sys
f = json.load(open(sys.argv[1])); names = []
for t in f["testResults"]:
    fn = os.path.relpath(t["name"])
    failed = [fn + "::" + a["fullName"].replace("\\", "\\\\").replace("\n", "\\n") for a in t["assertionResults"] if a["status"] == "failed"]
    names += failed or [fn + " (the file)"] * (t["status"] == "failed")
print(f["numTotalTests"], f["numPassedTests"], f["numFailedTests"])
if len(sys.argv) > 2: open(sys.argv[2], "w").write("".join(n + "\n" for n in sorted(names)))
