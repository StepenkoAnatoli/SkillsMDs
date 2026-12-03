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
counts = {}
for r in starts:
    key = next((n for n, ro in roles.items() if fits(r, ro)), "other:" + " ".join((r["argv"] or [])[1:3])[-60:])
    counts[key] = counts.get(key, 0) + 1
print("starts by role:", json.dumps(counts))
for r in bad: print("NOT VALID:", r["pid"], json.dumps(r["argv"])[:110])
lost = os.path.exists(log + ".incomplete")
print("roles without starts of their own:", ", ".join(short) or "none", "| a line reported lost:", "yes" if lost else "no")
sys.exit(0 if starts and roles and not bad and not short and not lost else 1)
