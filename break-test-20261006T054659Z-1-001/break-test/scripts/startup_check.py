# $S/startup_check.py LOG FILE ROLES: checks the start lines that FILE, the shim, wrote to LOG. ROLES is JSON,
# {"name": {"argv": {"index": "regex"}, "count": n}}: a start fits a role when each regex fullmatches the argument at
# its index, and counts for it only if it fits no other role. Exit 0 if every start came from FILE with its arguments
# and no API left, no line was reported lost, and each role has `count` (default 1) starts of its own
import json, os, re, sys
log, file, roles = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
rows = [json.loads(line) for line in open(log)] if os.path.exists(log) else []
starts = [r for r in rows if "file" in r]
def fits(r, role):
    a = r["argv"] or []
    return all(int(i) < len(a) and re.fullmatch(x, a[int(i)]) for i, x in role["argv"].items())
bad = [r for r in starts if os.path.realpath(r["file"]) != os.path.realpath(file) or r["still_present"] or not r["argv"]]
short = []
for name, role in roles.items():
    own = [r for r in starts if fits(r, role) and not any(fits(r, o) for n, o in roles.items() if n != name)]
    if len(own) < role.get("count", 1):
        short.append(f"{name} ({len(own)} of {role.get('count', 1)})")
for r in starts:
    print("start:", r["pid"], json.dumps(r["argv"])[:110], "NOT VALID" if r in bad else "")
lost = os.path.exists(log + ".incomplete")
print("roles without starts of their own:", ", ".join(short) or "none", "| a line reported lost:", "yes" if lost else "no")
sys.exit(0 if starts and roles and not bad and not short and not lost else 1)
