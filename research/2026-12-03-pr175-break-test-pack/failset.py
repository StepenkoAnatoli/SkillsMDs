# failset.py LOGDIR: prints the sorted set of failing identifiers: gate steps that failed, run_regression steps that
# failed, and unittest FAIL/ERROR test ids in any log
import pathlib, re, sys
d = pathlib.Path(sys.argv[1]); out = set()
for line in (d / "gate.log").read_text().splitlines():
    m = re.match(r"### (\S+) rc=(\d+)", line)
    if m and m.group(1) != "gate" and m.group(2) != "0": out.add("step:" + m.group(1))
reg = (d / "regression.log").read_text(errors="replace") if (d / "regression.log").exists() else ""
cur = None
for line in reg.splitlines():
    m = re.match(r"== (\S+) ==", line)
    if m: cur = m.group(1); continue
    if cur and re.match(r"\s+FAIL", line): out.add("regression:" + cur)
for f in d.glob("*.log"):
    for line in f.read_text(errors="replace").splitlines():
        m = re.match(r"(FAIL|ERROR): (\S+) \((\S+)\)", line)
        if m: out.add(f"{f.stem}:{m.group(3)}.{m.group(2)}")
        if re.match(r"not ok \d+ ", line): out.add(f"{f.stem}:{line.strip()}")
print("\n".join(sorted(out)))
