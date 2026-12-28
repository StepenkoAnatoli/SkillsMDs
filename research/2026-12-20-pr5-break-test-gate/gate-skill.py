# gate-skill.py TREE WORK: the gate of the break-test skill at TREE (a checkout of SkillsMDs): the skill's form, then
# every recipe, extracted from the files of references/ and scripts/ and run as written, each output
# compared with what the text says it prints. Each check prints "CHECK <name>: PASS|FAIL|NOT PROBED <detail>"; the last
# line is "GATE: <passed> PASS, <failed> FAIL, <n> NOT PROBED, <run> run". Exit 1 on any FAIL. The recipes' python3 is
# the first on PATH; the validator runs under /usr/bin/python3 (it needs yaml). BT_VALIDATE names the validator.
import ast, hashlib, itertools, json, math, os, pwd, re, shlex, signal, socket, subprocess, sys, tarfile, tempfile, time, zipfile
import shutil
from shutil import which as shutil_which

for _stream in (sys.stdout, sys.stderr):  # R93-F5: an ASCII locale cannot stop a line being printed: escaped instead
    try:
        _stream.reconfigure(errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
results = []  # R74-F1: first, with the functions below, so even the setup ends in a FAIL and the summary
CHECKED, SKIPPED = [], []  # BT8-H5, R79-F1: each record (name, verdict, detail), and the blocks skipped (head, reason)


def check(name, ok, detail=""):
    ok = None if ok is None else ok is True  # any other verdict is a FAIL, and counted as one
    results.append(ok)
    CHECKED.append((name, ok, detail))
    word = "PASS" if ok is True else "NOT PROBED" if ok is None else "FAIL"
    print(f"CHECK {name}: {word} {detail}".rstrip(), flush=True)


def finish(note=""):  # the summary line, always: one place, so an early stop prints it as a full run does
    passed, failed, notp = results.count(True), results.count(False), results.count(None)
    mine = [f"selftest-{os.getpid()}-"] + [os.path.realpath(sys.argv[2]).replace("/", "_") + d for d in ("_fakecg_", "_plain31_")] if len(sys.argv) > 2 else []
    for lock in os.listdir("/tmp") if mine else ():  # the locks of the cgroups that its own checks made: nobody else has their names
        if lock.startswith("run-contained_") and lock.endswith(".lock") and any(m in lock for m in mine):
            try: os.remove(os.path.join("/tmp", lock))
            except OSError: pass
    print(f"GATE: {passed} PASS, {failed} FAIL, {notp} NOT PROBED, {len(results)} run{note}", flush=True)
    sys.exit(1 if failed else 0)


def read_text(path):  # R94-F2, R95-F2/F3: every text the gate reads or writes is UTF-8, whatever the locale
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        return f.read()


os.environ.pop("BT_CACHE", None)  # newhome's: where this gate runs with an empty home, its checks set their own (break test 17)
os.environ["BT_BOX"] = "1"  # the recipes that are run here one by one stop outside the box; the box has checks of its own


def write_text(path, body):
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
        return f.write(body)


def crashed(kind, value, tb):  # R73-F1, the class: any error the gate did not expect is a FAIL, with the summary
    import traceback
    traceback.print_exception(kind, value, tb, file=sys.stdout)
    check("gate: ran to its end", False, f"{kind.__name__}: {value}")
    finish(" (stopped: the gate itself failed)")


sys.excepthook = crashed


def ended(signum, frame):  # BT34-H1: ended from outside (a time limit, Ctrl-C): as an error is, so what is open is closed and
    signal.signal(signum, signal.SIG_IGN)  # the command that runs ends with it
    raise KeyboardInterrupt(f"signal {signum}")

for _sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
    if signal.getsignal(_sig) != signal.SIG_IGN:  # as nohup leaves it
        signal.signal(_sig, ended)


os.environ.setdefault("PATH", os.defpath)  # R71-F1: started with no PATH at all (env -i), the search path a shell uses
TREE, WORK = os.path.abspath(sys.argv[1]), os.path.realpath(sys.argv[2])  # WORK by its real path: the checks compare with it what the recipes print
SK = os.path.join(TREE, "break-test-20261006T054659Z-1-001", "break-test")
PARTS = ("session", "probes", "pinned-branch", "process-probes", "contract-probes", "contract-recipes", "rare-cases", "history")  # of references/: the recipes
VALIDATE = os.environ.get("BT_VALIDATE", "quick_validate.py")
SYSADMIN = bool(int([l for l in open("/proc/self/status") if l.startswith("CapEff:")][0].split()[1], 16) >> 21 & 1)
CHOWNS = os.geteuid() == 0 and sum(int(l.split()[2]) for l in open("/proc/self/uid_map")) > 65535  # not in a user namespace of one id


def mounts():  # BT34-H8: asked of the host: a user namespace, or a policy, can refuse what the capability allows
    try:
        return subprocess.run(["unshare", "-m", "mount", "--bind", "/tmp", "/tmp"], capture_output=True, stdin=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


MOUNTS = os.geteuid() == 0 and mounts()
ROOT = CHOWNS and SYSADMIN and MOUNTS  # as most containers have it, root cannot make a namespace
NOT_ROOT = "not root" if os.geteuid() else "root without CAP_SYS_ADMIN" if not SYSADMIN else "root, but in a user namespace or kept from mounting"
NNP0 = [l for l in open("/proc/self/status") if l.startswith("NoNewPrivs:")][0].split()[1] == "1"  # R84-F3: inherited
os.makedirs(WORK, exist_ok=True)
CALLERS = dict(os.environ)  # for the validator alone, which only reads: its yaml can be in the caller's home (BT34-H6)
for k in [k for k in os.environ if k.startswith("GIT_")] + ["XDG_CONFIG_HOME", "SNAP"]:
    os.environ.pop(k, None)  # break test 31: a git location or setting of the caller's would send the fixtures' commits and settings there
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"  # nor the machine's (BT34-H4)
os.environ["HOME"] = os.path.join(WORK, "gate-home")  # and a recipe that fails to make its empty home would write in theirs
os.makedirs(os.environ["HOME"], exist_ok=True)
with open(os.path.join(os.environ["HOME"], ".gitconfig"), "w", encoding="utf-8", errors="surrogateescape") as f:
    f.write("[safe]\n" + "".join("\tdirectory = " + d.replace("\\", "\\\\").replace('"', '\\"') + "\n" for d in dict.fromkeys((TREE, os.path.realpath(TREE)))))


def own_cgroup():  # BT8-H1: the cgroup run-contained.sh runs this gate in (its BT_IN_CGROUP, any name, v1 or v2),
    cgs = [os.environ.get("BT_IN_CGROUP")]  # when the gate is listed in it, else None; with BT_IN_CGROUP gone (env -i),
    try:  # the default one, a v1 pids cgroup named btgate..., as /proc/self/cgroup names it
        for line in open("/proc/self/cgroup"):
            _, ctl, path = line.rstrip("\n").split(":", 2)
            if "pids" in ctl.split(",") and os.path.basename(path).startswith("btgate"):
                cgs.append(os.path.join("/sys/fs/cgroup/pids", path.lstrip("/")))
    except (OSError, ValueError):
        pass
    for cg in filter(None, cgs):
        try:
            with open(os.path.join(cg, "cgroup.procs")) as f:  # one it cannot see (a namespace hid it) is not it
                if str(os.getpid()) in f.read().split():
                    return cg
        except OSError:
            pass
    return None


def ancestors():  # the gate's own parents (run-contained.sh's shell, a wrapper that did not exec): not leftovers
    seen, pid = set(), os.getppid()
    while pid > 0 and pid not in seen:
        seen.add(pid)
        try:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            break
    return seen


def others_left(cg):  # processes in the gate's cgroup, or in one below it, other than the gate itself and its parents
    mine, left = ancestors() | {os.getpid()}, []
    for d, _, _ in os.walk(cg):
        try:
            with open(os.path.join(d, "cgroup.procs")) as f:
                left += [int(x) for x in f.read().split() if int(x) not in mine]
        except OSError:
            if d == cg:
                raise  # one below it can be gone meanwhile
    return left


def run(argv, env=None, cwd=None, timeout=90):
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="surrogateescape",
                         env=env, cwd=cwd or WORK,  # R93-F5: UTF-8 whatever the locale
                         stdin=subprocess.DEVNULL, start_new_session=True)  # a socket on stdin makes bash read bashrc
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, (out + err).strip()
    except subprocess.TimeoutExpired:  # Codex P2: the command's descendants too, before the next check starts
        try:
            os.killpg(p.pid, 9)  # its own session and group: everything it started that stayed there
        except ProcessLookupError:
            pass
        p.wait()
        for f in (p.stdout, p.stderr):
            f.close()
        cg = own_cgroup()  # and, run contained, one that left the group (setsid) too
        if cg:
            left = others_left(cg)
            for _ in range(50):
                if not left:
                    break
                time.sleep(0.1)
                left = others_left(cg)
            if left:
                check("gate: a command that timed out left nothing running", False, f"{argv[:3]}: pids {left}")
                finish(" (stopped: a timed-out command left processes)")
        return 124, "timed out"
    except BaseException:  # ended from outside
        try:
            os.killpg(p.pid, 9)
        except ProcessLookupError:
            pass
        raise


def shell(sh, script, env=None, cwd=None):
    if env and "BT_OPEN_S" not in env and os.path.isdir(env.get("S") or "") and os.path.realpath(env["S"]).startswith(os.path.realpath(WORK) + "/"):
        os.chmod(env["S"], 0o700)  # a scratch directory as mktemp -d makes it: layout.sh names one that others can enter
    return run([sh, "-c", script], env=env, cwd=cwd)


def skip(head, reason):  # BT8-H5: a block not run; each inventory row under this head gets its NOT PROBED at the end
    SKIPPED.append((head, reason))


check("gate: run contained, it knows its cgroup, so a timed-out command's leftovers stop it (BT8-H1)",
      True if own_cgroup() else None, own_cgroup() or "not run contained (no BT_IN_CGROUP that lists it): a timed-out "
      "command's descendants that left its session are not looked for")


def envw(**kw):
    e = dict(os.environ, S=WORK)
    e.update(kw)
    return e


# --- the skill's form
def recipes(sk):  # the recipes as one text, each script in place of the line that names it, "Script: `scripts/NAME`"
    def script(m):
        return "```" + ("sh" if m[1].endswith(".sh") else "python") + "\n" + open(os.path.join(sk, "scripts", m[1]), encoding="utf-8").read() + "```"
    return "\n".join(re.sub(r"(?m)^Script: `scripts/([\w.-]+)`$", script, open(os.path.join(sk, "references", p + ".md"), encoding="utf-8").read()) for p in PARTS)


FILES = sorted(os.path.relpath(os.path.join(d, f), SK) for d, _, fs in os.walk(SK) for f in fs)
text = {"recipes": recipes(SK), "references/fetchproof.md": open(os.path.join(SK, "references", "fetchproof.md"), encoding="utf-8").read()}
text["SKILL.md"] = "\n".join([open(os.path.join(SK, "SKILL.md"), encoding="utf-8").read()] + [open(os.path.join(SK, "references", p + ".md"), encoding="utf-8").read() for p in PARTS if p != "history"]
                             + [text["references/fetchproof.md"]])  # what a check asks of the skill's rules can stand in any of the files that SKILL.md sends to
named = [re.findall(r"scripts/([\w-]+\.(?:sh|py))", open(os.path.join(SK, f), encoding="utf-8").read()) for f in FILES if f.endswith(".md")]
there = {f.split("/")[1] for f in FILES if f.startswith("scripts/")}
check("files: each script is in the recipes once, and each that a text names is there", there <= set(sum(named, [])) and
      sorted(re.findall(r"(?m)^Script: `scripts/([\w.-]+)`$", "\n".join(read_text(os.path.join(SK, "references", p + ".md")) for p in PARTS))) == sorted(there), str(sorted(there)))
rc, out = run(["/usr/bin/python3", VALIDATE, SK], env=CALLERS)
check("validator", rc == 0 and "Skill is valid!" in out, out.splitlines()[-1] if out else "")
fm = text["SKILL.md"].split("---")[1]
desc = re.search(r"^description:\s*(.*)$", fm, re.M).group(1).strip().strip('"')


def front(fm, desc):  # BT34-H3: judged in every clone, whatever it lacks
    return re.search(r'^name: "break-test"$', fm, re.M) is not None and 0 < len(desc) <= 1024


heads = {os.path.basename(f): set(re.findall(r"(?m)^#+ (?:\d+\w?\. )?(.+)$", read_text(os.path.join(SK, f)))) for f in FILES if f.endswith(".md")}


def astray(md):  # BT36-H2: the pointers of a text, `FILE.md`, *HEADING* or "HEADING", that lead to no such heading
    to = re.findall(r"`?(?:references/)?\b([\w-]+\.md)`?(?:,|'s)\s+(?:\*([A-Z][^*]+)\*|\"([A-Z][^\"]+)\")", re.sub(r"\s+", " ", md))
    return len(to), [(f, a or b) for f, a, b in to if (a or b).rstrip(",") not in heads.get(f, ())]


led36 = [astray(read_text(os.path.join(SK, f))) for f in FILES if f.endswith(".md")]
sent36 = [astray(x)[1] for x in ("see `rare-cases.md`, *Docker*", "SKILL.md's *Docker*", "see `references/session.md`,\n*Docker*", 'see `none.md`, "Docker"')]
check("files: each pointer to a heading of another file leads to one that is there (BT36-H2)", sum(n for n, _ in led36) > 15 and not any(b for _, b in led36)
      and sent36 == [[], [("SKILL.md", "Docker")], [("session.md", "Docker")], [("none.md", "Docker")]], f"{led36} {sent36}")
check("frontmatter: name, description <= 1024", front(fm, desc), f"description {len(desc)} characters")
fm34 = '\nname: "break-test"\n'
check("gate: another name, a long description and none are a FAIL (BT34-H3)", [front(*x) for x in ((fm34, "d"), ('\nname: "break-tests"\n', "d"), (fm34, "x" * 1025), (fm34, ""))] == [True, False, False, False])


def lf_only(path):  # R56-F2: the bytes, not text, which universal newlines turn from CRLF into LF
    with open(path, "rb") as f:
        return b"\r" not in f.read()


check("line endings: LF only", all(lf_only(os.path.join(SK, n)) for n in FILES))
crlf = os.path.join(WORK, "crlf-self-test.md")
with open(crlf, "wb") as f:
    f.write(b"a\r\n")
check("line endings: the check sees a CRLF file (R56-F2)", not lf_only(crlf))


def attr_mismatches(tree, env=None, walk=os.walk):  # the files git must keep LF; each attribute git applies that is
    roots = [os.path.join(tree, "break-test-20261006T054659Z-1-001", "break-test"),  # not text, eol=lf
             os.path.join(tree, "research", "2026-12-20-pr5-break-test-gate")]  # the kept gate too (autocrlf)
    errors = []  # R75-F1: a directory it cannot read is a mismatch, not a part left out
    files = sorted(os.path.relpath(os.path.join(d, f), tree) for r in roots if os.path.isdir(r)
                   for d, _, fs in walk(r, onerror=errors.append) for f in fs)  # R67-F1: every file below
    if errors:
        return [("cannot read", getattr(e, "filename", "") or "", str(e)) for e in errors]
    p = subprocess.run(["git", "-C", tree, "check-attr", "-z", "text", "eol", "--"] + files,
                       capture_output=True, stdin=subprocess.DEVNULL, env=env)  # R65-F1: what git applies; R66-F1: -z: a
    fields = [os.fsdecode(f) for f in p.stdout.split(b"\0")[:-1]]  # name is not quoted; R94-F4: decoded as os.walk
    # decodes the names it gives (the file system encoding), so they compare equal whatever the locale
    got = sorted(tuple(fields[k:k + 3]) for k in range(0, len(fields), 3))
    want = sorted((f, a, v) for f in files for a, v in (("text", "set"), ("eol", "lf")))
    if p.returncode != 0 or len(fields) % 3 != 0:
        return [("git check-attr", str(p.returncode), p.stderr.decode(errors="replace").strip())]
    return [g for g in got if g not in want] + [w for w in want if w not in got]


def git_env(home, inherit={}):  # R69-F1, R70-F1, BT8-H2: no user, system, XDG or environment git setting reaches it
    os.makedirs(home, exist_ok=True)
    e = {k: v for k, v in dict(os.environ, **inherit).items() if not k.startswith("GIT_")}
    e.update(HOME=home, XDG_CONFIG_HOME=home, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ATTR_NOSYSTEM="1")
    return e


def info_attrs(repo, env):  # BT8-H2: the clone's own $GIT_DIR/info/attributes outranks .gitattributes: any rule there
    rc, gd = run(["git", "-C", repo, "rev-parse", "--absolute-git-dir"], env=env)
    f = os.path.join(gd, "info", "attributes")
    rules = [l for l in read_text(f).splitlines()  # R94-F2
             if l.strip() and not l.lstrip().startswith("#")] if (
        rc == 0 and os.path.exists(f)) else []
    return [("info/attributes", "rule", l) for l in rules] + ([("git rev-parse", str(rc), gd)] if rc else [])


def tree_git(tree, home):  # BT34-H7: a tree that another account owns too
    e = git_env(os.path.join(WORK, home))
    for k, d in enumerate((tree, os.path.realpath(tree))):
        e.update({"GIT_CONFIG_COUNT": str(k + 1), f"GIT_CONFIG_KEY_{k}": "safe.directory", f"GIT_CONFIG_VALUE_{k}": d})
    return e


MAIN_GIT = tree_git(TREE, "attr-main-home")
bad_attrs = info_attrs(TREE, MAIN_GIT) + attr_mismatches(TREE, MAIN_GIT)
check(".gitattributes keeps the skill and the kept gate LF, as git applies it to each file (R65-F1, R66-F1)",
      bad_attrs == [], str(bad_attrs[:4]))


def attr_fixture(name, rule, extra, inherit={}):  # R68-F1: rounds 65 to 67's counterexamples, as repositories
    repo = os.path.join(WORK, "attr-" + name)
    gate = os.path.join(repo, "research", "2026-12-20-pr5-break-test-gate")
    os.makedirs(os.path.join(repo, "break-test-20261006T054659Z-1-001", "break-test"), exist_ok=True)
    os.makedirs(gate, exist_ok=True)
    fenv = git_env(os.path.join(WORK, "attr-home"), inherit)  # R69-F1, R70-F1: no user, system or environment setting
    run(["git", "init", "-q", repo], env=fenv)
    with open(os.path.join(repo, ".gitattributes"), "w") as f:
        f.write("break-test-20261006T054659Z-1-001/** text eol=lf\n" + rule)
    with open(os.path.join(repo, "break-test-20261006T054659Z-1-001", "break-test", "SKILL.md"), "w") as f:
        f.write("x\n")
    for rel, body in extra:  # R94-F4: by its UTF-8 bytes, a name any file system encoding can hold
        path = os.path.join(os.fsencode(gate), rel.encode("utf-8"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(body.encode("utf-8"))
    return attr_mismatches(repo, fenv)


GATE_RULE = "research/2026-12-20-pr5-break-test-gate/** text eol=lf\n"
fix_ok = attr_fixture("unicode", GATE_RULE, [("résumé.md", "x\n")])  # R94-F4: under any file system encoding
fix_nested = attr_fixture("nested", GATE_RULE, [("sub/x.sh", "echo x\n"), ("sub/.gitattributes", "x.sh eol=crlf\n")])
fix_off = attr_fixture("commented", "# " + GATE_RULE, [("run.sh", "echo x\n")])
check("attributes: a non-ASCII name with the right attributes passes (R66-F1 fixture)", fix_ok == [], str(fix_ok))
check("attributes: a nested file git makes CRLF is caught (R67-F1 fixture)",
      ("research/2026-12-20-pr5-break-test-gate/sub/x.sh", "eol", "crlf") in fix_nested, str(fix_nested))
check("attributes: a commented-out rule is caught (R65-F1 fixture)",
      ("research/2026-12-20-pr5-break-test-gate/run.sh", "eol", "unspecified") in fix_off, str(fix_off))
envattrs = os.path.join(WORK, "env-attributes")
with open(envattrs, "w") as f:
    f.write("*.sh text eol=lf\n")
fix_envcfg = attr_fixture("envcfg", "# " + GATE_RULE, [("run.sh", "echo x\n")],  # R70-F1: config from the environment
                          {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.attributesFile",
                           "GIT_CONFIG_VALUE_0": envattrs, "GIT_CONFIG_PARAMETERS": f"'core.attributesFile={envattrs}'"})

uh = os.path.join(WORK, "bt8h2-home")  # BT8-H2: a user's attributes file, as the main check would have read it
os.makedirs(os.path.join(uh, ".config", "git"), exist_ok=True)
with open(os.path.join(uh, ".config", "git", "attributes"), "w") as f:
    f.write("* text eol=lf\n")
off_repo = os.path.join(WORK, "attr-commented")
leak = attr_mismatches(off_repo, {k: v for k, v in dict(os.environ, HOME=uh).items() if k != "XDG_CONFIG_HOME"})
iso = attr_mismatches(off_repo, git_env(os.path.join(WORK, "attr-h2-home"), {"HOME": uh}))
info_repo = os.path.join(WORK, "attr-info")
attr_fixture("info", GATE_RULE, [("run.sh", "echo x\n")])
os.makedirs(os.path.join(info_repo, ".git", "info"), exist_ok=True)
with open(os.path.join(info_repo, ".git", "info", "attributes"), "w") as f:
    f.write("# a comment\nresearch/** -text\n")
info = info_attrs(info_repo, MAIN_GIT)
NAME_H2 = "attributes: the main check reads no user's attributes, and reports the clone's info/attributes (BT8-H2)"
if leak != []:  # the control: without the isolation the user's file does reach git, so the case is real here
    check(NAME_H2, None, f"a user's attributes file did not reach git here: {leak[:2]}")
else:
    check(NAME_H2, ("research/2026-12-20-pr5-break-test-gate/run.sh", "eol", "unspecified") in iso
          and info == [("info/attributes", "rule", "research/** -text")], f"{iso[:2]} {info}")

NAME_A95 = ("attributes: under an ASCII locale with UTF-8 mode off, a UTF-8 inventory, a UTF-8 write and résumé.md read "
            "right, and the old locale reads and writes fail (R94-F2, R94-F4, R95-F2, R95-F3)")
d95 = os.path.join(WORK, "ascii95")
os.makedirs(d95, exist_ok=True)
with open(os.path.join(d95, "inv.md"), "wb") as f:
    f.write("# Inventory \u2014 x\n".encode("utf-8"))
src95 = read_text(os.path.abspath(sys.argv[0]))
parts95 = "".join(re.search(r"\ndef %s\(.*?\n\n\n" % n, src95, re.S).group(0) for n in
                  ("read_text", "write_text", "git_env", "attr_mismatches"))
olds95 = parts95.replace('    with open(path, encoding="utf-8", errors="surrogateescape") as f:\n        return f.read()',
                         "    return open(path).read()").replace(
    '    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:\n        return f.write(body)',
    '    return open(path, "w").write(body)').replace("[os.fsdecode(f) for f in p.stdout", '[f.decode("utf-8", "surrogateescape") for f in p.stdout')
probe95 = (f"d, repo = {d95!r}, {os.path.join(WORK, 'attr-unicode')!r}\nout = []\n"
           "for t in (lambda: read_text(os.path.join(d, 'inv.md')) == '# Inventory \\u2014 x\\n',\n"
           "          lambda: write_text(os.path.join(d, 'w.txt'), 'caf\\u00e9\\n') and open(os.path.join(d, 'w.txt'), 'rb').read()"
           " == 'caf\\u00e9\\n'.encode('utf-8'),\n"
           "          lambda: attr_mismatches(repo, git_env(os.path.join(d, 'home'))) == []):\n"
           "    try:\n        out.append(bool(t()))\n    except Exception as e:\n        out.append(type(e).__name__)\n"
           "print(json.dumps(out))\n")
env95 = {k: v for k, v in os.environ.items() if not k.startswith(("LC_", "LANG", "PYTHON"))}
env95.update(LC_ALL="C", LANG="C", PYTHONCOERCECLOCALE="0")
got95 = []
for body in (parts95, olds95):
    rc95, out95 = run([sys.executable, "-I", "-X", "utf8=0", "-c", "import json, os, re, subprocess, sys\n" + body + probe95], env=env95)
    got95.append(json.loads(out95.splitlines()[-1]) if rc95 == 0 and out95 else f"rc {rc95}: {out95[-200:]}")
check(NAME_A95, got95[0] == [True, True, True] and isinstance(got95[1], list) and True not in got95[1], str(got95))


def failing_walk(top, onerror=None):  # R75-F1 stand-in for root, who can read any directory: sub cannot be read
    for d, ds, fs in os.walk(top):
        if os.path.basename(d) == "sub":
            onerror(PermissionError(13, "Permission denied", d))
            ds[:] = []
            continue
        yield d, ds, fs


fix_unread = attr_mismatches(os.path.join(WORK, "attr-nested"), walk=failing_walk)
check("attributes: a directory it cannot read is a mismatch, not left out (R75-F1, a stand-in)",
      any(m[0] == "cannot read" and m[1].endswith("/sub") for m in fix_unread), str(fix_unread))
if CHOWNS:
    attr_fixture("theirs", "", [("x.sh", "x\n")])
    theirs34 = os.path.join(WORK, "attr-theirs")
    run(["chown", "-R", "47:47", theirs34])
    got34 = [info_attrs(theirs34, e) for e in (git_env(os.path.join(WORK, "attr-home")), tree_git(theirs34, "attr-home"))]
    check("attributes: a tree that another account owns is looked at all the same (BT34-H7)", bool(got34[0]) and got34[1] == [], str(got34))
else:
    check("attributes: a tree that another account owns is looked at all the same (BT34-H7)", None, "no file can be given to another account here")
if os.geteuid() == 0:
    check("attributes: a directory it cannot read, for real (R75-F1)", None, "root reads every directory")
else:
    rd = os.path.join(WORK, "attr-nested", "research", "2026-12-20-pr5-break-test-gate", "sub")
    os.chmod(rd, 0)
    try:
        fix_real = attr_mismatches(os.path.join(WORK, "attr-nested"))
    finally:
        os.chmod(rd, 0o755)
    check("attributes: a directory it cannot read, for real (R75-F1)",
          any(m[0] == "cannot read" for m in fix_real), str(fix_real))
check("attributes: git config given in the environment does not reach the fixtures (R70-F1)",
      ("research/2026-12-20-pr5-break-test-gate/run.sh", "eol", "unspecified") in fix_envcfg, str(fix_envcfg))
PANDOC = shutil_which(os.environ.get("BT_PANDOC", "pandoc"))  # R91-F1..F3: Markdown is read by pandoc's gfm reader,
# not by rules of the gate's own; BT_PANDOC names another (or none: a run without it)
NO_PANDOC = "no pandoc: headings, tables and fences are read through it (R91-F1..F3)"
TITLE = "What #179's break tests taught"


def md_blocks(text):  # the top-level blocks as pandoc parses text (gfm), each with (first line, line after it); None
    if not PANDOC:    # without pandoc
        return None
    text = md_norm(text)  # R94-F3, R95-F1: one line ending and no BOM, before pandoc reads it and the gate indexes it
    p = subprocess.run([PANDOC, "-f", "gfm+sourcepos", "--preserve-tabs", "-t", "json"],  # R94-F5: tabs kept in code
                       input=text.encode("utf-8", "surrogateescape"), capture_output=True, timeout=120)  # R93-F5: UTF-8
    if p.returncode:
        raise RuntimeError(f"pandoc: {p.stderr.decode('utf-8', 'replace').strip()}")
    out = []
    for b in json.loads(p.stdout.decode("utf-8"))["blocks"]:
        attr = b["c"][0] if b["t"] in ("Div", "Table", "CodeBlock") else b["c"][1] if b["t"] == "Header" else None
        if b["t"] == "Div" and attr[0] == "" and not attr[1] and len(b["c"][1]) == 1:
            b = b["c"][1][0]  # sourcepos wraps a block that has no attributes of its own in a Div that carries them
        pos = [kv[1] for kv in (attr[2] if attr else []) if kv[0] == "data-pos"]
        spans = [tuple(map(int, m)) for m in re.findall(r"(\d+):\d+-(\d+):(\d+)", pos[0])] if pos else []
        first = min(a for a, _, _ in spans) if spans else None
        after = max(e if c == 1 else e + 1 for _, e, c in spans) if spans else None
        out.append((b, first, after))
    return out


def md_norm(text):  # R94-F3, R95-F1: \r\n and \r as \n, and a byte order mark at the start dropped
    return re.sub(r"\r\n?", "\n", text[1:] if text.startswith("\ufeff") else text)


def md_lines(text, keepends=False):  # R93-F3: lines as CommonMark (and pandoc) end them: \n, \r\n or \r, nothing else
    parts = re.split(r"(\r\n|\n|\r)", text[1:] if text.startswith("\ufeff") else text)  # R95-F1: no BOM
    out = [parts[k] + (parts[k + 1] if keepends and k + 1 < len(parts) else "") for k in range(0, len(parts), 2)]
    return out[:-1] if out and out[-1] == "" else out


def md_text(x):  # the text of pandoc inlines or blocks
    if isinstance(x, list):
        return "".join(md_text(i) for i in x)
    if isinstance(x, dict):
        if x["t"] == "Str":
            return x["c"]
        if x["t"] in ("Space", "SoftBreak", "LineBreak"):
            return " "
        if x["t"] in ("Code", "CodeBlock", "RawInline", "RawBlock"):
            return x["c"][1]
        return md_text(x.get("c", []))
    return ""


def md_count(x, kind):  # pandoc nodes of a kind, at any depth
    if isinstance(x, list):
        return sum(md_count(i, kind) for i in x)
    if isinstance(x, dict):
        return (x["t"] == kind) + md_count(x.get("c"), kind)
    return 0


def md_prose(x):  # R92-F2: the text of pandoc blocks or inlines without code or HTML, at any depth
    if isinstance(x, list):
        return "".join(md_prose(i) for i in x)
    if isinstance(x, dict):
        return "" if x["t"] in ("Code", "CodeBlock", "RawInline", "RawBlock") else md_text(x) if x["t"] == "Str" else \
            " " if x["t"] in ("Space", "SoftBreak", "LineBreak") else md_prose(x.get("c", []))
    return ""


def md_code(text):  # R94-F5: each python or sh code block, at any depth, as pandoc reads it (tabs kept), with its last
    blocks = md_blocks(text)  # newline; None without pandoc
    if blocks is None:
        return None
    out = []

    def walk(x):
        if isinstance(x, dict):
            if x["t"] == "CodeBlock" and set(x["c"][0][1]) & {"python", "sh"}:
                out.append((x["c"][0][1][0], x["c"][1] + "\n"))
            walk(x.get("c"))
        elif isinstance(x, list):
            for i in x:
                walk(i)
    walk([b for b, _, _ in blocks])
    return out


def fences_closed(text):  # R90-F4, R91-F3, R92-F1: every fenced code block pandoc finds, at any depth, ends at a closing
    blocks = md_blocks(text)  # fence of its own: its last line, from its container's column, the same character, at
    if blocks is None:        # least as long, up to 3 spaces before, only blanks after; indented code has none to close
        return None
    lines, found = md_lines(text), []

    def walk(x):
        if isinstance(x, dict):
            if x["t"] == "CodeBlock":
                found.append(x)
            walk(x.get("c"))
        elif isinstance(x, list):
            for i in x:
                walk(i)
    walk([b for b, _, _ in blocks])
    for x in found:  # R93-F1, R93-F2: fenced, its opener is a line of its own, not in its text; closed, its own last line
        pos = [kv[1] for kv in x["c"][0][2] if kv[0] == "data-pos"]  # is a closer, from its container's column (1 at the
        spans = [tuple(map(int, m)) for m in re.findall(r"(\d+):(\d+)-(\d+):(\d+)", pos[-1])] if pos else []  # top)
        if not spans:
            continue
        own = sorted({n for a, _, e, d in spans for n in range(a, e if d == 1 else e + 1)})
        body = x["c"][1]
        if len(own) <= (body.count("\n") + 1 if body else 0):
            continue  # indented code: every line of it is text, nothing to close
        l0, c0 = spans[0][0], spans[0][1]
        m = re.match(r" {0,3}(`{3,}|~{3,})", lines[l0 - 1].expandtabs(4)[c0 - 1:] if l0 - 1 < len(lines) else "")  # R94-F1
        if not m:
            continue
        fence, last = m.group(1), own[-1]
        if last == l0 or last > len(lines):
            return False  # only its opener, or it runs past the text's end: never closed
        col = 1 if len(spans) == 1 else next(b for a, b, e, d in spans if a <= last < (e if d == 1 else e + 1))
        if not re.fullmatch(r" {0,3}" + re.escape(fence[0]) + "{%d,}[ \t]*" % len(fence),
                            lines[last - 1].expandtabs(4)[col - 1:]):  # R94-F1: pandoc's columns count a tab to the next 4
            return False
    return True


def history_section(md):  # R88-F1, R89-F1, R90-F1/F2, R91-F1/F2: the level-2 heading TITLE, once, as pandoc reads it
    blocks = md_blocks(md)  # (outside code and HTML, ATX or setext), to the next level-1 or level-2 heading
    if blocks is None:
        return None, None
    heads = [i for i, (b, _, _) in enumerate(blocks) if b["t"] == "Header" and b["c"][0] == 2 and md_text(b["c"][2]) == TITLE]
    if len(heads) != 1:
        return "", ""
    i = heads[0]
    nxt = next((j for j in range(i + 1, len(blocks)) if blocks[j][0]["t"] == "Header" and blocks[j][0]["c"][0] <= 2), None)
    lines = md_lines(md, keepends=True)
    end = blocks[nxt][1] - 1 if nxt is not None else len(lines)
    return "## " + TITLE, "".join(lines[blocks[i][2] - 1:end])


def raw_cells(line, ncols=2):  # a table line as written: one pipe at each end, ncols non-empty cells (no \| in them)
    t = line.strip()
    if not (t.startswith("|") and t.endswith("|") and len(t) > 1):
        return None
    c = [x.strip() for x in t[1:-1].split("|")]
    return c if len(c) == ncols and all(c) else None


def read_table(text, header=None, ncols=2):  # R75..R91: the one table in text, as pandoc finds it; its lines as written,
    blocks = md_blocks(text)  # each raw_cells (pandoc drops a cell too many); no block after it with a pipe in its
    if blocks is None:        # text but code and HTML (a row cut off from the table); returns (header, rows, errors)
        return None, None, [(0, NO_PANDOC)]
    tables = [k for k, (b, _, _) in enumerate(blocks) if b["t"] == "Table"]
    nested = md_count([b for b, _, _ in blocks], "Table") - len(tables)  # R93-F4: a table inside another block counts
    if len(tables) != 1 or nested:
        return None, [], [(0, f"{len(tables)} tables, not one" + (f", and {nested} inside other blocks" if nested else ""))]
    k = tables[0]
    _, first, after = blocks[k]
    lines, errors, rows = md_lines(text), [], []
    for n in range(first, after):
        c = raw_cells(lines[n - 1], ncols)
        if c is None:
            errors.append((n, lines[n - 1]))
        elif n == first + 1:
            if not all(re.fullmatch(r":?-{3,}:?", x) for x in c):
                errors.append((n, lines[n - 1]))
        elif n > first + 1:
            rows.append(c)
    head = raw_cells(lines[first - 1], ncols)
    if header is not None and head != header:
        errors.append((0, f"the header is {head}"))
    errors += [(bf, md_prose(b)) for b, bf, _ in blocks[k + 1:] if "|" in md_prose(b)]  # R92-F2: code and HTML, at any depth
    return head, rows, errors


def table_ok(section):  # R75-F2, R77-F3, R85-F3: one table, its header, its separator and at least one row, two columns
    head, rows, errors = read_table(section)  # each, nothing cut off after it
    if rows is None and head is None and errors and errors[0][1] == NO_PANDOC:
        return None, 0
    return (not errors and bool(rows)), 2 + len(rows) if head else 0


MD = {  # R91: each Markdown self-test, by pandoc's gfm reader: (name, what it gives, what CommonMark/GFM says)
    "fences": "code fences balanced",
    "f90": "code fences: one left open, or closed by a shorter or another fence, is not closed (R90-F4)",
    "h88": "history table: its heading is the line itself, once, not the words inside another line (R88-F1)",
    "h90": "history table: a heading in an HTML block is no heading, and any level-1 or level-2 heading ends the section "
           "(R90-F1, R90-F2)",
    "h89": "history table: a heading in a code block is no heading, before it or after it (R89-F1)",
    "main": "history table: there, a header, its separator and rows, two columns each",
    "t75": "history table: one row alone, or no separator, is not a table (R75-F2)",
    "t77": "history table: rows with other lines between them are not one table (R77-F3)",
    "t86": "history table: a table in code is no table, prose with a pipe before it is free, code after it too (R86-F1, R86-F2)",
    "t88": "history table: a table in an HTML block is no table, and HTML before or after one is HTML (R88-F2)",
    "t87": "history table: a closing fence with text after it, or a space and a tab, still code; a fence ends a table "
           "(R87-F1..F3)",
    "t85": "history table: a row cut off after the table, a valid one or not, makes it not one table (R85-F3)",
    "r91": "history table: an autolink before the heading, two thematic breaks, a setext heading of two lines, a fence with a "
           "backtick in its info, as CommonMark reads them (R91-F1..F3)",
    "r92": "code fences: in a list or a blockquote, a closer indented four spaces, indented code of tildes; a table then code "
           "or a pipe in a blockquote (R92-F1, R92-F2)",
    "r95": "code fences: a byte order mark before an unclosed fence (R95-F1)",
    "r94": "code fences: a tab after a blockquote marker, CR line ends; a block with ``` in its text extracted whole "
           "(R94-F1, R94-F3, R94-F5)",
    "r93": "code fences: an opener's info as its only line, a closer less indented than its opener, U+2028 and CRLF; a second "
           "table in a blockquote; UTF-8 to pandoc (R93-F1..F5)",
}
if not PANDOC:
    for name in MD.values():
        check(name, None, NO_PANDOC)
    hsep, hist = "", ""
else:
    check(MD["fences"], all(fences_closed(t) for t in text.values()), str([n for n, t in text.items() if not fences_closed(t)]))
    fc90 = [fences_closed(t) for t in ("~~~\nx\n", "````\nx\n```\n", "````\nx\n````\n", "```\nx\n~~~\n```\n", "``` a\nx\n``` b\n```\n")]
    check(MD["f90"], fc90 == [False, False, True, True, True], str(fc90))
    hsep, hist = history_section(text["recipes"])  # R73-F1: may be gone
    H90 = "## " + TITLE + "\n"
    hs88 = [bool(history_section(t)[0]) for t in ("x\n" + H90 + "body\n", "x " + H90, "## " + TITLE + ", and more\n",
                                                  "#" + H90, H90 + "a\n" + H90 + "b\n")]
    check(MD["h88"], hs88 == [True, False, False, False, False] and history_section(H90 + "A\n## Next\nB\n")[1] == "A\n",
          str(hs88))
    hs90 = [history_section(t)[1] for t in ("<details>\n" + H90 + "A\n</details>\n", "<!-- note\n" + H90 + "-->\n" + H90 + "A\n",
            H90 + "A\n# Top\nB\n", H90 + "A\n   ## Next\nB\n", H90 + "A\n##\tNext\nB\n", H90 + "A\n\nNext\n----\nB\n",
            H90 + "A\n\nNext\n===\nB\n", H90 + "A\n### Sub\nB\n", H90 + "| a | b |\n|---|---|\n\n---\nB\n")]
    check(MD["h90"], hs90 == ["", "A\n", "A\n", "A\n", "A\n", "A\n\n", "A\n\n", "A\n### Sub\nB\n",
                              "| a | b |\n|---|---|\n\n---\nB\n"], str(hs90))
    hs89 = [history_section(t)[1] for t in ("intro\n\n```md\n" + H90 + "\n| a | b |\n|---|---|\n| c | d |\n\n## Next\n```\n",
                                            H90 + "A\n```\n## Not a heading\n```\nB\n## Next\nC\n")]
    check(MD["h89"], hs89 == ["", "A\n```\n## Not a heading\n```\nB\n"], str(hs89))
    hist_ok, nrows = table_ok(hist)
    check(MD["main"], bool(hsep) and hist_ok, f"{nrows} rows" if hsep else f"no heading \"{TITLE}\"")
    check(MD["t75"], not table_ok("| a | b |\n")[0] and not table_ok("| a | b |\n| c | d |\n| e | f |\n")[0]
          and table_ok("| a | b |\n|---|---|\n| e | f |\n")[0])
    check(MD["t77"], not table_ok("| a | b |\ntext\n|---|---|\npara\n| e | f |\n")[0]
          and not table_ok("| a | b |\n|---|---|\n\n| e | f |\n")[0]
          and table_ok("intro\n\n| a | b |\n|---|---|\n| e | f |\n\nafter\n")[0])
    T86 = "| a | b |\n|---|---|\n| c | d |\n"
    got86 = [table_ok(t)[0] for t in (T86, "text\n\n" + "".join("    " + l + "\n" for l in T86.splitlines()),
                                      "text\n\n```\n" + T86 + "```\n", "~~~md\n" + T86 + "~~~\n",
                                      "Columns are A | B.\n\n" + T86, T86 + "\n```\n| x | y |\n```\n", T86 + "\nx | y\n")]
    check(MD["t86"], got86 == [True, False, False, False, True, True, False], str(got86))
    got88 = [table_ok(t)[0] for t in ("<pre>\n" + T86 + "</pre>\n", T86 + "\n<details>\n| x | y |\n</details>\n",
                                      "  <!-- c -->\n\n" + T86)]
    check(MD["t88"], got88 == [False, True, True], str(got88))
    got87 = [table_ok(t)[0] for t in ("~~~\n~~~ text\n" + T86 + "\n~~~\n", "".join(" \t" + l + "\n" for l in T86.splitlines()),
                                      T86 + "~~~text\n| x | y |\n~~~\n", "\t" + T86)]
    check(MD["t87"], got87 == [False, False, True, False], str(got87))
    H85 = "| Rule | Observation |\n|---|---|\n| A | happened |\n"
    got85 = [table_ok(t)[0] for t in (H85, H85 + "\n| B | happened |\n", H85 + "\n| B | c | d |\n", H85 + "\nafter\n")]
    check(MD["t85"], got85 == [True, False, False, True], str(got85))
    got91 = [history_section("<https://x.example>\n" + H90 + "A\n")[1], history_section(H90 + "A\n\n***\n---\nB\n")[1],
             history_section(H90 + "A\n\nNext\nline two\n---\nB\n")[1], fences_closed("```a`b\n```\nx\n")]
    check(MD["r91"], got91 == ["A\n", "A\n\n***\n---\nB\n", "A\n\n", False], str(got91))
    got92 = [fences_closed(t) for t in ("- item\n\n  ```\n  code\n- next\n", "- item\n\n  ```\n  code\n  ```\n- next\n",
                                        "```\ncode\n    ```\n", "para\n\n    ~~~\n    x\n", "> ```\n> x\n> ```\n", "> ```\n> x\n")]
    got92 += [table_ok(T86 + "\n> ```\n> x|y\n> ```\n")[0], table_ok(T86 + "\n> | x | y |\n")[0], table_ok(T86 + "\nuse `a|b` here\n")[0]]
    check(MD["r92"], got92 == [False, True, False, True, True, False, True, False, True], str(got92))
    got93 = [fences_closed(t) for t in ("~~~example\n~~~example\n", "  ~~~\nx\n~~~\n", "~~~\nfirst\u2028second\n~~~\n",
                                        "```\r\nx\r\n```\r\n", "```\n```\n", "```\n")]
    got93 += [table_ok(T86 + "\n> " + "\n> ".join(T86.splitlines()) + "\n")[0], bool(md_blocks("caf\u00e9"))]
    check(MD["r93"], got93 == [False, True, True, True, True, False, False, True], str(got93))
    got94 = [fences_closed(t) for t in (">\t~~~\n", "> ~~~\n>\t~~~\n", "~~~\rtext\r~~~\r", "~~~\r\ntext\r\n~~~\r\n")]
    cut94 = md_code("```python\nx = '```'\ny = 1\n```\n")  # R94-F5: three backticks inside the block's text
    check(MD["r94"], got94 == [False, True, True, True] and cut94 == [("python", "x = '```'\ny = 1\n")], f"{got94} {cut94}")
    got95f = [fences_closed("\ufeff~~~\nx\n"), fences_closed("\ufeff~~~\nx\n~~~\n")]
    check(MD["r95"], got95f == [False, True], str(got95f))
zpath, unz = os.path.join(WORK, "break-test.zip"), os.path.join(WORK, "unzipped")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for n in FILES:
        z.write(os.path.join(SK, n), "break-test/" + n)
with zipfile.ZipFile(zpath) as z:
    z.extractall(unz)
same = all(hashlib.sha256(open(os.path.join(unz, "break-test", *n.split("/")), "rb").read()).digest()
           == hashlib.sha256(open(os.path.join(SK, n), "rb").read()).digest() for n in FILES)
rc, out = run(["/usr/bin/python3", VALIDATE, os.path.join(unz, "break-test")], env=CALLERS)
check("package: the zip's files unchanged and valid", same and rc == 0, out.splitlines()[-1] if out else "")

# --- the recipes, extracted as written
blocks = md_code(text["recipes"])
BLOCKS_BY = "pandoc"
if blocks is None:  # without pandoc, the fences' own pattern, which a ``` inside a block's text would cut short
    blocks, BLOCKS_BY = re.findall(r"```(python|sh)\n(.*?)```", text["recipes"], re.S), "a pattern (no pandoc)"
marks = {"prctl_shim.py": "# $S/prctl_shim.py", "prctl_check.sh": "import prctl_shim as shim",
         "errno0.py": "# $S/errno0.py", "errno0_check.sh": "from errno0 import errno0\nheld",
         "ns_check.sh": 'mkdir "$u/tree" "$u/tmp"', "compare_runs.py": "# $S/compare_runs.py", "hide.sh": "# $S/hide.sh [-n] "}
found = {}
for name, mark in marks.items():
    hits = [b for _, b in blocks if mark in b]
    if len(hits) == 1:
        found[name] = hits[0]
        write_text(os.path.join(WORK, name), hits[0])
missing = sorted(set(marks) - set(found))
check("recipes: each found once", not missing,
      (", ".join(f"{n} ({sum(marks[n] in b for _, b in blocks)} found)" for n in missing) or "7 of 7") + f", read by {BLOCKS_BY}")


if missing:  # R72-F1: every check below runs a recipe it extracted: none of them can say anything without it
    finish(" (stopped: a recipe not found once)")

# prctl shim
rc, out = shell("sh", "sh prctl_check.sh", env=envw())
check("prctl check, MATCH = 4", rc == 0 and out.splitlines() == [
    "0 0 answered 2 dumpable 1 same object True", "a c_int subclass: TypeError, dumpable 1",
    "log: 2 answered, 1 refused"], out.replace("\n", " / "))
write_text(os.path.join(WORK, "prctl_none.sh"), found["prctl_check.sh"].replace("' \"$S\" 4\n", "' \"$S\" None\n"))
rc, out = shell("sh", "sh prctl_none.sh", env=envw())
check("prctl check, MATCH = None", rc == 0 and out.splitlines() == ["0 0 answered 0 dumpable 0 same object True",
                                                                    "log: 0 answered, 0 refused"], out.replace("\n", " / "))
nosh = os.path.join(WORK, "r82-noshim")  # R82-F3: a shim it cannot import is the run's status, not the summary line's
os.makedirs(nosh, exist_ok=True)
rc82, out82 = shell("sh", "sh prctl_check.sh", env=envw(S=nosh))
check("prctl check: a shim it cannot import exits 1, the summary line still printed (R82-F3)",
      rc82 == 1 and "ModuleNotFoundError" in out82 and "log: 0 answered, 0 refused" in out82.splitlines()
      and "exits with the Python's status" in " ".join(text["recipes"].split()), f"rc {rc82}: {out82[-160:]!r}")
log = os.path.join(WORK, "caught.log")
rc, out = run(["python3", "-I", "-c", "import ctypes, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as shim\n"
               "libc = ctypes.CDLL(None)\nlibc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4\ntry:\n"
               "    libc.prctl(4, 0, 0, 0, 0)\nexcept Exception:\n    pass\n", WORK], env=dict(os.environ, BT_PRCTL_LOG=log))
check("shim: a refusal the code catches is in the log", rc == 0 and " refused: " in open(log).read() if os.path.exists(log) else False)


rc, out = run(["python3", "-I", "-c", "import ctypes, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
               "l = ctypes.CDLL(None)\nprint(l.prctl(4, 0, 0, 0, 0), s._Prctl.answered)\ntry:\n    l.prctl(4, 0)\n"
               "except TypeError:\n    print('TypeError')", WORK], env=dict(os.environ, BT_PRCTL_LOG="/no/such/dir/log"))
check("shim: a log it cannot write changes no answer, and is said on stderr (H8)", rc == 0 and [l for l in out.splitlines()
      if not l.startswith("prctl_shim: ")] == ["0 1", "TypeError"] and out.count("prctl_shim: BT_PRCTL_LOG /no/such/dir/log: No such file or directory: not logged:") == 2,
      repr(out))
rc, out = shell("sh", "python3 -I -c 'import ctypes, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
               "l = ctypes.CDLL(None)\nprint(l.prctl(4, 0, 0, 0, 0))\ntry:\n    l.prctl(4, 0)\nexcept TypeError:\n"
               "    print(\"TypeError\")\nprint(s._Prctl.answered, s.LOG_LOST)' \"$S\" 2>/dev/full",
                env=envw(BT_PRCTL_LOG="/no/such/dir/log"))  # R24-F3: the log and stderr both unwritable
check("shim: no log and no stderr: answers stand, LOG_LOST counts (R24-F3)", rc == 0 and out.splitlines() == ["0", "TypeError", "1 2"],
      repr(out))
for redirect in ("", "2>/dev/full"):  # R25-F1: a log path with a non-UTF-8 byte, stderr writable and not
    rc, out = shell("sh", "python3 -I -c 'import ctypes, os, sys; sys.path.insert(0, sys.argv[1])\n"
                    "os.environb[b\"BT_PRCTL_LOG\"] = b\"/dev/null/\\xff\"\nimport prctl_shim as s\nl = ctypes.CDLL(None)\n"
                    "print(l.prctl(4, 0, 0, 0, 0))\ntry:\n    l.prctl(4, 0)\nexcept TypeError:\n    print(\"TypeError\")\n"
                    f"print(s._Prctl.answered, s.LOG_LOST)' \"$S\" {redirect}", env=envw())
    lines = out.splitlines()
    check(f"shim: a non-UTF-8 log path, stderr {redirect or 'writable'}: answers stand (R25-F1)", rc == 0
          and [l for l in lines if not l.startswith("prctl_shim: ")] == ["0", "TypeError", "1 2"]
          and (bool(redirect) or sum("/dev/null/\\udcff" in l for l in lines) == 2), repr(out))
wlog = os.path.join(WORK, "werror.log")  # R26-F1: a writable log, encoding warnings made errors
open(wlog, "w").close()
rc, out = run(["python3", "-X", "warn_default_encoding", "-Werror", "-I", "-c",
               "import ctypes, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\nl = ctypes.CDLL(None)\n"
               "print(l.prctl(4, 0, 0, 0, 0))\ntry:\n    l.prctl(4, 0)\nexcept TypeError:\n    print('TypeError')\n"
               "print(s.LOG_LOST)", WORK], env=dict(os.environ, BT_PRCTL_LOG=wlog))
check("shim: a writable log under -X warn_default_encoding -Werror: answers and both records (R26-F1)",
      rc == 0 and out.splitlines() == ["0", "TypeError", "0"] and len(open(wlog).read().splitlines()) == 2, repr(out))
os.makedirs(os.path.join(WORK, "h2sub"), exist_ok=True)  # BT2-H2: a relative log, then a chdir
open(os.path.join(WORK, "h2.log"), "w").close()
rc, out = run(["python3", "-I", "-c", "import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
               "l = ctypes.CDLL(None); l.prctl(4, 0, 0, 0, 0); os.chdir('h2sub'); l.prctl(4, 0, 0, 0, 0)\nprint(s.LOG_LOST)",
               WORK], env=dict(os.environ, BT_PRCTL_LOG="h2.log"))
check("shim: a relative log stays the same file after a chdir (BT2-H2)", rc == 0 and out == "0"
      and len(open(os.path.join(WORK, "h2.log")).read().splitlines()) == 2
      and not os.path.exists(os.path.join(WORK, "h2sub", "h2.log")), repr(out))
os.makedirs(os.path.join(WORK, "r37", "real", "sub"), exist_ok=True); os.makedirs(os.path.join(WORK, "r37", "other"), exist_ok=True)
if not os.path.lexists(os.path.join(WORK, "r37", "link")):
    os.symlink("real/sub", os.path.join(WORK, "r37", "link"))
open(os.path.join(WORK, "r37", "real", "events"), "w").close()
rc, out = run(["python3", "-I", "-c", "import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
               "l = ctypes.CDLL(None); os.chdir('other'); l.prctl(4, 0, 0, 0, 0)\nprint(s.LOG_LOST)", WORK],
              env=dict(os.environ, BT_PRCTL_LOG="link/../events"), cwd=os.path.join(WORK, "r37"))  # R37-F1
check("shim: a relative log through link/.. is the file the kernel names, after a chdir (R37-F1)", rc == 0 and out == "0"
      and len(open(os.path.join(WORK, "r37", "real", "events")).read().splitlines()) == 1
      and not os.path.exists(os.path.join(WORK, "r37", "events")), repr(out))
open(os.path.join(WORK, "abs38.log"), "w").close()
R38 = ("import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); d = sys.argv[1]\n"
       "os.mkdir(os.path.join(d, 'gone38')); os.chdir(os.path.join(d, 'gone38')); os.rmdir(os.path.join(d, 'gone38'))\n"
       "os.environ['BT_PRCTL_LOG'] = os.path.join(d, 'abs38.log')\nimport prctl_shim as s\nl = ctypes.CDLL(None)\n"
       "print(l.prctl(4, 0, 0, 0, 0), s.LOG_LOST)\nos.environ['BT_PRCTL_LOG'] = 'rel38.log'\n"
       "print(l.prctl(4, 0, 0, 0, 0), s.LOG_LOST)\ntry:\n    l.prctl(4, 0)\nexcept TypeError:\n    print('TypeError', s.LOG_LOST)")
rc, out = run(["python3", "-I", "-c", R38, WORK])  # R38-F1: no working directory; an absolute log, then a relative one
check("shim: no working directory: absolute log written, relative one counted lost, answers stand (R38-F1)", rc == 0
      and [l for l in out.splitlines() if not l.startswith("prctl_shim: ")] == ["0 0", "0 1", "TypeError 2"]
      and len(open(os.path.join(WORK, "abs38.log")).read().splitlines()) == 1, repr(out))
for d in ("A39", "B39"):
    os.makedirs(os.path.join(WORK, d), exist_ok=True)
R39 = ("import ctypes, os, sys; d = sys.argv[1]; sys.path.insert(0, d)\n"
       "os.mkdir(os.path.join(d, 'gone39')); os.chdir(os.path.join(d, 'gone39')); os.rmdir(os.path.join(d, 'gone39'))\n"
       "os.environ['BT_PRCTL_LOG'] = 'ev39.log'\nimport prctl_shim as s\nl = ctypes.CDLL(None)\n"
       "os.chdir(os.path.join(d, 'A39')); l.prctl(4, 0, 0, 0, 0); os.chdir(os.path.join(d, 'B39')); l.prctl(4, 0, 0, 0, 0)\n"
       "print(s.LOG_LOST)")
rc, out = run(["python3", "-I", "-c", R39, WORK])  # R39-F1: unresolvable at import, then two directories
check("shim: a relative log unresolvable at import is fixed by its first line (R39-F1)", rc == 0 and out == "0"
      and len(open(os.path.join(WORK, "A39", "ev39.log")).read().splitlines()) == 2
      and not os.path.exists(os.path.join(WORK, "B39", "ev39.log")), repr(out))
os.makedirs(os.path.join(WORK, "A40"), exist_ok=True); os.makedirs(os.path.join(WORK, "B40", "logs"), exist_ok=True)
R40 = R39.replace("'ev39.log'", "'logs/events'").replace("gone39", "gone40").replace("A39", "A40").replace("B39", "B40")
rc, out = run(["python3", "-I", "-c", R40, WORK])  # R40-F1: the first line's directory fixes it, even when it cannot write
flat40 = " ".join(text["recipes"].split())
check("shim: anchored at the first line's directory, written or not, as the text says (R40-F1)", rc == 0
      and [l for l in out.splitlines() if not l.startswith("prctl_shim: ")] == ["2"]
      and out.count("A40/logs/events") == 2 and os.listdir(os.path.join(WORK, "B40", "logs")) == []
      and "whether or not that line could be written there" in flat40, repr(out))
os.makedirs(os.path.join(WORK, "B41", "logs"), exist_ok=True)
R41 = ("import ctypes, os, sys; d = sys.argv[1]; sys.path.insert(0, d)\n"
       "os.mkdir(os.path.join(d, 'gone41')); os.chdir(os.path.join(d, 'gone41')); os.rmdir(os.path.join(d, 'gone41'))\n"
       "os.environ['BT_PRCTL_LOG'] = 'logs/events'\nimport prctl_shim as s\nl = ctypes.CDLL(None)\nl.prctl(4, 0, 0, 0, 0)\n"
       "os.chdir(os.path.join(d, 'B41')); l.prctl(4, 0, 0, 0, 0)\nprint(s.LOG_LOST)")
rc, out = run(["python3", "-I", "-c", R41, WORK])  # R41-F1: no working directory at import nor at the first line
check("shim: fixed by the first line that finds a working directory, as the text says (R41-F1)", rc == 0
      and [l for l in out.splitlines() if not l.startswith("prctl_shim: ")] == ["1"]
      and len(open(os.path.join(WORK, "B41", "logs", "events")).read().splitlines()) == 1
      and "the first working directory a line finds (a line before any is lost)" in " ".join(text["recipes"].split()),
      repr(out))


def shim(match, body):
    code = (f"import ctypes, sys; sys.path.insert(0, {WORK!r}); import prctl_shim as shim; shim.MATCH = {match}\n"
            "libc = ctypes.CDLL(None, use_errno=True)\n" + body)
    rc, out = run(["python3", "-I", "-c", code])
    last = out.splitlines()[-1] if out else ""
    return out if rc == 0 else last.split(":")[0]


GUARD = ("\ntry:\n    print({call})\nexcept TypeError:\n    print('TypeError')\n"  # the state read back through a
         "print('dumpable', libc['prctl'](3, 0, 0, 0, 0))")  # function of its own: lib['prctl'], which the shim leaves alone
SUB = "class Option(ctypes.c_int):\n    value = property(lambda self: str(ctypes.c_int.value.__get__(self)))\n"
refused = {  # call: what ctypes does with it when nothing is answered (MATCH = None)
    "typed prctl, c_ubyte 260": ("libc.prctl.argtypes = [ctypes.c_ubyte]", "libc.prctl(260, 0, 0, 0, 0)", "0\ndumpable 0"),
    "1025 arguments": ("", "libc.prctl(*((4,) * 1025))", "ctypes.ArgumentError"),
    "two arguments": ("", "libc.prctl(4, 0)", "0\ndumpable 0"),
    "no arguments": ("", "libc.prctl()", "*"),  # the native call reads whatever its registers hold
    "1 << 100": ("", "libc.prctl(4, 1 << 100, 0, 0, 0)", "ctypes.ArgumentError"),
    "2**32 + 4 as the option": ("", "libc.prctl(2**32 + 4, 0, 0, 0, 0)", "0\ndumpable 0"),
    "c_ulong(2**32 + 4) as the option": ("", "libc.prctl(ctypes.c_ulong(2**32 + 4), 0, 0, 0, 0)", "0\ndumpable 0"),
    "a c_int subclass": (SUB, "libc.prctl(Option(4), 0, 0, 0, 0)", "0\ndumpable 0"),
    "errcheck set": ("libc.prctl.errcheck = lambda r, f, a: ('checked', r)", "libc.prctl(4, 0, 0, 0, 0)",
                     "('checked', 0)\ndumpable 0"),
    "a str argument": ("", "libc.prctl(4, 'invalid', 0, 0, 0)", "-1\ndumpable 1"),
}
for name, (pre, call, control) in refused.items():
    body = pre + GUARD.format(call=call)
    got4, gotn = shim(4, body), shim("None", body)
    check(f"shim refuses: {name}", got4 == "TypeError\ndumpable 1" and (gotn == control or control == "*" and "TypeError" not in gotn),
          f"4: {got4!r}; None: {gotn!r}")
for name, body, want in (("option -1 goes through", "print(libc.prctl(-1, 0, 0, 0, 0), ctypes.get_errno())", "-1 22"),
                         ("PR_SET_NAME goes through", "print(libc.prctl(15, b'shim-test', 0, 0, 0), "
                          "open('/proc/self/comm').read().strip())", "0 shim-test"),
                         ("c_int32(4) is answered", "print(libc.prctl(ctypes.c_int32(4), 0, 0, 0, 0), "
                          "shim._Prctl.answered, libc.prctl(3, 0, 0, 0, 0))", "0 1 1"),
                         ("a library without prctl loads", "m = ctypes.CDLL('libm.so.6'); print(m.cos is not None)", "True")):
    got = shim(4, body)
    check(f"shim: {name}", got == want, repr(got))
KW = ("print(libc.prctl(3, 0, 0, 0, 0, extra=0), libc['prctl'](3, 0, 0, 0, 0, extra=0), "  # R18-F1, R19-F1: keywords,
      "libc.prctl(3, 0, 0, 0, 0, self=0), libc['prctl'](3, 0, 0, 0, 0, self=0))")  # self among them
got = [shim(m, KW) for m in (4, "None")] + [shim(4, "print(libc.prctl(4, 0, 0, 0, 0, extra=0))")]
check("shim: keywords go through unmatched and in the control; refused when matched", got == ["1 1 1 1", "1 1 1 1", "TypeError"],
      repr(got))
DEL = ("p = libc.prctl; p.errcheck = lambda r, f, a: r; del p.errcheck\n"  # R8-F3
       "print(p.errcheck, libc['prctl'].errcheck, p(3, 0, 0, 0, 0))")
got = [shim(m, DEL) for m in (4, "None")]
check("shim: errcheck set, deleted and called, active and control", got == ["None None 1"] * 2, repr(got))

# errno0: the descriptors it takes are the three lowest free once ctypes is imported (BT-1: an import can hold one)
def errno0_want(prefix, nnp, setp=not SYSADMIN and not NNP0):  # what the check prints, from four opens made the same way in the same interpreter
    rc, out = shell("sh", f"{prefix} python3 -I -c 'import ctypes, os; print(*[os.open(\"/\", 0) for _ in range(4)])'")
    four = [int(x) for x in out.split()]
    held, nxt = four[:3], four[3]
    if nxt != held[-1] + 1:  # the descriptor after the three is open already
        return 1, [f"NOT PROBED: descriptor {held[-1] + 1}, the next after {held}, was open already"]
    return 0, [f"listing on fd {held[-1] + 1}: 0 entries, no error", f"listing on fd {held[0]}: True",
               f"fd -1: -1 errno 9 | no_new_privs: {nnp} set here: {setp}"]


NNP, SETP = NNP0 or not SYSADMIN, not SYSADMIN and not NNP0  # R84-F3: in effect after; set by the helper (not inherited)
for name, prefix, nnp, setp in (("errno0 check", "", NNP, SETP),
                                ("errno0 check: descriptors 3 to 5 inherited (R16-F1)", "exec 3</ 4</ 5</;", NNP, SETP),
                                ("errno0 check: descriptor 6 inherited (R17-F1)", "exec 6</dev/null;", NNP, SETP),
                                ("errno0 check under setpriv --no-new-privs: inherited, not set here (R7-F3)",
                                 "exec setpriv --no-new-privs", True, False),
                                ("errno0 check as root without CAP_SYS_ADMIN (H12)",
                                 "exec setpriv --bounding-set=-sys_admin --inh-caps=-sys_admin", True, not NNP0)):
    if not ROOT and "bounding-set" in prefix:
        check(name, None, NOT_ROOT)
        continue
    want = errno0_want(prefix, nnp, setp)
    rc, out = shell("sh", f"{prefix} sh errno0_check.sh", env=envw())
    check(name, (rc, out.splitlines()) == want, f"rc {rc}: {out!r}; want {want}")
H11 = ("import ctypes, sys; sys.path.insert(0, sys.argv[1]); real = ctypes.CDLL\n"
       "class Fake:\n    def __init__(self, *a, **k): self._l = real(*a, **k)\n"
       "    def prctl(self, op, *r):\n        if op == 22: ctypes.set_errno(13); return -1\n        return self._l.prctl(op, *r)\n"
       "ctypes.CDLL = Fake\nfrom errno0 import errno0\ntry:\n    errno0(217, 6)\nexcept OSError as e:\n    print(e.strerror)\n"
       "print(errno0.nnp_set, errno0.nnp, real(None).prctl(39, 0, 0, 0, 0))")
rc, out = run(["python3", "-I", "-c", H11, WORK])  # H11: NO_NEW_PRIVS set, then the filter refused
check("errno0: set NO_NEW_PRIVS then failed: recorded and said", rc == 0 and out.splitlines() == [
    "the filter was not installed, and NO_NEW_PRIVS is now set", "True True 1"], repr(out))
H9A = ("import io, sys; sys.path.insert(0, sys.argv[1]); import errno0 as m\n"  # an aarch64 interpreter's ELF header
       "m.open = lambda *a, **k: io.BytesIO(b'\\x7fELF\\x02\\x01' + bytes(12) + b'\\xb7\\x00')\nfrom errno0 import errno0\n"
       "try:\n    errno0(217, 6)\nexcept OSError as e:\n    print(e.errno, e.strerror)\n"
       "print(errno0.nnp_set, errno0.nnp)")
rc, out = run(["python3", "-I", "-c", H9A, WORK])  # BT2-H9a, and BT3-H4: nnp known after this refusal too
check("errno0: another architecture refused, not installed answering nothing, nnp known (BT2-H9a, BT3-H4)", rc == 0
      and out.splitlines() == ["95 errno0 models x86_64 calls only, which this interpreter does not make: not installed",
                               f"False {NNP0}"], repr(out))  # R84-F3: nnp as inherited
H9B = H11.replace("ctypes.set_errno(13)", "ctypes.set_errno(1)").replace(
    'print(errno0.nnp_set, errno0.nnp, real(None).prctl(39, 0, 0, 0, 0))', 'print(errno0.nnp_set, errno0.nnp)')
rc, out = run(["python3", "-I", "-c", H9B, WORK])
check("errno0: a first refusal other than EACCES leaves nnp known (BT2-H9b)", rc == 0
      and out.splitlines() == ["the filter was not installed", f"False {NNP0}"], repr(out))  # R84-F3: as inherited
if not shutil_which("setpriv"):  # R84-F3: the two refusals with NO_NEW_PRIVS inherited, whatever this gate's own state
    check("errno0: the refusals say NO_NEW_PRIVS as inherited, under setpriv --no-new-privs (R84-F3)", None, "no setpriv")
else:
    got84 = [run(["setpriv", "--no-new-privs", "python3", "-I", "-c", c, WORK]) for c in (H9A, H9B)]
    check("errno0: the refusals say NO_NEW_PRIVS as inherited, under setpriv --no-new-privs (R84-F3)",
          [(rc, o.splitlines()[-1:]) for rc, o in got84] == [(0, ["False True"])] * 2, str(got84))
rc, out = run(["python3", "-I", "-c", "import fcntl, os, sys; sys.path.insert(0, sys.argv[1]); from errno0 import errno0\n"
               "fd = fcntl.fcntl(os.open('/', 0), fcntl.F_DUPFD, 20); errno0(217, 6); print(fd, len(os.listdir(fd)) > 0)",
               WORK])  # R7-F2: the duplicate os.listdir makes lands below the minimum, so the listing is not answered
check("errno0: a duplicate below the minimum is listed, as the text says", rc == 0 and out == "20 True", repr(out))
R97F3 = """import ctypes, os, struct, sys, threading
sys.path.insert(0, sys.argv[1])
from errno0 import errno0
def listed(): return len(os.listdir("/proc")) > 0
def worker():
    ready.set(); go.wait(); seen.append(listed())
seen, ready, go = [], threading.Event(), threading.Event()
t = threading.Thread(target=worker); t.start(); ready.wait()
if sys.argv[2] == "errno0":
    errno0(217, 0)
else:  # SECCOMP_FILTER_FLAG_TSYNC, by the seccomp call itself: getdents64 answers 0
    class P(ctypes.Structure): _fields_ = [("n", ctypes.c_ushort), ("f", ctypes.c_void_p)]
    b = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *i) for i in (
        (0x20, 0, 0, 0), (0x15, 0, 1, 217), (6, 0, 0, 0x50000), (6, 0, 0, 0x7FFF0000))))
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl(38, 1, 0, 0, 0)
    if libc.syscall(317, 1, 1, ctypes.byref(P(4, ctypes.addressof(b)))): sys.exit(f"errno {ctypes.get_errno()}")
go.set(); t.join()
later = threading.Thread(target=lambda: seen.append(listed())); later.start(); later.join()
print(seen + [listed()])"""
got = [run(["python3", "-I", "-c", R97F3, WORK, how]) for how in ("errno0", "tsync")]  # before, started after, installer
check("errno0: a worker already running is not answered, one started after is; TSYNC answers both, as the text says (R97-F3)",
      got == [(0, "[True, False, False]"), (0, "[False, False, False]")]
      and all("install it in the thread that makes the call, before the call" in " ".join(text[n].split())
              for n in ("SKILL.md", "recipes")), str(got))

accounts = {p.pw_uid for p in pwd.getpwall()}


def ns_ok(rc, out, mnt):  # R84-F2: the namespace run's success, its working directory the physical one, by its repr
    said = [re.fullmatch(r"uid (\d+) pid \d+ cwd (.*)", l) for l in out.splitlines()]  # R101-F1: a uid with no account
    return rc == 0 and any(m and m[2] == repr(os.path.join(mnt, "tree")) and int(m[1]) not in accounts for m in said) \
        and "rc=0" in out.splitlines()


ok84 = [ns_ok(0, f"uid 47113 pid 28 cwd {c!r}\nrc=0", m) for c, m in (("/mnt/tree", "/mnt"), ("/var/mnt/tree", "/var/mnt"),
                                                                    ("/var/mnt/tree", "/mnt"), ("/mnt/tree", "/var/mnt"))]
check("namespace run: success is judged by where /mnt leads, a link to /var/mnt included (R84-F2)",
      ok84 == [True, True, False, False] and not ns_ok(1, "uid 47113 pid 28 cwd '/mnt/tree'\nrc=1", "/mnt"), str(ok84))
# the unprivileged namespace run
mounts_before = open("/proc/self/mountinfo").read().count(" /mnt ")
rc, out = shell("sh", "sh ns_check.sh", env=envw())
if not ROOT and ("Operation not permitted" in out or "Invalid argument" in out):  # the second where an id has no place in a user namespace
    check("namespace run", None, NOT_ROOT + ": unshare refused, as the text says")
    skip("namespace run: ", NOT_ROOT + ": unshare refused (the namespace run)")  # BT8-H5: each of its rows gets a record
elif "rc=126" in out and "Permission denied" in out:  # the interpreter under test is where that uid cannot reach it
    check("namespace run", None, "that uid cannot reach the interpreter under test, as the text says: " + out.splitlines()[-1])
    skip("namespace run: ", "that uid cannot reach the interpreter under test (the namespace run)")
else:
    check("namespace run", ns_ok(rc, out, os.path.realpath("/mnt")), out.replace("\n", " / "))  # R84-F2: where it leads
    write_text(os.path.join(WORK, "ns_exe.sh"), found["ns_check.sh"].replace(
        'print(\\"uid\\", os.getuid(), \\"pid\\", os.getpid(), \\"cwd\\", repr(os.getcwd()))', 'import sys; print(sys.executable)'))
    rc, out = shell("sh", "sh ns_exe.sh", env=envw())  # H13: the interpreter under test, not /usr/bin's
    os.makedirs(os.path.join(WORK, "relpy"), exist_ok=True)
    if not os.path.lexists(os.path.join(WORK, "relpy", "python3")):
        os.symlink(shutil_which("python3"), os.path.join(WORK, "relpy", "python3"))
    rrc, rout = shell("sh", "cd relpy && PATH=.:$PATH sh ../ns_exe.sh", env=envw())  # R24-F2: python3 found through .
    denied = [l for l in rout.splitlines() if "denied" in l]  # that uid refused the path it was given, or it ran
    used = re.search(r"‘([^’]*)’", denied[0]).group(1) if denied and "‘" in denied[0] else (rout.splitlines() or [""])[0]
    check("namespace run: a relative python3 made absolute before the cd (R24-F2)", "'./python3'" not in rout
          and os.path.isabs(used) and os.path.realpath(used) == os.path.realpath(os.path.join(WORK, "relpy", "python3")),
          f"{used!r}: {rout!r}")
    exe = run(["python3", "-c", "import sys; print(sys.executable)"])[1]
    check("namespace run: the interpreter is the one under test (H13)", rc == 0 and exe in out.splitlines(), f"{out!r} vs {exe}")
    rc, out = shell("sh", 'unshare -m sh -c \'mount -t tmpfs none /mnt && mkdir -p /mnt/venv/bin && '
                    f'ln -s {shutil_which("python3")} /mnt/venv/bin/python3 && PATH=/mnt/venv/bin:$PATH sh ns_check.sh\'', env=envw())
    check("namespace run: an interpreter under /mnt is NOT PROBED, not a missing file (R31-F2)", rc == 4
          and out == "NOT PROBED: /mnt/venv/bin/python3 is under /mnt, which this run mounts over", f"rc {rc}: {out!r}")
    rc, out = shell("sh", 'unshare -m sh -c \'mount -t tmpfs none /mnt && mkdir -p /mnt/venv/bin && '
                    f'ln -s {shutil_which("python3")} /mnt/venv/bin/python3 && ln -sfn /mnt/venv "$S/venvlink" && '
                    'PATH="$S/venvlink/bin:$PATH" sh ns_check.sh\'', env=envw())  # R32-F1: a linked directory into /mnt
    check("namespace run: an interpreter reached through a link into /mnt is NOT PROBED (R32-F1)", rc == 4
          and out == f"NOT PROBED: {WORK}/venvlink/bin/python3 is under /mnt, which this run mounts over", f"rc {rc}: {out!r}")
    os.makedirs(os.path.join(WORK, "chainbin"), exist_ok=True)
    if not os.path.lexists(os.path.join(WORK, "chainbin", "python3")):
        os.symlink("/mnt/hop", os.path.join(WORK, "chainbin", "python3"))
    rc, out = shell("sh", 'unshare -m sh -c \'mount -t tmpfs none /mnt && '
                    f'ln -s {shutil_which("python3")} /mnt/hop && PATH="$S/chainbin:$PATH" sh ns_check.sh\'', env=envw())
    check("namespace run: a link chain through /mnt is NOT PROBED (R32-F1, a hop in the middle)", rc == 4
          and out.startswith("NOT PROBED: ") and out.endswith("is under /mnt, which this run mounts over"), f"rc {rc}: {out!r}")
    os.makedirs(os.path.join(WORK, "outside", "bin"), exist_ok=True)
    if not os.path.lexists(os.path.join(WORK, "outside", "bin", "python3")):
        os.symlink(shutil_which("python3"), os.path.join(WORK, "outside", "bin", "python3"))
    rc, out = shell("sh", 'unshare -m sh -c \'mount -t tmpfs none /mnt && ln -s "$S/outside" /mnt/hop && '
                    'ln -sfn /mnt/hop "$S/alias" && PATH="$S/alias/bin:$PATH" sh ns_check.sh\'', env=envw())  # R33-F1
    check("namespace run: a directory link into /mnt that leads back out is NOT PROBED (R33-F1)", rc == 4
          and out == f"NOT PROBED: {WORK}/alias/bin/python3 is under /mnt, which this run mounts over", f"rc {rc}: {out!r}")
    rc, out = shell("sh", 'unshare -m sh -c \'mount -t tmpfs none /mnt && ln -s "$S/outside" /mnt/hop && '
                    'ln -sfn /mnt/hop "$S/jump\n" && ln -sfn "$S/jump\n" "$S/alias2" && PATH="$S/alias2/bin:$PATH" sh ns_check.sh\'',
                    env=envw())  # R34-F1: a link whose target ends in a newline, on the way into /mnt
    check("namespace run: a link target ending in a newline, on the way into /mnt, is NOT PROBED (R34-F1)", rc == 4
          and out == f"NOT PROBED: {WORK}/alias2/bin/python3 is under /mnt, which this run mounts over", f"rc {rc}: {out!r}")
pyl = [l for l in found["ns_check.sh"].splitlines() if l.startswith("py=")]
shimd = os.path.join(WORK, "shimbin")
os.makedirs(shimd, exist_ok=True)
write_text(os.path.join(shimd, "python3"), '#!/bin/sh\nif [ -n "$PYENV_VERSION" ]; then exec /usr/bin/python3.12 "$@"; '
                                                 'else exec /usr/bin/python3.11 "$@"; fi\n')
os.chmod(os.path.join(shimd, "python3"), 0o755)
if len(pyl) == 1 and os.path.exists("/usr/bin/python3.11") and os.path.exists("/usr/bin/python3.12"):
    rc, out = shell("sh", pyl[0] + '\nenv -i PATH=/usr/bin:/bin "$py" -c "import sys; print(sys.version_info[:2])"',
                    env=envw(PATH=f"{shimd}:{os.environ['PATH']}", PYENV_VERSION="3.12"))
    check("namespace run: a version manager's shim resolved to the interpreter itself (BT2-H8)", rc == 0 and out == "(3, 12)",
          repr(out))
else:
    check("namespace run: a version manager's shim resolved to the interpreter itself (BT2-H8)", None,
          f"py= line found {len(pyl)}; python3.11 and 3.12 needed in /usr/bin")
pyline = [l for l in found["ns_check.sh"].splitlines() if '-c "import os; print' in l]  # R70-F2: on its own, not in
if len(pyline) != 1:                                                                  # the branch above
    check("namespace run: the command's status passes through (R70-F2)", False, "its python3 line not found")
elif not ROOT:
    check("namespace run: the command's status passes through (R70-F2)", None, NOT_ROOT)
else:
    write_text(os.path.join(WORK, "ns_fail.sh"), found["ns_check.sh"].replace(
        pyline[0], '  py=$1; set -- -c "raise SystemExit(5)"'))
    rc, out = shell("sh", "sh ns_fail.sh", env=envw())
    if "rc=126" in out and "Permission denied" in out:  # as the namespace run above: that uid cannot reach it
        check("namespace run: the command's status passes through (R70-F2)", None,
              "that uid cannot reach the interpreter under test, as the text says")
    else:
        check("namespace run: the command's status passes through (R70-F2)", rc == 5 and "rc=5" in out, f"rc {rc}: {out!r}")
check("namespace run: nothing left mounted here", open("/proc/self/mountinfo").read().count(" /mnt ") == mounts_before)
NAME_WALL = ("namespace run: the user's files, world-writable or its uid's own, cannot be written, nor /tmp; its tree, TMPDIR, "
             "/dev/shm and /proc can (R101-F1)")
NAME_IPC = "namespace run: an IPC namespace of its own, and a user lookup's failure is the run's, as the text says (FB3-F4, FB3-F5)"
NAME_FD = ("namespace run: no inherited descriptor, its output a file of its own, NO_NEW_PRIVS, so a setuid program gains nothing "
           "(R103-P2-F1, R103-P2-F2)")
WALL = """import multiprocessing, os, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
def can(f):
    try: f(); return True
    except OSError: return False
def put(p): return lambda: open(p, "a").write("x")
print("wall", [can(put(p)) for p in (here + "/open", here + "/own", here + "/a b/new", "/tmp/r101-new")]
      + [can(lambda: open("new", "w")), can(tempfile.TemporaryFile), can(multiprocessing.Lock),
         can(lambda: open("/proc/self/oom_score_adj", "w").write("500")), can(lambda: open("/dev/null", "w").write("x"))])
print("opts", *[l.split()[5] for l in open("/proc/self/mountinfo") if l.split()[4] == here.replace(" ", chr(92) + "040") + "/a" + chr(92) + "040b"])
print("ipc", os.readlink("/proc/self/ns/ipc"))
print("fds", [can(lambda: os.write(n, b"destroyed")) for n in (9, 12)], [os.readlink(f"/proc/self/fd/{i}") for i in range(3)])
print("suid", subprocess.run([here + "/id", "-u"], capture_output=True, text=True).stdout.strip() == str(os.getuid()) != "0")
"""
if not ROOT or len(pyline) != 1:
    for name in (NAME_WALL, NAME_IPC, NAME_FD):
        check(name, None if not ROOT else False, NOT_ROOT if not ROOT else "its python3 line not found")
else:  # outside the scratch directory, where any uid can go: a directory of /tmp, removed after
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="r101.") as d101:
        os.chmod(d101, 0o755)
        write_text(os.path.join(d101, "wall.py"), WALL)
        for f101 in ("open", "own", "fd"):
            write_text(os.path.join(d101, f101), "mine")
        os.chmod(os.path.join(d101, "open"), 0o666)
        shutil.copyfile(shutil_which("id", path="/usr/bin:/bin"), os.path.join(d101, "id"))
        os.chmod(os.path.join(d101, "id"), 0o4755)
        os.mkdir(os.path.join(d101, "a b"))  # a mount whose name holds a space, with options of its own to keep
        write_text(os.path.join(WORK, "ns_wall.sh"), found["ns_check.sh"].replace(pyline[0], f'  py=$1; set -- {d101}/wall.py'))
        rc, out = shell("bash", f'unshare -m bash -c \'mount -t tmpfs -o nosuid,noexec,mode=1777 none "{d101}/a b" && '
                        f'chown 47113 {d101}/own && exec 12>>{d101}/fd && bash ns_wall.sh 9>>{d101}/fd\'', env=envw())
        said = dict(l.split(" ", 1) for l in out.splitlines() if " " in l)
        rec101, mine = " ".join(text["recipes"].split()), [read_text(os.path.join(d101, f)) for f in ("open", "own", "fd")]
        unreached = "that uid cannot reach the interpreter under test, as the text says" if "rc=126" in out and "Permission denied" in out else ""
        for name, ok in ((NAME_WALL, said.get("wall") == str([False] * 4 + [True] * 5) and {"ro", "nosuid", "noexec"} <= set(said.get("opts", "").split(","))
                          and mine[:2] == ["mine"] * 2 and "A PID and mount namespace is not a sandbox" in rec101),
                         (NAME_IPC, said.get("ipc", "").startswith("ipc:[") and said["ipc"] != os.readlink("/proc/self/ns/ipc")
                          and "`getpass.getuser()` and `pwd.getpwuid()`): that is the run's doing" in rec101),
                         (NAME_FD, said.get("fds") == f"[False, False] {['/dev/null', '/mnt/out', '/mnt/out']}" and said.get("suid") == "True"
                          and mine[2] == "mine" and "needs `--no-new-privs` taken out" in rec101)):
            check(name, None if unreached else ok, unreached or f"rc {rc}: {out!r}")
NAME_LEFT = "namespace run: a mount left writable stops it, one covered by another does not (R101-F1)"
if not ROOT:
    check(NAME_LEFT, None, NOT_ROOT)
else:  # two mounts of its own: one covered, and the same one uncovered and passed over by the loop
    lw = tempfile.mkdtemp(prefix="left.", dir=WORK)
    write_text(os.path.join(lw, "pass.sh"), found["ns_check.sh"].replace('case $point in "$3"', f'case $point in {lw}/m/deep) continue ;; "$3"'))
    two = 'mkdir -p "$L/m" && mount -t tmpfs none "$L/m" && mkdir "$L/m/deep" && mount -t tmpfs none "$L/m/deep"'
    got = [shell("sh", f"unshare -m sh -c '{two} {more} && sh {script}'", env=envw(L=lw)) for more, script in (
        ("", "ns_check.sh"), ('&& mount -t tmpfs none "$L/m"', "ns_check.sh"), ("", f"{lw}/pass.sh"), ('&& mount -t tmpfs none "$L/m"', f"{lw}/pass.sh"))]
    reach = [0, 0, 4, 0] if not any("rc=126" in o for _, o in got) else [126, 126, 4, 126]
    check(NAME_LEFT, [c for c, _ in got] == reach and f"{lw}/m/deep' can still be written" in got[2][1], str(got))
NAME_OWN = "namespace run: files an earlier probe left mounted or hard-linked under S keep their owner (R97-F1)"
NAME_SNAP = "namespace run: SNAP is unpacked as the run's uid, its files its own; one it cannot read is NOT PROBED (R97-F1)"
if not ROOT:
    for name in (NAME_OWN, NAME_SNAP, "namespace run: nothing inherited runs first: not tar's options, Python's startup module or bash's file (R104-P2-F1, R104-P2-F2)",
                 "namespace run: a venv's startup code does not run as root, and a uid in use as a real one alone is not taken (R105-P2-F1, R105-P2-F3)",
                 "namespace run: a process name cut inside a letter does not stop the search for a uid (FB7-F1)"):
        check(name, None, NOT_ROOT)
else:
    d97 = tempfile.mkdtemp(prefix="r97.", dir=WORK)
    for sub in ("s/u/tree/m", "outside", "repo"):
        os.makedirs(os.path.join(d97, sub))
    for f97 in ("outside/file", "repo/object"):
        write_text(os.path.join(d97, f97), "theirs\n")
    os.link(os.path.join(d97, "repo/object"), os.path.join(d97, "s/u/tree/object"))  # as a local git clone links them
    rc, out = shell("sh", 'unshare -m sh -c \'mount --bind "$D/outside" "$S/u/tree/m" && sh ns_check.sh\'',
                    env=envw(S=os.path.join(d97, "s"), D=d97))
    owners = [os.stat(os.path.join(d97, p)).st_uid for p in ("outside", "outside/file", "repo/object")]
    ran = rc == 0 or ("rc=126" in out and "Permission denied" in out)  # as above: that uid cannot reach the interpreter
    check(NAME_OWN, ran and owners == [0, 0, 0], f"rc {rc}, owners {owners}: {out!r}")
    with tarfile.open(os.path.join(d97, "snap.tar"), "w") as tar97:
        tar97.add(os.path.join(d97, "repo"), arcname="pkg")
    write_text(os.path.join(WORK, "ns_snap.sh"), found["ns_check.sh"].replace(pyline[0] if len(pyline) == 1 else "\0",
               '  py=$1; set -- -c "import os; print(open(\\"pkg/object\\").read().strip(), os.stat(\\"pkg/object\\").st_uid, '
               'open(\\"new\\", \\"w\\").close())"'))
    NAME_ROOT = "namespace run: nothing inherited runs first: not tar's options, Python's startup module or bash's file (R104-P2-F1, R104-P2-F2)"
    os.mkdir(os.path.join(d97, "s2"))
    os.mkdir(os.path.join(d97, "pp"))
    write_text(os.path.join(d97, "pp", "sitecustomize.py"), f"open({os.path.join(d97, 'ran-python')!r}, 'a').write('x')")
    write_text(os.path.join(d97, "be.sh"), f"echo x >> {d97}/ran-bash\n")
    rc, out = shell("sh", "sh ns_check.sh", env=envw(SNAP=os.path.join(d97, "snap.tar"), S=os.path.join(d97, "s2"), PYTHONPATH=os.path.join(d97, "pp"),
                    BASH_ENV=os.path.join(d97, "be.sh"), TAR_OPTIONS="--checkpoint=1 --checkpoint-action=exec='touch ran-tar'"))
    tree = [f for u in os.listdir(os.path.join(d97, "s2")) for f in os.listdir(os.path.join(d97, "s2", u, "tree"))]
    ran = [f for f in os.listdir(d97) if f.startswith("ran-")] + [f for f in tree if f.startswith("ran-")]
    check(NAME_ROOT, ran == [] and tree == ["pkg"], f"rc {rc}, ran {ran}, tree {tree}: {out!r}")
    NAME_VENV = "namespace run: a venv's startup code does not run as root, and a uid in use as a real one alone is not taken (R105-P2-F1, R105-P2-F3)"
    v105 = os.path.join(d97, "venv")
    real = run(["python3", "-I", "-c", "import os, sys; print(os.path.realpath(sys.executable), *sys.version_info[:2])"])[1].split()
    sp = f"lib/python{real[1]}.{real[2]}/site-packages"
    os.makedirs(os.path.join(v105, sp))
    os.mkdir(os.path.join(v105, "bin"))
    os.symlink(real[0], os.path.join(v105, "bin", "python3"))
    write_text(os.path.join(v105, "pyvenv.cfg"), f"home = {os.path.dirname(real[0])}\n")
    write_text(os.path.join(v105, sp, "zz.pth"), f"import os; os.getuid() or open({os.path.join(d97, 'ran-pth')!r}, 'a').write('x')\n")
    run([os.path.join(v105, "bin", "python3"), "-I", "-c", "pass"])  # the control: with -I alone it runs, as root
    control = os.path.exists(os.path.join(d97, "ran-pth"))
    if control:
        os.remove(os.path.join(d97, "ran-pth"))
    shell("sh", "sh ns_check.sh", env=envw(PATH=os.path.join(v105, "bin") + ":" + (os.environ.get("PATH") or "/usr/bin:/bin")))
    held105 = subprocess.Popen(["setpriv", "--ruid=47113", "--euid=0", "sleep", "20"], stdin=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if "\nUid:\t47113\t0" in read_text(f"/proc/{held105.pid}/status"):
                break
            time.sleep(0.1)
        rc, out = shell("sh", "sh ns_check.sh", env=envw())
    finally:
        held105.kill()
        held105.wait()
    free = "rc=126" in out and "Permission denied" in out
    cut106 = os.fsencode(d97) + b"/" + b"".join(bytes([0xD1, 0x80]) if c == "r" else bytes([0xD0, 0xB5]) for c in "rererere") + b".sh"
    with open(cut106, "wb") as f:  # Cyrillic, in bytes: a locale of ASCII cannot say it; the kernel cuts the name at 15 bytes, inside a letter
        f.write(b"#!/bin/sh\nsleep 20\n")
    os.chmod(cut106, 0o755)
    slow = subprocess.Popen([cut106], stdin=subprocess.DEVNULL, start_new_session=True)
    try:
        time.sleep(0.3)
        with open(f"/proc/{slow.pid}/status", "rb") as f:
            name106 = f.readline()
        rc106, out106 = shell("sh", "sh ns_check.sh", env=envw())
    finally:
        os.killpg(slow.pid, 9)
        slow.wait()
    check("namespace run: a process name cut inside a letter does not stop the search for a uid (FB7-F1)",
          len(name106.rstrip()) == 21 and name106.rstrip()[-1] in (0xD0, 0xD1) and "UnicodeDecodeError" not in out106 and ("rc=0" in out106 or "rc=126" in out106), f"{name106!r} {out106!r}")
    check(NAME_VENV, control and not os.path.exists(os.path.join(d97, "ran-pth")) and (free or re.search(r"^uid (?!47113 )\d+ ", out, re.M) is not None),
          f"control {control}, ran {os.path.exists(os.path.join(d97, 'ran-pth'))}: {out!r}")
    got = [shell("sh", "sh ns_snap.sh", env=envw(SNAP=os.path.join(d97, n))) for n in ("snap.tar", "no-such.tar")]
    if "rc=126" in got[0][1] and "Permission denied" in got[0][1]:
        check(NAME_SNAP, None, "that uid cannot reach the interpreter under test, as the text says")
    else:
        check(NAME_SNAP, got[0][0] == 0 and None is not re.fullmatch(r"theirs (\d+) None\nrc=0", got[0][1])
              and int(got[0][1].split()[1]) not in accounts and got[1][0] == 4
              and "NOT PROBED: cannot read " in got[1][1] and "rc=" not in got[1][1], str(got))

# compare_runs
rec = {"a": "case\tpassed\tOK\tnone\nother\tfailed\tassertion\tnone\n"}
rec.update(same=rec["a"], changed="case\tfailed\tassertion\tnone\nother\tfailed\tassertion\tnone\n",
           missing="case\tpassed\tOK\tnone\n", dup="case\tfailed\tx\tnone\ncase\tpassed\tOK\tnone\nother\tfailed\tassertion\tnone\n",
           short="case\tpassed\tOK\n", badout="case\tok\tOK\tnone\n", tabs=rec["a"] + "\t\t\t\n", spaces=rec["a"] + "   \n",
           blank="case\tpassed\tOK\tnone\n\nother\tfailed\tassertion\tnone\n")
for n, t in rec.items():
    write_text(os.path.join(WORK, f"{n}.tsv"), t)
want = dict(same=0, changed=1, missing=1, dup=2, short=2, badout=2, tabs=2, spaces=2, blank=0)
got = {n: run(["python3", "-I", "compare_runs.py", "a.tsv", f"{n}.tsv"])[0] for n in want}
check("compare_runs exit codes", got == want, " ".join(f"{n}={c}" for n, c in got.items()))
write_text(os.path.join(WORK, "r1.tsv"), "case\tskipped\trequired command unavailable: git\tnone\n")  # R11-F2
write_text(os.path.join(WORK, "r2.tsv"), "case\tskipped\trequired command unavailable: unshare\tnone\n")
rc, out = run(["python3", "-I", "compare_runs.py", "r1.tsv", "r2.tsv"])
check("compare_runs: two reasons with the same first words differ, and the text records the whole reason",
      rc == 1 and "1 changed" in out and "the reason's whole text" in text["recipes"]
      and "first words, and" not in text["recipes"], f"rc {rc}: {out}")
cr = {"cr_in.tsv": "case\tskipped\tA\rB\tnone\n", "cr_end.tsv": "case\tskipped\tA\tnone\r\n",  # R12-F2
      "cr_esc1.tsv": "case\tskipped\tA\\rB\tnone\n", "cr_esc2.tsv": "case\tskipped\tA\\rC\tnone\n",
      "u1.tsv": "case\tskipped\tna\u00efve: git\tnone\n", "u2.tsv": "case\tskipped\tna\u00efve: unshare\tnone\n",
      "plain.tsv": "case\tskipped\tA\tnone\n"}
for n, body in cr.items():
    open(os.path.join(WORK, n), "w", encoding="utf-8", newline="").write(body)
C = dict(os.environ, LC_ALL="C", PYTHONUTF8="0")
got = [run(["python3", "-I", "compare_runs.py", a, b], env=C)[0] for a, b in (
    ("plain.tsv", "cr_in.tsv"), ("plain.tsv", "cr_end.tsv"), ("cr_esc1.tsv", "cr_esc2.tsv"), ("u1.tsv", "u1.tsv"),
    ("u1.tsv", "u2.tsv"))]
check("compare_runs: a raw carriage return refused, an escaped one compared, UTF-8 under the C locale",
      got == [2, 2, 1, 0, 1] and "`\\r`" in text["recipes"], str(got))
esc = {"q.tsv": "x\tpassed\tbad\\q\t\n", "lone.tsv": "x\tpassed\tbad\\\t\n",  # R20-F1: an unknown escape, a lone one
       "ok.tsv": "x\tpassed\ta\\\\b\\tc\\nd\\re\t\n"}
for n, body in esc.items():
    open(os.path.join(WORK, n), "w", newline="").write(body)
got = [run(["python3", "-I", "compare_runs.py", n, n])[0] for n in esc]
check("compare_runs: an unknown escape or a lone backslash refused, the four escapes accepted", got == [2, 2, 0], str(got))
why83 = {"sk-empty.tsv": "x\tskipped\t\tnone\n", "sk-blank.tsv": "x\tskipped\t \\t \tnone\n",  # R83-F2: a skip says why
         "sk-ok.tsv": "x\tskipped\tmissing git\tnone\n", "pass-empty.tsv": "x\tpassed\t\tnone\n"}
for n, body in why83.items():
    open(os.path.join(WORK, n), "w", newline="").write(body)
got = [run(["python3", "-I", "compare_runs.py", a, b])[0] for a, b in (
    ("sk-empty.tsv", "sk-empty.tsv"), ("sk-blank.tsv", "sk-blank.tsv"), ("sk-ok.tsv", "sk-empty.tsv"),
    ("sk-empty.tsv", "sk-ok.tsv"), ("sk-ok.tsv", "sk-ok.tsv"), ("pass-empty.tsv", "pass-empty.tsv"))]
check("compare_runs: a skipped run with no reason is refused, in either file; a passed one may have none (R83-F2)",
      got == [2, 2, 2, 2, 0, 0] and "a skipped run whose reason is empty or only blanks" in
      " ".join(text["recipes"].split()), str(got))


fisher = [b for _, b in blocks if "from math import comb" in b]  # R98-F1: run as written, then with other counts
want98 = {"20 30 10 30": "0.0097 weakened", "2 3 1 3": "0.5 not shown", "3 3 0 3": "0.05 weakened", "0 30 0 30": "1.0 not shown", "10 30 20 30": "0.9979 not shown",
          "20 30 18 30": "0.3946 not shown"}
got = {c: shell("sh", fisher[0].replace("20 30 10 30", c)) for c in want98} if len(fisher) == 1 else {}


def by_draws(a, n, b, m):  # the same chance, counted over every way the runs that had the check can fall
    ways = [sum(i >= n for i in w) <= b for w in itertools.combinations(range(n + m), a + b)]
    return f"{round(sum(ways) / len(ways), 4)} {'weakened' if 20 * sum(ways) <= len(ways) else 'not shown'}"  # R104-P3-F1


small = [(a, 4, b, 5) for a in range(5) for b in range(6)]
off98 = [c for c in small if not fisher or shell("sh", fisher[0].replace("20 30 10 30", " ".join(map(str, c)))) != (0, by_draws(*c))]
flat98 = " ".join(text["SKILL.md"].split())
check("intermittent execution: a rerun does not clear a check that runs less often; its counts compared as written (R98-F1)",
      got == {c: (0, v) for c, v in want98.items()} and off98 == [] and "only if all three runs lack it" not in flat98
      and "whether or not the gate's own run executed the check" in flat98 and "two reruns" not in flat98,
      f"{len(fisher)} recipe; {got}; {len(small)} small tables, wrong: {off98[:3]}")



def fell(a, b, n, seen={}):  # the recipe's test, for N runs of each: 0 no fall, 1 a fall it calls weakened, 2 unresolved
    if (a, b, n) not in seen:
        chance = sum(math.comb(n, k) * math.comb(n, a + b - k) for k in range(b + 1) if k <= a + b) / math.comb(2 * n, a + b)
        seen[a, b, n] = 0 if b >= a else 1 if chance <= 0.05 else 2
    return seen[a, b, n]


def outcomes(u, f):  # the exact chance of each outcome, 30 runs of each and one extension, for true rates U and F
    pu, pf = ([math.comb(30, k) * r ** k * (1 - r) ** (30 - k) for k in range(31)] for r in (u, f))
    out, open_u = [0.0, 0.0, 0.0], {}
    for a, b in itertools.product(range(31), repeat=2):
        if fell(a, b, 30) == 2:
            open_u[a, b] = pu[a] * pf[b]
        else:
            out[fell(a, b, 30)] += pu[a] * pf[b]
    for (a, b), chance in open_u.items():
        if chance > 1e-7:
            for c, d in itertools.product(range(31), repeat=2):
                out[fell(a + c, b + d, 60)] += chance * pu[c] * pf[d]
    return out


found99 = [outcomes(u, f)[1] for u, f in ((0.9, 0.5), (2 / 3, 1 / 3), (0.5, 0.4))]  # said: over 0.95 twice, about 0.3
same99 = [outcomes(u, u)[1:] for u in (1 / 3, 2 / 3, 0.9)]  # said: about 1 in 20 called weakened, 1 in 4 unresolved
rec99 = " ".join(text["recipes"].split())
check("intermittent execution: compared for every fix, unresolved is not retained, and its rates are those the text gives "
      "(R99-F1..F3)", min(found99[:2]) > 0.95 and 0.25 < found99[2] < 0.35
      and all(0.03 < w < 0.06 and 0.2 < o < 0.3 for w, o in same99)
      and "for each fix before it is retained, and for the final state" in flat98
      and "do not retain the fix, or accept the final state, without the user's decision" in flat98
      and "one left unresolved is not retained without the user's decision" in flat98 and "is not chance" not in rec99
      and "missing there too, it is intermittent" in flat98 and "That is evidence that the check runs less often, not proof" in rec99,
      f"found {[round(x, 3) for x in found99]}; unchanged, (weakened, unresolved) {[[round(x, 3) for x in y] for y in same99]}")


check("intermittent execution: listed from the sources too, complete sets, what decides kept, an outcome unattended "
      "(R100-F1..F3, FB-F3)", round(0.9 ** 3, 2) == 0.73 and all(x in flat98 for x in (
          "a check that runs 9 times in 10 is in all three of them 73% of the time",
          "List these from the gate's own sources", "and again from each fix's diff",
          "Compare only complete sets: finish one that was cut short first",
          "Use the smallest command that keeps what decides whether the check runs",
          "or the full gate where that is not known", "leave the fix out and keep it as a patch with the report",
          "report the gate as INCONCLUSIVE, with the counts, and revert nothing for that alone")))
for n, body in {"cnt.tsv": rec["a"], "cut.tsv": rec["missing"]}.items():
    write_text(os.path.join(WORK, n), body)
got = [run(["python3", "-I", "compare_runs.py", *a])[0] for a in (
    ("cnt.tsv", "cnt.tsv", "2"), ("cut.tsv", "cnt.tsv"), ("cut.tsv", "cnt.tsv", "2"), ("cnt.tsv", "cnt.tsv", "x"),
    ("cnt.tsv", "cnt.tsv", ""), ("cnt.tsv", "cnt.tsv", "2", "2"), ("cnt.tsv", "changed.tsv", "2"), ("cnt.tsv", "cnt.tsv", "1" * 5000))]
check("compare_runs: an OLD cut short at a line's end is refused when COUNT is given, and a COUNT too long for a number (FB-F11, R101-F3, FB2-F5)",
      got == [0, 0, 2, 2, 2, 2, 1, 2], str(got))
hand = [b for _, b in blocks if '"$S/review.diff"' in b]
d100 = tempfile.mkdtemp(prefix="hand.", dir=WORK)  # FB-F4: the hand-off as written, and with a directory left out
GC = "git -c user.name=x -c user.email=x@x -c commit.gpgsign=false commit -q"
rc, out = shell("sh", f"git init -q clone && cd clone && mkdir -p research/break-tests src && echo a > src/a && git add . && {GC} -m 1 && "
                f"echo b >> src/a && echo H1 > research/break-tests/inventory.md && git add . && {GC} -m 2", cwd=d100)
got = []
for i, body in enumerate((hand[0], hand[0].replace("set -- .  #", "set -- . ':(exclude)research/break-tests'  #")) if len(hand) == 1 else ()):
    os.makedirs(os.path.join(d100, f"s{i}"))
    os.symlink("../clone", os.path.join(d100, f"s{i}", "clone"))
    h_rc, h_out = shell("sh", "BASE_SHA=$(git -C $S/clone rev-parse HEAD~1) HEAD_SHA=$(git -C $S/clone rev-parse HEAD)\n" + body,
                        env=envw(S=os.path.join(d100, f"s{i}")))
    tree = sorted(os.path.relpath(os.path.join(p, f), os.path.join(d100, f"s{i}", "review"))
                  for p, _, fs in os.walk(os.path.join(d100, f"s{i}", "review")) for f in fs)
    diff = read_text(os.path.join(d100, f"s{i}", "review.diff"))
    got.append((h_rc, tree, "src/a" in diff, "inventory" in diff))
check("hand-off: the kept counterexamples are left out of the snapshot and the diff when named (FB-F4)",
      got == [(0, ["research/break-tests/inventory.md", "src/a"], True, True), (0, ["src/a"], True, False)]
      and "the kept counterexamples with their inventory (step 5) and earlier break-test reports, and name the directories left out" in flat98 and "Commit them on a branch of their own" in flat98, f"{out!r} {got}")
lay = [b for _, b in blocks if "mkclone() {" in b] + [b for _, b in blocks if "mkclone fix/clone &&" in b] \
    + [b for _, b in blocks if "--no-write-fetch-head" in b] + [b for _, b in blocks if "mkclone probe/clone &&" in b]
got, dl = [], os.path.join(d100, "layout")
FILL = 'S= CHECKOUT=; S="/path/to/scratch" CHECKOUT="/path/to/checkout"'
if len(lay) == 4 and FILL + " " not in lay[0]:  # never run it with the example's own paths
    lay = []
os.makedirs(dl)


def checkout_state():  # each file of the user's repository, its mode and sum: not its objects, nor the branches handed over
    said = {}
    for p, _, fs in os.walk(os.path.join(dl, "co")):
        for f in fs:
            q = os.path.relpath(os.path.join(p, f), os.path.join(dl, "co"))
            if not q.startswith(".git/objects/") and "refs/heads/break-test/" not in q:
                with open(os.path.join(dl, "co", q), "rb") as o:
                    said[q] = (os.lstat(os.path.join(dl, "co", q)).st_mode, hashlib.sha256(o.read()).hexdigest())
    return said


if len(lay) == 4:
    helper = lay[0].replace(FILL + " ", ": ").replace("S=/path/to/scratch CHECKOUT=/path/to/checkout ", ": ").replace(
        "HEAD_SHA=FULL_COMMIT_ID B=break-test/YYYY-MM-DD ", 'HEAD_SHA=${HEAD_SHA:-$(git -C "$CHECKOUT" rev-parse HEAD)} B=break-test/gate ')
    envl = envw(S=dl, CHECKOUT=os.path.join(dl, "co"), HOME=os.path.join(dl, "home"), GIT_CONFIG_NOSYSTEM="1", NC="commit -q --no-verify")
    envl.pop("TMPDIR", None)
    # a global hooks directory, the checkout's too, with a hook that says when it ran; a pull request's branch, not the one out
    shell("sh", 'mkdir home ghooks && git config --global core.hooksPath "$S/ghooks" && git init -q co && cd co && git config user.name U && '
                'git config user.email u@u && git config http.x.extraheader secret && echo a > f && ln -s f in && git add . && git $NC -m 1 && '
                'git switch -q -c pr && git $NC --allow-empty -m pr && git switch -q - && echo dirty >> f && '
                'printf "#!/bin/sh\\necho ran >> %s/ran\\n" "$S" > "$S/ghooks/reference-transaction" && chmod +x "$S/ghooks/reference-transaction"', env=envl, cwd=dl)
    before, ran = checkout_state(), os.path.join(dl, "ran")

    def step(body):
        rc, out = shell("sh", body, env=envl, cwd=dl)
        with open(os.path.join(dl, "ghooks", "reference-transaction"), encoding="utf-8") as o:
            return (rc != 0, checkout_state() == before and "echo ran" in o.read() and not os.path.exists(ran))
    fix = lambda n: (helper + f'cd "$S/fix/clone" && echo "exit 0" > "$(git rev-parse --git-path hooks)/reference-transaction" && git config x.y z && '
                     f'echo {n} > g && git add g && git $NC -m {n} && B=$(git branch --show-current)\n' + lay[2])
    got = [step(helper + lay[3]), step("HEAD_SHA=$(git -C co rev-parse pr)\n" + helper + lay[1]), step(fix("one")), step(fix("two")),
           step('cd "$S/fix/clone" && ! git push -q origin HEAD 2> /dev/null'),
           step(helper + 'cd "$S/fix/clone" && B=$(git branch --show-current) && git $NC --amend -m other && ' + lay[2])]
    subjects = shell("sh", "git -C co log --format=%s,%an $(git -C co branch --list 'break-test/*' --format='%(refname:short)')", cwd=dl)[1].split()
    got += [subjects, shell("sh", "find co fix probe node22 autocrlf -type f -links +1", cwd=dl)[1]]
    # its own hooks path only where one was set; no user.name to copy is not a failure
    got.append(shell("sh", 'git config --global --unset core.hooksPath; git -C co config --unset user.name; mkdir -m 700 s2; S=$S/s2\n' + helper
                     + 'mkclone plain && git -C "$S/plain" config core.hooksPath; ' + lay[1] + 'echo "rc $?"', env=envl, cwd=dl)[1].splitlines()[-1:])
    # FB5-F2: git's own location variables, inherited; then alternates, a hook from a template, and no python3
    was = checkout_state()
    env2 = dict(envl, GIT_DIR=os.path.join(dl, "co", ".git"), GIT_INDEX_FILE=os.path.join(dl, "co", ".git", "index"))
    rc, out = shell("sh", "mkdir s4; S=$S/s4\n" + helper + lay[3] + lay[1], env=env2, cwd=dl)
    more = [rc, checkout_state() == was]
    one = lambda n, pre: shell("sh", f'mkdir -m 700 {n}; {pre}; S=$S/{n}; HEAD_SHA=$(git -C co rev-parse pr)\n' + helper
                               + 'mkclone one 2> /dev/null; echo "rc $?"; ls "$S/one/.git/objects/info/alternates" 2> /dev/null', env=envl, cwd=dl)[1].splitlines()
    more += [one("s5", "git clone -q --shared co shared; CHECKOUT=$PWD/shared"),
             one("s6", 'mkdir -p tpl/hooks; ln -s "$PWD/ghooks/reference-transaction" tpl/hooks/pre-commit; git config --global init.templateDir "$PWD/tpl"'),
             one("s7", "git config --global --unset init.templateDir; mkdir bin; for t in git sh find readlink mkdir mv ls sort cksum awk date mktemp chmod; do "
                       'ln -s "$(command -v $t)" bin/; done; PATH=$PWD/bin')]
    # FB6: a link to what is not built yet, a loop, another name for origin; a failed clone's status; no branch name to hand over
    rc, out = shell("sh", "git clone -q --no-hardlinks co dang; cd dang; git switch -q -c d; mkdir inc; ln -s ../build/gen/x.h inc/x.h; ln -s l1 l2; ln -s l2 l1; "
                    "git add .; git -c user.name=U $NC -m d; cd ..; git config --global clone.defaultRemoteName up; mkdir s9; S=$S/s9 CHECKOUT=$PWD/dang\n" + helper
                    + 'mkclone one; echo "one $?"; git config --global --unset clone.defaultRemoteName\n' + lay[3] + 'echo "all $?"\n' + lay[3] + 'echo "again $?"', env=envl, cwd=dl)
    six = [[l for l in out.splitlines() if re.fullmatch(r"(one|all|again) \d", l)]]
    rc, out = shell("sh", helper + "unset B\n" + lay[2], env=envl, cwd=dl)
    six.append(rc != 0 and "B" in out)
    # FB7-F2: the final clone's line, from the text, and a clone made after it in the same shell; then with no such branch
    line = [None, final[0]] if (final := [b for _, b in blocks if "mkclone clone-final" in b]) else None
    rc, out = shell("sh", "mkdir s10; git -C co branch -q break-test/fin pr; S=$S/s10\n" + helper + "B=break-test/fin\n" + (line[1] if line else "false")
                    + '\nmkclone later; echo "$(git -C "$S/clone-final/clone" log -1 --format=%s) $(git -C "$S/later" log -1 --format=%s)"; B=none; mv "$S/clone-final" "$S/first"\n'
                    + (line[1] if line else "true") + 'echo "none $?"; ls "$S"; git -C co branch -q -D break-test/fin', env=envl, cwd=dl)
    six.append([l for l in out.splitlines() if l in ("pr 1", "none 1", "clone-final")])
    links = shell("sh", 'cd co && git config user.name U && ln -s "$PWD/f" abs && ln -s ../ran up && ln -s abs twice && git add . && git $NC -m links && cd .. && mkdir s3 && S=$S/s3\n'
                  + helper + 'mkclone bad; echo "rc $?"', env=envl, cwd=dl)[1].splitlines()
    got.append(([l for l in links if l.startswith("rc ")], sorted(l.split()[2] for l in links if l.startswith("LEADS OUT: "))))
    # the links are at the pinned head alone, which is not out; the rejected clone is not where a later step looks
    rc, out = shell("sh", "git -C co stash -q; HEAD_SHA=$(git -C co rev-parse HEAD); git -C co switch -q pr; mkdir s8; S=$S/s8\n" + helper + lay[1], env=envl, cwd=dl)
    more += [rc != 0 and "LEADS OUT: ./abs" in out, sorted(n.split(".")[0:2] for n in os.listdir(os.path.join(dl, "s8")) if n.startswith("fix"))]
else:
    more, six = [], []
check("session layout: a link to what is not built yet, another name for origin, STOP's status, no branch name (R105-P1-F1, FB6-F1, FB6-F2, "
      "FB6-F4, FB6-F5)", six[:2] == [["one 0", "all 0", "again 1"], True] and "HEAD_SHA=FULL_COMMIT_ID B=break-test/YYYY-MM-DD " in "".join(lay), str(six))
check("session layout: fixes are made in a clone and handed over; the checkout's files, hooks and configuration stay as they were "
      "(FB-F1, FB2-F1, FB3-F1..F3, FB3-F6, R102-F1, R102-F2)",
      got[:6] == [(False, True)] * 5 + [(True, True)] and got[7:8] == [""] and "No setup, install or build step runs there" in flat98
      and "Not a git worktree" in flat98 and "--local --list" not in flat98 and "in a fresh clone of the fix branch" in flat98, str(got))
check("session layout: from the head under test, no hook run, a global hooks directory not shared, no user.name, a link that leads out "
      "(R103-P1-F1, R103-P1-F2, FB4-F2, FB4-F5..F7)", got[6:7] == [["two,U", "one,U", "pr,U", "1,U"]]
      and got[8:] == [["rc 0"], (["rc 1"], ["./abs", "./twice", "./up"])] and "--no-auto-maintenance" in "".join(lay)
      and "with the recipe's `mkclone`, not a plain `git clone`" in flat98 and "A clone is not a sandbox" in flat98, str(got))
check("session layout: git's inherited variables cleared, no alternates, a template's hook, no python3, the links at the pinned head, a "
      "rejected clone out of the way (R104-P1-F1..F3, FB5-F1..F5)", more == [0, True, ["rc 0"], ["rc 0"], ["rc 0"], True, [["fix", "rejected"]]], str(more))
check("session layout: the final gate's clone is of the fix branch, and later ones still of the head under test (FB7-F2)",
      six[2:] == [["pr 1", "none 1"]], str(six[2:]))
few = shell("sh", fisher[0].replace("20 30 10 30", "31 30 0 30")) if len(fisher) == 1 else (0, "")
os.makedirs(os.path.join(WORK, "allow"), exist_ok=True)
write_text(os.path.join(WORK, "allow", "errno0.py"), found["errno0.py"].replace("0x00050000", "0x7FFF0000"))  # it answers nothing
allow = [shell("sh", "sh errno0_check.sh", env=envw(S=d)) for d in (os.path.join(WORK, "allow"), WORK)]
check("errno0 check: a filter that does not answer is exit 1; the count comparison: impossible counts are refused (R105-P2-F4, R105-P3-F3)",
      few[0] == 1 and "not counts" in few[1] and "weakened" not in few[1] and allow[0][0] == 1
      and "the filter did not answer as it should" in allow[0][1] and allow[1][0] == 0, f"{few} {allow}")
check("text: a clone half made, global filters, the first run here, a whole comparison's length, the diff, a descriptor, other bytes "
      "(R105-P1-F2..F5, R105-P2-F5, R105-P3-F1, R105-P3-F4, FB6-F3, FB6-F6)", all(x in flat98 for x in (
          "The first run on this machine of a project the user has not run here before", "or comparison of counts taken as a whole (section 2)",
          "leaves the check unresolved (step 4)", "leave out, of the files and of the diff alike,")) and all(x in rec99 for x in (
          "is there already, checked or not: remove it first", "A filter that the user's global git configuration names", "env -u TAR_OPTIONS tar",
          "through a descriptor of its directory opened before hide.sh started", "Bytes that are not UTF-8 are kept and compared as they are"))
      and "`setpriv` for `SNAP`" not in rec99)
sub106 = tempfile.mkdtemp(prefix="subst.", dir=d100)
rc, out = shell("sh", "git init -q clone && cd clone && mkdir d && printf 'v export-subst\\nq export-ignore\\n' > .gitattributes && echo '$Format:%s$' | tee v > d/v && "
                f"echo q | tee q > d/q && git add . && {GC} -m base && echo x > y && git add y && {GC} -m title-of-the-fix", cwd=sub106)
rc, out = shell("sh", "BASE_SHA=HEAD~1 HEAD_SHA=HEAD\n" + (hand[0] if len(hand) == 1 else "false"), env=envw(S=sub106))
got106 = {os.path.relpath(os.path.join(p, f), os.path.join(sub106, "review")): read_text(os.path.join(p, f))
          for p, _, fs in os.walk(os.path.join(sub106, "review")) for f in fs}
check("hand-off: every file as committed, whatever its export attributes say (R106-P2-F3)", rc == 0 and {k: v for k, v in got106.items() if k != ".gitattributes"}
      == {"v": "$Format:%s$\n", "d/v": "$Format:%s$\n", "q": "q\n", "d/q": "q\n", "y": "x\n"}, f"rc {rc}: {out!r} {got106}")
check("text: the user asked before changed scripts run, links looked at again, what root runs, a clone that holds commits "
      "(R106-P1-F1, R106-P1-F2, R106-P2-F1, FB7-F3)", "So too the first run of a change to those scripts, or to what they run, that the user has not seen" in flat98
      and all(x in rec99 for x in ("or turn a directory that a link leads to into a link of its own", "not a wrapper from the project under test",
                                   "remove it first, unless it holds commits not handed over", "goes back to that clone with `cd`, not with `mkclone`")))
ROOTS = lambda: (sorted(os.listdir("/")), sorted(os.listdir("/info")) if os.path.isdir("/info") else None,
                 os.path.getsize("/info/attributes") if os.path.isfile("/info/attributes") else None)
bad, roots = tempfile.mkdtemp(prefix="bad.", dir=d100), ROOTS()  # FB8-F1: no clone at all; not run where the text would write in /
bad104 = shell("sh", "BASE_SHA=x HEAD_SHA=no-such-commit CHECKOUT=\n" + hand[0], env=envw(S=bad)) if len(hand) == 1 and "--absolute-git-dir)/info" not in hand[0] else (0, "not run")
none108 = bad104[0] != 0 and os.listdir(bad) == [] and ROOTS() == roots
rel104 = run(["sh", f"{WORK}/hide.sh", "unshare", "true"], env=envw(S="rel"))
check("hand-off: a failed snapshot is said, status not 0; hide.sh: a relative S is NOT PROBED (R104-P2-F4, R104-P3-F3)", bad104[0] != 0
      and "NO HAND-OFF: " in bad104[1] and rel104[0] == 4 and "not set to an absolute path" in rel104[1], f"{bad104} {rel104}")
check("text: the user agrees before a gate in the checkout, an unrun probe is no finding, the free uid, sh for hide.sh, configured hooks "
      "(R104-P1-F4, R104-P1-F5, R104-P2-F3, R104-P3-F2, FB5-F6)", all(x in flat98 for x in (
          "only where the user has set it up and agrees to it, told that", "and as a remaining risk: nothing was reproduced",
          "runs no hook from a hooks directory")) and "record it as a finding." not in flat98 and all(x in rec99 for x in (
          "files of a removed account or of a container can still have its number", "Start it with `sh`, not `bash`",
          "a hook that the user's git configuration defines as a command")))
check("text: the hand-over after every commit and before the clones go, the pinned branch's gate, the corpus and report commits, PATH "
      "(FB4-F1, FB4-F3, FB4-F4, FB4-F8, R103-P2-F3, R103-P3-F1)", all(x in flat98 for x in (
          "and every revert, corpus or report commit, hand that branch", "Only then remove the temporary clones",
          "run the gate's steps that install and build nothing in the checkout only",
          "the recipe's commands that commit a fix, or undo one, instead of the `fetch`", "Both commits go on the branch the fixes go on")) and all(x in rec99 for x in (
          "A forked child does not: it keeps the name its parent resolved", "which it does not export, so the command still gets no PATH")))
check("text: a check that cannot run here, the counterexamples' branch, the gate's own word, places in the report, the chroot, the rate "
      "per check (FB2-F2..F4, FB2-F6..F8)", round(1 - 0.72 ** 3, 1) == 0.6 and all(x in flat98 for x in (
          "record the check as not executed, with what it needs, and compare no counts",
          "hand them over as an archive with the report instead", "FAILED; or INCONCLUSIVE, with the counts)",
          "Then each fix left out because a check's count stayed unresolved")) and all(x in rec99 for x in (
          "with three of them, about 6 in 10 fixes", "In a chroot whose root is a plain directory", "SkillsMDs pull request #8")))
check("text: GREEN against a baseline's failures, the counterexamples' branch on a later head (FB3-F7, FB3-F8)", all(x in flat98 for x in (
    "GREEN: no failure beyond the baseline's", "with the baseline's own failures named",
    "on a later head, switch to it in the clone and add to it")))
check("text: likelihood on the scale, the report's places, no version for --map-current-user, provenance (FB-F6..F10)",
      all(x in flat98 for x in ("a finding of likelihood Unlikely until that version ships", "Then the kept counterexamples: where they are",
                                "or that a restart or a time limit interrupted")) and "pull request (StepenkoAnatoli/SkillsMDs #5" in rec99
      and "2.38" not in text["recipes"] and "- `could not`, exit 3:" in text["recipes"])


# --- break test 9 and Fable's eighth review, on 5d2aedb
d108 = tempfile.mkdtemp(prefix="bt9.", dir=WORK)
rc, out = shell("sh", "git init -q clone && cd clone && printf 'q export-ignore\\n' > .gitattributes && echo q > q && echo a > f && git add . && "
                f"{GC} -m 1 && git branch -M main && git switch -q -c pr && echo b > f && git add . && {GC} -m pr && git switch -q main && "
                f"echo guard > new-on-base && git add . && {GC} -m base2 && git switch -q pr && git config color.ui always && "
                "git config diff.external /bin/false && git config diff.conv.textconv 'sed s/b/CONVERTED/' && echo 'f diff=conv' > .git/info/attributes && "
                "git archive HEAD | tar -t > ../was", cwd=d108)
snap = re.search(r"`(git --git-dir=\"\$S/review\.git\" archive [^`]*)`", rec99)
rc, out = shell("sh", "BASE_SHA=main HEAD_SHA=$(git -C \"$S/clone\" rev-parse pr)\n" + (hand[0] if len(hand) == 1 else "false") + (snap[1] if snap else "false")
                + ' && tar -tf "$S/snap.tar" && git -C "$S/clone" archive HEAD | tar -t | cmp - "$S/was" && [ "$(cat "$S/clone/.git/info/attributes")" = "f diff=conv" ]',
                env=envw(S=d108, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="safe.bareRepository", GIT_CONFIG_VALUE_0="explicit"))
diff = read_text(os.path.join(d108, "review.diff")) if os.path.exists(os.path.join(d108, "review.diff")) else ""
check("hand-off: with no clone nothing is written, the clone's own archive stays as it was, SNAP holds every file, and the diff is from "
      "where the branch left the base, without colours or conversion, bare repositories only by name (FB8-F1..F3, BT9-H11, FB9-F5, FB9-F6)", none108 and rc == 0 and out.split()[-3:] == [".gitattributes", "f", "q"]
      and "+b" in diff.splitlines() and "new-on-base" not in diff, f"none {none108} rc {rc}: {out!r} {diff!r}")
os.makedirs(os.path.join(d108, "un quoted"))
bare = {k: v for k, v in os.environ.items() if k not in ("S", "CHECKOUT")}
lay15 = ("mkdir() { echo WROTE; }; " + lay[0].replace(FILL, f"S= CHECKOUT=; S={d108} CHECKOUT={d108}/un quoted")) if len(lay) == 4 and "NO LAYOUT: " in lay[0] else ""
write_text(os.path.join(d108, "un quoted", "l.sh"), lay15 or "false")  # not run where the text has no such stop: it would write in /
stops = [shell(sh, c, env=dict(bare, **old), cwd=os.path.join(d108, "un quoted")) for sh in ("sh", "bash") for c in ('. ./l.sh; echo "rc $?"', f'{sh} ./l.sh; echo "rc $?"')
         for old in ({}, {"S": d108, "CHECKOUT": d108})]
check("session layout: a path with a space left unquoted stops it before anything is written, read or run, and in a shell with another layout's values (FB15-F4, FB16-F2)", lay15 != "" and all("rc 1" in out.splitlines() and "NO LAYOUT: " in out and "WROTE" not in out for _, out in stops) and os.listdir(os.path.join(d108, "un quoted")) == ["l.sh"], str(stops))
pin = [b for _, b in blocks if 'cat "$S/fix.patch"' in b] + [b for _, b in blocks if "co commit-tree" in b]


def as_file(layout, name="as files"):  # BT36-H5: apply_fix.sh started as the text says, beside a layout.sh, which it reads: what starts it
    d = os.path.join(d108, name)
    os.makedirs(d, exist_ok=True)
    write_text(os.path.join(d, "layout.sh"), layout)
    shutil.copyfile(os.path.join(SK, "scripts", "apply_fix.sh"), os.path.join(d, "apply_fix.sh"))
    return "sh " + shlex.quote(os.path.join(d, "apply_fix.sh")) + " "


said109 = {n: re.search(x, rec99) for n, x in (("clone", r"`(git -C \"\$S/probe/clone\" -c core\.hooksPath=/dev/null [^`]* commit [^`]*)`"),
                                               ("unclone", r"`(git -C \"\$S/probe/clone\" [^`]* revert --no-edit)`"), ("undo", r"`(git -C \"\$CHECKOUT\" diff-tree -p -R [^`]*)`"))}
found_by_time = [b for _, b in blocks if b.startswith('find "$CHECKOUT/"')]
GITU = "git -c user.name=U -c user.email=u@u -c commit.gpgsign=false"
if len(lay) == 4 and len(pin) == 2 and "owned() (" in lay[0]:
    help108 = lay[0].replace(FILL + " ", ": ").replace("S=/path/to/scratch CHECKOUT=/path/to/checkout ", ": ").replace("HEAD_SHA=FULL_COMMIT_ID B=break-test/YYYY-MM-DD ", ": ")
    envp = envw(S=os.path.join(d108, "s"), CHECKOUT=os.path.join(d108, "co"), HOME=os.path.join(d108, "home"), GIT_CONFIG_NOSYSTEM="1", B="main")
    envp.pop("TMPDIR", None)
    # the pinned branch: hooks that write, staged and unstaged work of the user's, whitespace and prefix settings that would change a patch
    rc, out = shell("sh", "mkdir home s && git init -q -b main co && cd co && git config user.name U && git config user.email u@u && git config diff.noprefix true && "
                    "git config apply.whitespace fix && mkdir scripts && printf 'a\\nb\\nc\\n' > scripts/x.mjs && echo o > other && echo o > gone && printf '.env\\n' > .gitignore && "
                    f"echo KEY=real > .env && git add . && {GITU} commit -q -m base && printf '#!/bin/sh\\necho ran > \"%s/hook-ran\"\\n' \"$S\" > .git/hooks/pre-commit && "
                    "chmod +x .git/hooks/pre-commit && echo STAGED > other && git add other && echo LOOSE > loose", env=envp, cwd=d108)
    base108 = shell("sh", "git -C co rev-parse HEAD", cwd=d108)[1].strip()
    envp["HEAD_SHA"] = base108
    make = lambda fix, files: (help108 + f'cd "$S/probe/clone" && {fix} && cd / && echo "fix {files}" > "$S/msg.txt"\n' + pin[0].replace("set -- scripts/x.mjs ", f"set -- {files} "))
    fixer = as_file(help108)
    second = lambda files: fixer + files + "\n"
    both = (said109["clone"][1] if said109["clone"] else "false") + "\n"
    shell("sh", "for h in post-index-change reference-transaction post-commit prepare-commit-msg commit-msg; do cp .git/hooks/pre-commit .git/hooks/$h; done; "
                "git config diff.external /nonexistent/tool; git config diff.conv.textconv /nonexistent/conv; echo 'scripts/x.mjs diff=conv' > .git/info/attributes; ln -s co ../link",
          env=dict(envp, S="/dev/null"), cwd=os.path.join(d108, "co"))
    state = 'echo "rc $?"; git -C "$CHECKOUT" -c core.hooksPath=/dev/null show --no-ext-diff --no-renames --format= --name-status HEAD; git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain'
    # the user saves another file, and one of the fix's own, just before the commit: a git that does so when the commit is made
    os.makedirs(os.path.join(d108, "late"))
    write_text(os.path.join(d108, "late", "git"), '#!/bin/sh\ncase " $* " in *" update-ref "*) echo "SAVED LATE" >> "$CHECKOUT/scripts/x.mjs"; esac\n'
               f'exec {shlex.quote(shutil_which("git"))} "$@"\n')
    os.chmod(os.path.join(d108, "late", "git"), 0o755)
    one = shell("sh", help108 + "mkclone probe/clone && sleep 0.05\n" + make("printf 'a  \\nFIXED\\nc\\n' > scripts/x.mjs && chmod +x scripts/x.mjs", "scripts/x.mjs")
                + 'PATH="$S/../late:$PATH"\n' + second("scripts/x.mjs") + state + "\n" + both, env=envp, cwd=d108)
    same = shell("sh", 'git -C co show HEAD:scripts/x.mjs | cmp - s/probe/clone/scripts/x.mjs && [ -x co/scripts/x.mjs ] && [ "$(tail -1 co/scripts/x.mjs)" = "SAVED LATE" ] && '
                       '[ ! -e s/hook-ran ] && git -c core.hooksPath=/dev/null -C co checkout -q -- scripts/x.mjs', cwd=d108)[0]
    shell("sh", make("echo n > new && git rm -q gone && printf 'a  \\nFIXED\\nC2\\n' > scripts/x.mjs", "scripts/x.mjs new gone"), env=envp, cwd=d108)
    two = shell("sh", help108 + second("scripts/x.mjs new gone") + state + "\n" + both, env=envp, cwd=d108)  # FB10-F1: a new shell
    undo = shell("sh", help108 + 'COMMIT=$(git -C "$CHECKOUT" rev-parse HEAD); echo undo > "$S/msg.txt"\n'
                 + (said109["undo"][1].replace("COMMIT^ COMMIT", '"$COMMIT^" "$COMMIT"') if said109["undo"] else "false") + "\n" + second("scripts/x.mjs new gone")
                 + 'echo "rc $?"; ' + (said109["unclone"][1] + " HEAD > /dev/null" if said109["unclone"] else "false") + '; [ "$(git -C "$S/probe/clone" rev-parse "HEAD^{tree}")" = '
                 '"$(git -C "$CHECKOUT" rev-parse "HEAD^{tree}")" ] && git -C "$CHECKOUT" diff-tree --quiet HEAD~2 HEAD && echo undone; git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain', env=envp, cwd=d108)
    # refused, and nothing changed: another branch out, a commit of the user's in between, a file of the fix changed by the user
    snap108 = 'git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain -b; git -C "$CHECKOUT" rev-parse HEAD; cat "$CHECKOUT/scripts/x.mjs"'
    late2 = os.path.join(d108, "late2")
    os.makedirs(late2)
    write_text(os.path.join(late2, "git"), f'#!/bin/sh\ncase " $* " in *" update-ref "*) exit 1; esac\nexec {shlex.quote(shutil_which("git"))} "$@"\n')
    os.chmod(os.path.join(late2, "git"), 0o755)
    no = []
    for pre in ('git -C "$CHECKOUT" -c core.hooksPath=/dev/null switch -q -c other', 'PATH="$S/../late2:$PATH"', 'echo "USER WORK" >> "$CHECKOUT/scripts/x.mjs"'):
        rc, out = shell("sh", make("echo more >> scripts/x.mjs", "scripts/x.mjs") + pre + "\nwas=$(" + snap108 + ")\n" + second("scripts/x.mjs") + 'echo "rc $?"; [ "$was" = "$(' + snap108 + ')" ] && echo same; '
                        'git -C "$CHECKOUT" -c core.hooksPath=/dev/null switch -q main 2> /dev/null; git -C "$S/probe/clone" checkout -q HEAD -- scripts/x.mjs', env=envp, cwd=d108)
        no.append([l for l in out.splitlines() if l in ("rc 1", "same") or l.startswith(("NOT APPLIED: ", "NOT COMMITTED: "))])
    ran = os.path.exists(os.path.join(d108, "s", "hook-ran")) or os.path.exists("/dev/null/hook-ran")
    # R109-P1-F2: another branch at the same commit put out during the run, just before the commit is recorded, and before the files are patched
    shell("sh", "cp -r co sw && mkdir s6 && git -C sw -c core.hooksPath=/dev/null reset -q --hard && rm sw/loose && git -C sw branch other2", cwd=d108)
    env6 = dict(envp, S=os.path.join(d108, "s6"), CHECKOUT=os.path.join(d108, "sw"), HEAD_SHA=shell("sh", "git -C sw rev-parse HEAD", cwd=d108)[1].strip())
    shell("sh", help108 + "mkclone probe/clone", env=env6, cwd=d108)
    sw = []
    for when in ("update-ref", "apply --index", "read-tree"):
        os.makedirs(os.path.join(d108, "sw " + when))
        write_text(os.path.join(d108, "sw " + when, "git"), f'#!/bin/sh\ncase " $* " in *" {when} "*) R={shlex.quote(shutil_which("git"))}; "$R" -C "$CHECKOUT" symbolic-ref HEAD refs/heads/other2;; esac\n'
                   f'exec {shlex.quote(shutil_which("git"))} "$@"\n')
        os.chmod(os.path.join(d108, "sw " + when, "git"), 0o755)
        rc, out = shell("sh", make(f"echo '{when}' >> scripts/x.mjs", "scripts/x.mjs") + f"PATH='{os.path.join(d108, 'sw ' + when)}':$PATH\n" + second("scripts/x.mjs") + 'echo "rc $?"; PATH=${PATH#*:}\n'
                        'git -C "$CHECKOUT" rev-parse other2; git -C "$CHECKOUT" log -1 --format=%s main; git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain -b; '
                        'git -C "$CHECKOUT" symbolic-ref HEAD refs/heads/main; git -C "$CHECKOUT" -c core.hooksPath=/dev/null reset -q --hard "$HEAD_SHA"; '
                        'git -C "$S/probe/clone" -c core.hooksPath=/dev/null reset -q --hard', env=env6, cwd=d108)
        lines = out.splitlines()
        sw.append([l for l in lines if l.startswith("committed ") and l.endswith(" on main")] != [] and "rc 0" in lines
                  and lines[lines.index("rc 0") + 1:lines.index("rc 0") + 4] == [env6["HEAD_SHA"], "fix scripts/x.mjs", "## other2"] and "TAKEN BACK" in out or out)
    check("the pinned branch: with another branch put out meanwhile, the commit is on its own branch and the files are as they were (R109-P1-F2)", sw == [True] * 3, str(sw))
    # FB11-F1: the branch put out just after the commit is recorded: at the new commit, and at the old one
    late11 = []
    for to in ("switch -q -c feature", "switch -q other2"):
        w = os.path.join(d108, "after " + to.split()[-1])
        os.makedirs(w)
        write_text(os.path.join(w, "git"), f'#!/bin/sh\nR={shlex.quote(shutil_which("git"))}; "$R" "$@"; rc=$?\ncase " $* " in *" update-ref "*) "$R" -C "$CHECKOUT" -c core.hooksPath=/dev/null {to};; esac\nexit $rc\n')
        os.chmod(os.path.join(w, "git"), 0o755)
        rc, out = shell("sh", make("echo after >> scripts/x.mjs", "scripts/x.mjs") + f"PATH='{w}':$PATH\n" + second("scripts/x.mjs") + 'echo "rc $?"; PATH=${PATH#*:}\n'
                        'git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain -b; git -C "$CHECKOUT" log -1 --format=%s main; '
                        'git -C "$CHECKOUT" -c core.hooksPath=/dev/null switch -q -f main; git -C "$CHECKOUT" -c core.hooksPath=/dev/null reset -q --hard "$HEAD_SHA"; '
                        'git -C "$S/probe/clone" -c core.hooksPath=/dev/null reset -q --hard', env=env6, cwd=d108)
        lines = out.splitlines()
        late11.append(lines[lines.index("rc 0") + 1:lines.index("rc 0") + 3] if "rc 0" in lines else out)
    w = os.path.join(d108, "commits")
    os.makedirs(w)
    write_text(os.path.join(w, "git"), f'#!/bin/sh\nR={shlex.quote(shutil_which("git"))}\ncase " $* " in *" update-ref "*) "$R" -C "$CHECKOUT" -c core.hooksPath=/dev/null commit -q -m mine;; esac\nexec "$R" "$@"\n')
    os.chmod(os.path.join(w, "git"), 0o755)
    rc, out = shell("sh", make("echo mine >> scripts/x.mjs", "scripts/x.mjs") + f"PATH='{w}':$PATH\n" + second("scripts/x.mjs") + 'echo "rc $?"; PATH=${PATH#*:}\n'
                    'git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain -b; git -C "$CHECKOUT" log -1 --format=%s main; '
                    'git -C "$CHECKOUT" -c core.hooksPath=/dev/null reset -q --hard "$HEAD_SHA"; git -C "$S/probe/clone" -c core.hooksPath=/dev/null reset -q --hard', env=env6, cwd=d108)
    lines = out.splitlines()
    late11.append(lines[lines.index("rc 1") + 1:lines.index("rc 1") + 3] if "rc 1" in lines and "NOT COMMITTED: " in out else out)
    check("the pinned branch: with another branch put out just after the commit, or a commit of the user's just before it, nothing is staged that the branch does not have (FB11-F1, FB12-F6)", late11 == [["## feature", "fix scripts/x.mjs"], ["## other2", "fix scripts/x.mjs"], ["## main", "mine"]], str(late11))
    # BT10-H4: each of a fix's two files in turn in a directory that cannot be written: a read-only mount as root, its mode otherwise
    half = []
    shell("sh", "cp -r sw ro && mkdir s8 && mkdir ro/a && echo a > ro/a/f && echo p > 'ro/a/[id]' && git -C ro add a && git -C ro -c core.hooksPath=/dev/null commit -q -m a", env=envp, cwd=d108)
    env8 = dict(envp, S=os.path.join(d108, "s8"), CHECKOUT=os.path.join(d108, "ro"), HEAD_SHA=shell("sh", "git -C ro rev-parse HEAD", cwd=d108)[1].strip())
    shell("sh", help108 + "mkclone probe/clone", env=env8, cwd=d108)
    fix4 = ("git -c core.hooksPath=/dev/null reset -q --hard && git clean -fdxq && echo fix >> a/f && echo fix >> 'a/[id]' && echo fix >> scripts/x.mjs && ln -s a/f alink && mkdir 'new dir' && echo n > 'new dir/n' && echo b > build")
    kinds, envk = [], dict(env8, S=os.path.join(d108, "s13"), CHECKOUT=os.path.join(d108, "kinds"))
    shell("sh", "cp -r ro kinds; mkdir s13; " + help108 + "mkclone probe/clone", env=envk, cwd=d108)
    for fix, files in (("rm a/f && mkdir a/f && echo in > a/f/inner", "a/f a/f/inner"), ("rm -r a && echo f > a", "a/f/inner 'a/[id]' a")):
        rc, out = shell("sh", make(fix, files) + second(files) + both + 'echo "rc $?"; for r in "$CHECKOUT" "$S/probe/clone"; do git -C "$r" rev-parse "HEAD^{tree}"; git -C "$r" -c core.hooksPath=/dev/null status --porcelain; done',
                        env=envk, cwd=d108)
        kinds.append(out.splitlines()[out.splitlines().index("rc 0") + 1:] if "rc 0" in out.splitlines() else out)
    check("the pinned branch: a fix with a directory in a file's place, or a file in a directory's, is committed in the checkout and in the clone alike (FB16-F1)", all(isinstance(k, list) and len(k) == 2 and k[0] == k[1] for k in kinds), str(kinds))
    for ro in ("a", "scripts", "in the way", "ignored", ""):
        files = "a/f alink 'a/[id]' scripts/x.mjs 'new dir/n'" + (" build" if ro == "ignored" else "")
        body = make(fix4, files) + (f"mount --bind '{d108}/ro/{ro}' '{d108}/ro/{ro}' && mount -o remount,bind,ro '{d108}/ro/{ro}' || echo NO-MOUNT\n" if os.geteuid() == 0 and ro in ("a", "scripts") else
                                    f"chmod a-w '{d108}/ro/{ro}'\n" if ro in ("a", "scripts") else 'echo theirs > "$CHECKOUT/new dir"\n' if ro == "in the way" else
                                    'mkdir "$CHECKOUT/build"; echo theirs > "$CHECKOUT/build/o"; echo build > "$CHECKOUT/.git/info/exclude"\n' if ro == "ignored" else "")
        body += second(files) + ('echo "rc $?"; git -C "$CHECKOUT" -c core.hooksPath=/dev/null status --porcelain; ' + f"chmod u+w '{d108}/ro/a' '{d108}/ro/scripts' 2> /dev/null; "
                                 'cat "$CHECKOUT/new dir" "$CHECKOUT/build/o" 2> /dev/null; git -C "$CHECKOUT" clean -fdxq; true')
        rc, out = run((["unshare", "-m"] if MOUNTS else []) + ["sh", "-c", body], env=env8, cwd=d108)
        half.append(None if "NO-MOUNT" in out or "unshare failed" in out else sorted({l for l in out.splitlines() if re.match(r"rc |[ADM ][ADM ] |\?\? |NOT APPLIED|theirs", l)}))
    said4 = "NOT APPLIED: not your checkout, not on main, or one of these files is changed or cannot be written:"
    check("the pinned branch: where git stops halfway the files are as they were: a read-only directory, a file or a directory in the way, a name like a pattern, a link (BT10-H4, FB12-F3, FB13-F2, FB14-F2)", None if None in half else half == [[said4, "rc 1"], [said4, "rc 1"],
          sorted(['?? "new dir"', said4, "rc 1", "theirs"]), sorted([said4, "rc 1", "theirs"]), ["rc 0"]],
          "no read-only mount could be made" if None in half else str(half))
    check("the pinned branch: a fix is a patch with its mode, refused over the user's own change, committed alone, no hook run (BT9-H1, BT9-H7, FB9-F1, FB9-F3, FB10-F1)",
          [l for l in one[1].splitlines() if re.match(r"rc |[ADM]\t|[ADM ][ADM ] |\?\? ", l)] == ["rc 0", "M\tscripts/x.mjs", "M  other", " M scripts/x.mjs", "?? loose"]
          and [l for l in two[1].splitlines() if re.match(r"rc |[ADM]\t|[ADM ][ADM ] |\?\? ", l)] == ["rc 0", "D\tgone", "A\tnew", "M\tscripts/x.mjs", "M  other", "?? loose"]
          and all(x[:2] == ["rc 1", "same"] and len(x) == 3 for x in no) and len(no) == 3 and not ran, f"{out!r} {one} {two} {no} {ran}")
    check("the pinned branch: what is committed is the patch, whatever the user saves meanwhile, and it is undone over their staged work "
          "(R108-P1-F1, FB9-F4, FB10-F3)", same == 0 and undo[1].splitlines()[-4:] == ["rc 0", "undone", "M  other", "?? loose"], f"{same} {one} {undo}")
    said = shell("sh", help108 + (final[0] if final else "false") + 'echo "rc $?"; git -C "$CHECKOUT" log -1 --format=%H; B=none\n' + (final[0] if final else "true") + 'echo "rc $?"',
                 env=envp, cwd=d108)[1].splitlines()
    bun = [re.search(r"`(git -C \"\$CHECKOUT\" bundle create)`", rec99), re.search(r"or with that branch checked out, `(git pull --ff-only) /path/to/fixes\.bundle BRANCH`", rec99)]
    bun = [None, bun[0][1], bun[1][1]] if all(bun) else None
    pulled = shell("sh", f'git clone -q co user && git -C user reset -q --hard {base108} && {bun[1]} -q "$S/../pin.bundle" main && cd user && {bun[2]} -q ../pin.bundle main && git rev-parse HEAD' if bun else "false",
                   env=envp, cwd=d108)[1].splitlines()[-1:]
    check("the pinned branch: the final gate's clone is of its last commit, and says which; no such branch is said; a bundle of it is taken by a user who has it out (BT9-H4, FB8-F4, FB14-F3)",
          len(said) == 5 and said[0] == f"the final gate runs on {said[2]}" and said[2] != base108 and said[1] == "rc 0"
          and said[3:] == ["rc 1", "NO FINAL CLONE of none"] and pulled == [said[2]], str(said))
    shell("sh", "sleep 0.05; echo KEY=test > .env; echo made > made; rm loose", cwd=os.path.join(d108, "co"))
    late = [shell("sh", help108 + f"BT_BOX=; CHECKOUT={os.path.join(d108, c)}\n" + (found_by_time[0] if found_by_time else "false"), env=envp, cwd=d108)[1].replace("GONE: ", "GONE:").split() for c in ("co", "link")]
    check("session layout: what changed in the checkout is found by time, ignored files too, and what did not is not named (BT9-H9)",
          {os.path.relpath(p, os.path.join(d108, "co")) for p in late[0] if not p.startswith("GONE:")} == {".", ".env", "made", "scripts", "scripts/x.mjs", "gone"}, str(late))
    shell("sh", "mkdir s7; touch 'co/two\nlines'; ln -s /nowhere co/dangling", cwd=d108)
    env7 = dict(envp, S=os.path.join(d108, "s7"), CHECKOUT=os.path.join(d108, "link"))
    shell("sh", help108 + "sleep 0.05; rm link/made 'link/two\nlines'; echo again > link/.env", env=env7, cwd=d108)
    via = shell("sh", help108 + "BT_BOX=\n" + (found_by_time[0] if found_by_time else "false"), env=env7, cwd=d108)[1].replace("GONE: ", "GONE:").split()
    check("session layout: a file that is gone is named, and a checkout reached through a link is looked at (R108-P1-F2, R108-P2-F2, FB9-F2, R109-P1-F1, R109-P2-F1)",
          [p for p in late[0] if p.startswith("GONE:")] == ["GONE:" + os.path.join(d108, "co", "loose")]
          and sorted(p.replace(os.path.join(d108, "link"), "") for p in via) == ["/", "/.env", "GONE:/made", "GONE:/two?lines"], f"{late} {via}")
    # a head only the host's clone has: the clones come from there, the fix goes to the checkout
    rc, out = shell("sh", "git clone -q --no-hardlinks co host && cd host && git switch -q -c theirs && echo t > t && git add t && "
                    f"{GITU} commit -q -m theirs && cd .. && mkdir s2 && git clone -q --no-hardlinks host s2/clone", env=envp, cwd=d108)
    theirs = shell("sh", "git -C host rev-parse theirs", cwd=d108)[1].strip()
    env3 = dict(envp, S=os.path.join(d108, "s2"), B="break-test/x", HEAD_SHA=theirs)
    ten = [shell("sh", help108 + lay[1], env=env3, cwd=d108),
           shell("sh", help108 + 'FROM="$S/clone"\n' + lay[1] + f"echo k > k && git add k && {GITU} commit -q --no-verify -m k &&\n" + lay[2] + 'echo "rc $?"; ' + (final[0] if final else "false")
                 + 'git -C "$CHECKOUT" log --format=%s "$B"', env=env3, cwd=d108)]
    check("session layout: a head that only the host's clone has: clones from there, and the fix branch in the user's repository (BT9-H10)",
          ten[0][0] != 0 and "NO CLONE: " in ten[0][1] and "rc 0" in ten[1][1].splitlines() and [l for l in ten[1][1].splitlines() if l in ("k", "theirs")] == ["k", "theirs"], str(ten))
    # BT10-H5: the same day's earlier branch in the user's repository, no fix handed over in this run
    rc, out = shell("sh", "mkdir s9; git -C co -c core.hooksPath=/dev/null branch -q break-test/old HEAD~1; S=$S/../s9 B=break-test/old\n" + help108 + 'mkclone fix/clone && git -C "$S/fix/clone" switch -q -c "$B"\n'
                    + (final[0] if final else "true") + 'echo "rc $?"; ls "$S"; git -C "$CHECKOUT" -c core.hooksPath=/dev/null branch -q -D "$B"', env=envp, cwd=d108)
    check("session layout: a branch of the same name that is not this run's fix branch is not taken for it at the final gate (BT10-H5)", "rc 1" in out.splitlines() and "clone-final" not in out.splitlines() and "has another break-test/old, not the one of fix/clone" in out, out)
    # BT10-H8: nothing in .git named after a hand-over; then a hook and a setting
    env11 = dict(env3, S=os.path.join(d108, "s11"), CHECKOUT=os.path.join(d108, "co"), B="break-test/hk", HEAD_SHA=shell("sh", "mkdir s11; git -C co rev-parse HEAD", cwd=d108)[1].strip())
    shell("sh", "echo > .git/hooks/pre-rebase; chmod -x .git/hooks/pre-rebase; ln -s nowhere .git/hooks/broken", cwd=os.path.join(d108, "co"))
    hk, handed = [], shell("sh", help108 + "sleep 0.05\n" + lay[1] + f"echo k > k && git add k && {GITU} commit -q --no-verify -m k &&\n" + lay[2] + 'echo "rc $?"', env=env11, cwd=d108)[1]
    tz = shell("sh", "export TZ=Pacific/Kiritimati TIME_STYLE=long-iso\n" + help108 + "BT_BOX=\n" + (found_by_time[0] if found_by_time else "false"), env=env11, cwd=d108)[1]
    for body in ("true", "rm .git/hooks/broken", "ln -s nowhere .git/hooks/broken; echo > .git/hooks/post-merge; git config core.hooksPath .husky; rm .git/hooks/commit-msg",
                 "chmod +x .git/hooks/pre-rebase", "git config --unset core.hooksPath; mv .git/hooks ../hk; ln -s ../../hk .git/hooks; echo x >> ../hk/post-merge"):
        shell("sh", body, cwd=os.path.join(d108, "co"))
        hk.append(sorted({f"{l[0]}{l.split()[1]}" for l in shell("sh", help108 + "BT_BOX=\n" + (found_by_time[0] if found_by_time else "false"), env=env11, cwd=d108)[1].splitlines() if l[:2] in ("< ", "> ")}))
    os.makedirs(os.path.join(d108, "cdp", ".git"))
    write_text(os.path.join(d108, "cdp", ".git", "config"), "x")
    odd = shell("sh", f"export CDPATH={d108}/cdp\n" + help108 + 'gitown | grep -c hooks; git init -q "$S/bare"; mkdir "$S/kept"; mv "$S/bare/.git/hooks" "$S/bare/.git/config" "$S/kept/"; CHECKOUT="$S/bare"; gitown; echo "rc $?"', env=env11, cwd=d108)[1].splitlines()
    # a hook that is a link to a tool outside, whose mode changes; hooks itself a link to nothing, gone; a loop, with a setting changed beside it
    more15 = []
    for n, (before, after) in enumerate((("echo t > ../tool; chmod +x ../tool; ln -s \"$PWD/../tool\" .git/hooks/linked", "chmod -x ../tool"),
                                         ("mv .git/hooks ../hooks15; ln -s nowhere .git/hooks", "rm .git/hooks"),
                                         ("mv ../hooks15 .git/hooks; ln -s loop .git/hooks/loop", "git config x.y changed"))):
        env12 = dict(env11, S=os.path.join(d108, f"s12-{n}"))
        os.makedirs(env12["S"])
        shell("sh", before, cwd=os.path.join(d108, "co"))
        shell("sh", help108 + ":", env=env12, cwd=d108)
        shell("sh", after, cwd=os.path.join(d108, "co"))
        out = shell("sh", help108 + "BT_BOX=\n" + (found_by_time[0] if found_by_time else "false"), env=env12, cwd=d108)[1].splitlines()
        more15.append(sorted(f"{l[0]}{l.split()[1]}" for l in out if l[:2] in ("< ", "> ")) + [l.rsplit("/", 1)[-1] for l in out if ":INCOMPLETE: " in l])
    check("session layout: a hook or a setting put into the checkout's .git during the run, gone from it, of another mode, or a link to nothing, is named, and none in an honest run, nor after a change of time zone; one not read is said, the rest compared; CDPATH, or nothing to list, changes nothing (BT10-H8, R111-P1-F2, R111-P2-F2, FB12-F4, FB13-F4, R112-P1-F1, R112-P2-F1, R113-P1-F1, R113-P1-F2, R113-P2-F1, R113-P2-F2, FB14-F1, R114-P1-F1, R114-P2-F1, FB15-F1..F3, FB16-F3, R115-P1-F1, R115-P2-F1)",
          "rc 0" in handed.splitlines() and hk[0] == [] and not re.search("(?m)^[<>] ", tz) and hk[1] == ["<hooks/broken"] and hk[2] == ["<config", "<hooks/commit-msg", ">config", ">hooks/post-merge"]
          and [h for h in hk[3] if h not in hk[2]] == ["<hooks/pre-rebase", ">hooks/pre-rebase"]
          and [h for h in hk[4] if "config" not in h] == ["<hooks/commit-msg", "<hooks/pre-rebase", ">hooks/post-merge", ">hooks/pre-rebase"]
          and len(odd) == 2 and int(odd[0]) > 10 and odd[1] == "rc 0"
          and more15 == [["<hooks/linked", ">hooks/linked"], ["<hooks"], ["<config", ">config", "git-was:INCOMPLETE: not every hook or setting could be read",
                                                                                "git-end:INCOMPLETE: not every hook or setting could be read"]],
          f"{handed} {hk} {tz!r} {more15} {odd}")
    if CHOWNS:  # another user's repository: refused, nothing written, and a bundle takes its place
        rc, out = shell("sh", 'cp -r co co2 && chown -R 47:47 co2 && find co2 | sort | xargs -d "\n" stat -c "%n %u %Y" > was2', env=envp, cwd=d108)
        env4 = dict(env3, CHECKOUT=os.path.join(d108, "co2"), SUDO_UID="47")
        two = shell("sh", help108 + lay[2] + 'echo "rc $?"; find co2 | sort | xargs -d "\n" stat -c "%n %u %Y" | cmp - was2 && echo same; mv "$S/clone-final" "$S/first"\n' + (final[0].replace('\nfinal "$CHECKOUT"', '\nfinal "$S/fix/clone"') if final else "false") + "\n"
                    'git -C "$S/fix/clone" bundle create -q "$S/../fixes.bundle" "$B" && cd host && git fetch -q ../fixes.bundle "$B:$B" && git log -1 --format=%s "$B"', env=env4, cwd=d108)
        ok = two[1].splitlines()[:2] == ["rc 1", "same"] and two[1].splitlines()[2].startswith("the final gate runs on ") and two[1].splitlines()[3] == "k" and "NOT YOURS: " in two[1]
        env5 = {k: v for k, v in dict(envp, CHECKOUT=os.path.join(d108, "co2"), S=os.path.join(d108, "s10")).items() if k != "SUDO_UID"}
        rc, out = shell("sh", "mkdir s10; " + help108 + 'mkclone one; echo "rc $? ${GIT_CONFIG_GLOBAL:-none}"; owned; echo "owned $?"; find co2 | sort | xargs -d "\\n" stat -c "%n %u %Y" | cmp - was2 && echo same', env=env5, cwd=d108)
        dub = [l for l in out.splitlines() if re.match("rc |owned |same", l)] == ["rc 1 none", "owned 1", "same"] and "Do not work on a checkout that another user owns" in rec99 and "GIT_CONFIG_GLOBAL" not in rec99
    else:
        ok, two = None, "no other user's repository can be made here: " + NOT_ROOT
        dub, out = None, two
    check("session layout: another user's checkout is not worked on: the recipes change nothing in it, and set no git configuration (BT10-H7, FB12-F2, FB12-F5, R111-P1-F1, R111-P2-F1, FB13-F1, FB13-F3)", dub, out)
    check("session layout: another user's repository is not written, and a bundle hands the branch over (BT9-H2, R108-P2-F1)", ok, str(two))
else:
    for n in ("the pinned branch: where git stops halfway the files are as they were: a read-only directory, a file or a directory in the way, a name like a pattern, a link (BT10-H4, FB12-F3, FB13-F2, FB14-F2)",
              "the pinned branch: with another branch put out just after the commit, or a commit of the user's just before it, nothing is staged that the branch does not have (FB11-F1, FB12-F6)",
              "session layout: a branch of the same name that is not this run's fix branch is not taken for it at the final gate (BT10-H5)",
              "session layout: a hook or a setting put into the checkout's .git during the run, gone from it, of another mode, or a link to nothing, is named, and none in an honest run, nor after a change of time zone; one not read is said, the rest compared; CDPATH, or nothing to list, changes nothing (BT10-H8, R111-P1-F2, R111-P2-F2, FB12-F4, FB13-F4, R112-P1-F1, R112-P2-F1, R113-P1-F1, R113-P1-F2, R113-P2-F1, R113-P2-F2, FB14-F1, R114-P1-F1, R114-P2-F1, FB15-F1..F3, FB16-F3, R115-P1-F1, R115-P2-F1)",
              "session layout: another user's checkout is not worked on: the recipes change nothing in it, and set no git configuration (BT10-H7, FB12-F2, FB12-F5, R111-P1-F1, R111-P2-F1, FB13-F1, FB13-F3)",
              "the pinned branch: a fix with a directory in a file's place, or a file in a directory's, is committed in the checkout and in the clone alike (FB16-F1)",
              "the pinned branch: a fix is a patch with its mode, refused over the user's own change, committed alone, no hook run (BT9-H1, BT9-H7, FB9-F1, FB9-F3, FB10-F1)",
              "the pinned branch: the final gate's clone is of its last commit, and says which; no such branch is said; a bundle of it is taken by a user who has it out (BT9-H4, FB8-F4, FB14-F3)",
              "the pinned branch: what is committed is the patch, whatever the user saves meanwhile, and it is undone over their staged work (R108-P1-F1, FB9-F4, FB10-F3)",
              "the pinned branch: with another branch put out meanwhile, the commit is on its own branch and the files are as they were (R109-P1-F2)",
              "session layout: a file that is gone is named, and a checkout reached through a link is looked at (R108-P1-F2, R108-P2-F2, FB9-F2, R109-P1-F1, R109-P2-F1)",
              "session layout: what changed in the checkout is found by time, ignored files too, and what did not is not named (BT9-H9)",
              "session layout: a head that only the host's clone has: clones from there, and the fix branch in the user's repository (BT9-H10)",
              "session layout: another user's repository is not written, and a bundle hands the branch over (BT9-H2, R108-P2-F1)"):
        check(n, False, "not in the text")
comm = [b for _, b in blocks if "comm -13 baseline-fail.txt" in b]
check("text: which head without a pull request, the order comm reads, errors that are no test's, a short scratch path, the host's main in a clone "
      "(BT10-H1, BT10-H3, BT10-H6, BT10-H9, BT10-H10, FB12-F1, FB15-F5, FB15-F6)", len(comm) == 1 and comm[0].count("LC_ALL=C comm ") == 2 and "export" not in comm[0] and all(x in flat98 for x in (
          "the checkout's own branch, so that their unpushed work is what is tested",)) and all(x in rec99 for x in (
          "or with that branch checked out, `git pull --ff-only", "name what it removes first", "ask the user which head is meant, and without an answer test the checkout's", "compare the errors in the logs as well",
          "S a short one: a socket under", "+refs/heads/main:refs/remotes/origin/main`")))
two = [b for _, b in blocks if "a version outside package.json#engines" in b]
for v in ("22", "24"):
    os.makedirs(os.path.join(d108, "n" + v))
    for c in ("node", "npm", "npx"):
        write_text(os.path.join(d108, "n" + v, c), f"#!/bin/sh\necho {c} on {v}\n")
        os.chmod(os.path.join(d108, "n" + v, c), 0o755)
os.makedirs(os.path.join(d108, "s22", "node22/clone"))
line22 = two[0].replace("/opt/node22/bin", d108 + "/n22").replace("... full gate ...", "npm run build && npx vitest run") if two else "false"
env22 = dict(os.environ, S=os.path.join(d108, "s22"), PATH=d108 + "/n24:" + os.environ.get("PATH", os.defpath))
rc, out = shell("sh", line22, env=env22, cwd=d108)
check("another toolchain: every step of the gate runs on it, not the install alone (BT11-H1)", rc == 0 and out.splitlines() == ["node on 22", "npm on 22", "npm on 22", "npx on 22"], f"rc {rc}: {out!r}")
rc, out = shell("sh", "echo mine > kept; " + line22 + '\necho "rc $?"; ls', env=dict(env22, S=os.path.join(d108, "s22", "none")), cwd=os.path.join(d108, "n22"))
where = shell("sh", line22.replace("npm run build", "pwd -P"), env=env22, cwd=d108)[1].splitlines()
check("another toolchain: it installs in its own clone, and nowhere where that is not there (BT12-H4)", bool(two) and not re.search("(?m)^np[mx] on ", out) and "kept" in out.splitlines() and "rc 0" not in out.splitlines()
      and os.path.realpath(os.path.join(d108, "s22", "node22/clone")) in where, f"{out!r} {where}")
sv = [b for _, b in blocks if "shim_venv() {" in b]
write_text(os.path.join(d108, "nothing.py"), "")
rc, out = shell("sh", "S=$PWD; python3 -m venv --without-pip pv || { echo NO-VENV; exit; }; sp=$(pv/bin/python -c 'import sysconfig; print(sysconfig.get_path(\"purelib\"))'); mkdir sv extra; "
                "echo 'print(\"the project\")' > \"$sp/btdep.py\"; echo \"$PWD/extra\" > \"$sp/editable.pth\"; echo 'print(\"editable\")' > extra/btedit.py; echo 'raise SystemExit(\"wrong json\")' > extra/unused.py\n"
                "PATH=$PWD/pv/bin:$PATH; S=$PWD/sv\n" + (sv[0].replace('SHIM=$(shim_venv no_waitid "$S/no_waitid.py")', "") if sv else "false")
                + '\nshim_venv t nothing.py > /dev/null; echo "rc $?"; "$S/venv-t/bin/python" -I -c "import _bt_shim, btdep, btedit"', cwd=d108)
check("shim: a gate whose python3 is a venv keeps that venv's packages, .pth files too, before the system's (BT11-H6)", None if "NO-VENV" in out else out.splitlines() == ["rc 0", "the project", "editable"], out)
def h8():
    reset = re.search(r"take the fix out of the clone before the next one \(`([^`]*)`\)", rec99)
    if not (len(lay) == 4 and len(pin) == 2 and reset):
        return "not in the text"
    e = dict(envp, S=os.path.join(d108, "s14"), CHECKOUT=os.path.join(d108, "co14"))
    shell("sh", "mkdir s14 && git init -q -b main co14 && cd co14 && git config user.name U && git config user.email u@u && echo a > a.txt && echo b > b.txt && git add . && git commit -q -m 1", env=e, cwd=d108)
    e["HEAD_SHA"] = shell("sh", "git -C co14 rev-parse HEAD", cwd=d108)[1].strip()
    shell("sh", help108 + "mkclone probe/clone; echo mine >> co14/a.txt", env=e, cwd=d108)
    said = [shell("sh", make(f"echo fix > {f} && echo new > {f}.new && echo left > {f}.left", f"{f} {f}.new") + second(f"{f} {f}.new") + 'echo "rc $?"\n' + then, env=e, cwd=d108)[1]
            for f, then in (("a.txt", reset[1]), ("b.txt", said109["clone"][1]))]
    trees = [shell("sh", f"git -C {d} rev-parse 'HEAD^{{tree}}'", cwd=d108)[1] for d in ("co14", "s14/probe/clone")]
    return "rc 1" in said[0].splitlines() and "rc 0" in said[1].splitlines() and trees[0] == trees[1] and not any(os.path.exists(os.path.join(d108, "s14/probe/clone/a.txt." + x)) for x in ("new", "left")) or f"{said} {trees}"
said8 = h8()
check("the pinned branch: a refused fix is taken out of the clone, and the next one is recorded alone (BT11-H8)", said8 is True, str(said8))
zones = [b for _, b in blocks if "date +%z" in b]
z = shell("sh", re.split("(?:fresh && )?TZ=Pacific/Kiritimati LANG=C", zones[0])[0], env={k: v for k, v in os.environ.items() if k != "S"})[1].splitlines() if zones else []
check("text: what did not run is no pass: caches, retries, a zone or a locale the machine lacks; a full restore; the run's own fixes; the user's own checkout; the kit in a clone; a time limit (BT11-H2..H5, BT11-H7, BT11-H10..H12)", z[:1] == ["+1400"] and z[1:2] in (["-0330"], ["-0230"]) and len(z) == 3 and all(x in flat98 for x in (
    "A result replayed from a cache did not run: switch result caches off for every run, probes included", 
    "do not make a clone new, since they leave what is in its submodules and its `.git`",
    "the run's own recorded fix commits are no such move", "in a clone made for it, not in the user's checkout, nor in the clone the fixes go on",
    "with the retries that the project configures for its tests switched off", "a missing one is replaced without a word, and its run is NOT PROBED")) and all(x in rec99 for x in (
    "--retry=0 --reporter=json", "look at the user's own checkout too, `find /their/checkout/", 'timeout -k 10 600 "$S/venv-recorder/bin/python"', "So it does where the user has that branch checked out")), str(z))
FRESH = (re.findall("(?ms)^export CI=.*?^fresh[(][)].*?^}\n", lay[0]) + re.findall("(?m)^fresh[(][)] .*\n", lay[0]) + [""])[0] if lay else ""  # layout.sh's own
OWNGIT = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C"}  # not the user's: a signing key can need a network
RUNCLONE = os.path.join(d108, "runclone")  # as mkclone leaves one
shell("sh", "git init -q runclone && cd runclone && git -c user.name=U -c user.email=u@u -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -q --allow-empty -m 1 && git remote add origin x && git remote set-url --push origin no-push && git rev-parse --show-toplevel > .git/break-test-clone", env=dict(os.environ, **OWNGIT), cwd=d108)
bare18 = [l for l in (zones[0] if zones else "").splitlines() if re.match("(fresh && )?env -i ", l)]
os.makedirs(os.path.join(d108, "npxbin"))
write_text(os.path.join(d108, "npxbin", "npx"), '#!/bin/sh\necho "HOME=$HOME"; mkdir -p "$HOME/.made" 2> /dev/null && echo MADE || echo REFUSED; echo x > "${TMPDIR:?}/x"\n')
os.chmod(os.path.join(d108, "npxbin", "npx"), 0o755)
s18 = os.path.join(d108, "s18")
os.makedirs(os.path.join(s18, "tmp"))
write_text(os.path.join(s18, "layout.sh"), "")
out = shell("sh", FRESH + bare18[0], env=dict(os.environ, S=s18, PATH=os.path.join(d108, "npxbin") + ":" + os.environ.get("PATH", os.defpath)), cwd=RUNCLONE)[1] if len(bare18) == 1 and "/nonexistent" not in bare18[0] else "not run: it would write in /"
check("bare environment: HOME is a directory that not even root can make, and nothing is left (FB18-F1)", out.splitlines() == [f"HOME={s18}/layout.sh/none", "REFUSED"] and sorted(os.listdir(s18)) == ["layout.sh", "tmp"] and len(os.listdir(os.path.join(s18, "tmp"))) == 1, out)
summ = [b for _, b in blocks if b.startswith("# summarize.py")]
write_text(os.path.join(d108, "summarize.py"), summ[0] if summ else "")
write_text(os.path.join(d108, "r.json"), json.dumps({"numTotalTests": 3, "numPassedTests": 2, "numFailedTests": 1, "testResults": [
    {"name": os.path.join(d108, "pa/tests/x.js"), "status": "failed", "assertionResults": [{"fullName": "old", "status": "failed"}]},
    {"name": os.path.join(d108, "pb/tests/x.js"), "status": "failed", "assertionResults": []},
    {"name": os.path.join(d108, "pc/tests/x.js"), "status": "failed", "assertionResults": [{"fullName": "ok", "status": "passed"}]},
    {"name": os.path.join(d108, "pd/tests/x.js"), "status": "passed", "assertionResults": [{"fullName": "ok", "status": "passed"}]}]}))
rc, out = run(["python3", "-I", "summarize.py", "r.json", "o.txt"], cwd=d108)
got = read_text(os.path.join(d108, "o.txt")).split("\n") if rc == 0 else []
check("summarize.py: a test file that did not load, or whose hook failed, is in the failure set (BT9-H3)",
      [re.sub("/tests/x.js", "", l) for l in got if l] == ["pa::old", "pb (the file)", "pc (the file)"], f"rc {rc}: {out!r} {got}")
check("summarize.py: files of one name in two packages are two, named from the clone's top (R108-P3-F2)", got[1:3] == ["pb/tests/x.js (the file)", "pc/tests/x.js (the file)"], str(got))
write_text(os.path.join(d108, "none.json"), json.dumps({"numTotalTests": 1, "numPassedTests": 1, "numFailedTests": 0, "testResults": [
    {"name": os.path.join(d108, "t.js"), "status": "passed", "assertionResults": [{"fullName": "ok", "status": "passed"}]}]}))
rc, out = run(["python3", "-I", "summarize.py", "none.json", "none.txt"], cwd=d108)
check("summarize.py: a run with no failure writes an empty set, not one blank name (R111-P3-F1)", rc == 0 and os.path.getsize(os.path.join(d108, "none.txt")) == 0, f"rc {rc}: {out!r}")
write_text(os.path.join(WORK, "h5o.tsv"), "a\tfailed\tlost\t\nb\tpassed\t\t\n")
write_text(os.path.join(WORK, "h5n.tsv"), "a\tfailed\tlost\t\nb\tpassed\t\t\nc\tfailed\tnew\t\n")
rc, out = run(["python3", "-I", "compare_runs.py", "h5o.tsv", "h5n.tsv", "2"])
check("compare_runs: a run that still fails, and a new one, are named; exit 0 is said to be no pass (BT9-H5)", rc == 0 and out.splitlines() == [
    "c: new, ['failed', 'new', '']", "a: still ['failed', 'lost', '']", "2 compared, 0 changed, 1 new, 2 failed now"]
      and "Nor is exit 0 a pass" in rec99, f"rc {rc}: {out!r}")
gs = [b for _, b in blocks if 'step install   npm ci' in b]
shell("sh", "git init -q gated && cd gated && git -c user.name=U -c user.email=u@u -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -q --allow-empty -m 1 && git remote add origin x && git remote set-url --push origin no-push && git rev-parse --show-toplevel > .git/break-test-clone", cwd=d108)
IN = os.path.join(d108, "gated")
gate109 = re.sub(r"(?ms)^step install.*?(?=^(say|printf) .### gate)", 'step one true\n[ -z "$BAD" ] || { rm "$L/gate.log"; mkdir "$L/gate.log"; }\nstep two true\n', gs[0]) if gs and "${L:?" in gs[0] else "exit 9"
got = [shell("sh", gate109, env=dict(os.environ, L=os.path.join(d108, d), BAD=bad), cwd=IN)[0] for d, bad in (("L1", ""), ("L1", ""), ("L2", "1"), ("none/L3", ""))]
def two_runs():
    if not (len(lay) == 4 and gate109 != "exit 9"):
        return "not in the text"
    e = dict(envp, S=os.path.join(d108, "s21"), CHECKOUT=os.path.join(d108, "co"), HEAD_SHA="x")
    os.makedirs(e["S"])
    said = shell("sh", help108 + 'echo "$TMPDIR"; : > "$TMPDIR/left"\n' + help108 + 'echo "$TMPDIR"; ls -A "$TMPDIR"', env=e, cwd=d108)[1].splitlines()
    said = [x for x in said if not x.startswith("find: ")]  # the checkout has a link loop by now
    leaves = gate109.replace("step one true", """step one sh -c '[ ! -e "$TMPDIR/left" ] && echo x > "$TMPDIR/left"'""")
    rcs = [shell("sh", leaves, env=dict(os.environ, TMPDIR=os.path.join(e["S"], "tmp"), L=os.path.join(d108, "L21-" + i), BAD=""), cwd=IN)[0] for i in "ab"]
    return len(said) == 2 and said[0] != said[1] and all(x.startswith(e["S"] + "/tmp/") for x in said) and rcs == [0, 0] or f"{said} {rcs}"
said21 = two_runs()
check("runs: what one run leaves in the temporary directory is not there for the next, nor for a shell that reads the layout again (BT12-H1)", said21 is True, str(said21))
shell("sh", "git init -q g7 && cd g7 && git config user.name U && git config user.email u@u && git commit -q --allow-empty -m 1 && git remote add origin x && git remote set-url --push origin no-push && git rev-parse --show-toplevel > .git/break-test-clone && echo x > new", env=dict(os.environ, **OWNGIT), cwd=d108)
top7 = shell("sh", gs[0].split("step typecheck")[0].replace("npm ci", "echo ran ci") if gs else "false", env=dict(os.environ, L=os.path.join(d108, "L7")), cwd=os.path.join(d108, "g7"))[1].splitlines()
head7 = shell("sh", "git rev-parse HEAD; cd -P . && pwd", cwd=os.path.join(d108, "g7"))[1].splitlines()
log7 = os.path.join(d108, "L7", "install.log")
check("the gate script: its log names the commit, the changed files and the directory, and its install has a cache of the run's (BT12-H7, BT12-H8)", bool(top7) and re.sub(" +", " ", top7[0]) == f"### commit {head7[0]}, 1 files changed, in {head7[1]}"
      and os.path.isfile(log7) and read_text(log7).split() == ["ran", "ci", "--cache", os.path.join(d108, "L7") + "/../../npm-cache"], f"{top7} {head7}")
shell("sh", "git init -q co3 && cd co3 && git config user.name U && git config user.email u@u && echo .env > .gitignore && echo a > a && git add . && git commit -q -m 1 && echo s > .env && echo edit >> a && echo n > new", env=dict(os.environ, **OWNGIT), cwd=d108)
wipes = re.findall(r"git (?:-C \S+ )?(?:reset|clean) -[^`;&)]*", flat98 + rec99)
check("no command is offered that makes an old clone new, and each git reset or clean to run names its clone (BT12-H3, BT15-H3)", "never run them there, and name the clone where you run them" in flat98 and len(wipes) >= 4
      and [w.strip() for w in wipes if '-C "$S/' not in w] == ["git reset --hard", "git clean -ffdx"] and "break-test-ran" not in flat98, str(wipes))
flaky = [b for _, b in blocks if "--sequence.shuffle" in b]
write_text(os.path.join(d108, "npxbin", "npx"), """#!/bin/sh
echo "$*" >> "$SEEN"; echo "$TMPDIR $(ls -A "$TMPDIR" | wc -l)" >> "$SEEN.tmp"; : > "$TMPDIR/left"; out=; for a; do case $a in --outputFile=*) out=${a#*=} ;; esac; done
[ -n "$out" ] || exit 0
case $out in *"$CRASH".json) exit 7 ;; esac
s=passed r=0; case $out in *3.json|*6.json|*9.json) s=failed r=1 ;; esac
one='{"name":"'$PWD'/a.test.ts","status":"'$s'","assertionResults":[{"fullName":"flaky","status":"'$s'"}]}'; [ -z "$TWIN" ] || one=$one,$one
printf '{"numTotalTests":1,"numPassedTests":0,"numFailedTests":%s,"testResults":[%s]}' "$r" "$one" > "$out"
exit $r
""")
os.makedirs(os.path.join(d108, "s23", "tmp"))
write_text(os.path.join(d108, "s23", "summarize.py"), summ[0] if summ else "")
env23 = dict(os.environ, **OWNGIT, TWIN="", S=os.path.join(d108, "s23"), L=os.path.join(d108, "L23"), SEEN=os.path.join(d108, "seen"), CRASH="none", PATH=os.path.join(d108, "npxbin") + ":" + os.environ.get("PATH", os.defpath))
out = [shell("sh", FRESH + flaky[0] if flaky else "false", env=env23, cwd=RUNCLONE)[1]]
os.makedirs(os.path.join(d108, "L24"))
for f in ("fail1.txt", "flaky1.txt"):
    write_text(os.path.join(d108, "L24", f), "b::old\n")
out.append(shell("sh", FRESH + flaky[0] if flaky else "false", env=dict(env23, L=os.path.join(d108, "L24")), cwd=RUNCLONE)[1])
seen = read_text(os.path.join(d108, "seen")).splitlines() if os.path.isfile(os.path.join(d108, "seen")) else []
check("order and flakiness: no configured retry, each failure counted in as many runs as it was in, and no count from another run's files (BT12-H5, BT12-H6)", "3 a.test.ts::flaky" in [l.strip() for l in out[0].splitlines()] and "b::old" not in out[1]
      and len(seen) >= 12 and all("--retry=0" in l for l in seen), f"{out} {seen}")
if os.path.isfile(os.path.join(d108, "seen.tmp")):
    os.remove(os.path.join(d108, "seen.tmp"))
out = shell("sh", FRESH + flaky[0] if flaky else "false", env=dict(env23, L=os.path.join(d108, "L25"), CRASH="t5"), cwd=RUNCLONE)[1]
dirs25 = [l.rsplit(" ", 1) for l in read_text(os.path.join(d108, "seen.tmp")).splitlines()] if os.path.isfile(os.path.join(d108, "seen.tmp")) else []
check("order and flakiness: each of the twelve runs has an empty temporary directory of its own, and a run that failed as a whole, with no report, is counted (R119-P3-F1, R119-P3-F2, FB20-F1)", len({d for d, _ in dirs25}) == 12 and all(d.startswith(env23["S"] + "/tmp/") and k == "0" for d, k in dirs25)
      and {"3 a.test.ts::flaky", "1 (the run itself: exit 7, no report)"} <= {l.strip() for l in out.splitlines()}, f"{out[-300:]!r} {dirs25}")
os.makedirs(os.path.join(d108, "s26"))
write_text(os.path.join(d108, "s26", "tmp"), "")
out = shell("sh", help108 + "echo READ-ON", env=dict(envp, S=os.path.join(d108, "s26"), CHECKOUT=os.path.join(d108, "co"), HEAD_SHA="x"), cwd=d108) if len(lay) == 4 else (0, "not in the text")
check("session layout: with no temporary directory to be made, reading it stops there, with status 1 (R119-P2-F1)", out[0] == 1 and "NO LAYOUT: no temporary directory" in out[1] and "READ-ON" not in out[1], str(out))
plain = [l for b in (flaky + zones) for l in b.splitlines() if "npx vitest run" in l and not re.match(r"\s*(#|fresh && )", l)]
check("text: a fresh directory before each run of the recipes, what a run writes in the clone, a branch that was set back, the restore in a shell that read the layout (R119-P3-F3, FB20-F1)", len(flaky) == 1 and len(zones) == 1 and plain == []
      and "a pass of the next run counts only if a new clone of the same commit gives it too" in flat98
      and "merge-base --is-ancestor" in rec99 and "(pytest's own exits are single digits)" in rec99, str(plain))
envci = {k: v for k, v in dict(os.environ, **OWNGIT).items() if k != "CI"}
got27 = [shell("sh", FRESH + 'echo "CI=$CI"; sh -c "echo $CI"', env=dict(envci, **e), cwd=d108)[1].split() for e in ({}, {"CI": "1"})]
gate27 = re.sub(r"(?ms)^step install.*?(?=^(say|printf) .### gate)", "step one sh -c 'echo CI=$CI'\n", [b for _, b in blocks if "step install   npm ci" in b][0])
shell("sh", gate27, env=dict(envci, L=os.path.join(d108, "L27")), cwd=RUNCLONE)
log27 = os.path.join(d108, "L27", "one.log")
check("runs: CI is set as CI sets it, by the layout and by the gate script, unless it has a value already (BT13-H1)", got27 == [["CI=true", "true"], ["CI=1", "1"]] and os.path.isfile(log27) and read_text(log27).split() == ["CI=true"], str(got27))
s28 = dict(env23, S=os.path.join(d108, "s28"))
os.makedirs(os.path.join(s28["S"], "tmp"))
out28 = shell("sh", FRESH + """cd ../co3 && fresh && echo RAN; git init -q ../run28 && cd ../run28 && git remote add origin x && git remote set-url --push origin no-push && git rev-parse --show-toplevel > .git/break-test-clone && echo build/ > .gitignore && mkdir -p build && echo old > build/old && fresh; echo "first $?"
sleep 0.05; echo x > build/left; echo y > seen; fresh; echo "second $?"; sleep 0.05; fresh; echo "third $?" """, env=s28, cwd=RUNCLONE)[1].splitlines()
every = re.findall(r"(?ms)^```(?:sh|bash)\n(.*?)^```", text["recipes"])
loose28 = [b.splitlines()[0][:60] for b in every if re.search(r"npx vitest run|-m pytest tests|node scripts/gen", b) and "fresh &&" not in b and "step install" not in b and "... full gate ..." not in b]
made = [b.replace("GENERATOR && OTHER_GENERATOR", "node one.mjs && node two.ts") for b in every if "GENERATOR && OTHER_GENERATOR" in b]
write_text(os.path.join(d108, "npxbin", "node"), "#!/bin/sh\necho generated > a\n")
os.chmod(os.path.join(d108, "npxbin", "node"), 0o755)
shell("sh", FRESH + (made[0].split("git -C ")[0]if made else ""), env=s28, cwd=os.path.join(d108, "co3"))
mine = read_text(os.path.join(d108, "co3", "a"))
left28 = [l for l in out28 if "CHANGED IN THE CLONE" in l]
check("fresh: outside a clone of the run it stops and nothing is run; in one it names what the runs so far left, in an ignored directory too, and nothing else; every block that runs tests or generators calls it (BT13-H3, BT13-H4, BT13-H5)", "RAN" not in out28 and [l for l in out28 if re.match("first|second|third", l)] == ["first 0", "second 0", "third 0"] and "NOT IN A CLONE of this run: nothing was run" in out28
      and len(left28) == 2 and [l.split() for l in out28 if re.match(" +[0-9]", l)] == [["1", "./build"], ["1", "./seen"], ["1", "."], ["1", "./build"]] * 2 and loose28 == [] and "generated" not in mine, f"{out28} {loose28} {mine!r}")
off = [b for b in every if "unshare -rn bash -c" in b]
write_text(os.path.join(d108, "npxbin", "unshare"), '#!/bin/sh\necho "$HOME" "$(ls -A "$HOME" | wc -l)"; echo "cache ${XDG_CACHE_HOME#"$HOME"}"\n')
os.chmod(os.path.join(d108, "npxbin", "unshare"), 0o755)
out29 = shell("sh", FRESH + (off[0] if off else ""), env=dict(s28, HOME=d108, XDG_CACHE_HOME=d108), cwd=RUNCLONE)[1].splitlines()
os.remove(os.path.join(d108, "npxbin", "unshare"))
check("offline: the run has an empty home directory (BT13-H2)", len(off) == 1 and any(re.fullmatch(re.escape(s28["S"]) + "/tmp/home[.]\\S+ 0", l) for l in out29) and "cache /.cache" in out29, str(out29))
out30 = shell("sh", FRESH + flaky[0] if flaky else "false", env=dict(env23, L=os.path.join(d108, "L30"), TWIN="1"), cwd=RUNCLONE)[1].splitlines()
check("order and flakiness: two tests of one name count once for each run, and the summary says how many runs are on record (BT13-H6, R120-P1-F2)", "3 a.test.ts::flaky" in [l.strip() for l in out30] and any(l.startswith("10 of 10 runs are on record") for l in out30), str(out30[-4:]))
check("text: CI's environment, an empty home for two probes, what errno0 cannot give, a run not to rerun, the kit's folder (BT13-H1, BT13-H2, BT13-H8, BT13-H9)", all(x in flat98 for x in (
    "with the environment that CI gives them (`CI=true`, and what its configuration sets)", "empty caches and an empty home directory (`HOME` and `XDG_CACHE_HOME` new ones)", "see the recipes) and an empty home directory",
    "not where the test itself waits for what the probe took away", "Every kit command after that runs from inside that folder")) and "`errno0` cannot be relied on for those that take no argument" in rec99, "")
s31 = dict(env23, S=os.path.join(d108, "s31"), CHECKOUT=os.path.join(d108, "co31"))
os.makedirs(s31["S"])
shell("sh", "git init -q co31 && cd co31 && git config user.name U && git config user.email u@u && git commit -q --allow-empty -m 1 && git remote add origin x && git remote set-url --push origin no-push", env=s31, cwd=d108)
s31["HEAD_SHA"] = shell("sh", "git -C co31 rev-parse HEAD", env=s31, cwd=d108)[1]
in31 = ("mkclone one && cp -a one-src/. . 2> /dev/null; cp -a \"$S/one\" \"$S/copy\"; cd \"$S/one\" && mkdir sub; for d in \"$CHECKOUT\" \"$S/copy\" \"$S/one\" \"$S/one/sub\"; do cd \"$d\"; fresh 2> /dev/null; echo \"$?\"; done")
got31 = shell("sh", help108 + in31, env=s31, cwd=s31["S"])[1].splitlines() if len(lay) == 4 else []
got31 += [str(shell("sh", gate27, env=dict(s31, L=os.path.join(d108, "L31" + x)), cwd=os.path.join(d, ""))[0]) for x, d in (("a", s31["CHECKOUT"]), ("b", os.path.join(s31["S"], "copy")), ("c", os.path.join(s31["S"], "one"))) if os.path.isdir(d)]
check("fresh and the gate script: a clone is known by the mark that mkclone leaves, its own path: a checkout whose push address is no-push, and a copy of a clone, are not taken for one (R121-P1-F1, R121-P2-F1, R121-P3-F1)", [l for l in got31 if re.fullmatch("[0-9]+", l)] == ["1", "1", "0", "0", "2", "2", "0"], str(got31))
one31 = os.path.join(s31["S"], "one") if os.path.isdir(os.path.join(s31["S"], "one")) else RUNCLONE
out32 = shell("sh", FRESH + "fresh 2> /dev/null; sleep 0.05; for d in a b c d e f; do mkdir -p $d/deep; for i in 1 2 3 4; do echo x > $d/deep/$i; done; done; fresh", env=s31, cwd=one31)[1].splitlines()
list32 = os.path.join(one31, ".git", "break-test-ran.left")
check("fresh: every directory in which the last run left a file is named, and every file is in a list, however many (FB22-F1)", [l.split() for l in out32 if re.match(" +[0-9]", l)] == [["4", f"./{d}"] for d in "abcdef"] + [["4", f"./{d}/deep"] for d in "abcdef"]
      and os.path.isfile(list32) and len(read_text(list32).splitlines()) == 24, str(out32))
write_text(os.path.join(d108, "npxbin", "find"), "#!/bin/sh\necho ./some; exit 1\n")
os.chmod(os.path.join(d108, "npxbin", "find"), 0o755)
out33 = [shell("sh", FRESH + "fresh && echo RAN; echo \"$? $TMPDIR\"", env=dict(s31, TMPDIR="/kept"), cwd=one31)[1].splitlines()]
os.remove(os.path.join(d108, "npxbin", "find"))
out33.append(shell("sh", FRESH + "rm -f .git/break-test-ran; ln -s /nonexistent-dir/x .git/break-test-ran; fresh && echo RAN; echo \"$? $TMPDIR\"; rm .git/break-test-ran", env=dict(s31, TMPDIR="/kept"), cwd=one31)[1].splitlines())
check("fresh: a clone that cannot be searched, or marked, stops the run, and TMPDIR stays as it was (R121-P1-F2, R121-P1-F3, R121-P2-F2, R121-P2-F3)", all(any(re.fullmatch("[12] /kept", l) for l in o) and "RAN" not in o for o in out33) and any("could not be searched" in l for l in out33[0]), str(out33))
again = re.sub("(?m)^step (prepare|typecheck|lint|build) .*\\n", "", [b for _, b in blocks if "step install   npm ci" in b][0]).replace("npm ci", "true").replace("npx vitest run", "sh -c 'sleep 0.05; echo x > kept.txt'")
shell("sh", "rm -f .git/break-test-ran*", cwd=RUNCLONE)
out34 = [shell("sh", again, env=dict(s31, L=os.path.join(d108, "L34" + x)), cwd=RUNCLONE)[1].splitlines() for x in "ab"]
out35 = shell("sh", FRESH + "fresh 2> /dev/null; sleep 0.05; mkdir -p later; echo x > later/one; fresh", env=s31, cwd=RUNCLONE)[1].splitlines()
shell("sh", "rm -f kept.txt later/one .git/break-test-ran*", cwd=RUNCLONE)
check("the gate script: run again in a clone, it says that the clone is not new; what it left is still named two runs later (R121-P3-F2)", len(out34[1]) > 1 and ["NOT A NEW CLONE" in "".join(o) for o in out34] == [False, True] and [l.split() for l in out35 if re.match(" +[0-9]", l)] == [["1", "./kept.txt"], ["1", "./later"], ["1", "."], ["1", "./later"]], f"{out34} {out35}")
check("text: what a project does only where CI is set, CI in the bare environment, an install that keeps things at home, the cache directory's own variable (R121-P1-F4)", "Read first what the project does only where `CI` is set" in flat98 and "but for what the install step itself keeps there" in flat98 and len(bare18) == 1 and 'CI="$CI"' in bare18[0]
      and "Where the install step keeps things at home (Go, Cargo, Maven, a browser for the tests), run it again at this line" in rec99.replace("# ", ""), "")
shell("sh", "git init -q many && cd many && git -c user.name=U -c user.email=u@u -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -q --allow-empty -m 1 && git remote add origin x && git remote set-url --push origin no-push && git rev-parse --show-toplevel > .git/break-test-clone", env=s31, cwd=d108)
out36 = shell("sh", FRESH + "fresh 2> /dev/null; sleep 0.05; mkdir var 'odd'; echo 1 > var/fixture; echo 1 > \"odd/a\nb\"; fresh 2> /dev/null; sleep 0.05; "
              "for i in $(seq 100 160); do mkdir -p .venv/lib/p$i/__pycache__; echo x > .venv/lib/p$i/__pycache__/a; done; fresh", env=s31, cwd=os.path.join(d108, "many"))[1].splitlines()
rows36 = [l.split() for l in out36 if re.match(" +[0-9]", l)]
check("fresh: a leftover is seen beside a tree of more than forty directories, after a second install, and with a newline in its name (FB23-F1, R122-P1-F1, R122-P2-F1)", rows36[:3] == [["61", "./.venv"], ["1", "./odd"], ["1", "./var"]] and ["1", "./var"] in rows36[3:6] and out36[-1:] == ["23 more directories: read the file"]
      and "./odd/a?b" in read_text(os.path.join(d108, "many", ".git", "break-test-ran.left")).splitlines(), str(out36[:8] + out36[-2:]))
got37 = []
for x in "ab":
    shell("sh", "rm -f .git/break-test-ran" + ("; ln -s /nonexistent-dir/x .git/break-test-ran" if x == "b" else ""), env=s31, cwd=os.path.join(d108, "many"))
    got37.append(shell("sh", again.replace("echo x > kept.txt", "true"), env=dict(s31, L=os.path.join(d108, "L37" + x)), cwd=os.path.join(d108, "many"))[1].splitlines())
check("the gate script: a mark that cannot be made fails the gate (R122-P3-F1)", ["### gate rc=0" in got37[0], "### gate rc=1" in got37[1], "### test1 rc=0" in got37[1], "### .git/break-test-ran could not be made" in got37[1]] == [True] * 4, str(got37))
check("text: what the list of leftovers shows and where it is whole, a clone with its install alone for the offline probe (FB23-F1)", "It prints the number of files under each top entry, then the directories, and the name of the file that lists them all, to be read where the print was cut" in flat98
      and "Use a clone that has had its install and nothing else" in rec99, "")
shell("sh", "git init -q odd40 && cd odd40 && git remote add origin x && git remote set-url --push origin no-push && git rev-parse --show-toplevel > .git/break-test-clone && echo x > gone && echo x > kept && echo ign/ > .gitignore && git add . && "
            "git config user.name U && git config user.email u@u && git commit -q -m 1", env=s31, cwd=d108)
out40 = shell("sh", FRESH + "fresh && echo x > atonce; mkdir -p empty nested/.git; echo x > nested/.git/left; rm gone; fresh; cat .git/break-test-ran.left", env=s31, cwd=os.path.join(d108, "odd40"))[1].splitlines()
check("fresh: an empty directory, a committed file that is gone, a file in another repository's .git and one written right after the mark are named (BT14-H6, BT14-H7, BT14-H10, R123-P1-F1)", {"./atonce", "./empty", "./nested/.git/left", "gone"} <= set(out40) and not {"./kept", "./nested"} & {l for l in out40 if not l.startswith(" ")}, str(out40))
outf = re.findall("(?ms)^outside[(][)] .*?^[)]\n", lay[0])[0] if lay and "outside() (" in lay[0] else "outside() { false; }\n"
was41 = tempfile.mkdtemp(prefix="btgate-", dir="/tmp")
write_text(os.path.join(was41, "old"), "")
shell("sh", "sleep 0.05; true > started; sleep 0.05", env=s31, cwd=s31["S"])
write_text(os.path.join(was41, "new"), "")
os.makedirs(os.path.join(was41, "empty"))
write_text(os.path.join(s31["S"], "own"), "")
said41 = shell("sh", outf + "outside", env=s31, cwd=d108)[1].splitlines()
none41 = shell("sh", outf + "outside", env=dict(s31, S="/nonexistent"), cwd=d108)
os.rmdir(os.path.join(was41, "empty"))
for x in ("old", "new"):
    os.remove(os.path.join(was41, x))
os.rmdir(was41)
check("outside: what the run's user wrote in /tmp since the run began is named, not what was there, nor what is in the scratch directory (BT14-H1)", was41 + "/new" in said41 and was41 + "/old" not in said41 and s31["S"] + "/own" not in said41, str([l for l in said41 if "btgate-" in l or l.startswith(s31["S"])]))
check("outside: an empty directory made at a fixed place is named, and a run whose start is not on record is said, not passed over (R124-P1-F1, R124-P2-F1)", was41 + "/empty" in said41 and none41[0] == 1 and "NOT LOOKED AT" in none41[1], f"{none41}")
write_text(os.path.join(d108, "npxbin", "node"), "#!/bin/sh\necho ran >> \"$RAN\"; case $GEN in fail) exit 1 ;; new) echo x > new.json ;; drift) echo two > kept ;; ign) mkdir -p ign; echo x > ign/out ;; esac\n")
got42 = []
for x, d in (("fail", "odd40"), ("new", "odd40"), ("drift", "odd40"), ("same", "odd40"), ("drift", "co31")):
    shell("sh", "git checkout -q -- . 2> /dev/null; git clean -ffdxq", env=s31, cwd=os.path.join(d108, "odd40"))
    ran42 = os.path.join(d108, "ran42-" + str(len(got42)))
    got42.append((shell("sh", FRESH + (made[0].split("git -C ")[0] if made else "") + '\nexit "$?"', env=dict(s31, GEN=x, RAN=ran42), cwd=os.path.join(d108, d))[0] != 0, os.path.exists(ran42)))
check("generated files: a generator that fails, or writes a new file, is no pass; outside a clone neither it nor git runs (BT14-H2)", got42 == [(True, True), (True, True), (True, True), (False, True), (True, False)], str(got42))
shell("sh", "git checkout -q -- .; git clean -ffdxq", env=s31, cwd=os.path.join(d108, "odd40"))
out44 = shell("sh", FRESH + (made[0].split("git -C ")[0] if made else "false"), env=dict(s31, GEN="ign", RAN=os.path.join(d108, "ran44")), cwd=os.path.join(d108, "odd40"))
check("generated files: what a generator writes where git ignores it is named, and is no drift; the block's status is the check's own (R124-P3-F1)", out44[0] == 0 and "WRITTEN, BUT IGNORED: ./ign/out" in out44[1].splitlines() and "DRIFT" not in out44[1] and len(made) == 1 and "ls-files --eol" not in made[0], str(out44))
s31["B"] = "break-test/r"
got43 = shell("sh", help108 + 'mkclone fix/clone && cd "$S/fix/clone" && git config user.name U && git config user.email u@u && git commit -q --allow-empty -m fix && cd "$S"; '
              + 'git -C fix/clone switch -q -c "$B"; recheck "$S/fix/clone"; for c in fix/clone recheck-*/clone; do git -C $c log -1 --format=%s; done', env=s31, cwd=s31["S"])[1].splitlines() if len(lay) == 4 else []
check("session layout: the clone that a fix's pass is tried in again has the fix (BT14-H3)", got43[-2:] == ["fix", "fix"] and any(l.startswith("recheck in ") for l in got43), str(got43))
check("text: fixed places, the gate script without fresh, what changed and by whom, a step left out of the gate (BT14-H1, BT14-H4, BT14-H5, BT14-H8)", all(x in flat98 for x in ("**Nothing from fixed places outside the clone** (`/tmp/x`, a local service's data). Search the tests for them.", "a later install and your own edits show too", "(but for what section 1 leaves out)"))
      and "before each run of tests or generators but the gate script's" in rec99 and "\noutside\n```" in text["recipes"], "")
out45 = shell("sh", help108 + 'cd "$S/fix/clone" && echo more > uncommitted; cd "$S"; mkdir was; mv recheck-* was; recheck "$S/fix/clone"; echo "rc $?"; echo x > fix/clone/.git/index; rm fix/clone/uncommitted; recheck "$S/fix/clone"; echo "rc $?"; ls -d recheck-*', env=s31, cwd=s31["S"])[1] if len(lay) == 4 else ""
check("session layout: a fix that is not committed is not taken for one in the clone it is tried in again (FB25-F2)", [l for l in out45.splitlines() if l.startswith("rc ")] == ["rc 1"] * 2 and "?? uncommitted" in out45 and "\nrecheck-" not in "\n" + out45, out45)
out46 = shell("sh", help108 + """for c in side1 side2 side3/clone; do mkclone $c > /dev/null && (cd "$S/$c" && [ ! -e ../bt15 ] && echo new || echo seen; true > ../bt15); done; rm bt15""", env=s31, cwd=s31["S"])[1].split() if len(lay) == 4 else []
check("session layout: a clone alone in its directory does not see what a run left beside another clone (BT15-H1)", out46 == ["new", "seen", "new"] and "alone in a directory of its own (`mkclone clean/clone`)" in flat98, str(out46))
out47 = shell("sh", FRESH + """cd "$S/one" && fresh 2> /dev/null && (newhome && echo "$HOME $(ls -A "$HOME" | wc -l)" "${XDG_CACHE_HOME#"$HOME"}" "$XDG_CONFIG_HOME $XDG_DATA_HOME $XDG_STATE_HOME"); echo "$HOME" """,
              env=dict(s31, HOME=d108, XDG_CACHE_HOME=d108, XDG_CONFIG_HOME=d108, XDG_DATA_HOME=d108, XDG_STATE_HOME=d108), cwd=d108)[1].splitlines()
check("session layout: with newhome a run has a home of its own, no directory of the user's (BT15-H2)", len(out47) == 2 and out47[0].startswith(s31["S"] + "/tmp/home.") and out47[0] == "{0} 0 /.cache {0}/.config {0}/.local/share {0}/.local/state".format(out47[0].split(" 0 ")[0]) and out47[1] == d108, str(out47))
out48 = shell("sh", "mkdir -m 700 s48; git -C co31 branch -q main 2> /dev/null; " + help108 + """mkclone fix/clone && cd "$S/fix/clone" && git switch -q -c "$B" && git config user.name U && git config user.email u@u && for i in 1 2; do
git commit -q --allow-empty -m "fix $i"; recheck "$S/fix/clone" > /dev/null; echo "rc $?"; done; git -C "$CHECKOUT" fetch -q "$S/fix/clone" "$B:$B"; mv "$S"/recheck-"$(git rev-parse --short HEAD)" "$S/was"; recheck "$CHECKOUT" > /dev/null; echo "rc $?"
for c in "$S"/recheck-*/clone; do git -C "$c" log -1 --format=%s; git -C "$c" rev-parse -q --verify origin/main > /dev/null && echo main; done | sort; git -C "$CHECKOUT" branch -q -D "$B" """,
              env=dict(s31, S=os.path.join(d108, "s48"), B="break-test/bt15", FROM=s31["CHECKOUT"]), cwd=d108)[1].splitlines() if len(lay) == 4 else []
check("session layout: each fix is tried in a clone of its own, with the checkout's origin/main, and the tip of a branch committed in the checkout too (BT15-H7, BT15-H8, FB26-F1)", out48 == ["rc 0"] * 3 + ["fix 1", "fix 2", "main", "main"], str(out48))
write_text(os.path.join(d108, "npxbin", "node"), "#!/bin/sh\ncase $GEN in new) echo x > api.gen ;; commit) echo two > kept; git commit -q -a -m gen ;; esac\n")
write_text(os.path.join(d108, "ign49"), "[core]\n\texcludesFile = " + os.path.join(d108, "ign49.txt") + "\n")
write_text(os.path.join(d108, "ign49.txt"), "*.gen\n")
got49 = []
for x, stub in (("same", False), ("new", False), ("commit", False), ("same", True)):
    shell("sh", "git reset -q --hard \"$(git rev-list --max-parents=0 HEAD)\"; git clean -ffdxq", env=s31, cwd=os.path.join(d108, "odd40"))
    if stub:
        write_text(os.path.join(d108, "npxbin", "git"), "#!/bin/sh\nfor a; do [ \"$a\" != status ] || exit 128; done\nPATH=${PATH#*:} exec git \"$@\"\n")
        os.chmod(os.path.join(d108, "npxbin", "git"), 0o755)
    got49.append(shell("sh", FRESH + (made[0] if made else "") + '\nexit "$?"', env=dict(s31, GEN=x, GIT_CONFIG_GLOBAL=os.path.join(d108, "ign49")), cwd=os.path.join(d108, "odd40"))[0])
os.remove(os.path.join(d108, "npxbin", "git"))
check("generated files: output that only the user's own ignore file covers, or that the generator commits, is drift, and a status that cannot be read is no pass (BT15-H5, BT15-H6, R125-P1-F1, R125-P3-F2)", len(made) == 1 and [r == 0 for r in got49] == [True, False, False, False], str(got49))
cut50 = [b for _, b in blocks if "step install   npm ci" in b][0].split("[ -e $m ] ||")[0].replace("npm ci", "true")
cut50 = re.sub("(?m)^step (prepare|typecheck|lint) .*\\n", "", cut50).replace("npm run build", "sh -c 'kill -9 $PPID'")
shell("sh", "rm -f .git/break-test-ran*", cwd=RUNCLONE)
out50 = [shell("sh", b, env=dict(s31, L=os.path.join(d108, "L50" + x)), cwd=RUNCLONE) for x, b in (("a", cut50), ("b", again))]
shell("sh", "rm -f kept.txt .git/break-test-ran*", cwd=RUNCLONE)
check("the gate script: after a gate that was cut short before its tests, it says that the clone is not new (BT15-H12)", out50[0][0] != 0 and ["NOT A NEW CLONE" in o for _, o in out50] == [False, True] and "### gate rc=0" in out50[1][1], str(out50))
check("text: what fresh and outside do not see, a fix verified and handed over only after its recheck (BT15-H1, BT15-H2, BT15-H4, BT15-H9, BT15-H10, BT15-H11)", all(x in flat98 for x in ("alone in a directory of its own (`mkclone NAME/clone`), since a run can leave files beside its clone as well. `fresh` does not look there, nor in the clone's `.git`",
    "The fix is verified, and in the default setup handed over, only once it passes there too", "After every commit on it that passed the recheck of section 4, step 6, and every revert, corpus or report commit, hand that branch", "as it can on what was there before the run, which `outside` does not list"))
      and all(x in rec99.replace("# ", "") for x in ("It does not see an ignored file that is gone, what is in the clone's .git (a tag, a hook), or what is beside the clone", "`fresh && (newhome && REPRO)`", "a fixed place that the search of the tests found goes in the report")), "")
java51 = """newhome && echo "$JAVA_TOOL_OPTIONS" | sed "s#$HOME#HOME#"; ! command -v java > /dev/null || java -XshowSettings:properties -version 2>&1 | sed -n "s#^ *user.home = $HOME#user.home = HOME#p" """
os.makedirs(os.path.join(d108, "s 51", "tmp"), exist_ok=True)
out51 = shell("sh", FRESH + java51, env=dict(s31, S=os.path.join(d108, "s 51"), JAVA_TOOL_OPTIONS="-Dbt=1"), cwd=d108)[1].splitlines()
check("session layout: newhome tells a JVM the empty home too, one with a space in its name, and keeps the options it had (FB27-F1)", out51 == ["-Dbt=1 -Duser.home='HOME'"] + (["user.home = HOME"] if shutil_which("java") else []), str(out51))
shell("sh", """git init -q co52 && cd co52 && git config user.name U && git config user.email u@u && echo 'mkdir -p "$HOME/.cache" && echo lib > "$HOME/.cache/made"' > build.sh && echo 'grep -q lib "$HOME/.cache/made"' > test.sh && git add . && git commit -q -m 1 && mkdir ../s52 ../home52""", env=s31, cwd=d108)
write_text(os.path.join(d108, "s52", "gate.sh"), re.sub("(?m)^step (install|prepare|typecheck|lint) .*\\n", "", [b for _, b in blocks if "step install   npm ci" in b][0]).replace("npm run build", "sh build.sh").replace("npx vitest run", "sh test.sh"))
line52 = re.search(r'`[(](newhome && [{] rc=0; L="[$]S/logs/clean" sh "[$]S/gate.sh" [|][|] rc=.*? exit "[$]rc"; [}])[)]`', rec99)
out52 = shell("sh", help108 + """mkclone probe/clone && (cd "$S/probe/clone" && L="$S/logs/a" sh "$S/gate.sh"); """ + lay[1] + "\ntrue > build.sh; git config user.name U; git config user.email u@u; git commit -q -a -m fix; " + (final[0] if final else "").replace('\nfinal "$CHECKOUT"', '\nfinal "$S/fix/clone"')
              + '\ncd "$S/clone-final/clone" && L="$S/logs/own" sh "$S/gate.sh"; git -C "$S/clone-final/clone" status > /dev/null; rm -f .git/break-test-ran*; echo EMPTY; (' + (line52[1] if line52 else "true") + ")",
              env=dict(s31, HOME=os.path.join(d108, "home52"), S=os.path.join(d108, "s52"), CHECKOUT=os.path.join(d108, "co52"), B="break-test/r", HEAD_SHA=shell("sh", "git rev-parse HEAD", cwd=os.path.join(d108, "co52"))[1].strip(), FROM=os.path.join(d108, "co52")), cwd=d108)[1] if len(lay) == 4 else ""
check("the final gate: with the empty home a fix that breaks a build step does not pass on what an earlier run built at home, and the clone is new to it (R126-P1-F1)", re.findall("(?m)^(?:### gate rc=.|EMPTY|### NOT A NEW CLONE)", out52) == ["### gate rc=0", "### gate rc=0", "EMPTY", "### gate rc=1"], out52)
os.makedirs(os.path.join(d108, "tpl53", "info"), exist_ok=True)
write_text(os.path.join(d108, "tpl53", "info", "exclude"), "*.gen\n")
out53 = shell("sh", help108 + """mkdir "$S/used" && true > "$S/used/left"; mkclone used/clone; echo "rc $?"; ls "$S/used"; mkclone unused/clone; echo "rc $?"; true > "$S/unused/clone/x.gen"; git -C "$S/unused/clone" status --porcelain""",
              env=dict(s31, GIT_TEMPLATE_DIR=os.path.join(d108, "tpl53")), cwd=s31["S"])[1].splitlines() if len(lay) == 4 else []
check("session layout: a clone to be alone in its directory is not made in one that is there already, and has no ignore rules of the user's git template (R126-P1-F2, R126-P3-F1)", [l for l in out53 if not l.startswith(("NO CLONE", "mkdir"))] == ["rc 1", "left", "rc 0", "?? x.gen"], str(out53))
check("text: the final gate is run as the clean-checkout probe was, and compared with it; what an empty home does not reach (R126-P1-F1, FB27-F1)", all(x in flat98 for x in ("as probe 1 ran it, the clone alone in its directory and the home directory empty", "since the final gate is run the same way and compared with it", "the recheck of a fix (section 4, step 6) and the final gate take an empty one",
      "say in the report that a pass can rest on what is there")) and line52 is not None and "a program that asks the account for its home (ssh, for one; not a JVM" in rec99 and "other than Go's, Cargo's, Gradle's, npm's and pnpm's, which `newhome` sees to" in rec99, "")
pin171 = open(os.path.join(SK, "scripts", "pin.sh"), encoding="utf-8").read()
hand54 = [b for _, b in blocks if "NO HAND-OFF" in b]
out54 = []
for x in ("file", "dir", "hook"):
    t54 = os.path.join(d108, "tpl54" + x)
    os.makedirs(os.path.join(t54, "mine"))
    for f in ("exclude", "attributes", "post-commit"):
        write_text(os.path.join(t54, "mine", f), "KEEP\n")
    shell("sh", {"file": 'mkdir t; mkdir t/info; for f in exclude attributes; do ln -s "$PWD/mine/$f" t/info/$f; done', "dir": 'mkdir t; ln -s "$PWD/mine" t/info', "hook": 'mkdir -p t/hooks; ln -s "$PWD/mine/post-commit" t/hooks/post-commit'}[x], cwd=t54)
    got54 = shell("sh", "mkdir s54" + x + "; " + help108 + 'mkclone clone; echo "rc $?"; BASE_SHA=$HEAD_SHA; (cd "$S/clone" && echo z > z54 && git add z54 && git -c core.hooksPath=/dev/null -c user.name=U -c user.email=u@u -c commit.gpgsign=false commit -qm z); HEAD_SHA=$(git -C "$S/clone" rev-parse HEAD); ' + (hand54[0] if hand54 else "false") + '\necho "rc $?"',
                env=dict(s31, S=os.path.join(d108, "s54" + x), CHECKOUT=os.path.join(d108, "co52"), FROM=os.path.join(d108, "co52"), HEAD_SHA=shell("sh", "git rev-parse HEAD", cwd=os.path.join(d108, "co52"))[1].strip(), GIT_TEMPLATE_DIR=os.path.join(t54, "t")), cwd=d108)[1] if len(lay) == 4 else ""
    out54.append(([l for l in got54.splitlines() if l.startswith("rc ")], [read_text(os.path.join(t54, "mine", f)) for f in ("exclude", "attributes", "post-commit")]))
check("clones and the hand-off: a file or a directory of the user's that their git template links to is not written, and a linked hook of it does not reject a clone (R127-P1-F1, R127-P2-F1, R127-P3-F1, FB28-F1)", len(hand54) == 1 and out54 == [(["rc 0"] * 2, ["KEEP\n"] * 3)] * 3 and "--template=" in pin171.split(" clone -q ")[1], str(out54))
opts55 = """newhome && export JAVA_TOOL_OPTIONS=-Dfile.encoding=UTF-8 && echo "$_JAVA_OPTIONS" | sed "s#$HOME#HOME#"; ! command -v java > /dev/null || java -Duser.home=/z -XshowSettings:properties -version 2>&1 | sed -n "s#^ *user.home = $HOME#user.home = HOME#p" """
out55 = [shell("sh", FRESH + opts55, env=dict({k: v for k, v in s31.items() if k not in ("JDK_JAVA_OPTIONS", "_JAVA_OPTIONS")}, **e), cwd=d108)[1].splitlines() for e in ({}, {"JDK_JAVA_OPTIONS": "-Duser.home=/x", "_JAVA_OPTIONS": "-Duser.home=/y"})]
check("session layout: newhome holds against JVM options of the user's, and of a gate that sets JAVA_TOOL_OPTIONS itself (R127-P1-F2, R127-P2-F2, FB29-F1)", out55 == [a + (["user.home = HOME"] if shutil_which("java") else []) for a in (["-Duser.home='HOME'"], ["-Duser.home=/y -Duser.home='HOME'"])], str(out55))
check("text: a log directory for each run, set-up that keeps things at home after newhome, a check that an empty home stops run with the user's too, what still leads to the user's home (R127-P1-F3)", '`L="$S/logs/final"` for the final gate' in rec99 and "goes in there too, after `newhome`" in rec99 and "`env | sed -n 's|^\\([A-Za-z0-9_]*\\)=/.*|\\1|p'` names them" in rec99 and "run such a check with the user's home as well" in flat98, "")
check("text: a Python that uv installs for the run puts nothing in the user's ~/.local/bin; an empty home is looked at after the run (FB29-F2, FB29-F1)", re.findall("[^ `]+(?= uv python install 3.10 )", flat98) == ["UV_PYTHON_INSTALL_BIN=0;"] and "The `ls` shows what the run kept in the new home" in rec99, "")
out56 = [shell("sh", help108 + c + '; echo "rc $?"', env=s31, cwd=s31["S"])[1] for c in ('mkdir "$S/used56"; mkclone used56/probe', "mkclone new56/probe", '(mkclone "")')] if len(lay) == 4 else []
check("session layout: a clone in any directory that is there already is refused, and one with no name (R128-P2-F1)", [("is there already" in o, re.findall("(?m)^rc .*", o)) for o in out56[:2]] == [(True, ["rc 1"]), (False, ["rc 0"])] and "mkclone needs a name" in out56[2] and "rc 0" not in out56[2], str(out56))
pin57 = pin[1:]
owned57 = re.findall(r"(?ms)^owned\(\) \(.*?^\)\n", lay[0]) if lay else []
os.makedirs(os.path.join(d108, "bin57"), exist_ok=True)
for t57 in ("rm", "mv"):
    write_text(os.path.join(d108, "bin57", t57), f'#!/bin/sh\nn=$(($(cat "$CNT") + 1)); echo $n > "$CNT"; [ $n != "$AT" ] || sh -c "$EDIT"\nPATH=${{PATH#*:}} exec {t57} "$@"\n')
    os.chmod(os.path.join(d108, "bin57", t57), 0o755)
lost57, stops57, seen57 = [], [], 0
for name57, edit57 in (("m.txt", "echo user >> m.txt"), ("n.txt", "echo user > n.txt")) if pin57 and owned57 else ():
    at57, all57 = 0, 1
    while at57 < all57:
        at57 += 1
        w57 = os.path.join(d108, f"w57-{name57}-{at57}")
        shell("sh", f"""mkdir '{w57}' && cd '{w57}' && git init -q -b main co && cd co && git config user.name U && git config user.email u@u && echo base > m.txt && echo base > d.txt && git add . && git commit -q -m 1 && mkdir ../s && git clone -q . ../s/p && echo theirs > way &&
cd ../s/p && echo fix >> m.txt && rm d.txt && echo new > n.txt && mkdir way && echo w > way/w && git add -A && git diff --cached --binary HEAD > ../fix.patch; echo fix > ../msg.txt; echo 0 > ../cnt""", env=dict(os.environ, **OWNGIT), cwd=d108)
        rc57, out57 = shell("sh", as_file(owned57[0] + 'HEAD_SHA=$(git -C "$CHECKOUT" rev-parse HEAD)\n', "as files 57") + "m.txt d.txt n.txt way/w", env=dict({k: v for k, v in s31.items() if k != "GIT_TEMPLATE_DIR"}, S=os.path.join(w57, "s"), CHECKOUT=os.path.join(w57, "co"), B="main", CNT=os.path.join(w57, "s", "cnt"),
                            AT=str(at57), EDIT=f"cd '{w57}/co' && {edit57}", PATH=os.path.join(d108, "bin57") + ":" + os.environ.get("PATH", os.defpath), GIT_COMMITTER_NAME="U", GIT_COMMITTER_EMAIL="u@u", GIT_AUTHOR_NAME="U", GIT_AUTHOR_EMAIL="u@u"), cwd=w57)
        all57 = int(read_text(os.path.join(w57, "s", "cnt")))
        p57 = os.path.join(w57, "co", name57)
        stops57.append((rc57, read_text(os.path.join(w57, "co", "d.txt")) if os.path.isfile(os.path.join(w57, "co", "d.txt")) else "gone", [x for x in os.listdir(os.path.join(w57, "co")) if "break-test" in x]))
        if at57 <= all57:
            seen57 += 1
            if not (os.path.isfile(p57) and "user" in read_text(p57)):
                lost57.append((name57, at57, out57[-200:]))
check("the pinned branch: where git stops halfway, what the user saves at that moment is not lost, before any command that moves or removes a file", seen57 >= 4 and lost57 == [] and set(map(str, stops57)) == {str((1, "base\n", []))}, f"{seen57} edits; lost: {lost57}; {stops57}")
out58 = shell("sh", help108 + 'ln -s "$S/nowhere" "$S/dangling"; mkclone dangling; echo "rc $?"; readlink "$S/dangling"; mkclone dangling/clone; echo "rc $?"', env=s31, cwd=s31["S"])[1] if len(lay) == 4 else ""
check("mkclone: a link to nothing where the clone would be is refused, and left as it is (R129-P1-F1, R129-P2-F1)", re.findall("(?m)^rc .*", out58) == ["rc 1"] * 2 and out58.count("is there already") == 2 and s31["S"] + "/nowhere" in out58.splitlines(), out58)
shell("sh", "git init -q bad59 && cd bad59 && git rev-parse --show-toplevel > .git/break-test-clone && echo x > .git/index", env=s31, cwd=d108)
out59 = shell("sh", again, env=dict(s31, L=os.path.join(d108, "L59")), cwd=os.path.join(d108, "bad59"))
check("the gate script: a clone that git cannot read fails the gate, and its commit is said not to be known", out59[0] == 1 and "### commit and changed files NOT KNOWN: git cannot read the clone, in " in out59[1] and "### gate rc=1" in out59[1] and "### test1 rc=0" in out59[1], str(out59))
write_text(os.path.join(d108, "r60.json"), json.dumps({"numTotalTests": 2, "numPassedTests": 0, "numFailedTests": 2, "testResults": [{"name": os.path.join(d108, "a.js"), "status": "failed", "assertionResults": [{"fullName": "one\ntwo", "status": "failed"}, {"fullName": "one\\ntwo", "status": "failed"}, {"fullName": "(the file)", "status": "failed"}, {"fullName": "one", "status": "failed"}]}, {"name": os.path.join(d108, "b.js"), "status": "failed", "assertionResults": []}]}))
run(["python3", "-I", "summarize.py", "r60.json", "o60.txt"], cwd=d108)
got60 = read_text(os.path.join(d108, "o60.txt")).splitlines() if os.path.isfile(os.path.join(d108, "o60.txt")) else []
check("summarize.py: a test's name with a newline in it is one line, and no two failures are written alike (R128-P3-F2, R130-P4-F1, R130-P4-F3)", got60 == ["a.js::(the file)", "a.js::one", "a.js::one\\\\ntwo", "a.js::one\\ntwo", "b.js (the file)"], str(got60))
check("text: uv's variables hold for the commands of one job and no others, nor for an empty home; a limit that cannot be set runs nothing, an empty new home proves nothing by itself (FB31-F1, FB32-F1, FB30-F1, R129-P1-F2, R129-P2-F2, R129-P3-F1)", '`( export UV_PYTHON=3.10 UV_PYTHON_INSTALL_DIR="$S/py" UV_CACHE_DIR="$S/uv-cache" UV_PYTHON_INSTALL_BIN=0; uv python install 3.10 && JOB )`' in flat98 and rec99.count("UV_PYTHON=") == rec99.count('For uv, `export UV_PYTHON="$PWD/.venv/bin/python"` in that clone sends it there (it holds for every uv command after it') + rec99.count("( export UV_PYTHON=3.10 ") == 2 and "can take another one there without failing: the install's log says which" in rec99 and "( ulimit -n 256 && NODE_OPTIONS" in text["recipes"] and "find the place it used, or say in the report that a pass can rest on the user's own" in rec99, "")
w61 = os.path.join(d108, "w61")
shell("sh", f"""mkdir '{w61}' && cd '{w61}' && git init -q -b main co && cd co && git config user.name U && git config user.email u@u && echo base > m.txt && echo base > e.txt && git add . && git commit -q -m 1 && mkdir ../s && git clone -q . ../s/p && echo theirs > way &&
cd ../s/p && rm m.txt && mkdir -p m.txt/deep way && echo i > m.txt/deep/in && echo fix >> e.txt && echo w > way/w && git add -A && git diff --cached --binary HEAD > ../fix.patch; echo fix > ../msg.txt""", env=dict(os.environ, **OWNGIT), cwd=d108)
out61 = shell("sh", (as_file(owned57[0] + 'HEAD_SHA=$(git -C "$CHECKOUT" rev-parse HEAD)\n', "as files 57") + "m.txt m.txt/deep/in e.txt way/w" if owned57 and pin57 else "false") + '\necho "rc $?"; git -C "$CHECKOUT" status --porcelain; cat "$CHECKOUT/way"', env=dict(s31, S=os.path.join(w61, "s"), CHECKOUT=os.path.join(w61, "co"), B="main", GIT_COMMITTER_NAME="U", GIT_COMMITTER_EMAIL="u@u", GIT_AUTHOR_NAME="U", GIT_AUTHOR_EMAIL="u@u"), cwd=w61)[1]
check("the pinned branch: where git stops halfway a file whose place a directory took is back, and what is set aside goes into a new directory (R130-P2-F1)", re.findall("(?m)^(?:rc .*|theirs|[ MADRC?]{2} .*)$", out61) == ["rc 1", "?? way", "theirs"] and 'mktemp -d "$CHECKOUT/$f.break-test.XXXXXX"' in text["recipes"], out61)
os.makedirs(os.path.join(d108, "s62", "tmp"))
write_text(os.path.join(d108, "s62", "gate.sh"), "mkdir \"$HOME/kept\"; exit 3\n")
out62 = shell("bash", FRESH + "set -e\n(" + (line52[1] if line52 else "true") + ")", env=dict(s31, S=os.path.join(d108, "s62")), cwd=d108)
check("the empty home: a gate that fails leaves its status and the listing, under set -e too (R130-P2-F2)", out62[0] == 3 and out62[1].split() == ["kept"], str(out62))
v63 = [os.path.join(d108, "mine 63"), os.path.join(d108, "conda63"), os.path.join(s31["S"], "own63")]
for v in v63:
    os.makedirs(os.path.join(v, "bin"), exist_ok=True)
out63 = [shell("sh", help108 + 'printf "%s\\n" "$PATH" | tr : "\\n" | grep -E "(mine |conda|own)63/bin"; echo "${VIRTUAL_ENV-none} ${CONDA_PREFIX-none} $PIP_REQUIRE_VIRTUALENV"', env=dict({k: v for k, v in s31.items() if k not in ("VIRTUAL_ENV", "CONDA_PREFIX")}, PATH=v63[i] + "/bin:" + v63[1] + "/bin:" + os.environ.get("PATH", os.defpath), VIRTUAL_ENV=v63[i], CONDA_PREFIX=v63[1]), cwd=d108)[1].splitlines() for i in (0, 2)] if len(lay) == 4 else []
check("session layout: an environment of the user's that is active is left out of the shell, one of the run's is not, and pip installs into neither theirs nor the machine's (BT16-H1)", [sorted(l.replace(d108, "D") for l in o) for o in out63] == [sorted(["none none 1", "LEFT OUT of this shell: D/mine 63", "LEFT OUT of this shell: D/conda63"]), sorted([(v63[2] + "/bin").replace(d108, "D"), (v63[2] + " none 1").replace(d108, "D"), "LEFT OUT of this shell: D/conda63"])], str(out63))
inst64 = [re.sub(r"\s+# .*", "", l) for l in ([b for _, b in blocks if "step install   npm ci" in b] + [""])[0].splitlines() if l.startswith("step install")]
out64 = shell("sh", FRESH + "step() { echo \"$5\"; }; L=/l/a\n" + (inst64[0] if inst64 else "") + "\nfor i in 1 2; do (newhome && " + (inst64[0] if inst64 else "true") + "); done", env=s31, cwd=d108)[1].splitlines()
check("the gate script: with an empty home its install has a new cache each time, else the run's (BT16-H4)", len(out64) == 3 and out64[0] == "/l/a/../../npm-cache" and len(set(out64)) == 3 and all(re.fullmatch(re.escape(s31["S"]) + "/tmp/home[.][^/]+/npm-cache", l) for l in out64[1:]), str(out64))
venv65 = re.findall(r"(?ms)^shim_venv[(][)] [{]\n.*?^}\n", text["recipes"])
write_text(os.path.join(d108, "none65.py"), "")
out65 = shell("sh", 'mkdir s65; for c in one two; do mkdir -p c65/$c/src && echo "WHERE = \\"$c\\"" > c65/$c/src/code65.py && python3 -m venv --without-pip c65/$c/.venv && c65/$c/.venv/bin/python -c "import sysconfig; print(sysconfig.get_path(\\"purelib\\"))" > sp65 && echo "$PWD/c65/$c/src" > "$(cat sp65)/code65.pth" || echo "no venv"; done\n'
              + (venv65[0] if venv65 else "") + 'for c in one two; do (PATH="$PWD/c65/$c/.venv/bin:$PATH"; shim_venv x65 none65.py > made65) && "$S/venv-x65/bin/python" -c "import code65; print(code65.WHERE)"; done', env=dict(s31, S=os.path.join(d108, "s65")), cwd=d108)[1].split()
check("the shim's environment: made again in another clone, it sees that clone's code and not the first one's (BT16-H3)", None if "venv" in out65 else out65 == ["one", "two"], "python3 here makes no virtual environment" if "venv" in out65 else str(out65))
check("text: a gate that installs into the home runs with an empty one, the tools at home that PATH still gives, the shim's environment made in each clone (BT16-H2, BT16-H3, BT16-H5)", "run every gate that has such a step with an empty home directory (the recipe's `newhome`), the baseline's and each fix's too" in flat98 and "Five things still lead to the user's own: - PATH, with the tools in the user's home" in rec99
      and "once per session" not in rec99 and rec99.count("# each time, in the clone the test runs in") == 2, "")
places66 = "GOPATH GOBIN GOMODCACHE GOCACHE CARGO_HOME CARGO_INSTALL_ROOT GRADLE_USER_HOME".split()
out66 = shell("sh", FRESH + "(newhome && env) > in66; env > after66", env=dict(s31, RUSTUP_HOME="/mine/rustup", **{x: "/mine/" + x for x in places66}), cwd=d108)
in66, after66 = (read_text(os.path.join(d108, f)) if os.path.isfile(os.path.join(d108, f)) else "" for f in ("in66", "after66"))
check("the empty home: Go's, Cargo's and Gradle's own variables do not lead back to the user's, and a gate that installs into the home never runs with the user's (FB34-F1)", re.findall("(?m)^([A-Z_]+)=/mine/", in66) == ["RUSTUP_HOME"] and len(re.findall("(?m)^[A-Z_]+=/mine/", after66)) == 8
      and "where no step of the gate installs or builds there, it is enough to say in the report" in rec99 and "but not a gate that installs into the home, section 0, item 8: leave that step out, and say so" in flat98, f"{out66} {re.findall('(?m)^.*=/mine/.*', in66)}")
for d in ("old67/bin", "s67/tmp"):
    os.makedirs(os.path.join(d108, d), exist_ok=True)
write_text(os.path.join(d108, "old67", "bin", "tool67"), "#!/bin/sh\necho older\n")
os.chmod(os.path.join(d108, "old67", "bin", "tool67"), 0o755)
out67 = shell("sh", FRESH + """for d in go/bin .cargo/bin .local/bin; do (newhome && mkdir -p "$HOME/$d" && printf '#!/bin/sh\\necho head\\n' > "$HOME/$d/tool67" && chmod +x "$HOME/$d/tool67" && tool67); done; (newhome && tool67); tool67""",
              env=dict(s31, S=os.path.join(d108, "s67"), PATH=os.path.join(d108, "old67", "bin") + ":" + os.environ.get("PATH", os.defpath)), cwd=d108)[1].split()
check("the empty home: a tool that a step of the gate installs there is the one that a later step runs, not the user's older copy (FB35-F1)", out67 == ["head"] * 3 + ["older"] * 2 and "which come after the new home's: ask `command -v`, in the ( )," in rec99, str(out67))
one68 = "UV_PROJECT_ENVIRONMENT CARGO_TARGET_DIR CARGO_BUILD_TARGET_DIR CARGO_BUILD_BUILD_DIR".split()
out68 = shell("sh", help108 + "env; echo end68", env=dict(s31, KEPT68="/mine/kept", **{k: "/mine/" + k for k in one68}), cwd=d108)[1].splitlines()
check("session layout: a variable that gives all the user's checkouts one environment or build directory is unset in every shell that works on a clone, and a Cargo configuration that does so is asked for (R134-F1)", [l for l in out68 if "/mine/" in l and not l.startswith("UNSET in this shell: ")] == ["KEPT68=/mine/kept"] and "end68" in out68
      and "`cargo metadata --no-deps --format-version 1`, in the directory where the gate runs cargo, must name a `target_directory`, and a `build_directory` where it names one, inside the clone." in rec99
      and "export `CARGO_TARGET_DIR` and `CARGO_BUILD_BUILD_DIR`, both as `target` in the `workspace_root` that it names, in every shell that works on that clone, after `layout.sh`." in rec99, str([l for l in out68 if "/mine/" in l]))
for d in ("env69", "plain69"):
    os.makedirs(os.path.join(d108, d, "bin"))
    write_text(os.path.join(d108, d, "bin", "tool69"), "#!/bin/sh\necho yours\n")
    os.chmod(os.path.join(d108, d, "bin", "tool69"), 0o755)
write_text(os.path.join(d108, "env69", "pyvenv.cfg"), "")
out69 = {(d, end): shell("sh", help108 + 'tool69 2> /dev/null || echo none; echo "${UV_PROJECT_ENVIRONMENT-unset}"', env=dict(s31, UV_PROJECT_ENVIRONMENT=os.path.join(d108, d) + end, PATH=os.path.join(d108, d, "bin") + ":" + os.environ.get("PATH", os.defpath)), cwd=d108)[1].replace(d108, "D").splitlines()
         for d in ("env69", "plain69") for end in ("", "/")}
check("session layout: each such variable is named, and the tools of the environment that it gave are off PATH, but not a directory that is no environment; what the gate reads or calls by name gets a place in each clone (FB36-F1)", all(sorted(o) == sorted([f"UNSET in this shell: UV_PROJECT_ENVIRONMENT=D/{d}{end}", "none" if d == "env69" else "yours", "unset"] + ["LEFT OUT of PATH: D/env69/bin"] * (d == "env69")) for (d, end), o in out69.items())
      and "each clone gets one of its own, in every shell that works on it, after `layout.sh`: `export VIRTUAL_ENV=\"$PWD/.venv\" UV_PROJECT_ENVIRONMENT=\"$PWD/.venv\" PATH=\"$PWD/.venv/bin:$PATH\"`, or `export CARGO_TARGET_DIR=\"$PWD/target\"`, in the project's directory of that clone." in rec99
      and "search the gate's commands and scripts for each path that `UNSET` or `cargo metadata` named, and report such a step as not run." in rec99, str(out69))
check("the empty home: a tool that a step installs and that is not found in the new home gets its directory there first on PATH (FB36-F2)", "one that a step of the gate installs must be found in the new home, or in the clone where the step installs it there: where it is not (bun's go to `.cache/.bun/bin` there), run the gate again in a new clone with that directory of the new home first on PATH, set after `newhome`;" in rec99, "not in the text")
gate70 = re.sub(r"(?ms)^step install.*?(?=^(say|printf) .### gate)", "step before tool67\nstep install sh mk70\nstep after tool67\n", gs[0]) if gs else "exit 9"
write_text(os.path.join(IN, "mk70"), "mkdir -p \"$HOME/.local/bin\"; printf '#!/bin/sh\\necho head\\nexit 1\\n' > \"$HOME/.local/bin/tool67\"; chmod +x \"$HOME/.local/bin/tool67\"\n")
write_text(os.path.join(d108, "gate70.sh"), gate70)
rc70 = shell("sh", FRESH + '(newhome && sh "$GATE70")', env=dict(s31, S=os.path.join(d108, "s67"), GATE70=os.path.join(d108, "gate70.sh"), L=os.path.join(d108, "L70"), PATH=os.path.join(d108, "old67", "bin") + ":" + os.environ.get("PATH", os.defpath)), cwd=IN)[0]
said70 = [read_text(p).split() if os.path.isfile(p) else None for p in (os.path.join(d108, "L70", x + ".log") for x in ("before", "after"))]
os.remove(os.path.join(IN, "mk70"))
check("the gate script: a step finds the tool that the step before it installed, not the one its shell had found earlier (R135-F1)", (rc70, said70) == (1, [["older"], ["head"]]), f"{rc70} {said70}")
os.makedirs(os.path.join(d108, "s71", "c", ".venv", "bin"))
write_text(os.path.join(d108, "s71", "c", ".venv", "pyvenv.cfg"), "")
os.symlink(os.path.join(d108, "env69", "bin"), os.path.join(d108, "bin71"))
os.symlink(os.path.join(d108, "env69"), os.path.join(d108, "link71"))
own71 = os.path.join(d108, "s71", "c", ".venv", "bin")
out71 = {}
for name, first, more in (("alone", "env69/bin", {}), ("slash", "env69/bin/", {"UV_PROJECT_ENVIRONMENT": "env69"}), ("slash, active", "env69/bin/", {"VIRTUAL_ENV": "env69"}), ("link", "env69/bin", {"VIRTUAL_ENV": "link71"}), ("link to bin", "bin71", {})):
    out71[name] = shell("sh", help108 + 'tool69 2> /dev/null || echo none; echo "$PATH"', env=dict(s31, S=os.path.join(d108, "s71"), PATH=os.path.join(d108, first) + ":" + own71 + ":" + os.environ.get("PATH", os.defpath), **{k: os.path.join(d108, v) for k, v in more.items()}), cwd=d108)[1].splitlines()
check("session layout: the tools of a Python environment of the user's are off PATH, however PATH or a variable spells it; the run's own stay (R137-F1)", all("none" in o and "yours" not in o and own71 + ":" + os.path.join(d108, "s71", "guard") + ":" + os.environ.get("PATH", os.defpath) in o for o in out71.values()), str(out71)[:900])
os.makedirs(os.path.join(d108, "shim72"))
write_text(os.path.join(d108, "shim72", "python3"), "#!/bin/sh\n[ \"$PYENV_VERSION\" = mine ] || [ -e .python-version ] && echo /mine/env72 || echo\n")
os.chmod(os.path.join(d108, "shim72", "python3"), 0o755)
e72 = dict(s31, S=os.path.join(d108, "s71"), PATH=os.path.join(d108, "shim72") + ":" + os.environ.get("PATH", os.defpath))
shell("sh", "for d in own72 theirs72; do git init -q $d; git -C $d remote add origin x; done; echo mine > theirs72/.python-version", env=dict(os.environ, **OWNGIT), cwd=d108)
out72 = [shell("sh", help108 + x, env=dict(e72, **m), cwd=d108) for x, m in (("echo read", {"PYENV_VERSION": "mine"}), ('settle own72; echo "rc $?"; settle theirs72; echo "rc $?"', {}))]
check("session layout: where a shim still leads python to an environment of the user's, no layout is read and no clone is made (R137-F1)", out72[0][0] == 1 and "NO LAYOUT: a clone's pip would write into it." in out72[0][1] and "read" not in out72[0][1].split("\n") and re.findall("(?m)^rc [0-9]+$", out72[1][1]) == ["rc 0", "rc 1"] and out72[1][1].count("YOURS: python3, in ") == 1
      and not os.path.exists(os.path.join(d108, "theirs72", ".git", "break-test-clone")), str(out72)[:900])
out73 = [re.findall("(?m)^(UV_[A-Z_]+=.*)$", shell("sh", help108 + "env", env=dict({k: v for k, v in s31.items() if not k.startswith("UV_")}, UV_SYSTEM_PYTHON="1", UV_PYTHON=v), cwd=d108)[1]) for v in ("/mine/bin/python", "3.12")]
check("session layout: uv's variables that send a clone's uv pip install to the machine's Python, or to the user's environment, are unset; a version stays (R137-F1)", out73 == [[], ["UV_PYTHON=3.12"]] and "the clone's environment is made with it (`uv venv --python` and that path)." in rec99, str(out73))
out74 = shell("sh", FRESH + '(newhome && echo "$HOME" && env)', env=dict({k: v for k, v in s31.items() if k.lower() != "npm_config_prefix"}, S=os.path.join(d108, "s67"), NPM_CONFIG_PREFIX="/mine/npm"), cwd=d108)[1].splitlines()
check("the empty home: npm's global installs and links go to it, and not beside the user's node or to their own prefix (R137-F1)", len(out74) > 1 and [l for l in out74 if l.lower().startswith("npm_config_prefix=")] == ["npm_config_prefix=" + out74[0] + "/.local"] and any(l.startswith("PATH=") and out74[0] + "/.local/bin" in l[5:].split(":") for l in out74)
      and "`npm link`, `npm install -g`, `gem install`), and replace what the user has there: run every gate that has such a step with an empty home directory" in flat98
      and "a toolchain that installs beside itself, whatever the home is (`gem install`; npm's go to `.local` in the new home):" in rec99, str(out74[:1]))
out75 = [re.findall("(?m)^(UV_PYTHON=.*)$", shell("sh", help108 + "env", env=dict(s31, S=os.path.join(d108, "s71"), UV_PYTHON=v), cwd=d108)[1]) for v in ("../env69/bin/python", os.path.join(d108, "s71") + "/../env69/bin/python", "3.12", "python3")]
check("session layout: UV_PYTHON is unset where it is a path, relative or back out of the scratch directory too; a version or a name stays (R138-F1)", out75 == [[], [], ["UV_PYTHON=3.12"], ["UV_PYTHON=python3"]], str(out75))
for d in ("mine76", "s76/c/.venv/bin"):
    os.makedirs(os.path.join(d108, d))
for f, body in (("env69/bin/pip", "echo WROTE"), ("mine76/pip3", 'exec "$ENV69/bin/pip" "$@"'), ("s76/c/.venv/bin/pip", "echo own")):
    write_text(os.path.join(d108, f), "#!/bin/sh\n" + body + "\n")
    os.chmod(os.path.join(d108, f), 0o755)
for f in ("pip", "pip3.99"):
    os.symlink(os.path.join(d108, "env69", "bin", "pip"), os.path.join(d108, "mine76", f))
p76 = os.path.join(d108, "mine76") + ":" + os.environ.get("PATH", os.defpath)
out76 = shell("sh", help108 + 'for p in pip pip3 pip3.99; do $p install x; echo "rc $?"; done; PATH="$S/c/.venv/bin:$PATH"; pip install x', env=dict(s31, S=os.path.join(d108, "s76"), ENV69=os.path.join(d108, "env69"), PATH=p76), cwd=d108)[1]
check("session layout: a bare pip that is not the clone's own runs nothing, whatever it is: a link, a wrapper, one with a version in its name (R138-F2, FB38-F1)", re.findall("(?m)^rc [0-9]+$", out76) == ["rc 3"] * 3 and out76.count("NO PIP HERE: ") == 3 and "WROTE" not in out76 and out76.splitlines().count("own") == 1, out76[-600:])
os.symlink(os.path.join(d108, "s76"), os.path.join(d108, "lnk77"))
g77 = os.path.join(d108, "s76", "guard")
out77 = [shell("sh", help108 + 'echo "P $PATH"\n' + help108 + 'echo "P $PATH"; echo "S $S ${VIRTUAL_ENV-none}"', env=dict({k: v for k, v in s31.items() if k != "VIRTUAL_ENV"}, S=os.path.join(d108, "lnk77"), PATH=a + ":" + os.environ.get("PATH", os.defpath), VIRTUAL_ENV=os.path.join(d108, "s76", "c", ".venv")), cwd=d108)[1] for a in (":", "/a b", os.path.join(d108, "s76", "c", ".venv", "bin"))]
want77 = [[f"P {g77}::", f"P {g77}:/a b", f"P {os.path.join(d108, 's76', 'c', '.venv', 'bin')}:{g77}"][i] + ":" + os.environ.get("PATH", os.defpath) for i in range(3)]
check("session layout: PATH is as it was, but for the stop for pip; a second read changes nothing; a scratch directory reached through a link is known by its real path (FB38's follow-up 2)", all(re.findall("(?m)^P .*$", o) == [w, w] and f"S {os.path.join(d108, 's76')} {os.path.join(d108, 's76', 'c', '.venv')}" in o.splitlines() and "LEFT OUT" not in o for o, w in zip(out77, want77)), str(out77)[:900])
out78 = shell("sh", FRESH + '(newhome && echo "$HOME" && env)', env=dict(s31, S=os.path.join(d108, "s67"), PNPM_HOME="/mine/pnpm", XDG_BIN_HOME="/mine/bin", XDG_DATA_HOME="/mine/data", XDG_CONFIG_HOME="/mine/config", XDG_STATE_HOME="/mine/state"), cwd=d108)[1].splitlines()
check("the empty home: the places that yarn and pnpm take for global packages are in it (FB38-F3)", len(out78) > 1 and sorted(l.replace(out78[0], "H") for l in out78 if re.match("(PNPM_HOME|XDG_(BIN|DATA|CONFIG|STATE)_HOME)=", l)) == ["PNPM_HOME=H/.local/bin", "XDG_CONFIG_HOME=H/.config", "XDG_DATA_HOME=H/.local/share", "XDG_STATE_HOME=H/.local/state"], str([l for l in out78 if "HOME=" in l])[:600])
check("text: each installer that the gate calls is asked where it would write, before anything is installed, and a clone's exports name its own environment to every tool (FB38-F2, R138-F3)", "in each clone, once its environment is made and before anything is installed: `uv pip install --dry-run -v -r /dev/null`" in rec99
      and "For uv, `export UV_PYTHON=\"$PWD/.venv/bin/python\"` in that clone sends it there (it holds" in rec99 and "`export VIRTUAL_ENV=\"$PWD/.venv\" UV_PROJECT_ENVIRONMENT=\"$PWD/.venv\" PATH=" in rec99, "not in the text")
BOXES = shell("sh", 'r=; [ "$(id -u)" = 0 ] && unshare -m true 2> /dev/null || r=-r; unshare $r -m mount --bind /tmp /tmp', cwd=d108)[0] == 0  # mounts of one's own
def box79(where):  # boxed as the text has it, a script on its input; the user's home, checkout and scratch directory in one directory of the name given
    top = os.path.join(d108, "box " + where)
    home, co, sc = os.path.join(top, "home"), os.path.join(top, "home/co" if where == "co in home" else "co"), os.path.join(top, "home/s" if where == "s in home" else "s")
    for d in (home, co, sc):
        os.makedirs(d, exist_ok=True)
    write_text(os.path.join(home, "f"), "mine\n")
    write_text(os.path.join(sc, "layout.sh"), help108)
    env = dict({k: v for k, v in s31.items() if k not in ("BT_BOX", "BT_S")}, **OWNGIT, HOME=home, S=sc, CHECKOUT=co)
    shell("sh", "git init -q . && echo a > a && git add a && git -c user.name=U -c user.email=u@u -c commit.gpgsign=false commit -q -m 1", env=env, cwd=co)
    out = shell("sh", """. "$S/layout.sh" && cd "$S" && boxed <<'END'
for f in "$CHECKOUT/a" "$CHECKOUT/.git/config" "$CHECKOUT/new"; do (echo x >> "$f") 2> /dev/null && echo "WROTE $f"; done; for d in / /usr /etc; do [ ! -w "$d" ] || echo "WRITABLE $d"; done
echo theirs > "$HOME/f" && cat "$HOME/f"; echo s > "$S/f" && cat "$S/f"; pwd; boxed sh -c 'echo "in $BT_BOX"'; (newhome && echo n > "$HOME/n" && cat "$HOME/n"); exit 7
END
echo "rc $?"; cat "$HOME/f"; git -C "$CHECKOUT" status --porcelain; boxed sh -c 'exit 5'; echo "rc $?" """, env=env, cwd=co)[1]
    return out.replace(top, "T").splitlines() == ["theirs", "s", "T/" + os.path.relpath(sc, top), "in 1", "n", "rc 7", "mine", "rc 5"] or out[-900:]
for k, where in enumerate(("apart", "co in home", "s in home")):
    said79 = box79(where) if BOXES else None
    if k == 0:
        check("the box: what runs in it writes nothing in the checkout or in the machine's directories, what it writes in the home goes to a layer of the run's, and its status is kept (FB39-F1 to F4, R139-F1)", True if said79 is True else None if said79 is None else False, "no mounts of one's own here" if said79 is None else "" if said79 is True else said79)
    else:
        both79 = said79 if k == 1 else (both79 if both79 is not True else said79)
check("the box: with the checkout in the home, the scratch directory in the home, and names with a space (FB39-F4)", True if both79 is True else None if both79 is None else False, "no mounts of one's own here" if both79 is None else "" if both79 is True else both79)
def in82(name, script, user=False, home_in=False, own_co=False):  # one script of the caller's, that calls boxed; user: as an ordinary user's, by a stand-in id
    top = os.path.join(d108, "b82", name)
    home, sc = os.path.join(top, "home"), os.path.join(top, "home/s" if home_in else "s")
    co = os.path.join(sc, "clone") if own_co else os.path.join(top, "co")
    for d in (home, co, sc, os.path.join(top, "bin")):
        os.makedirs(d, exist_ok=True)
    write_text(os.path.join(sc, "layout.sh"), help108)
    path = os.environ.get("PATH", os.defpath)
    if user:
        write_text(os.path.join(top, "bin", "id"), "#!/bin/sh\necho 1000\n")
        os.chmod(os.path.join(top, "bin", "id"), 0o755)
        path = os.path.join(top, "bin") + ":" + path
    env = dict({k: v for k, v in s31.items() if k not in ("BT_BOX", "BT_S")}, **OWNGIT, HOME=home, S=sc, CHECKOUT=co, PATH=path)
    shell("sh", "git init -q . && git -c user.name=U -c user.email=u@u -c commit.gpgsign=false commit -q --allow-empty -m 1", env=env, cwd=co)
    return shell("sh", '. "$S/layout.sh" && cd "$S" && ' + script, env=env, cwd=co)[1].replace(top, "T").strip().splitlines()
none82 = "no mounts of one's own here"
move82 = """mkdir -p "$HOME/old/sub" && boxed sh -c 'mkdir "$HOME/new" && mv "$HOME/new" "$HOME/old/new" && mv "$HOME/old" "$HOME/moved" && rm -r "$HOME/moved" && ls "$HOME" | wc -l'; echo "rc $?"; ls "$HOME" """
got82 = [in82("move" + str(u), move82, user=u) for u in (False, True)] if BOXES else None
check("the box: directories in the home can be renamed and removed there, in an ordinary user's box too (FB40-F1)", None if got82 is None else got82 == [["0", "rc 0", "old"]] * 2, none82 if got82 is None else str(got82))
mark82 = f"82.{os.getpid()}"  # this run's own: another run beside it, of a text whose box leaves this, is not counted
end82 = """boxed sh -c 'sleep MARK82 & echo "$S/started" > "$S/started82"'; echo "rc $?"; sleep 0.2; ps -eo args | grep -c '^sleep MARK82$'; (boxed sh -c 'touch "$S/open82"; sleep 2' & while [ ! -e "$S/open82" ]; do sleep 0.05; done; boxed echo RAN; echo "rc $?"; wait); boxed echo next""".replace("MARK82", mark82)
got83 = [in82("end" + str(u), "export S; " + end82, user=u) for u in (False, True)] if BOXES and shutil_which("ps") else None
check("the box: what it started ends with it, a second one at the same time is refused, and the next one works (FB40-F2)", None if got83 is None else all([l for l in o if not re.fullmatch("BOX BUSY: process [0-9]+ has one open: nothing was run. Wait for it, or endbox", l)] == ["rc 0", "0", "rc 125", "next"] and len(o) == 5 for o in got83), (none82 + ", or no ps") if got83 is None else str(got83))
got84 = in82("names", """export c=1 h=2 d=3 m=4 i=5 p=6 n=7 o=8 v=9; boxed sh -c 'echo "$c $h $d $m $i $p $n $o $v ${BT_C-none} ${BX_I-none}"; export -p | grep -c "bx_"'""") if BOXES else None
check("the box: the caller's variables reach what it runs unchanged, and none of its own does (FB40's follow-up 2)", None if got84 is None else got84 == ["1 2 3 4 5 6 7 8 9 none none", "0"], none82 if got84 is None else str(got84))
got85 = [in82("inhome", """boxed sh -c 'echo in > "$HOME/s/w"'; cat "$S/w"; ls -A "$S/home-layer/up" """, home_in=True),
         in82("own", """boxed sh -c 'echo own > "$CHECKOUT/w" && cat "$CHECKOUT/w"'; echo "rc $?" """, own_co=True)] if BOXES else None
check("the box: with the scratch directory in the home, what is written there is there outside; a checkout that is the run's own copy can be written (FB40's follow-ups 3 and 5)", None if got85 is None else got85 == [["in"], ["own", "rc 0"]], none82 if got85 is None else str(got85))
check("text: one box at a time, it is the containment that section 2 asks for, ssh in an ordinary user's box, a step agreed in the checkout, the home's layer (FB40's follow-ups 1, 4, 6 and 7)", "One box at a time. It is the containment that section 2 asks for: what a script starts, a build's daemon too, ends with it, so what must run together goes in one script." in rec99 and "but a step that the user agreed to run in the checkout itself (`pinned-branch.md`)." in rec99
      and "an install that would go to the user's stops, or, where that is in their home, goes to `$S/home-layer`." in rec99, "not in the text")
reg86 = """mkdir -p "$HOME/.gradle/daemon/8" && echo reg > "$HOME/.gradle/daemon/8/registry.bin"; boxed sh -c 'ls -A "$HOME/.gradle/daemon" | wc -l; echo new > "$HOME/.gradle/daemon/x" && echo wrote'; echo "rc $?"; ls -A "$HOME/.gradle/daemon"; ls -A "$S/home-layer/up" | wc -l"""
got86 = [in82("reg" + str(u), reg86, user=u) for u in (False, True)] if BOXES else None
check("the box: a build daemon of the user's that runs already is not found there, so that the clone's build does not run outside (BT17-H1)", None if got86 is None else got86 == [["0", "wrote", "rc 0", "8", "0"]] * 2, none82 if got86 is None else str(got86))
sock87 = """cd "$HOME"; python3 -c 'import socket, time
s = socket.socket(socket.AF_UNIX); s.bind("d/s"); s.listen(); time.sleep(8)' & cd "$S"; while [ ! -S "$HOME/d/s" ]; do sleep 0.05; done; boxed sh -c 'cd "$HOME" && python3 -c "import socket; s = socket.socket(socket.AF_UNIX); s.connect(\\"d/s\\"); print(\\"connected\\")"' 2>&1 | tail -n 1; kill $! 2> /dev/null; true"""
got87 = [in82("sock" + str(u), 'mkdir "$HOME/d"; ' + sock87, user=u) for u in (False, True)] if BOXES else None
check("the box: a service that listens at a socket in the home is reached (BT17-H7)", None if got87 is None else got87 == [["connected"]] * 2, none82 if got87 is None else str(got87))
got88 = in82("disk", """unshare -m sh -c 'mount -t tmpfs none /run && mkdir -p /run/media/u/d && mount -t tmpfs none /run/media/u/d && echo keep > /run/media/u/d/f && . "$S/layout.sh" && boxed sh -c "echo x > /run/media/u/d/f" 2> /dev/null; cat /run/media/u/d/f'
case $S/ in /tmp/*) boxed sh -c 'f=$(mktemp /tmp/bt88.XXXXXX) && { python3 -c "import os, sys; os.rename(sys.argv[1], sys.argv[2])" "$f" "$BT_S/moved" || rm -f "$f"; }; ls "$BT_S/moved" > /dev/null && echo moved' ;; *) echo moved ;; esac""") if BOXES and ROOT else None
check("the box: a disk of the user's under /run/media cannot be written there, and a rename between /tmp and a scratch directory in it works (BT17-H3, BT17-H6)", None if got88 is None else got88 == ["keep", "moved"], (none82 if ROOT else NOT_ROOT) if got88 is None else str(got88))
co89 = os.path.join(d108, "co89")
os.makedirs(os.path.join(co89, "bin"))
out89 = shell("sh", help108 + 'echo "${PYTHONPATH-none} ${NODE_PATH-none} ${RUBYLIB-none}"; echo "$PATH"', env=dict(s31, CHECKOUT=co89, PYTHONPATH="/mine/lib:" + co89 + "/src", NODE_PATH=co89, RUBYLIB="/mine/ruby", PATH=co89 + "/bin:" + os.environ.get("PATH", os.defpath)), cwd=d108)[1].splitlines()
check("session layout: what leads into the checkout is taken out of the shell, a variable or an entry of PATH (BT17-H4)", "none none /mine/ruby" in out89 and os.path.join(s31["S"], "guard") + ":" + os.environ.get("PATH", os.defpath) in out89 and sorted(l.split(":")[0].split("=")[0] for l in out89 if l.startswith(("UNSET", "LEFT OUT"))) == ["LEFT OUT of PATH", "UNSET in this shell", "UNSET in this shell"], str(out89))
out90 = shell("sh", help108 + "env", env=dict(s31, CONDA_PREFIX="/mine/conda", CONDA_SHLVL="1", CONDA_DEFAULT_ENV="base", CONDA_PROMPT_MODIFIER="(base) "), cwd=d108)[1]
out91 = shell("sh", help108 + "echo READ", env=dict(s31, S=os.path.join(co89, "s"), CHECKOUT=co89), cwd=d108)
check("session layout: conda's activation goes whole, so that a clone's own environment can be activated; a scratch directory in the checkout is refused (BT17-H9)", not re.findall("(?m)^CONDA_.*$", out90) and "LEFT OUT of this shell: /mine/conda" in out90 and out91[0] == 1 and "NO LAYOUT: S is in the checkout" in out91[1] and "READ" not in out91[1].split("\n"), f"{re.findall('(?m)^CONDA_.*$', out90)} {out91}")
got92 = in82("busy", """true; boxed sleep 9 & while [ ! -s "$S/home-layer/pid" ]; do sleep 0.05; done; sleep 0.3; boxed echo RAN 2>&1 | sed "s/process $(cat "$S/home-layer/pid") /process P /"; kill -KILL "$(cat "$S/home-layer/pid")"; wait 2> /dev/null; boxed echo next""") if BOXES else None
os.makedirs(os.path.join(d108, "old93"))
write_text(os.path.join(d108, "old93", "unshare"), "#!/bin/sh\nfor a; do [ \"$a\" != --kill-child ] || { echo unrecognized >&2; exit 1; }; done\nexec " + (shutil_which("unshare") or "false") + " \"$@\"\n")
os.chmod(os.path.join(d108, "old93", "unshare"), 0o755)
out93 = shell("sh", help108 + 'boxed echo RAN; echo "rc $?"', env=dict({k: v for k, v in s31.items() if k != "BT_BOX"}, PATH=os.path.join(d108, "old93") + ":" + os.environ.get("PATH", os.defpath)), cwd=d108)[1]
check("the box: a busy one says which process has it and is not NO BOX, killing that process ends it, and an unshare that lacks an option is NO BOX (BT17-H11, BT17-H12)", None if got92 is None else [l for l in got92 if "Killed" not in l] == ["BOX BUSY: process P has one open: nothing was run. Wait for it, or endbox", "next"] and "rc 125" in out93.splitlines() and "NO BOX: this system gives no mount and process namespaces, or has no unshare and flock that can make them" in out93 and "RAN" not in out93.splitlines(), none82 if got92 is None else f"{got92} {out93[-300:]}")
check("text: a commit in a clone in the box, containers that outlive it, what a run meets only because of the box, ssh's settings with and without a file of the user's (BT17-H2, H5, H6, H8, H10)", 'Commit there in the box too, `boxed git commit -m "..."`: a commit runs the hooks that the clone\'s setup can have put there.' in rec99 and "commit, in the box, with a message naming the finding." in flat98 and "git -c core.hooksPath=/dev/null commit -m" in text["references/fetchproof.md"]
      and "After each run with Docker, outside the box, `undock` removes what the run's own compose project has there, an image that the next clone would take for its own too, and nothing else." in rec99 and "What a run meets only because of the box is not the project's failure: `Read-only file system`; `Invalid cross-device link`," in rec99
      and "keep `$S` off a small tmpfs." in rec99 and '`export GIT_SSH_COMMAND="ssh -F $([ -e ~/.ssh/config ] && echo ~/.ssh/config || echo none)"`' in rec99, "not in the text")
reg94 = """D="$HOME/.local/share/kotlin/daemon $HOME/.kotlin/daemon $HOME/g/daemon $HOME/x/kotlin/daemon $HOME/.m2/mvnd/registry"; for d in $D; do mkdir -p "$d" && echo reg > "$d/r"; done; export D GRADLE_USER_HOME="$HOME/g" XDG_DATA_HOME="$HOME/x" SCCACHE_SERVER_PORT=4226 SCCACHE_SERVER_UDS=/x; boxed sh -c 'for d in $D; do ls -A "$d" | wc -l; echo new > "$d/n" || echo refused; done; echo "$SCCACHE_SERVER_PORT ${SCCACHE_SERVER_UDS-unset}"'; echo "rc $?"; cat $HOME/.kotlin/daemon/* $HOME/g/daemon/* $HOME/x/kotlin/daemon/* | sort | uniq -c | tr -d ' '"""
got94 = [in82("reg94" + str(u), reg94, user=u) for u in (False, True)] if BOXES else None
check("the box: the registries of the user's build daemons are hidden where Kotlin keeps its own, where GRADLE_USER_HOME and XDG_DATA_HOME name them, and sccache gets a server of the box's (BT18-H1)", None if got94 is None else got94 == [["0"] * 5 + ["42260 unset", "rc 0", "3reg"]] * 2, none82 if got94 is None else str(got94))
got95 = in82("ro95", """unshare -m sh -c 'mkdir -p "$S/tm" && mount -t tmpfs none /var/tmp && export HOME=/var/tmp/h && mkdir -p "$HOME/m" && mount -t tmpfs none "$HOME/m" && echo mine | tee "$HOME/f" > "$HOME/m/f" && . "$S/layout.sh" && boxed sh -c "echo box > \\"\\$HOME/f\\"; echo box > \\"\\$HOME/m/f\\"; echo ran" 2>&1 | grep -v "cannot create"; cat "$HOME/f" "$HOME/m/f"' """) if BOXES and ROOT else None
check("the box: a home that gets no layer is read-only, as the message says, where it is under /tmp too (BT18-H4)", None if got95 is None else got95 == ["YOUR HOME IS READ-ONLY in the box (a disk is mounted in it, or no layer can be put over it): a run that writes there needs newhome", "ran", "mine", "mine"], (none82 if ROOT else NOT_ROOT) if got95 is None else str(got95))
got96 = in82("end96", """boxed true; sleep 30 & u=$!; boxed sh -c 'touch "$BT_S/open96"; sleep 30' & while [ ! -e "$S/open96" ]; do sleep 0.05; done; p=$(cat "$S/home-layer/pid"); echo "$u" > "$S/home-layer/pid"; endbox 2>&1; echo "rc $?"; kill -0 "$u" && echo "yours lives"; echo "$p" > "$S/home-layer/pid"; endbox; echo "rc $?"; sleep 0.3; kill -0 "$p" 2> /dev/null || echo "the box ended"; boxed echo next; kill "$u" """) if BOXES else None
check("the box: endbox ends the box that is open, and no process that only has its number (BT18-H5)", None if got96 is None else [l for l in got96 if "Killed" not in l] == ["NOTHING ENDED: the process that has the box open is not known, or it has ended", "rc 1", "yours lives", "rc 0", "the box ended", "next"], none82 if got96 is None else str(got96))
write_text(os.path.join(d108, "first97.py"), """import os, signal, sys, time
r, w = os.pipe()
if os.fork() == 0:
    p = os.fork()
    if p:
        os.write(w, str(p).encode()); os._exit(0)
    time.sleep(0.2); os._exit(0)
os.wait(); p = int(os.read(r, 20)); time.sleep(1)
try:
    os.kill(p, 0); print("left there", flush=True)
except ProcessLookupError:
    print("taken in", flush=True)
os.kill(os.getpid(), signal.SIGTERM); print("still here")
""")
bash97 = shutil_which("bash")
got97 = in82("first97", f"""unshare -m sh -c 'mount --bind "$(readlink -f {bash97})" "$(readlink -f /bin/sh)" && exec sh -c ". \\"\\$S/layout.sh\\"; boxed python3 {os.path.join(d108, "first97.py")}; echo \\"rc \\$?\\""' """) if BOXES and ROOT and bash97 else None
check("the box: RUN is not the namespace's first process where sh is bash, so a signal ends it and what it leaves is taken in (BT18-H8)", None if got97 is None else [l for l in got97 if "Terminated" not in l] == ["taken in", "rc 143"], (none82 if ROOT else NOT_ROOT) if got97 is None else str(got97))
got98 = in82("media98", """unshare -m sh -c 'mount -t tmpfs none /run && mkdir -p /run/media/u/d && mount -t tmpfs none /run/media/u/d && mkdir -m 700 /run/media/u/d/bt && sed "s#^S=[^#]*#S=/run/media/u/d/bt CHECKOUT=\\"$CHECKOUT\\"  #" "$S/layout.sh" > /run/media/u/d/bt/layout.sh && export S=/run/media/u/d/bt && . /run/media/u/d/bt/layout.sh && echo "touch \\"\\$S/x\\" && echo in" | boxed; ls /run/media/u/d/bt/x' """) if BOXES and ROOT else None
check("the box: a scratch directory under /run/media can be written (BT18-H10)", None if got98 is None else got98 == ["in", "/run/media/u/d/bt/x"], (none82 if ROOT else NOT_ROOT) if got98 is None else str(got98))
co99 = os.path.join(d108, "co99")
os.makedirs(os.path.join(co99, "src"))
os.symlink(co99, os.path.join(d108, "alias99"))
out99, bash99 = [shell(x, help108 + 'echo "${PYTHONPATH-none} ${CLASSPATH-none} ${PERL5LIB-none}"', env=dict(s31, CHECKOUT=co99, PYTHONPATH=os.path.join(d108, "alias99", "src"), CLASSPATH="/mine/a.jar:/" + co99 + "/b.jar", PERL5LIB="lib:/mine/perl"), cwd=co99)[1].splitlines() for x in ("sh", "bash")]  # bash keeps // at the start of a path
os.makedirs(os.path.join(d108, "s99"))
if CHOWNS:
    os.chown(os.path.join(d108, "s99"), 1000, 1000)
said99 = shell("sh", help108 + "echo READ", env=dict(s31, S=os.path.join(d108, "s99")), cwd=d108) if CHOWNS else None
check("session layout: what leads into the checkout by another name is unset too, and another account's scratch directory is refused (BT18-H6, BT18-H3)", out99[:1] == bash99[:1] and "none none lib:/mine/perl" in out99 and (said99 is None or (said99[0] == 1 and "NO LAYOUT: the scratch directory cannot be made, or is another account's" in said99[1] and "READ" not in said99[1].split("\n"))), f"{out99} {said99}")
zsh100 = os.environ.get("BT_ZSH") or shutil_which("zsh")
got100 = in82("zsh100", f"""PATH=$PATH:/nonexistent {zsh100} -fc '. "$S/layout.sh"; echo "rc $?"; HEAD_SHA=$(git -C "$CHECKOUT" rev-parse HEAD); mkclone c && cd "$S/c" && boxed echo "one word" two; echo "echo in; pwd -P" | boxed' """) if zsh100 and BOXES else None
check("session layout: zsh reads it, makes a clone and runs in the box (BT18-H12)", None if got100 is None else got100 == ["rc 0", "one word two", "in", "T/s/c"], "no zsh here (BT_ZSH names one), or " + none82 if got100 is None else str(got100))
reg101 = re.search(r"(?m)^\{ env; cat [^\n]*\|\n  grep -E '([^']+)'$", text["recipes"])
check("text: hooks of every git command in a clone, a property that names a daemon's registry, set-uid programs, a submodule's relative url, what else leads into the checkout (BT18-H1, H2, H6, H7, H9)", "So can `revert`, `switch`, `checkout`, `merge`, `rebase` and `bisect`: in a clone that is set up, each of them goes in the box." in rec99
      and "All that runs in a clone, its setup, build and tests, and each git command that can run a hook (`commit`, `revert`, `switch`, `bisect`), runs in the recipe's box (`boxed`)" in flat98
      and reg101 is not None and all(re.search(reg101[1], l) for l in ("org.gradle.daemon.registry.base=/x", "mvnd.daemonStorage=/x", "mvnd.registry=/x", "JAVA_OPTS=-Dkotlin.daemon.options=runFilesPath=/x")) and not re.search(reg101[1], "org.gradle.daemon=true")
      and "Where that prints a line, build nothing until the user has ended those daemons" in rec99 and "not with `kill` and that number, which can name another process by then." in rec99
      and "a program that needs its set-uid bit (`sudo`; `newuidmap`, which rootless Podman and Buildah call): a step that needs one is not run, and the report says so;" in rec99
      and '`git -C "$S/probe/clone" remote set-url origin https://github.com/OWNER/REPO` (pushes stay closed).' in rec99 and "a `--require` in `NODE_OPTIONS`, say): a clone would run its code." in rec99, "not in the text")
got102 = [in82("bash102" + str(u), """printf '%s\\n' 'false &> "$TMPDIR/o"; echo "rc $?"; if [[ a = a ]]; then echo yes; fi; set -o pipefail; false | true; echo "rc $?"' | boxed""", user=u) for u in (False, True)] if BOXES and shutil_which("bash") else None
check("the box: a script on its input is bash's, so that a failing run whose output goes to a file with &> is not read as passed (BT19-H2)", None if got102 is None else got102 == [["rc 1", "yes", "rc 1"]] * 2, (none82 + ", or no bash") if got102 is None else str(got102))
os.makedirs(os.path.join(d108, "find103"))
write_text(os.path.join(d108, "find103", "find"), "#!/bin/sh\nfor a; do [ \"$a\" != -cnewer ] || { echo 'find: unrecognized: -cnewer' >&2; exit 1; }; done\nexec " + (shutil_which("find") or "false") + " \"$@\"\n")
os.chmod(os.path.join(d108, "find103", "find"), 0o755)
out103 = shell("sh", help108 + "echo READ", env=dict(s31, PATH=os.path.join(d108, "find103") + ":" + os.environ.get("PATH", os.defpath)), cwd=d108)
got103 = in82("noexec103", """unshare -m sh -c 'mount -t tmpfs -o noexec none "$S/tmp" && mkdir -m 700 "$S/tmp/s" && sed "s#^S=[^#]*#S=\\"$S/tmp/s\\" CHECKOUT=\\"$CHECKOUT\\"  #" "$S/layout.sh" > "$S/tmp/s/layout.sh" && S="$S/tmp/s" && export S && . "$S/layout.sh"; echo "rc $?"' """) if BOXES and ROOT else None
check("session layout: a find that lacks -cnewer, and a scratch directory where nothing can be executed, stop it, each with its reason (BT19-H5, BT19-H11)", out103[0] == 1 and "NO LAYOUT: this find has no -cnewer or no -samefile, as BusyBox's has not." in out103[1] and "READ" not in out103[1].split("\n") and (got103 is None or (len(got103) == 2 and "rc 1" in got103 and any(l.startswith("NO LAYOUT: no file in ") for l in got103))), f"{out103} {got103}")
cd104 = {"bash": """cd() { builtin cd "$@" && echo "now in $PWD"; }; f() { builtin cd "$@" && echo "now in $PWD"; }; [ -z "$ALIAS" ] || { unset -f cd; shopt -s expand_aliases; }
[ -z "$ALIAS" ] || alias cd=f
""", "zsh": "chpwd() { ls / }; chpwd_functions=(chpwd)\n"}
out104 = {}
write_text(os.path.join(d108, "lay104.sh"), help108)
for sh104, set104 in cd104.items():
    exe104 = shutil_which(sh104) or (os.environ.get("BT_ZSH") if sh104 == "zsh" else None)
    for alias104 in ("", "y") if exe104 and sh104 == "bash" else ("",) if exe104 else ():
        out104[sh104 + alias104] = shell(exe104, set104 + '. "$LAY104"; echo "rc $? $S $cor"\ncd / && echo done', env=dict(s31, ALIAS=alias104, LAY104=os.path.join(d108, "lay104.sh")), cwd=d108)[1].strip().splitlines()
want104 = [f"rc 0 {os.path.realpath(s31['S'])} {os.path.realpath(s31['CHECKOUT'])}", "done"]
check("session layout: a cd of the user's that prints is not read as a path (BT19-H10)", None if not out104 else all([l for l in o if not l.startswith(("LEFT OUT", "UNSET"))] == want104 for o in out104.values()), str(out104) if out104 else "neither bash nor zsh here")
re105 = text["recipes"]
re105 = re105[re105.index("# $S/reuse.py MODE"):]
re105 = re105[:re105.index("\n```")] + "\n"
sent105 = "    os.killpg(old_id, signal.SIGTERM)"
assert re105.count(sent105) == 1
got105 = {}
for name105, body105 in (("sends", sent105), ("refuses", '    if os.path.exists(f"/proc/{old_id}"):\n        raise RuntimeError("stale id refused")')):
    write_text(os.path.join(d108, name105 + "105.py"), re105.replace(sent105, body105))
    for mode105 in ("reuse", "control"):
        got105[name105, mode105] = shell("sh", f"unshare --user --map-root-user --pid --fork --mount-proc python3 -I {os.path.join(d108, name105 + '105.py')} {mode105} 2>&1", cwd=d108)
can105 = hasattr(os, "pidfd_open") and run(["unshare", "--user", "--map-root-user", "--pid", "--fork", "--mount-proc", "sh", "-c", "echo 100 > /proc/sys/kernel/ns_last_pid"])[0] == 0  # asked of the host, not of the recipe
check("reuse.py: a refusal of the code under test is not reported as a signal that arrived, and one that arrived is (BT19-H4)", None if not can105 else [v[0] for v in got105.values()] == [1, 0, 5, 0] and "the code under test: RuntimeError: stale id refused | reached the replacement: []" in got105["refuses", "reuse"][1], "no user namespaces, or no pidfd_open, here" if not can105 else str(got105))
gate106 = text["recipes"]
gate106 = gate106[gate106.index("## A gate script"):]
gate106 = gate106[gate106.index("```sh\n") + 6:]
gate106 = re.sub("(?ms)^step install .*?^say .### gate rc", "step test false &> $L/my.log\nsay \"### gate rc", gate106[:gate106.index("\n```")] + "\n", count=1)
write_text(os.path.join(d108, "gate106.sh"), gate106)
shell("sh", "git init -q gate106 && cd gate106 && git -c user.name=U -c user.email=u@u -c commit.gpgsign=false commit -q --allow-empty -m 1 && pwd -P > .git/break-test-clone", env=dict(os.environ, **OWNGIT), cwd=d108)
out106 = shell("sh", 'sh "$G"; echo "rc $?"; grep "gate rc" "$L/gate.log"', env=dict(s31, G=os.path.join(d108, "gate106.sh"), L=os.path.join(d108, "gate106-log")), cwd=os.path.join(d108, "gate106")) if shutil_which("bash") else None
log106 = read_text(os.path.join(d108, "gate106-log", "gate.log")).splitlines() if out106 else []
check("the gate script: a failing step whose output goes to a file with &> fails the gate, though sh starts the script (BT19-H2)", None if out106 is None else "rc 1" in out106[1].splitlines() and log106[-3:] == ["### test: false", "### test rc=1", "### gate rc=1"], "no bash here" if out106 is None else f"{out106} {log106}")
check("text: what boxed does not do without a box, the offline probe's uid, a stopped replacement (BT19-H1, H3, H7)", "`boxed` only starts RUN then: it neither ends what a run leaves nor keeps two runs apart. SKILL.md, *Where the box cannot be made*, says what is kept then." in rec99
      and "run what fails or is skipped here alone again under `unshare -r`, which leaves the network. What stays is this probe's own." in rec99
      and "one that is stopped gives no report (exit 4)." in rec99, "not in the text")
os.makedirs(os.path.join(d108, "env107", "bin"))
write_text(os.path.join(d108, "env107", "pyvenv.cfg"), "")
write_text(os.path.join(d108, "env107", "bin", "pip"), "#!/bin/sh\necho \"$0 $*\" >> " + os.path.join(d108, "ran107") + "\n")
os.chmod(os.path.join(d108, "env107", "bin", "pip"), 0o755)
write_text(os.path.join(d108, "benv107"), "VIRTUAL_ENV=" + os.path.join(d108, "env107") + " PATH=" + os.path.join(d108, "env107", "bin") + ":$PATH; export VIRTUAL_ENV PATH\n")
write_text(os.path.join(d108, "gate107.sh"), gate106.replace("step test false &> $L/my.log", "step pip pip install x"))
write_text(os.path.join(d108, "lay107.sh"), help108)
out107 = shell("bash", '. "$LAY107"; cd "$CL"; sh "$G"; echo "rc $?"; cat "$L/pip.log"', env=dict(s31, BASH_ENV=os.path.join(d108, "benv107"), LAY107=os.path.join(d108, "lay107.sh"), CL=os.path.join(d108, "gate106"), G=os.path.join(d108, "gate107.sh"), L=os.path.join(d108, "gate107-log")), cwd=d108) if shutil_which("bash") else None
check("the gate script: a file that BASH_ENV names does not put the user's environment back on PATH (BT20-H1)", None if out107 is None else "UNSET in this shell: BASH_ENV=" in out107[1] and "rc 1" in out107[1].splitlines() and "NO PIP HERE" in out107[1] and not os.path.exists(os.path.join(d108, "ran107")), "no bash here" if out107 is None else str(out107))
ren108 = """mkdir -p "$HOME/.t/d" && echo '{"refresh_token":"old"}' | tee "$HOME/.t/a.json" "$HOME/.t/d/refreshToken b" > "$HOME/.t/c.json" && echo x > "$HOME/.t/plain"; boxed sh -c 'cd "$HOME/.t"; echo "{\\"refresh_token\\":\\"new\\"}" | tee a.json own.json > "d/refreshToken b"; touch c.json; echo y > plain'; renewed; cat "$HOME/.t/a.json"; cp "$S/home-layer/up/.t/a.json" "$HOME/.t/a.json"; renewed"""
got108 = [in82("ren108" + str(u), ren108, user=u) for u in (False, True)] if BOXES else None
check("session layout: renewed names a login of the user's that a step in the box renewed, and nothing else that differs (BT20-H2)", None if got108 is None else [sorted(o) for o in got108] == [sorted(["RENEWED IN THE BOX: T/s/home-layer/up/.t/a.json", "RENEWED IN THE BOX: T/s/home-layer/up/.t/d/refreshToken b", '{"refresh_token":"old"}', "RENEWED IN THE BOX: T/s/home-layer/up/.t/d/refreshToken b"])] * 2, none82 if got108 is None else str(got108))
got109 = {}
for name109, src109 in (("exits", re105.replace(sent105, sent105 + "; raise SystemExit(0)")), ("leaves", re105.replace(sent105, "    raise SystemExit(0)")), ("slips", re105.replace(sent105, '    raise AttributeError("a slip")')), ("nopid", re105.replace('open("/proc/sys/kernel/ns_last_pid", "w")', 'open("/dev/null/ns_last_pid", "w")'))):
    write_text(os.path.join(d108, name109 + "109.py"), src109)
    got109[name109] = shell("sh", f"unshare --user --map-root-user --pid --fork --mount-proc python3 -I {os.path.join(d108, name109 + '109.py')} reuse 2>&1", cwd=d108)
check("reuse.py: an exit or a slip of the code under test is not a pass, and a failure of the probe is not a result (BT20-H4)", None if not can105 else [v[0] for v in got109.values()] == [1, 5, 5, 4] and "the code under test: AttributeError: a slip |" in got109["slips"][1], "no user namespaces, or no pidfd_open, here" if not can105 else str(got109))
fix110 = [b for _, b in blocks if b.startswith('mkclone fix/clone && cd "$S/fix/clone"')]
out110 = shell("sh", "mkclone() { git init -q \"$S/$1\"; }; mkdir -p \"$S\" && git config --global commit.gpgsign true && git config --global user.name U && git config --global user.email u@u && git init -q \"$CHECKOUT\" && git -C \"$CHECKOUT\" commit --no-gpg-sign -q --allow-empty -m 0\n" + (fix110[0].replace("&& git log -1", "&& true git log -1") if len(fix110) == 1 else "false") + '\ncd "$S/fix/clone" && git commit -q --allow-empty -m 1 && git log -1 --format="%s %an %G?"', env=dict(os.environ, S=os.path.join(d108, "s110"), CHECKOUT=os.path.join(d108, "co110"), B="b110", GIT_CONFIG_GLOBAL=os.path.join(d108, "gc110"), GIT_CONFIG_NOSYSTEM="1"), cwd=d108)
check("the clone that the fixes go on: its commits are not signed with the user's key, whatever their configuration says (BT20-H8)", out110[0] == 0 and out110[1].splitlines()[-1:] == ["1 U N"], f"{len(fix110)} {out110}")
check("text: git-lfs content, a deep socket, a check that reads the whole tree, the layer before it is removed (BT20-H2, H3, H7, H9)", "A fix that changes a file which git-lfs keeps is not made: no fetch, bundle or `recheck` carries its content." in rec99
      and "A service that listens at a socket three or more directories down in the user's home is not reached (git's credential cache)." in rec99
      and "With no answer, leave `$S/home-layer` where it is, and say so in the report." in rec99
      and "is run on that last commit too, since those two came after the final gate." in flat98 and "can have the only valid copy of a login of the user's: it stays until what the recipe says of `renewed` (\"Session layout\") is done." in flat98, "not in the text")
old111 = """mkdir -p "$HOME/.t" && echo '{"refresh_token":"A"}' > "$HOME/.t/c"; boxed sh -c ': >> "$HOME/.t/c"'; sleep 0.1; echo '{"refresh_token":"B"}' > "$HOME/.t/c"; cat "$S/home-layer/up/.t/c"; renewed; boxed sh -c 'echo "{\\"refresh_token\\":\\"C\\"}" > "$HOME/.t/c"'; renewed"""
got111 = in82("old111", old111) if BOXES else None
check("session layout: renewed does not name a copy that is older than the user's own login (BT21-H1)", None if got111 is None else got111 == ['{"refresh_token":"A"}', "RENEWED IN THE BOX: T/s/home-layer/up/.t/c"], none82 if got111 is None else str(got111))
lfs112 = shell("sh", """git init -q lfs112 && cd lfs112 && git remote add origin /x && mkdir -p .git/lfs/objects/aa ../store112 && echo one > ../store112/o && ln ../store112/o .git/lfs/objects/aa/o && echo own > .git/lfs/objects/aa/p &&
""" + help108 + """settle "$PWD"; echo "rc $?"; echo two >> .git/lfs/objects/aa/o; cat ../store112/o .git/lfs/objects/aa/o .git/lfs/objects/aa/p; ls .git/lfs/objects/aa; find .git/lfs -links +1 -type f""", env=dict(s31, **OWNGIT), cwd=d108)
check("session layout: a clone shares no file with the checkout's git-lfs store (BT21-H5)", [l for l in lfs112[1].splitlines() if not l.startswith(("LEFT OUT", "UNSET"))][-7:] == ["rc 0", "one", "one", "two", "own", "o", "p"], str(lfs112))
check("text: when the layer over the home stays, a step that uses a login where the home is read-only, a fix to a git-lfs file (BT21-H2, H3, H4, H7)", "A login of the user's that a step renews is renewed in `$S/home-layer` alone, or nowhere where the box cannot write its file, and theirs can be dead by then." in rec99
      and "renewed # and again before `$S/home-layer` is removed, where a box was open since" in rec99 and "It is reported, with the changed file beside the report." in rec99, "not in the text")
got113 = in82("in113", """mkdir -p "$HOME/.t" && echo '{"refresh_token":"A"}' > "$HOME/.t/c" && sleep 0.1; boxed sh -c 'echo "{\\"refresh_token\\":\\"B\\"}" > "$HOME/.t/c"'; echo 'renewed; echo "rc $?"' | boxed 2>&1; renewed; BT_BOX=agreed; renewed""") if BOXES else None
check("session layout: renewed says so where it is run in the box, and does not answer with nothing (BT22-H1)", None if got113 is None else got113 == ["NOT LOOKED AT: in the box your home has the layer's files. Run renewed outside it", "rc 1"] + ["RENEWED IN THE BOX: T/s/home-layer/up/.t/c"] * 2, none82 if got113 is None else str(got113))
check("text: no step that uses a login that renews itself is run with the user's home, no file is copied over theirs, and a clone's own filter runs in the box (BT22-H2, H3, H4)", "So no step that uses such a login (a cloud's or a host's command-line tool) is run with their home: it gets an empty one (`newhome`) and a login that the user makes for the run, or it is not run, and the report says so." in rec99
      and "never copy the file over theirs, which can have a newer login than it, or other settings." in rec99 and "`renewed` names what a step renewed all the same; it does not know every login." in rec99
      and "So does every other git command there but the hand-over's and the bundle's:" in rec99, "not in the text")
out115 = [shell(sh, help108 + 'echo "$COMPOSE_PROJECT_NAME $TURBO_API"; sh -c \'echo "$COMPOSE_PROJECT_NAME"\'', env=dict(s31, COMPOSE_PROJECT_NAME="app", TURBO_CACHE="remote:rw"), cwd=d108)[1].splitlines()[-2:] for sh in ("sh", "sh")]
check("session layout: docker compose has a project name of the run's own, whatever the user's shell or the project's file gives, and Turborepo's shared cache is off (BT23-H1, H2)", out115[0] == out115[1] and len(out115[0]) == 2 and re.fullmatch("bt[0-9]+ http://127.0.0.1:1", out115[0][0]) is not None and out115[0][1] + " http://127.0.0.1:1" == out115[0][0], str(out115))
var116 = "KUBECONFIG DOCKER_CONFIG CLOUDSDK_CONFIG AZURE_CONFIG_DIR GH_CONFIG_DIR AWS_CONFIG_FILE AWS_SHARED_CREDENTIALS_FILE".split()
out116 = shell("sh", help108 + "(newhome && env) | grep -c '=/mine/'; env | grep -c '=/mine/'", env=dict(s31, **{v: "/mine/" + v for v in var116}), cwd=d108)[1].splitlines()[-2:]
check("session layout: an empty home does not leave the user's logins in reach by a variable (BT23-H4)", out116 == ["0", str(len(var116))], str(out116))
check("text: the run's own containers alone are removed, a name past the variable is looked for, no shared cache is written, every git command in a set-up clone goes in the box (BT23-H1, H2, H5, H10)", "What else a run made there (`docker run`, `docker build`, a project of another name, an `image` with a name of its own that an older builder made) is removed by its id, once the user has seen it: the next clone would run its images." in rec99
      and "switch a cache that others read (a remote one) off altogether, by its own option, or a probe's build is replayed for them; where that cannot be done, ask the user." in flat98
      and "which `add`, `status`, `diff` and `reset` run. `recheck` is a function: `echo 'recheck \"$S/fix/clone\"' | boxed`." in rec99, "not in the text")
made117 = re.findall(r'(?m)^(?:  )?mkclone ([^ "$]+)', text["recipes"]) + re.findall(r"&& mkclone ([^ \"$]+) &&", text["recipes"])
ex117 = [b for _, b in blocks if b.startswith("mkclone probe/clone &&")]
out117 = shell("sh", help108 + 'HEAD_SHA=$(git -C "$CHECKOUT" rev-parse HEAD)\n' + (ex117[0] if len(ex117) == 1 else "false") + '\nfor c in probe node22 autocrlf; do (cd "$S/$c/clone" && [ ! -e ../left ] && echo x > ../left && echo "$c alone"); done', env=dict(s31, S=os.path.join(d108, "s117")), cwd=d108)[1].splitlines()[-3:]
again117 = shell("sh", help108 + 'HEAD_SHA=1111111111111111111111111111111111111111; mkclone one/clone; echo "rc $?"; HEAD_SHA=$(git -C "$CHECKOUT" rev-parse HEAD); mkclone one/clone; echo "rc $?"; ls "$S" | grep -c "^one.rejected"', env=dict(s31, S=os.path.join(d108, "t117")), cwd=d108)[1].splitlines()
check("session layout: each clone that the text has made is alone in its directory, so that none passes on what another wrote beside it (Codex on 76ae666)", len(made117) >= 5 and all(m.count("/") == 1 and m.endswith("/clone") for m in made117) and out117 == ["probe alone", "node22 alone", "autocrlf alone"] and [l for l in again117 if re.fullmatch("rc [01]|[0-9]+", l)] == ["rc 1", "rc 0", "1"], f"{made117} {out117} {again117}")
env118 = {k: v for k, v in s31.items() if k != "COMPOSE_PROJECT_NAME"}
bare118 = [l for _, b in blocks for l in b.splitlines() if " env -i " in l and "vitest" in l]
kept118 = shell("sh", "COMPOSE_PROJECT_NAME=bt1; S=/x; " + bare118[0].replace("fresh && ", "").replace("npx vitest run", "env"), env=env118, cwd=d108)[1].splitlines() if len(bare118) == 1 else []
check("text: the emptied environment keeps the run's name for docker compose (BT24-H3)", "COMPOSE_PROJECT_NAME=bt1" in kept118, str(kept118))
os.makedirs(os.path.join(d108, "dk119"))
write_text(os.path.join(d108, "dk119", "docker"), "#!" + sys.executable + " -I" + """
import fnmatch, os, sys
a, own = sys.argv[1:], os.environ["OWN119"]
if os.environ.get("DOWN119"): sys.exit("no daemon")
kind = {"ps": "container", "rm": "container"}.get(a[0]) or a.pop(0)
if a[0] == "rm":
    if a[-1] == os.environ.get("KEEP119"): sys.exit("in use")
    print(kind, a[-1], file=open(os.environ["RAN119"], "a")); sys.exit()
has = [("container", "c1", own, ""), ("container", "c2", own, ""), ("container", "cu", "co", ""), ("network", "n1", own, ""), ("network", "nu", "co", ""), ("volume", "v1", own, ""), ("volume", "vu", "", ""),
       ("image", "i1", own, "app:dev"), ("image", "i2", own, own + "-web:latest"), ("image", "i3", "", own + "-old:latest"), ("image", "iu", "", "co-web:latest"), ("image", "ix", "", own + "9-other:latest"), ("image", "i4", "", own + "_web:latest"), ("image", "i5", "", own + "b-web:latest")]
want = [a[i + 1].split("=", 1) for i, x in enumerate(a) if x == "--filter"]
for k, ident, project, name in has:
    ok = {"label": lambda v: project and v == "com.docker.compose.project=" + project, "reference": lambda v: fnmatch.fnmatch(name.split(":")[0], v), "dangling": lambda v: v == "false"}
    if k == kind and all(ok[f](v) for f, v in want): print(name if "--format" in a else ident)
""")
os.chmod(os.path.join(d108, "dk119", "docker"), 0o755)
got119 = []
for sh119, more119 in (("sh", {}), ("bash", {}), (os.environ.get("BT_ZSH") or "sh", {}), ("sh", {"KEEP119": "v1"}), ("sh", {"DOWN119": "1"})):
    ran119 = os.path.join(d108, "ran119"); write_text(ran119, "")
    end119 = shell(sh119, help108 + 'OWN119=$COMPOSE_PROJECT_NAME; export OWN119; undock; echo "rc $?"', env=dict(s31, PATH=os.path.join(d108, "dk119") + ":" + os.environ.get("PATH", os.defpath), RAN119=ran119, **more119), cwd=d108)[1]
    end119 = re.findall("(?m)^rc [0-9]+$", end119)
    got119.append((end119, sorted(re.sub("bt[0-9]+([-_])", r"OWN\1", l) for l in read_text(ran119).splitlines())))
all119 = ["container c1", "container c2", "image OWN-old:latest", "image OWN-web:latest", "image OWN_web:latest", "image app:dev", "network n1", "volume v1"]
check("session layout: undock removes what the run's own compose project has at Docker, its images too, and nothing of the user's; it fails where Docker is not reached or a removal is refused (BT25-H1, H6, H7)", got119 == [(["rc 0"], all119)] * 3 + [(["rc 1"], [l for l in all119 if l != "volume v1"]), (["rc 1"], [])], str(got119))
look120 = re.search(r"`(bash -c 'exec 3<> /dev/tcp/localhost/PORT')`", rec99)
with socket.socket() as l120:
    l120.bind(("127.0.0.1", 0)); l120.listen(); port120 = str(l120.getsockname()[1])
    try: socket.create_connection(l120.getsockname(), 5).close(); lo120 = True
    except OSError: lo120 = False  # a network namespace with its loopback down: nothing can be asked there
    end120 = [shell("sh", look120[1].replace("PORT", port120) if look120 else "false", env=s31, cwd=d108)[0]]
end120.append(shell("sh", look120[1].replace("PORT", port120) if look120 else "true", env=s31, cwd=d108)[0])
text120 = ("So before each run, not only the first, look whether something is there already that the project's files, scripts and tests use, with the values that this shell gives their variables: at each port (" in rec99
           and "and each socket file; where the project names none, or a probe unsets what names it, at the usual one of the client" in rec99
           and "Where something is there, the steps that use it are run only with the user's yes, told that they can change it and empty it. Without it they are not run, and the report says so. Nor is a test run whose own service did not start: `must`, in the gate script, ends the gate there, and with `free` where one of theirs has come up since the look, or one that an earlier run left is still up:" in rec99
           and "whether one of the user's own is there already where the tests look for it (they would write to it), and which steps use Docker, which the box does not hold" in flat98)
check("text: before each run a service of the user's is looked for at a port and a socket file, and what uses it is run only with their yes; the command given for a port tells one in use from a free one (BT25-H2 to H4)", None if text120 and not lo120 else text120 and end120[0] == 0 and end120[1] != 0, "no loopback here" if not lo120 else f"{end120}")
d121 = os.path.join(d108, "hand121")
os.makedirs(d121)
out121, sum121 = [], []
shell("sh", f"git init -q co && cd co && echo a > f && git add . && {GC} -m 1 && echo b > f && git add . && {GC} -m 2 && git clone -q . ../host", cwd=d121)
for x, base121 in (("host", True), ("co", True), ("co", False)):
    s121 = tempfile.mkdtemp(prefix="s.", dir=d121)
    if x == "host": os.symlink("../host", os.path.join(s121, "clone"))
    sha121 = shell("sh", "git rev-parse HEAD~1 HEAD", cwd=os.path.join(d121, "co"))[1].split()
    if base121 and len(sha121) == 2: write_text(os.path.join(s121, "provenance.txt"), f"head {sha121[1]}\nbase {sha121[0]}\nstatus UNVERIFIED\n")
    look121 = "find . -type f | LC_ALL=C sort | xargs cksum"
    sum121.append(shell("sh", look121, cwd=os.path.join(d121, "co"))[1])
    env121 = dict({k: v for k, v in envw(S=s121, CHECKOUT="/nowhere" if x == "host" else os.path.join(d121, "co"), HEAD_SHA=sha121[-1] if sha121 else "").items() if k not in ("HEAD", "BASE", "BASE_SHA", "C")})
    rc121, end121 = shell("sh", "set -u\n" + (hand54[0] if len(hand54) == 1 else "false"), env=env121, cwd=s121)
    sum121.append(shell("sh", look121, cwd=os.path.join(d121, "co"))[1])
    diff121 = os.path.join(s121, "review.diff")
    out121.append((rc121 == 0, "NO HAND-OFF" in end121, os.path.exists(os.path.join(s121, "review", "f")), "+b" in read_text(diff121).splitlines() if os.path.exists(diff121) else False))
check("hand-off: it runs as written with what layout.sh and the pinning recipe leave, from the host's clone or, without one, from the checkout, which stays as it was; with no base it says so (Codex on 6faa7bd)", out121[:2] == [(True, False, True, True)] * 2 and out121[2][:2] == (False, True) and not out121[2][3] and len(set(sum121)) == 1 and sum121[0] != "", str(out121))
d122 = os.path.join(d108, "must122")
os.makedirs(os.path.join(d122, ".git"))
write_text(os.path.join(d122, ".git", "break-test-clone"), os.path.realpath(d122) + "\n")
gate122 = [b for _, b in blocks if "step install   npm ci" in b]
out122 = []
for first in ("must services false", "must services true", "step services false"):
    b = gate122[0] if len(gate122) == 1 else "false\n"
    k = b.find("step install   npm ci"); l = b.find('say "### gate rc=$GATE"')
    write_text(os.path.join(d122, "gate.sh"), b[:k] + first + '\nstep test1 sh -c ": > ran"\n' + b[l:] if 0 < k < l else b)
    end122 = shell("sh", "rm -f ran; L=$PWD/l$N sh gate.sh", env=dict(s31, BT_BOX="agreed", N=str(len(out122))), cwd=d122)
    out122.append((end122[0], os.path.exists(os.path.join(d122, "ran")), "NOTHING AFTER IT WAS RUN" in end122[1], re.findall("(?m)^### gate rc=.*$", end122[1]) == ["### gate rc=1"]))
check("gate script: must ends the gate where a service of the run's own is not up, so that no test goes to one of the user's (BT26-H1)", out122 == [(1, False, True, True), (1, True, False, True), (1, True, False, True)], str(out122))
out123 = shell("sh", help108 + 'echo "at ${TURBO_CACHE-unset} $TURBO_API $(sh -c \'echo $TURBO_TOKEN\')"', env=dict(s31, TURBO_API="https://cache.example", TURBO_TOKEN="theirs", TURBO_CACHE="remote:rw"), cwd=d108)[1].splitlines()[-1:]
check("session layout: a Turborepo that does not know TURBO_CACHE does not reach the shared cache either (BT26-H4)", out123 == ["at local:rw http://127.0.0.1:1 none"], str(out123))
check("text: a step that uses Docker is run only with the user's yes, told what of theirs it can reach (BT25-H1, H5, BT26-H2, H3, H5, H7)", "The box does not hold Docker." in rec99 and "So, unless the machine is disposable, a step that uses Docker (Compose, a tool that starts containers) is run only with the user's yes, asked before the first run, as where there is no box." in rec99
      and "each port, and each name of a container, a volume, a network or an image; - each name of a Compose project that wins over the run's: `-p`, a `COMPOSE_PROJECT_NAME` that a script or a Makefile sets, and, where a tool empties the environment of the tests (tox), the file's `name`, or if it has none, the name of the directory that the compose file is in:" in rec99
      and "each directory outside the clone that a container mounts: it is written to, and made in their real home if it is missing. Without the yes these steps are not run, and the report says so." in rec99
      and "Docker still has its build cache and the images it fetched, and in the offline probe it still has its network." in rec99
      and "- Any step that uses Docker, or a service of the user's that is there already, unless the machine is disposable" in text["SKILL.md"], "not in the text")
fp124 = re.findall(r"(?ms)^```sh\n(.*?)^```", text["references/fetchproof.md"])
made124 = [b for b in fp124 if "doctor.mjs" in b and "mkclone kit/clone && cd" in b]
corp124 = [b for b in fp124 if "git add -f" in b]
os.makedirs(os.path.join(d108, "s124"))
write_text(os.path.join(d108, "s124", "layout.sh"), help108)
out124 = shell("sh", help108 + """HEAD_SHA=$(git -C "$CHECKOUT" rev-parse HEAD); mkclone kit/clone && mkclone fix/clone && cd "$S/fix/clone" && git switch -q -c "$B" && git config user.name x && git config user.email x@x && echo b > b && git add b && git commit -qm fix
K="$S/kit/clone/docs/research/p"; mkdir -p "$K/research/raw"; echo f > "$K/f.md"; echo l > "$K/research/raw/.fetches.jsonl"
recheck "$S/fix/clone" | grep -c "^recheck in"
""" + (corp124[0].replace("<project>", "p") if len(corp124) == 1 else "false") + """
git -C "$S/fix/clone" show --format= --name-only HEAD; git -C "$S/fix/clone" status --porcelain | wc -l""", env=dict(s31, BT_BOX="agreed", S=os.path.join(d108, "s124")), cwd=d108)[1].splitlines()
check("Fetchproof's project is made in a clone of its own, so that recheck and the gate do not meet its files, and goes to the fixes' clone by the commit alone (BT26-H9)", len(made124) == 1 and [l.strip() for l in out124 if re.fullmatch(" *[0-9]+|docs/.*", l)] == ["1", "docs/research/p/f.md", "docs/research/p/research/raw/.fetches.jsonl", "0"], str(out124[-8:]))
check("text: the scratch directory is the one that the pinning recipe made, and the offline probe's report is in the new directory of each run (BT26-H8, H10)", "Where the pinning recipe made one, it is that one." in re.sub(r"\s*\n# ?", " ", text["recipes"])
      and '--outputFile=$TMPDIR/offline.json" )' in text["recipes"], "not in the text")
out125 = []
with socket.socket() as l125, socket.socket() as f125:
    l125.bind(("127.0.0.1", 0)); l125.listen(); f125.bind(("127.0.0.1", 0)); used125, unused125 = str(l125.getsockname()[1]), str(f125.getsockname()[1])
    f125.close()
    for port in (used125, unused125):
        b = gate122[0] if len(gate122) == 1 else "false\n"
        k = b.find("step install   npm ci"); l = b.find('say "### gate rc=$GATE"')
        write_text(os.path.join(d122, "gate.sh"), b[:k] + f'must freeport free {port}\nstep test1 sh -c ": > ran"\n' + b[l:] if 0 < k < l else b)
        end125 = shell("sh", "rm -f ran; L=$PWD/f$N sh gate.sh", env=dict(s31, BT_BOX="agreed", N=port), cwd=d122)
        out125.append((end125[0], os.path.exists(os.path.join(d122, "ran"))))
check("gate script: free, with must, ends the gate where something has come up at a port of the run's own since the look (BT27-H1)", None if not lo120 else out125 == [(1, False), (1, True)], "no loopback here" if not lo120 else str(out125))
out126 = []
for sh126 in ("bash", os.environ.get("BT_ZSH") or "bash"):
    out126.append(shell(sh126, "[ -z \"${BASH_VERSION-}\" ] || shopt -s expand_aliases\nalias g=git co='git checkout'\n" + help108 + '\ng() { echo "g $1"; }\nco() { echo "co $1"; }\ng 1; co 2; git --version | cut -c1-11', env=s31, cwd=d108)[1].splitlines()[-3:])
check("session layout: an alias of the user's does not change what a function of these recipes is called, in bash and zsh (BT27-H8)", out126 == [["g 1", "co 2", "git version"]] * 2, str(out126))
check("text: the scratch directory that the pinning recipe makes is short wherever TMPDIR is, and what a compose project named after the clone's directory leaves is removed (BT27-H3, H5)", 'S=$(mktemp -d "${BT_DIR:-/var/tmp}/bt.XXXXXX")' in text["recipes"] and "${TMPDIR:-/tmp}/break-test" not in text["recipes"]
      and "that an older builder made) is removed by its id, once the user has seen it: the next clone would run its images." in rec99, "not in the text")
out127 = shell("sh", help108 + 'cd "$S/fix/clone" && echo "*.html" > "$(git rev-parse --git-path info/exclude)"; echo h > "$S/kit/clone/docs/research/p/a.html"\n' + "".join((corp124[0].replace("<project>", "p") if len(corp124) == 1 else "false\n") + 'echo "rc $?"\n' + 'cd "$S/fix/clone" && git reset -q --hard HEAD~1 && rm -rf docs\n' * (i == 0) for i in range(3)),
               env=dict(s31, BT_BOX="agreed", S=os.path.join(d108, "s124")), cwd=d108)[1].splitlines()
got127 = [l for l in out127 if re.match("rc |!! |NOT COMMITTED", l)]
check("Fetchproof's project: a commit where that project is there already says so, and what the project's ignore rules leave out of it is named (BT27-H6, H7)", sorted(got127) == sorted(["NOT COMMITTED: docs/research/p is there already", "rc 1", "!! docs/research/p/a.html", "rc 0", "NOT COMMITTED: docs/research/p is there already", "rc 1"]), str(out127[-9:]))
check("text: the name that Compose takes from the compose file's directory is told, and what an earlier run left at a port is not taken for the user's (BT28-H1, H6)", "`docker` for `docker/compose.yml`, as in the user's checkout, `clone` for one at a clone's top;" in rec99
      and "is still up: one gate to a box, and with Docker, `undock` after each." in rec99, "not in the text")
d129 = os.path.join(d108, "part129")
os.makedirs(d129)
shell("sh", f"git init -q src && cd src && mkdir a b && echo a > a/f && echo b > b/f && git add . && {GC} -m 1 && git clone -q --bare . ../host.git && git -C ../host.git config uploadpack.allowFilter true && cd .. && "
            "git -c protocol.file.allow=always clone -q --filter=blob:none --sparse \"file://$PWD/host.git\" part && git -C part -c protocol.file.allow=always sparse-checkout set a", cwd=d129)
out129 = []
for x in ("part", "src"):
    co129 = os.path.join(d129, x)
    end129 = shell("sh", help108 + 'mkclone probe/clone; echo "rc $?"; ls "$S/probe/clone/b" 2>&1', env=dict(s31, S=os.path.join(d129, "s-" + x), CHECKOUT=co129, FROM=co129, HEAD_SHA=shell("sh", "git rev-parse HEAD", cwd=co129)[1].strip()), cwd=d129)[1]
    out129.append(("rc 0" in end129.splitlines(), "NO CLONE: " in end129, "f" in end129.splitlines()))
lacks129 = shell("sh", "GIT_NO_LAZY_FETCH=1 git -C part cat-file -e HEAD:b/f", cwd=d129)[0] != 0  # an old git, or one whose filter was refused, has the file
check("mkclone: a clone that lacks files of the commit, as one of a partial checkout does, is rejected (BT29-H6)", None if not lacks129 else out129 == [(False, True, False), (True, False, True)], "no partial clone could be made here" if not lacks129 else str(out129))
open130 = re.search(r"first `(find [^`]*)`: directories alone", text["SKILL.md"])
d130 = os.path.join(d108, "ro130")
shell("sh", "mkdir -p m/a/b m/c && echo x > m/a/b/f && chmod 444 m/a/b/f && chmod 555 m/a/b m/a && chmod 0 m/c", cwd=(os.makedirs(d130) or d130))
rc130 = shell("sh", open130[1] if open130 else "false", env=dict(s31, S=d130), cwd=d108)[0]
got130 = [oct(os.stat(os.path.join(d130, "m", p)).st_mode & 0o777) for p in ("a", "a/b", "c", "a/b/f")]
check("SKILL.md: the command given before the last clean-up opens every directory under the scratch one and changes no file (BT29-H3)", rc130 == 0 and got130 == ["0o755", "0o755", "0o700", "0o444"], f"rc {rc130} {got130}")
py158 = {k: next((b for b in re.findall(r"(?ms)^```python\n(.*?)^```", text["recipes"]) if k in b), "") for k in ("class SeenLock", "_fd = os.open(LOG")}
d158 = os.path.join(d108, "f158")
os.makedirs(d158)
write_text(os.path.join(d158, "t.py"), py158["class SeenLock"])
HEAD158 = "import os, threading\n_lock = threading.Lock(); pins = set()\ndef _read(k): return open(k).read()\ndef lookup(k):\n    try: return _read(k)\n    except FileNotFoundError: return 'missing'\ndef entry_unused(k): return k not in pins\ndef pin(k):\n    with _lock: pins.add(k)\ndef evict(k):\n"
got158 = []
for body in ("    with _lock:\n        if entry_unused(k): os.remove(k)\n", "    with _lock: u = entry_unused(k)\n    if u: os.remove(k)\n", "    if entry_unused(k):\n        with _lock: os.remove(k)\n",
             "    if entry_unused(k): os.remove(k)\n", "    if entry_unused(k):\n        with _lock:\n            if entry_unused(k): os.remove(k)\n",
             "    with _lock: u = entry_unused(k)\n    if u:\n        with _lock: os.remove(k)\n",
             "    if entry_unused(k):\n        with _lock: u = entry_unused(k)\n        if u:\n            with _lock: os.remove(k)\n"):  # BT35-H2; BT33-H4: by chance, until the pin that waits goes first
    write_text(os.path.join(d158, "cache.py"), HEAD158 + body)
    end158 = shell("sh", "python3 -B -m unittest t", env=s31, cwd=d158)
    got158.append((end158[0] == 0, sorted(set(re.findall("paused_at='([a-z ]+)", end158[1])))))
check("interleaving test: it fails code that holds its lock for the check alone, or for the act alone, and passes code that holds it over both or checks again (follow-up 1)", got158 == [(True, []), (False, ["check", "removal"]), (False, ["check"]), (False, ["check", "removal"]), (True, []), (False, ["check"]), (False, ["second check"])], str(got158))
write_text(os.path.join(d158, "_bt_shim.py"), py158["_fd = os.open(LOG"])
write_text(os.path.join(d158, "closes.py"), """import sys; sys.path.insert(0, ".")
import _bt_shim, os, signal, subprocess
v = subprocess.Popen(["sleep", "30"])
if os.fork() == 0:
    os.closerange(3, 256)
    f = os.open("child.out", os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    os.kill(v.pid, signal.SIGTERM); os.write(f, b"its own"); os._exit(0)
os.wait(); subprocess.Popen.kill(v) if False else None
os.system("kill %d" % v.pid); v.wait()
""")
shell("sh", "python3 -B closes.py", env=dict(s31, SIGNAL_LOG=os.path.join(d158, "signals")), cwd=d158)
rows158 = read_text(os.path.join(d158, "signals")).splitlines() if os.path.exists(os.path.join(d158, "signals")) else []
check("recorder: a process that closed every descriptor and opened a file of its own has its line in the log (follow-up 2)", len([l for l in rows158 if '"kill"' in l or "SIGTERM" in l or '"sig' in l]) >= 1 and read_text(os.path.join(d158, "child.out")) == "its own", str(rows158)[-400:])
ran159 = os.path.join(d108, "ran159"); got159 = []
for arg in ("", " b"):
    write_text(ran159, "")
    shell("sh", help108 + 'OWN119=$COMPOSE_PROJECT_NAME; export OWN119; undock' + arg, env=dict(s31, PATH=os.path.join(d108, "dk119") + ":" + os.environ.get("PATH", os.defpath), RAN119=ran159), cwd=d108)
    got159.append(sorted(re.sub("bt[0-9]+", "OWN", l) for l in read_text(ran159).splitlines() if l.startswith("image")))
check("session layout: undock removes Compose 1's images too, and those of a second project by its suffix (follow-ups 3 and 17)", "image OWN_web:latest" in got159[0] and "image OWNb-web:latest" not in got159[0] and got159[1] == ["image OWNb-web:latest"], str(got159))
d160 = os.path.join(d108, "f160")
os.makedirs(os.path.join(d160, "node_modules")); os.makedirs(os.path.join(d160, "open")); os.chmod(os.path.join(d160, "open"), 0o755)
os.makedirs(os.path.join(d160, "group")); os.chmod(os.path.join(d160, "group"), 0o750)  # Codex on 0d92010: a shared group's
got160 = []
for x in ("open", "open", "new", "group"):
    end160 = shell("sh", help108, env=dict(s31, S=os.path.join(d160, x), BT_OPEN_S="1"), cwd=d108)[1]
    got160.append(("OPEN: other accounts can go into" in end160, f"ABOVE THE CLONES: {os.path.realpath(d160)}/node_modules: " in end160))
check("session layout: a scratch directory that others can enter, and what lies above it that a clone's tools read, are named once (follow-ups 9 and 10)", got160 == [(True, True), (False, False), (False, True), (True, True)] and os.stat(os.path.join(d160, "new")).st_mode & 0o77 == 0, str(got160))
got161 = in82("pipe161", """mkfifo p q && unshare -m sh -c 'mount --bind p q && . "$S/layout.sh" && cd "$S" && boxed echo ran'; echo "rc $?" """) if BOXES and ROOT else None
check("the box: a named pipe as a mount point does not stop it (follow-ups 11 and 16)", None if got161 is None else got161[-2:] == ["ran", "rc 0"] and '*" - autofs "*) continue' in text["recipes"], none82 if got161 is None else str(got161))
check("session layout: a step whose own flags Turborepo refuses beside its cache setting is told how to run (follow-up 13, BT35-H1)", all(x in re.sub(r"\s*\n *# ?", " ", lay[0]) for x in ("put env -u TURBO_CACHE before that step alone, and only for --no-cache", "whatever server and token a script names")), "not in the text")
out162 = shell("sh", help108 + 'mkclone probe/clone; echo "rc $?"', env=dict(s31, S=os.path.join(d129, "s-whole"), CHECKOUT=os.path.join(d129, "src"), FROM=os.path.join(d129, "src"), HEAD_SHA=shell("sh", "git rev-parse HEAD", cwd=os.path.join(d129, "src"))[1].strip()), cwd=d129)[1]
part162 = shell("sh", help108 + 'mkclone two/clone', env=dict(s31, S=os.path.join(d129, "s-part"), CHECKOUT=os.path.join(d129, "part"), FROM=os.path.join(d129, "part"), HEAD_SHA=shell("sh", "git rev-parse HEAD", cwd=os.path.join(d129, "part"))[1].strip()), cwd=d129)[1]
check("mkclone: a clone of a partial checkout is named as one that lacks older files (follow-up 14)", None if not lacks129 else "PARTIAL: " in part162 and "PARTIAL: " not in out162 and "rc 0" in out162, "no partial clone could be made here" if not lacks129 else f"{part162[-300:]} {out162[-200:]}")
free163 = re.search(r"(?ms)^free\(\) \{.*?\}\n(?!  )", gate122[0]) if len(gate122) == 1 else None
os.makedirs(os.path.join(d158, "nobash"))
out163 = shell("sh", (free163[0] if free163 else "false\n") + 'PATH=$PWD/nobash; free 5432; echo "rc $?"', env=s31, cwd=d158)[1].splitlines()
check("gate script: free says that there is no bash, not that the port is taken (follow-up 15)", sorted(out163) == ["no bash here: nobody has looked at port 5432", "rc 1"], str(out163))
d164 = os.path.join(d108, "f164")
os.makedirs(os.path.join(d164, "bin")); os.makedirs(os.path.join(d164, "co", "sub"))
write_text(os.path.join(d164, "bin", "readlink"), "#!/bin/sh\ncase $1 in -m) exit 1 ;; -f) for l; do :; done; [ -e \"$l\" ] || exit 1 ;; esac; exec " + (shutil_which("readlink") or "false") + ' "$@"\n')
os.chmod(os.path.join(d164, "bin", "readlink"), 0o755)
for l, to in (("current", "build/out"), ("sub/up", "../build/x"), ("away", "/nowhere/at/all"), ("back", "../beside/x"), ("sub/odd", "none/../../../beside")):
    os.symlink(to, os.path.join(d164, "co", l))
out164 = shell("sh", help108 + 'leadsout "$D164"; echo "rc $?"', env=dict(s31, D164=os.path.join(d164, "co"), PATH=os.path.join(d164, "bin") + ":" + os.environ.get("PATH", os.defpath)), cwd=d108)[1]
check("clones: a link to what is not there yet is followed without readlink -m, and one that leads out is still named (follow-up 18)", sorted(re.findall("LEADS OUT: (\\S+)", out164)) == ["./away", "./back", "./sub/odd"] and "rc 1" in out164, out164[-500:])
sk165, pr165 = text["SKILL.md"], text["recipes"]
want165 = {"4": "A check that a fix lets the gate reach for the first time has no baseline yet. Once its failures are judged as above, run it three times with that fix in place" in sk165, "5": "failing now and then before is no excuse for failing most of the time after" in sk165,
           "6": "`v8.getHeapStatistics().heap_size_limit`" in sk165, "19": "echo '*' > .venv/.gitignore" in pr165,
           "20": pr165.count("-c commit.gpgsign=false -c user.name=probe") == 2, "21": "the report goes to $TMPDIR/offline.json" in pr165 and "or the diff is empty" in pr165, "22": '`df -h "$S"`' in sk165, "23": "From 3.13 on it has" in pr165, "24": "in the directory where the gate runs cargo" in pr165}
check("text: the follow-ups that are a sentence or a word (4 to 8, 19 to 24)", all(want165.values()), str([k for k, v in want165.items() if not v]))
d166 = os.path.join(d108, "f166")
os.makedirs(os.path.join(d166, "probe", "clone", "vend")); os.makedirs(os.path.join(d166, "app"))
co166, cl166 = os.path.join(d166, "app"), os.path.join(d166, "probe", "clone")
grep166 = re.findall(r'`(git -C "\$S/probe/clone" grep[^`]*)`', pr165)
shell("sh", "git init -q . && git init -q vend", env=dict(os.environ, **OWNGIT), cwd=cl166)
for f, body in (("end", f"cd {co166} && x"), ("eol", f"P={co166}"), ("quoted", f'cd "{co166}"'), ("slash", f"{co166}/x"), (".env", f"D={co166}/d"), ("vend/s", f"run {co166}/s"), ("option", f"cc -I{co166}/include"), ("longer", f"{co166}lication {co166}2")):
    write_text(os.path.join(cl166, f), body + "\n")
write_text(os.path.join(cl166, ".gitignore"), ".env\n")
out166 = shell("sh", grep166[0] if len(grep166) == 1 else "false", env=dict(s31, S=d166, CHECKOUT=co166), cwd=d108)[1]
check("clones: a step that names the checkout by its full path is found: at a line's end, in quotes, in a copied .env, in a submodule; a longer name is not (BT32-H1)", sorted(l.split(":")[0] for l in out166.splitlines()) == [".env", "end", "eol", "option", "quoted", "slash", "vend/s"], out166[-600:])
gem167 = re.findall(r'`(export GEM_HOME=[^`]*)`', pr165)
os.makedirs(os.path.join(d166, "home")); os.makedirs(os.path.join(d166, "mine"))
out167 = shell("sh", (gem167[0] if len(gem167) == 1 else "false") + """ && ruby -e 'require "minitest"; puts "minitest"; puts Gem.path' && rake --version""", env=dict(os.environ, HOME=os.path.join(d166, "home"), GEM_PATH=os.path.join(d166, "mine")), cwd=d166)[1].splitlines() if shutil_which("ruby") and shutil_which("rake") and shell("sh", "rake --version && ruby -e 'require \"minitest\"'", cwd=d166)[0] == 0 else None
check("a new home: a step that installs gems still finds Ruby's own (rake, minitest), and not those of a GEM_PATH of the user's (BT32-H5)", None if out167 is None else out167[:1] == ["minitest"] and out167[-1].startswith("rake, version") and os.path.join(d166, "home", ".gem") in out167 and os.path.join(d166, "mine") not in out167, "no Ruby with its own rake and minitest here" if out167 is None else str(out167)[-500:])
write_text(os.path.join(d158, "stands.py"), """import sys; sys.path.insert(0, ".")
import _bt_shim, os
from unittest import mock
with mock.patch("os.fstat", return_value=mock.MagicMock()): os.kill(os.getpid(), 0)
""")
end168 = shell("sh", "python3 -B stands.py", env=dict(s31, SIGNAL_LOG=os.path.join(d158, "signals168")), cwd=d158)
rows168 = read_text(os.path.join(d158, "signals168")) if os.path.exists(os.path.join(d158, "signals168")) else ""
check("recorder: a signal sent while a test has its stand-in for os.fstat is in the log (BT32-H9)", end168[0] == 0 and rows168.count('"mechanism": "kill"') == 1 and "a line was lost" not in end168[1], end168[1][-300:] + rows168[-300:])
write_text(os.path.join(d158, "clocks.py"), """import sys; sys.path.insert(0, ".")
import _bt_shim, os, subprocess
from unittest import mock
p = subprocess.Popen(["sleep", "30"])
for name, kw in (("time.time", {}), ("time.time", {"side_effect": []}), ("os.getpid", {})):
    with mock.patch(name, **kw): os.kill(p.pid, 15)
subprocess.Popen.poll(p); print("still there", p.returncode is None); os.system("kill -9 %d" % p.pid)
""")
end170 = shell("sh", "python3 -B clocks.py", env=dict(s31, SIGNAL_LOG=os.path.join(d158, "signals170")), cwd=d158)
rows170 = read_text(os.path.join(d158, "signals170")) if os.path.exists(os.path.join(d158, "signals170")) else ""
check("recorder: a stand-in for the clock or the process id changes nothing in what os.kill does, and the line is written (BT33-H6)", end170[0] == 0 and "still there True" in end170[1] and rows170.count('"mechanism": "kill"') == 3, end170[1][-300:] + rows170[-200:])
d171 = os.path.join(d108, "pin 171's")
os.makedirs(os.path.join(d171, "bin")); os.makedirs(os.path.join(d171, "s"))
shell("sh", "git init -q -b main src && cd src && echo 1 > a && git add a && " + GC + " -m 1 && git clone -q --bare . ../host.git && git clone -q ../host.git ../co && git -C ../host.git config uploadpack.allowAnySHA1InWant true && "
      "echo 2 > a && " + GC + "a -m 2 && git push -q ../host.git HEAD:refs/heads/topic HEAD:refs/pull/7/head", cwd=d171)
write_text(os.path.join(d171, "bin", "gh"), "#!/bin/sh\n[ ! -e \"$GONE171\" ] || exit 1\necho \"$(git -C \"$HOST171\" rev-parse refs/pull/7/head) $(git -C \"$HOST171\" rev-parse refs/heads/main)$(case \"$*\" in *.head.ref*) echo ' topic' ;; esac)\"\n")
os.chmod(os.path.join(d171, "bin", "gh"), 0o755)
e171 = dict(s31, BT_DIR=os.path.join(d171, "s"), HOST171=os.path.join(d171, "host.git"), GONE171=os.path.join(d171, "gone"), BT_HOST=d171, PATH=os.path.join(d171, "bin") + ":" + os.environ.get("PATH", os.defpath))
PIN171 = shlex.quote(os.path.join(SK, "scripts", "pin.sh"))
sh171 = "sh"
def pinned(args, then="true"):  # the start's output and status, then what the shell of the run says
    out = shell("bash", f"""{sh171} {PIN171} start "$PWD/co" {args} > o 2>&1; echo "start $?"; S=$(sed -n 's/^scratch   //p' o); {then}""", env=e171, cwd=d171)[1]
    return [l for l in out.splitlines() if not l.startswith("hint")]
head171 = shell("sh", "git -C src rev-parse HEAD HEAD~1", cwd=d171)[1].split()
END171 = '''sh "$S/pin.sh" end; echo "end $?"'''
IN171 = '''sh -c '. "$1/layout.sh" && mkclone c && git -C "$S/c" rev-parse HEAD' sh "$S"; '''
got171 = {"here": pinned("", IN171 + END171), "branch": pinned("branch \"$HOST171\" topic", IN171 + END171), "pr": pinned("pr host.git 7", IN171 + END171 + '; touch "$GONE171"; ' + END171 + '; rm "$GONE171"'),
          "fixed": pinned("", 'cd co && echo 3 > a && ' + GC + 'a -m fix && git rev-parse HEAD > "$S/fixes.txt" && ' + END171 + '; echo 4 > a && ' + GC + "a -m mine && " + END171 + "; git reset -q --hard HEAD~2"),
          "none": pinned("branch \"$HOST171\" nothing", 'ls s | wc -l; echo "made $S"')}
moved171 = pinned("branch \"$HOST171\" topic", 'git -C "$HOST171" update-ref refs/heads/topic refs/heads/main; ' + END171)
check("pin.sh: the head that the checkout has, a branch's and a pull request's; a moved head, a fix of the run's own, a source that is gone, a name with a quote and a space", got171["here"] == ["start 0", head171[1], "HEAD UNCHANGED", "end 0"] and got171["branch"] == ["start 0", head171[0], "HEAD UNCHANGED", "end 0"]
      and got171["pr"] == ["start 0", head171[0], "HEAD UNCHANGED", "end 0", "HEAD NOT READ: the result is unverified", "end 3"] and got171["fixed"][:3] == ["start 0", "HEAD UNCHANGED, but for the run's own 1 fix commits", "end 0"]
      and got171["fixed"][-1] == "end 1" and got171["fixed"][-2].startswith("HEAD MOVED to ") and got171["none"][0] == "start 2" and got171["none"][-1] == "made" and moved171[1:] == [f"HEAD MOVED to {head171[1]}: the run is void for it", "end 1"], f"{got171} {moved171}")
write_text(os.path.join(d108, "r172.xml"), """<?xml version="1.0"?><testsuites><testsuite><testcase classname="t.a" name="ok"/><testcase classname="t.a" name="bad&#10;x"><failure>no</failure></testcase>
<testcase classname="t.a" name="off"><skipped/></testcase><testcase classname="" name="t.b"><error>collection failure</error></testcase></testsuite></testsuites>""")
write_text(os.path.join(d108, "r172.json"), json.dumps({"numTotalTests": 3, "numPassedTests": 1, "numFailedTests": 1, "testResults": [{"name": os.path.join(d108, "a.js"), "status": "failed", "assertionResults": [
    {"fullName": "ok", "status": "passed"}, {"fullName": "bad", "status": "failed"}, {"fullName": "off", "status": "pending"}]}]}))
out172 = [run(["python3", "-I", "summarize.py", "r172." + x, "f172", "r172"], cwd=d108) + (read_text(os.path.join(d108, "f172")).splitlines(), read_text(os.path.join(d108, "r172")).splitlines()) for x in ("xml", "json")]
check("summarize.py: JUnit XML gives the same two files as JSON: what failed, and what ran without the skipped", out172 == [(0, "4 1 2", ["::t.b", "t.a::bad\\nx"], ["::t.b", "t.a::bad\\nx", "t.a::ok"]), (0, "3 1 1", ["a.js::bad"], ["a.js::bad", "a.js::ok"])], str(out172))
write_text(os.path.join(d158, "scan.py"), """import sys; sys.path.insert(0, ".")
import _bt_shim, os, signal, subprocess
from unittest import mock
p = subprocess.Popen(["sleep", "30"], start_new_session=True)
for n, kw in (("os.listdir", {"return_value": []}), ("builtins.open", {"new": mock.mock_open(read_data="x")}), ("os.open", {"side_effect": OSError}), ("os.read", {"return_value": b""})):
    with mock.patch(n, **kw): os.killpg(p.pid, signal.SIGTERM)
os.system("kill -9 %d" % p.pid)
""")
end173 = shell("sh", "python3 -B scan.py", env=dict(s31, SIGNAL_LOG=os.path.join(d158, "signals173")), cwd=d158)
rows173 = [json.loads(l) for l in read_text(os.path.join(d158, "signals173")).splitlines() if '"mechanism"' in l] if os.path.exists(os.path.join(d158, "signals173")) else []
check("recorder: a stand-in for the calls that the group scan makes changes neither the record nor the call (BT35-H6)", end173[0] == 0 and [(r["outcome"], r["group_members"] is None or len(r["group_members"])) for r in rows173] in ([("not sent", 1)] * 4, [("not sent", True)] * 4), f"{end173} {rows173}"[-500:])
d176 = os.path.join(d108, "files 176")
os.makedirs(os.path.join(d176, "s"))
C176 = "commit -q -m "
shell("sh", """git init -q -b main src && cd src && echo 1 > a && echo 1 > b && mkdir -p sub && echo 1 > sub/c && mkdir .githooks && printf '#!/bin/sh\\necho ran >> "$MARK"\\n' > .githooks/post-checkout && chmod +x .githooks/post-checkout && git add . && """ + GC + """ -m 1 && git clone -q --bare . ../host.git && git switch -q -c topic && echo 2 > a && """ + GC + """a -m topic &&
git push -q ../host.git HEAD:refs/heads/topic HEAD:refs/pull/7/head && git clone -q -b topic ../host.git ../co && git switch -q main && echo later > later && git add . && """ + GC + """ -m later && git push -q ../host.git main &&
cd .. && git -C co config user.name U && git -C co config user.email u@u && git -C co config commit.gpgsign false""", cwd=d176)
os.makedirs(os.path.join(d176, "nobash"))
for x in ("awk", "cat", "chmod", "cksum", "cp", "cut", "date", "dirname", "find", "gh", "git", "grep", "head", "id", "ls", "mkdir", "mktemp", "mv", "paste", "python3", "readlink", "rm", "rmdir", "sed", "sh", "sort", "tr", "wc", "xargs"):
    if shutil_which(x): os.symlink(shutil_which(x), os.path.join(d176, "nobash", x))
e176 = {k: v for k, v in e171.items() if k not in ("S", "CHECKOUT", "HEAD_SHA", "BASE_SHA", "B", "FROM", "FIX")}  # nothing that an agent's own shell does not have
e176.update(BT_DIR=os.path.join(d176, "s"), HOST171=os.path.join(d176, "host.git"), GONE171=os.path.join(d176, "gone"), BT_HOST=d176, BT_BRANCH="topic")
def files(args, then, **kw):  # pin.sh start by sh, and then what the texts say, in a shell that has read the layout it filled in
    return shell("sh", f"""sh {PIN171} start "$PWD/co" {args} > o 2>&1; echo "start $?"; grep -E '^(NOT TESTED|APART|NO BASE|BEHIND|pin)' o; D=$(sed -n 's/^scratch   //p' o); . "$D/layout.sh"; {then}""", env=dict(e176, **kw), cwd=d176)[1]
fix176 = """mkclone probe/clone && cd "$S/probe/clone" && echo 3 > sub/c && """ + (pin[0].replace("set -- scripts/x.mjs ", "set -- sub/c ") if pin else "false") + """cd "$CHECKOUT/.." && sh "$S/apply_fix.sh" sub/c; echo "no message $?"; echo "fix c" > "$S/msg.txt"; sh "$S/apply_fix.sh"; echo "no file $?"
echo mine > co/b; git -C co add b; sh "$S/apply_fix.sh" sub/c; echo "applied $?"; git -C co log --format=%s -1; git -C co status --short; sh "$S/pin.sh" end; echo "end $?"; git -C co push -q origin topic; sh "$S/pin.sh" end; echo "end $?"; """
hand176 = (hand54[0] if hand54 else "false") + """echo "hand-off $?"; ls "$S/review"; grep -c '^diff' "$S/review.diff"\n"""
out176 = {"base": files("pr host.git 7", hand176 + """echo "from ${FROM#"$S/"}" """), "no host": files("pr host.git 7", hand176, BT_HOST="/nonexistent"), "fixed": files("branch host.git topic", fix176),
          "ahead": files("branch host.git topic", "true") + files("pr host.git 7", "true") if shell("sh", "cd co && git commit -q --no-verify -a -m mine", cwd=d176)[0] == 0 else "", "apart": files("branch host.git topic", "true") + files("pr host.git 7", "true") if shell("sh", "cd co && git commit -q --amend -m other && git reset -q --hard HEAD~1 && git commit -q --amend -m amended", cwd=d176)[0] == 0 else "",
          "level": files("branch host.git topic", "true") if shell("sh", "cd co && git reset -q --hard origin/topic", cwd=d176)[0] == 0 else "",
          "elsewhere": files("pr host.git 7", "git -C co switch -q topic; git -C co reset -q --hard origin/topic") if shell("sh", "cd co && git commit -q --no-verify --allow-empty -m mine && git switch -q -c elsewhere HEAD~3", cwd=d176)[0] == 0 else "",  # known by the name that gh gives
          "no bash": files("", """command -v bash; mkclone c && git -C "$S/c" log -1 --format=%s; sh "$S/pin.sh" end""", PATH=os.path.join(d176, "nobash"))}
check("the scripts as the files they are: a pull request whose base the checkout lacks is handed to the reviewer from the host's clone, and without a host it is said what is missing (BT36-H4)", out176["base"].splitlines() == ["start 0", "hand-off 0", "a", "b", "sub", "1", "from clone"]
      and "NO BASE: " in out176["no host"] and "start 0" in out176["no host"] and "NO HAND-OFF: " in out176["no host"] and "hand-off 1" in out176["no host"], f"{out176['base']!r} {out176['no host']!r}")
said176 = [l for l in out176["fixed"].splitlines() if re.match(r"(no |applied|end|HEAD|fix c$|[MADR ?]{2} )", l)]
check("the scripts as the files they are: a fix goes into the checkout by apply_fix.sh alone, beside what the user has staged, and stays the run's own once it is pushed (BT36-H5, BT36-H7)", said176 == ["no message 2", "no file 2", "applied 0", "fix c", "M  b", "HEAD UNCHANGED", "end 0", "HEAD UNCHANGED, but for the run's own 1 fix commits", "end 0"]
      and "NOT APPLIED: there is no patch in " in out176["fixed"] and "NOT APPLIED: name the files of the patch: " in out176["fixed"], out176["fixed"])  # the host's branch moves with the push alone
check("pin.sh: commits of the checkout's own that the host's head lacks are said, on top of it or apart from it, for a branch and a pull request, and it runs where there is no bash (BT36-H9, BT37-H3)", out176["ahead"].count("start 0") == 2 == out176["ahead"].count("NOT TESTED: the checkout has 1 commits of its own on top of this head, on topic.") and out176["apart"].count("start 0") == 2 and out176["apart"].count("APART: the checkout's branch topic has commits that this head lacks") == 1 == out176["apart"].count("NOT TESTED: the checkout has 1 commits")
      and out176["level"].splitlines() == ["start 0"] and out176["elsewhere"].startswith("start 0\nNOT TESTED: the checkout has 1 commits of its own on top of this head, on topic.") and out176["no bash"].splitlines()[:1] + out176["no bash"].splitlines()[-2:] == ["start 0", "fix c", "HEAD UNCHANGED"], f"{out176['ahead']!r} {out176['apart']!r} {out176['level']!r} {out176['elsewhere']!r} {out176['no bash']!r}")
shell("sh", """git -C co fetch -q && cd src && git switch -q topic && git pull -q ../host.git topic && echo 5 > b && git add . && """ + GC + """ -m T3 && git push -q ../host.git topic
mkdir ../hooks-home && cp "$HOME/.gitconfig" ../hooks-home/ && printf '[core]\n\thooksPath = .githooks\n' >> ../hooks-home/.gitconfig""", cwd=d176)
m176 = os.path.join(d176, "marker")
out179 = files("branch host.git topic", """mkclone probe/clone && cd "$S/probe/clone" && echo 9 > a && """ + (pin[0].replace("set -- scripts/x.mjs ", "set -- a ") if pin else "false") + """echo m > "$S/msg.txt"; git -C "$CHECKOUT" rev-parse topic; sh "$S/apply_fix.sh" a; echo "applied $?"; git -C "$CHECKOUT" rev-parse topic; [ ! -e "$S/clone/.git" ] || echo "the host was cloned" """,
                HOME=os.path.join(d176, "hooks-home"), GIT_CONFIG_GLOBAL=os.path.join(d176, "hooks-home", ".gitconfig"), MARK=m176)
shell("sh", "git clone -q host.git plain", env=dict(e176, GIT_CONFIG_GLOBAL=os.path.join(d176, "hooks-home", ".gitconfig"), MARK=m176 + " of a plain clone"), cwd=d176)  # the control: there it runs
new179 = [files(a, "true", BT_BRANCH=b) for a, b in (("", "break-test/new"), ("branch host.git main", "break-test/new"), ("", "topic"))]  # a branch that is not there yet, and one at the head
said179 = [l for l in out179.splitlines() if re.match(r"applied|[0-9a-f]{40}$", l)]
check("pin.sh: a fix is not put on a branch that lacks the head under test, and the start says so (BT37-H2)", "BEHIND: the checkout's branch topic does not have this head" in out179 and "NOT APPLIED: the checkout's branch topic does not have the head under test" in out179 and len(said179) == 3 and said179[1] == "applied 2" and said179[0] == said179[2] and all("start 0" in x and "BEHIND" not in x for x in new179), f"{out179} {new179}")
check("pin.sh: no hook of the project's runs at the start, where the user's git configuration names a directory of the tree for them (BT37-H1)", "the host was cloned" in out179.splitlines() and not os.path.exists(m176) and os.path.exists(m176 + " of a plain clone"), out179)
CASES180 = """git init -q -b main src && cd src && echo 1 > a && git add a && {GC} -m 1 && git clone -q --bare . ../host.git && git switch -q -c topic && echo 2 > a && {GC}a -m A && git push -q ../host.git topic main:release && cd ..
say() { sh {PIN171} start "$PWD/$2" branch "$PWD/host.git" "${3:-topic}" > o 2>&1; echo "$1 $? $(sed -nE 's/^(NOT TESTED|APART|BEHIND): .*/\\1/p' o | tr '\\n' ' ')"; }
git clone -q --single-branch -b main host.git h1 && git -C h1 fetch -q origin refs/heads/topic:refs/heads/topic
git clone -q -b topic host.git h2; git clone -q -b topic host.git h4 && cd h4 && git switch -q -c work && echo 8 > a && {GC}a -m W && cd ..
(cd src && echo 3 > a && {GC}a -m B && git push -q ../host.git topic && git switch -q main && echo 7 > b && git add b && {GC} -m later && git push -q ../host.git main)
say behind h1; git clone -q host.git k5; say further-on k5 release; say other-branch h4 release; git -C h4 reset -q --hard topic; say pushed h4
(cd src && git switch -q topic && git reset -q --hard HEAD~2 && echo 4 > a && {GC}a -m B2 && git push -q -f ../host.git topic); git -C h2 fetch -q; say replaced h2; git clone -q host.git h3 && cd h3 && git switch -q topic && echo 9 > a && {GC}a -m mine && git switch -q main && cd ..; say not-out h3
c=$(sed -n "s/^NOT TESTED: .*for the checkout's: //p" o); sh -c "$c" | sed -n 's/^head  *\\([0-9a-f]*\\),.*/\\1/p' > p; [ "$(cat p)" = "$(git -C h3 rev-parse topic)" ] && echo "its command tests them"
""".replace("{GC}", GC).replace("{PIN171}", PIN171)
d180 = os.path.join(d108, "cases 180")
os.makedirs(os.path.join(d180, "s"))
out180 = shell("sh", CASES180, env=dict({k: v for k, v in e176.items() if k != "BT_BRANCH"}, BT_DIR=os.path.join(d180, "s")), cwd=d180)[1]
check("pin.sh: a checkout that is only behind, or is on a branch that the host has, is not said to have commits of its own; one that the host has replaced is APART; those on another branch are named, and the command given tests them (BT38-H1 to H4)", [l for l in out180.splitlines() if re.match(r"[a-z-]+ [0-9] |its command", l)] ==
      ["behind 0 ", "further-on 0 ", "other-branch 0 NOT TESTED ", "pushed 0 ", "replaced 0 APART ", "not-out 0 NOT TESTED ", "its command tests them"], out180)
NAME_RO = "pin.sh: a skill whose files are read-only gives a run that can be set up, by an ordinary user too (BT36-H8)"
if not CHOWNS:
    check(NAME_RO, None, NOT_ROOT)
else:
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="r176.") as v176:
        out177 = shell("sh", f"""chmod 755 . && mkdir ro w && cp {shlex.quote(os.path.join(SK, 'scripts'))}/* ro/ && chmod 444 ro/* && git init -q -b main co && cd co && echo 1 > a && git add a && {GC} -m 1 && cd .. && chown -R 47113:47113 co w &&
HOME=$PWD/w BT_DIR=$PWD/w setpriv --reuid 47113 --regid 47113 --clear-groups sh ro/pin.sh start co > o 2>&1; echo "start $?"; find w -name gate.sh -perm -200 | wc -l""", env={k: v for k, v in e176.items() if k != "BT_BRANCH"}, cwd=v176)[1]
        check(NAME_RO, out177.split() == ["start", "0", "1"], out177)
if not ROOT:
    check("namespace run: as the file it is, its arguments are what the interpreter runs (BT36-H6)", None, NOT_ROOT)
else:
    out178 = files("", """export S; sh "$S/ns_run.sh" -c 'import os, sys; print(sys.argv[1:], os.getuid() > 47000)' 'a b' c; echo "ends $?"; unset S; sh "$D/ns_run.sh"; echo "no S $?" """)
    check("namespace run: as the file it is, its arguments are what the interpreter runs (BT36-H6)", None if "rc=126" in out178 else "['a b', 'c'] True\nrc=0\nends 0\nno S 2\n" in out178 + "\n" and "export S first" in out178,
          "that uid cannot reach the interpreter under test: " + out178 if "rc=126" in out178 else out178)
os.makedirs(os.path.join(d176, "r", "a")); os.makedirs(os.path.join(d176, "r", "b"))
for x, n in (("a/TEST-A.xml", "one"), ("b/TEST-B.xml", "two")):
    write_text(os.path.join(d176, "r", x), f'<testsuite><testcase classname="{x[7]}" name="{n}">{"<failure/>" if n == "two" else ""}</testcase></testsuite>')
for x, s in (("nunit.xml", '<test-run><test-case result="Failed"/></test-run>'), ("cut.xml", "<testsuites/>"), ("none.json", json.dumps({"numTotalTests": 0, "numPassedTests": 0, "numFailedTests": 0, "testResults": []})),
             ("[id].json", json.dumps({"numTotalTests": 0, "numPassedTests": 0, "numFailedTests": 0, "testResults": [{"name": os.path.join(d176, "r", "x.js"), "status": "failed", "assertionResults": []}]}))):
    write_text(os.path.join(d176, "r", x), s)
sum176 = {x: run(["python3", "-I", os.path.join(SK, "scripts", "summarize.py"), x, "f", "ran"], cwd=os.path.join(d176, "r")) + tuple(read_text(os.path.join(d176, "r", y)).split() if os.path.exists(os.path.join(d176, "r", y)) else None for y in ("f", "ran"))
          for x in ("nunit.xml", "cut.xml", "none.json", "gone.xml", "**/TEST-*.xml", "[id].json")}
os.makedirs(os.path.join(d176, "r2"))
shutil.copyfile(os.path.join(d176, "r", "a", "TEST-A.xml"), os.path.join(d176, "r2", "TEST-A.xml"))
spread176 = run(["python3", "-I", os.path.join(SK, "scripts", "summarize.py"), "TEST-A.xml", "TEST-B.xml", "TEST-C.xml", "TEST-D.xml"], cwd=os.path.join(d176, "r2"))  # a pattern that the shell has spread
check("summarize.py: a report that names no test, or none at all, is an error and writes nothing; several reports are read as one (BT36-H3)", all(sum176[x][0] == 1 and sum176[x][1].startswith("NO TEST in " + x) and sum176[x][2:] == (None, None) for x in ("nunit.xml", "cut.xml", "none.json", "gone.xml"))
      and spread176[0] == 1 and "in quotes" in spread176[1] and os.listdir(os.path.join(d176, "r2")) == ["TEST-A.xml"] and sum176["**/TEST-*.xml"] == (0, "2 1 1", ["B::two"], ["A::one", "B::two"]) and sum176["[id].json"][:2] == (0, "0 0 0") and sum176["[id].json"][2] == ["x.js", "(the", "file)"], str(sum176))
no36 = " ".join(read_text(os.path.join(SK, "SKILL.md")).split())
check("text: without the box only what is the run's is ended, and the installers are asked first; a start asks once the build is mapped (BT36-H1, BT36-H2)", all(x in no36 for x in ("a new process is the run's where its working directory (`lsof -a -p PID -d cwd`, or `readlink /proc/PID/cwd`) or its command line is under `$S`: end it by its id as soon as you have looked; any other can be the user's own: leave it",
      "an install only after each installer was asked where it writes (`references/rare-cases.md`, *The user's own places for installs and builds*)", "Then ask, in one message, all that *Decisions that are the user's* wants asked before the first run.")), "not in the text")
skill174 = " ".join(open(os.path.join(SK, "SKILL.md"), encoding="utf-8").read().split())
want174 = {x[:40]: x in skill174 for x in ("No size leaves out: the pinned commit, throwaway clones, the box or the user's yes, the control before a failure counts, the comparison by what failed *and* by what ran, the recheck of each fix, the kept script of each counterexample that was reproduced, the final gate in a new clone with an empty home directory, and the look at the user's checkout at the end.",
    "**Without a yes, or with nobody to ask,** run nothing in a clone.", "A finding blocks a merge when it was made to happen, needs no rare setup", "Say how many runs will use it (20 to 30 in a standard run), and, by the names of its variables, what it points at.",
    "**Limits of this run:** `$S/limits.md`", "a fresh reader on the diff since the last run (section 3A)")}
check("text: the sizes, what no size leaves out, where the box cannot be made, when to stop, copied credentials, the limits in the report", all(want174.values()), str([k for k, v in want174.items() if not v]))
want169 = {"H3, BT33-H2": "on the untouched code a test that this fix repaired fails, and would hide what a later fix breaks." in sk165 and "If it ran there and always passed, the fix's failure is new." in sk165 and "If it cannot run there at all" in sk165, "H4": "If it fails in either rerun, compare how often" in sk165 and "section 2's rule for intermittent failures decides first" in sk165, "H6": 'take (os, "waitid") out of REMOVE' in pr165,
           "H7": "a step that runs as one of them (su postgres) fails there for the probe's reason" in pr165, "H8": "for one there, say in the report that a pass can rest on it" in pr165, "BT33-H1": "but a script that gives a server and a token of its own still writes there: ask before it runs" in re.sub(r"\s*\n *# ?", " ", pr165), "BT33-H5": "before anything is installed there," in pr165 and "`./app/...` is listed as well." in pr165}
check("text: the state a new baseline is taken with, an intermittent test that fails again, the waitid entry, a file in /, another account's step, a token in a script (BT32-H3, H4, H6 to H8, BT33-H1, H2, H5)", all(want169.values()), str([k for k, v in want169.items() if not v]))
os.makedirs(os.path.join(d108, "none80"))
write_text(os.path.join(d108, "none80", "unshare"), "#!/bin/sh\necho not permitted >&2\nexit 1\n")
os.chmod(os.path.join(d108, "none80", "unshare"), 0o755)
e80 = dict({k: v for k, v in s31.items() if k != "BT_BOX"}, PATH=os.path.join(d108, "none80") + ":" + os.environ.get("PATH", os.defpath))
out80 = shell("sh", help108 + 'boxed sh -c "echo RAN"; echo "rc $?"; cd "$CO80" && fresh; echo "rc $?"; L="$S/L80" sh "$GATE80"; echo "rc $?"; ls -d "$S/L80" 2> /dev/null; export BT_BOX=agreed; boxed sh -c "echo agreed"; fresh 2> /dev/null; echo "rc $?"',
              env=dict(e80, CO80=RUNCLONE, GATE80=os.path.join(d108, "gate80.sh")), cwd=d108)[1] if write_text(os.path.join(d108, "gate80.sh"), gs[0] if gs else "") else ""
check("the box: where the system gives none, NO BOX and nothing is run; fresh and the gate script stop outside it, and run where the user agreed (FB39-F1 to F4)", out80.count("NO BOX: ") == 1 and "RAN" not in out80 and re.findall("(?m)^(rc [0-9]+|agreed)$", out80) == ["rc 125", "rc 1", "rc 2", "agreed", "rc 0"] and out80.count("NOT IN THE BOX: nothing was run.") == 2, out80[-700:])
shell("sh", "rm -f .git/break-test-ran*", cwd=RUNCLONE)
check("text: all that runs in a clone runs in the box, and without one the user is asked first; what an installer is asked, with the step's own options and for the executables too (FB39-F1 to F3)", "All that runs in a clone, its setup first of all, runs in the box:" in rec99 and "Ask the user before anything runs in a clone, and tell them so. With their yes, or on a disposable machine that holds nothing of theirs, `export BT_BOX=agreed` in each shell" in rec99
      and "with the options that the gate's own step gives it (`--system`), and go on only where all that it names is in this clone, or in the new home:" in rec99 and "`yarn global bin`, `pnpm root -g` and `pnpm bin -g`, `gem env`." in rec99 and "(any setting that is a path)" in rec99
      and "Any run in a clone where the box cannot be made (`NO BOX`), unless the machine is disposable" in flat98 and "runs in the recipe's box (`boxed`), where the user's files and tools cannot be written." in flat98, "not in the text")
write_text(os.path.join(d108, "shim72", "python3"), "#!/bin/sh\necho \"$OWN81\"\n")
out81 = [shell("sh", help108 + "yours; echo \"rc $?\"", env=dict(e72, S=os.path.join(d108, "s76"), OWN81=os.path.join(d108, x)), cwd=d108)[1].strip().splitlines()[-1] for x in ("lnk77/c/.venv", "s76/c/.venv")]
check("session layout: a clone's own environment is known by its real path where the clone is named through a link (FB39's follow-up 1)", out81 == ["rc 0", "rc 0"], str(out81))
rec23 = re.findall(r"(?ms)^```bash\n(RUN=baseline.*?)^```", text["recipes"])
os.makedirs(os.path.join(d108, "s25", "venv-recorder", "bin"))
write_text(os.path.join(d108, "s25", "startup_check.py"), "")
got25 = []
for body in ("exec sleep 30", "exit 1"):
    write_text(os.path.join(d108, "s25", "venv-recorder", "bin", "python"), "#!/bin/sh\n" + body + "\n")
    os.chmod(os.path.join(d108, "s25", "venv-recorder", "bin", "python"), 0o755)
    got25.append(shell("bash", FRESH + "shim_venv() { echo rec; }\nmkdir -p \"$S/tmp\"\n" + (rec23[0].replace("timeout -k 10 600", "timeout -k 1 1") if rec23 else ""), env=dict(os.environ, S=os.path.join(d108, "s25")), cwd=RUNCLONE)[1])
check("recorder: a run that the time limit cut short says so, and one that failed does not (BT12-H2)", len(rec23) == 1 and "tests exit 124" in got25[0] and "CUT SHORT by the time limit" in got25[0] and got25[1].endswith("tests exit 1") and "CUT SHORT" not in got25[1], str(got25))
kit = re.findall(r"(?ms)^```sh\n(.*?)^```", text["references/fetchproof.md"])  # without pandoc too
write_text(os.path.join(d108, "npxbin", "node"), """#!/bin/sh
case $1 in */new-project.mjs) mkdir -p "$2/research/raw" ;; */decompose.mjs) echo m > research/MAP.md; echo l > research/raw/.fetches.jsonl ;; esac
""")
for c in ("npx", "node"):
    os.chmod(os.path.join(d108, "npxbin", c), 0o755)
shell("sh", "git init -q co4 && cd co4 && git config user.name U && git config user.email u@u && git commit -q --allow-empty -m 1 && mkdir ../s4 && git clone -q . ../s4/fix/clone && cd ../s4/fix/clone && "
            "git config user.name U && git config user.email u@u; cd ../../../co4; echo half > wip; git add wip", env=dict(os.environ, **OWNGIT), cwd=d108)
write_text(os.path.join(d108, "s4", "layout.sh"), help108)
head4 = shell("sh", "git rev-parse HEAD", cwd=os.path.join(d108, "co4"))[1].strip()
for b in (b for b in kit if "FETCHPROOF_HOME" in b or "git add -f" in b):  # a shell each, all started in the checkout, with layout.sh read
    shell("sh", help108 + "export FETCHPROOF_HOME=/k; " + b.replace("/path/to/Fetchproof/fetchproof", "/k").replace("docs/research/<project>", "docs/research/$(date +%F)-break-test-external-facts"),
          env=dict(env23, S=os.path.join(d108, "s4"), CHECKOUT=os.path.join(d108, "co4"), HEAD_SHA=head4, B="b", BT_BOX="agreed"), cwd=os.path.join(d108, "co4"))
out = shell("sh", "git status --porcelain; git log --format=%s; cd ../s4/fix/clone; git log --format=%s --name-only", env=dict(os.environ, **OWNGIT), cwd=os.path.join(d108, "co4"))[1].splitlines()
check("fetchproof.md: from the user's checkout, the kit's project and its commit go to the clone, and their staged file stays theirs (BT12-H12)", out[:4] == ["A  wip", "1", "research: <topic>", ""]
      and [l.rsplit("/", 1)[-1] for l in out[4:]] == ["MAP.md", ".fetches.jsonl", "1"], str(out))
os.makedirs(os.path.join(d108, "bare"))
loose = [b for _, b in blocks if re.match(r'cd "\$(S|\{S:\?\})" && ', b)]
out = [shell("sh", b, env={k: v for k, v in os.environ.items() if k != "S"}, cwd=os.path.join(d108, "bare"))[1] for b in loose]
check("prctl shim and errno0: with S unset nothing is written where the shell is (BT12-H13)", len(loose) == 2 and os.listdir(os.path.join(d108, "bare")) == [] and all("Traceback" not in o for o in out), f"{len(loose)} {os.listdir(os.path.join(d108, 'bare'))} {out}")
check("text: ENOTDIR of the bare HOME, the run's own fixes at the end check, retries off for the order runs (BT12-H6, BT12-H10, BT12-H11)", "with the project's retries switched off, as in probe 7" in flat98 and all(x in rec99 for x in (
    "A read there answers ENOTDIR, where a missing home answers ENOENT", "In the pinned-branch setup the run's own fix commits are no move")), "not in the text")
head110 = shell("sh", "(" + gate109.replace("step two true", "sleep 0.2; step two true; step three false") + ") | head -1", env=dict(os.environ, L=os.path.join(d108, "L4"), BAD=""), cwd=IN)
got += [read_text(os.path.join(d108, "L4", "gate.log")).splitlines()[-3:] if os.path.isfile(os.path.join(d108, "L4", "gate.log")) else head110]
check("the gate script: a run whose log cannot be written, or that has another run's, is not green; a reader that stops does not stop it (R108-P3-F1, FB10-F2)", got == [0, 2, 1, 2, ["### three: false", "### three rc=1", "### gate rc=1"]], str(got))
out9 = [shell("sh", "touch() { :; }; " + gate109.replace("step one true", "step one sh -c 'echo x > ran'"), env=dict(os.environ, L=os.path.join(d108, "L9"), BAD=""), cwd=c)
        for c in (os.path.join(d108, "clone"), d108)] if "NOT IN A CLONE" in gate109 else [(0, "no such stop")] * 2
check("the gate script: outside a clone of the run nothing is run, and nothing written (BT11-H9)", all(rc == 2 and "NOT IN A CLONE" in o for rc, o in out9) and not any(os.path.exists(os.path.join(d108, p)) for p in ("L9", "ran", "clone/ran")), str(out9))
unset = shell("sh", gs[0].split("step install")[0], env={k: v for k, v in os.environ.items() if k != "L"}, cwd=IN) if gs and "${L:?" in gs[0] else (0, "not run")
check("text: the host read at both ends, no report commit on the pinned branch, a toolchain's link, the gate script's log directory "
      "(BT9-H6, BT9-H8, BT9-H12, BT9-H13)", unset[0] != 0 and "L: set it to" in unset[1] and all(x in flat98 for x in (
          "for a branch without one, `git ls-remote` of the host", "in the pinned-branch setup, hand them over as files instead",
          "(in the pinned-branch setup neither is made: section 5, step 3)")) and all(x in rec99 for x in (
          "A link to a toolchain is no reason to stop")), str(unset))


def unescaped(field):  # R97-F2: a decoder of its own, one character at a time, to hold the recipe's to
    out, i = "", 0
    while i < len(field):
        if field[i] == "\\":
            out, i = out + {"\\": "\\", "t": "\t", "n": "\n", "r": "\r"}[field[i + 1]], i + 2
        else:
            out, i = out + field[i], i + 1
    return out


reasons = {"\\\\\\t": 0, "\\\\t": 0, "\\t\\\\": 0, "\\t \\n\\r": 2}  # a backslash beside a blank escape; blanks alone
for i, body in enumerate(reasons):
    write_text(os.path.join(WORK, f"r97-{i}.tsv"), f"x\tskipped\t{body}\tnone\n")
got = [run(["python3", "-I", "compare_runs.py", f"r97-{i}.tsv", f"r97-{i}.tsv"])[0] for i in range(len(reasons))]
dec = [n for n in ast.parse(found["compare_runs.py"]).body if isinstance(n, ast.FunctionDef) and n.name == "decoded"]
env97, fields97 = {"re": re}, ["".join(c) for k in range(7) for c in itertools.product("\\tnr a", repeat=k)]
fields97 = [f for f in fields97 if re.fullmatch(r"(?:[^\\]|\\[\\tnr])*", f)]
exec(compile(ast.Module(body=dec, type_ignores=[]), "compare_runs.py", "exec"), env97)
wrong = [f for f in fields97 if env97["decoded"](f) != unescaped(f)] if dec else ["no decoded()"]
check("compare_runs: a skip's reason is decoded, each escape once, before it is called blank (R97-F2)",
      got == list(reasons.values()) and wrong == [], f"{got}; {len(fields97)} fields, {len(wrong)} decoded wrong: {wrong[:3]}")
got = [run(["python3", "-I", "compare_runs.py", *ab]) for ab in (("no-such.tsv", "ok.tsv"), ("ok.tsv", "no-such.tsv"),
                                                                  ("unzipped", "ok.tsv"))]  # R22-F2: unreadable input
check("compare_runs: a file that cannot be read is exit 2, with its path", [rc for rc, _ in got] == [2, 2, 2]
      and all("cannot be read" in out and "Traceback" not in out for _, out in got), str(got))
seq, seqdirs = [], []
for c in ("touch stale && false && test ! -e stale", "test ! -e stale", "touch stale && true && test ! -e stale",
          "touch stale; false; test ! -e stale"):  # R22-F1, GPT's sequence; R89-F4: each in a directory of its own, removed
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        seq.append(shell("sh", c, cwd=d)[0])
        seqdirs.append(d)
seq = seq if not any(os.path.exists(d) for d in seqdirs) else seq + ["a directory left"]
flat = " ".join(text["SKILL.md"].split())
check("SKILL.md: a newly exposed check rerun after what preceded it, else unresolved", seq == [1, 0, 1, 1]
      and "carried on past the earlier failure" in flat and "the cause is unresolved" in flat
      and "run that check alone" not in flat, f"{seq}")
write_text(os.path.join(WORK, "empty.tsv"), "")
write_text(os.path.join(WORK, "blanks.tsv"), "\n\n")
open(os.path.join(WORK, "bom.tsv"), "w", encoding="utf-8").write("\ufeff" + rec["a"])
got = [shell("sh", c)[0] for c in ("python3 -I compare_runs.py a.tsv", "python3 -I compare_runs.py a.tsv a.tsv >&-",
                                   "python3 -I compare_runs.py a.tsv a.tsv > /dev/full", "python3 -I compare_runs.py empty.tsv a.tsv",
                                   "python3 -I compare_runs.py a.tsv blanks.tsv", "python3 -I compare_runs.py a.tsv bom.tsv")]
check("compare_runs: usage, no stdout, a full disk, no record, a BOM: exit 2 (H6, H7)", got == [2] * 6, str(got))
got = [shell("sh", c)[0] for c in ("python3 -I compare_runs.py a.tsv changed.tsv > /dev/full 2>&1",
                                   "python3 -I compare_runs.py empty.tsv a.tsv 2> /dev/full", "python3 -I compare_runs.py a.tsv 2>&-",
                                   "python3 -I compare_runs.py a.tsv same.tsv 2> /dev/full")]
check("compare_runs: both streams full, stderr full or closed: 2, 2, 2, and 0 (R24-F4)", got == [2, 2, 2, 0], str(got))
rc, out = run(["python3", "-Wd", "-I", "compare_runs.py", "a.tsv", "same.tsv"])  # R23-F1: every file closed
check("compare_runs: no ResourceWarning under -Wd", rc == 0 and "ResourceWarning" not in out, repr(out))
NB = ("import fcntl, os, subprocess, sys\nr, w = os.pipe2(os.O_NONBLOCK)\nsize = fcntl.fcntl(w, fcntl.F_GETPIPE_SZ)\n"
      "os.write(w, b'x' * size)\nout = []\nfor flag in (['-u'], []):\n    for new in ('same.tsv', 'changed.tsv'):\n"
      "        out.append(subprocess.run(['python3', '-I'] + flag + ['compare_runs.py', 'a.tsv', new], stdout=w,\n"
      "                                  stderr=subprocess.DEVNULL).returncode)\nos.close(w)\n"
      "print(out, os.read(r, size) == b'x' * size, os.read(r, 100))")
rc, out = run(["python3", "-I", "-c", NB])  # R27-F1: a full nonblocking pipe, unbuffered and buffered
check("compare_runs: a full nonblocking pipe, -u and buffered, same and changed: exit 2 (R27-F1)",
      rc == 0 and out == "[2, 2, 2, 2] True b''", repr(out))
AUDIT = ("import sys, runpy\ndef audit(event, args):\n    if event == 'open' and args[0] == '/dev/null':\n"
         "        raise PermissionError(13, 'Permission denied')\nsys.addaudithook(audit)\n"
         "sys.argv = ['compare_runs.py'] + sys.argv[1:]\nrunpy.run_path(sys.argv[0], run_name='__main__')")
write_text(os.path.join(WORK, "audit_devnull.py"), AUDIT)
got = [shell("sh", f"python3 -I audit_devnull.py a.tsv {n} > /dev/full")[0] for n in ("same.tsv", "changed.tsv")]
got += [shell("sh", "python3 -I audit_devnull.py empty.tsv a.tsv 2> /dev/full")[0]]  # stderr full, /dev/null refused
check("compare_runs: a full disk with /dev/null refused: exit 2 (R28-F1)", got == [2, 2, 2], str(got))
got = [run(["python3", "compare_runs.py", *ab], env=dict(os.environ, PYTHONIOENCODING=enc))
       for enc in ("idna",) for ab in (("a.tsv", "same.tsv"), ("a.tsv", "changed.tsv"), ("a.tsv", "empty.tsv"))]
check("compare_runs: a stream codec that refuses backslashreplace (idna): 0, 1, 2 with reports (R29-F1)",
      [rc for rc, _ in got] == [0, 1, 2] and all("Traceback" not in o for _, o in got) and "1 changed" in got[1][1]
      and "no record" in got[2][1], str(got))
for n, body in (("h4b.tsv", "\n\ufeffx\tpassed\t\t\n"), ("h4ac.tsv", "x\tpassed\t\t\n\ufeffy\tpassed\t\t\n"),
                ("h6n.tsv", "case\tpassed\tOK\tnon")):
    open(os.path.join(WORK, n), "w", encoding="utf-8").write(body)
got = [run(["python3", "-I", "compare_runs.py", "a.tsv", n])[0] for n in ("h4b.tsv", "h4ac.tsv", "h6n.tsv")]
check("compare_runs: a BOM on a later line, and a last line cut short: exit 2 (BT2-H4, BT2-H6)", got == [2, 2, 2], str(got))
with open(os.path.join(WORK, "big_old.tsv"), "w") as o, open(os.path.join(WORK, "big_new.tsv"), "w") as n:
    for i in range(3000):
        o.write(f"run{i}\tpassed\t\t\n"); n.write(f"run{i}\tfailed\tsome reason text here\t\n")
write_text(os.path.join(WORK, "drain_wrap.py"), 
    "import os, runpy, sys\nr = int(sys.argv[1]); real = os.write\ndef write(fd, data):\n    n = real(fd, data)\n"
    "    if fd == 1:\n        os.read(r, n)\n    return n\nos.write = write\nsys.argv = sys.argv[2:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n")
NB2 = ("import os, subprocess, sys\nout = []\nfor wrap in (True, False):\n    r, w = os.pipe(); os.set_blocking(w, False)\n"
       "    pre = ['drain_wrap.py', str(r)] if wrap else []\n"
       "    out.append(subprocess.run(['python3', '-I'] + pre + ['compare_runs.py', 'big_old.tsv', 'big_new.tsv'], stdout=w,\n"
       "                              stderr=subprocess.DEVNULL, pass_fds=(r,)).returncode)\nprint(out)")
rc, out = run(["python3", "-I", "-c", NB2])  # R31-F1: a reader that keeps up lets a big report through; one that does not: 2
check("compare_runs: a big report on a nonblocking pipe: 1 with a reader that keeps up, 2 without; the text says so (R31-F1)",
      out == "[1, 2]" and "a write that would block is exit 2" in " ".join(text["recipes"].split()), repr(out))
flatr0 = " ".join(text["recipes"].split())
check("text: the stated limits (BT2-H1, H3, H5, H10)", all(s in flatr0 for s in (
    "A child started without `BT_PRCTL_LOG`", "says so only on its own standard error",
    "a write that would block is exit 2", "a relative entry (`bin`, `.`, an empty one) is overlaid")))
rc, out = run(["python3", "-X", "warn_default_encoding", "-Werror", "-I", "compare_runs.py", "a.tsv", "changed.tsv"])
check("compare_runs under -X warn_default_encoding -Werror", rc == 1 and "1 changed" in out, repr(out))
open(os.path.join(WORK, "e1.tsv"), "w", encoding="utf-8").write("x\tpassed\t\t\u00e9\n")  # R13-F2
open(os.path.join(WORK, "e2.tsv"), "w", encoding="utf-8").write("x\tpassed\t\t\u00e0\n")
rc, out = run(["python3", "compare_runs.py", "e1.tsv", "e2.tsv"], env=dict(C, PYTHONCOERCECLOCALE="0"))
check("compare_runs: a UTF-8 difference printed under an ASCII locale", rc == 1 and "1 changed" in out
      and "\\xe9" in out and "Error" not in out, f"rc {rc}: {out!r}")
flatr = " ".join(text["recipes"].split())
check("text: running hide.sh from bash is not offered as a way to keep exported functions (R24-F1)",
      "Run hide.sh from bash" not in flatr and "so running hide.sh from bash does not keep them" in flatr)
rc, out = shell("bash", 'f(){ echo yes; }; export -f f; bash hide.sh -n unshare bash -c f', env=envw())
check("hide.sh from bash: an exported function is dropped, as the text now says (R24-F1)",
      (rc == 127 and "f: command not found" in out) or (not ROOT and rc == 4), f"rc {rc}: {out!r}")
check("text: the limits stated (H1, H2, H4, H5, H9)", all(s in flatr for s in (
    "`PWD` set to the working directory when it was unset or named another", "entries whose names are not shell names dropped",
    "a lookup by name through another PATH", "`ctypes.PyDLL`", "`isinstance(lib, ctypes.CDLL)` is false"))
      and "the earlier check fails there and passes with the fix" in " ".join(text["SKILL.md"].split()))
check("text: the environment as a shell sets it (IFS, SHLVL, _)",  # R12-F3
      "`IFS` reset to its default" in " ".join(text["recipes"].split()))

# hide.sh
venv = os.path.join(WORK, "venv")
run(["python3", "-m", "venv", "--without-pip", venv])
for d in ("tooldir", "rel/bin", "fakebin", "home/hbin", "h7", "My Tools", "nl", "nl\n", "real/sub", "cdrel/bin",
          "cdp/bin", "wd", "wd\n", "-", "other", "empty", "la", "lb", "dc/unshare", "da", "loopdir", "dangdir"):
    os.makedirs(os.path.join(WORK, d), exist_ok=True)
files = {"tooldir/unshare": "#!/bin/sh\necho tooldir unshare ran\n", "tooldir/config.txt": "config read\n",
         "tooldir/cfgtool": '#!/bin/sh\ncat "$(dirname "$0")/config.txt"\n', "rel/bin/relcmd": "#!/bin/sh\necho relcmd ran\n",
         "fakebin/grep": "#!/bin/sh\nexit 1\n", "fakebin/mktemp": "#!/bin/sh\nexit 1\n",
         "home/hbin/unshare": "#!/bin/sh\necho home unshare ran\n", "h7/factor": "#!/bin/sh\necho bound factor\n",
         "My Tools/unshare": "#!/bin/sh\necho spaced unshare ran\n", "My Tools/factor": "#!/bin/sh\necho under factor\n",
         "nl\n/unshare": "#!/bin/sh\necho nl unshare ran\n", "real/unshare": "#!/bin/sh\necho real unshare ran\n",
         "cdrel/bin/unshare": "#!/bin/sh\necho cdrel unshare ran\n", "wd\n/marker.txt": "in wd-newline\n",
         "-/unshare": "#!/bin/sh\necho dash-dir unshare ran\n", "la/unshare": "#!/bin/sh\necho la unshare ran\n",
         "dc/unshare/config": "dc config\n", "da/unshare": "#!/bin/sh\necho da unshare ran\n"}
for n, target in (("loopdir", "unshare"), ("dangdir", "nowhere")):
    if not os.path.lexists(os.path.join(WORK, n, "unshare")):
        os.symlink(target, os.path.join(WORK, n, "unshare"))
if not os.path.lexists(os.path.join(WORK, "lb", "unshare")):
    os.symlink("../la/unshare", os.path.join(WORK, "lb", "unshare"))
if not os.path.lexists(os.path.join(WORK, "link")):
    os.symlink("real/sub", os.path.join(WORK, "link"))
for n, t in files.items():
    p = os.path.join(WORK, n)
    write_text(p, t)
    os.chmod(p, 0o755 if not n.endswith(".txt") else 0o644)
overlays_before = open("/proc/self/mountinfo").read().count(" overlay ")
P0, TD, HOST_DEV = os.environ["PATH"], os.path.join(WORK, "tooldir"), os.stat("/usr/bin").st_dev
SP = os.path.join(WORK, "My Tools")
RUNNING = re.compile(r"hide: \d+ directories overlaid( \(the neutral control\))?; running CMD")


def hide(sh, args, cmd, **kw):  # (rc, CMD's lines, hide.sh's own lines)
    rc, out = shell(sh, f"{sh} {args} {sh} -c '{cmd}'", **kw)
    lines = out.splitlines()
    return rc, [l for l in lines if not l.startswith("hide: ")], [l for l in lines if l.startswith("hide: ")]


PROBE = ('command -v unshare || echo none; python3 -c "import shutil, sys; print(shutil.which(\\"unshare\\"), '
         'sys.prefix == sys.argv[1])" "$V"; cfgtool; /usr/bin/unshare -V > /dev/null 2>&1; echo "abs $?"')
VENV = dict(env=envw(PATH=f"{venv}/bin:{TD}:{P0}", V=venv))
NAME_PRIV = "hide.sh: where unshare leaves the mounts shared, its overlays stay in its own namespace (FB-F2)"
if not ROOT:
    check(NAME_PRIV, None, NOT_ROOT)
else:  # unshare told to leave propagation as it is, in a namespace whose mounts are shared, as an old one on such a host
    os.makedirs(os.path.join(WORK, "privbin"), exist_ok=True)
    write_text(os.path.join(WORK, "privbin", "zz"), "#!/bin/sh\necho here\n")
    os.chmod(os.path.join(WORK, "privbin", "zz"), 0o755)
    old100 = found["hide.sh"].replace('exec "$_hide_u" -m /bin/sh', 'exec "$_hide_u" -m --propagation unchanged /bin/sh')
    write_text(os.path.join(WORK, "hide_shared.sh"), old100)
    got = [run(["unshare", "-m", "sh", "-c", 'mount --make-rshared / && sh "$S/hide_shared.sh" "$@" zz sh -c "command -v zz || echo gone"; '
                'echo "rc $?"; "$S/privbin/zz"; grep -c " $S/privbin .* - overlay " /proc/self/mountinfo', "sh", *a],
               env=envw(PATH=f"{WORK}/privbin:{os.environ.get('PATH') or '/usr/bin:/bin'}"))[1].splitlines() for a in ([], ["-n"])]
    got = [[l for l in g if not l.startswith("hide: ")] for g in got]
    check(NAME_PRIV, old100 != found["hide.sh"] and got == [["gone", "rc 0", "here", "0"], [f"{WORK}/privbin/zz", "rc 0", "here", "0"]], str(got))
write_text(os.path.join(WORK, "hide_nopath.sh"), "unset PATH\n" + found["hide.sh"])  # a shell with no default for PATH
rc, out = run([shutil_which("sh"), f"{WORK}/hide_nopath.sh", "unshare", "/bin/echo", "ran"], env=envw())
check("hide.sh: PATH unset with no default from the shell is NOT PROBED, not taken for the working directory (R101-F2)",
      (rc, out) == (4, "hide: NOT PROBED: PATH is unset, and this shell has no default for it"), f"rc {rc}: {out!r}")
NAME_NOPATH = "hide.sh: PATH unset stays unset for CMD, hidden and in the control, under dash and bash (R97-F4)"
if not ROOT:
    check(NAME_NOPATH, None, NOT_ROOT)
else:
    got, bare = [], {k: v for k, v in envw().items() if k != "PATH"}
    os.makedirs(os.path.join(WORK, "shbash"), exist_ok=True)
    if not os.path.lexists(os.path.join(WORK, "shbash", "sh")):
        os.symlink(shutil_which("bash"), os.path.join(WORK, "shbash", "sh"))
    write_text(os.path.join(WORK, "hide_bash.sh"), found["hide.sh"].replace("-m /bin/sh -c", f"-m {WORK}/shbash/sh -c"))
    for sh97, script in ((shutil_which("dash") or "/bin/sh", "hide.sh"), (f"{WORK}/shbash/sh", "hide.sh"), (f"{WORK}/shbash/sh", "hide_bash.sh")):
        for a in ([], ["-n"]):
            rc, out = run([sh97, f"{WORK}/{script}", *a, "unshare", "/usr/bin/python3", "-I", "-c",
                           "import os, shutil; print(os.environ.get('PATH'), shutil.which('unshare') is None)"], env=bare)
            got.append((rc, [l for l in out.splitlines() if not l.startswith("hide: ")]))
    check(NAME_NOPATH, got == [(0, ["None True"]), (0, ["None False"])] * 3, str(got))
for sh in ("bash", "sh"):
    rc, out, said = hide(sh, "hide.sh unshare", PROBE, **VENV)
    if not ROOT and rc == 4 and any("NOT PROBED" in l for l in said):
        check(f"hide.sh [{sh}]", None, NOT_ROOT + ": " + said[-1])
        skip(f"hide.sh [{sh}]: ", NOT_ROOT + " (the hide.sh runs under " + sh + ")")  # BT8-H5
        continue
    check(f"hide.sh [{sh}]: absent, its neighbour and the venv as before", rc == 0 and out == [
        "none", "None True", "config read", "abs 127"] and len(said) == 1 and RUNNING.fullmatch(said[0]) is not None,
        " / ".join(said + out))
    rc, out, said = hide(sh, "hide.sh -n unshare", PROBE, **VENV)
    check(f"hide.sh [{sh}]: neutral control -n", rc == 0 and out == [
        f"{TD}/unshare", f"{TD}/unshare True", "config read", "abs 0"] and len(said) == 1
        and "(the neutral control)" in said[0], " / ".join(said + out))
    seen = [hide(sh, f"hide.sh {a} unshare", 'stat -c %d /usr/bin; for d in /usr/bin "$T"; do '
                 'grep -c " $d .* - overlay " /proc/self/mountinfo; done', env=envw(T=TD, PATH=f"{TD}:{P0}"))[1] for a in ("", "-n")]
    check(f"hide.sh [{sh}]: the control has the same overlays",  # each overlay has a device number of its own
          all(len(v) == 3 and v[0] != str(HOST_DEV) and v[1:] == ["1", "1"] for v in seen),
          f"device, overlays on /usr/bin and the tool's directory: hidden {seen[0]}, control {seen[1]}, here {HOST_DEV}")
    rc, out, said = hide(sh, "../hide.sh unshare", 'command -v unshare || echo none; ./unshare > /dev/null 2>&1; '
                         'echo "dot $?"; cat config.txt', env=envw(PATH=f".::{TD}:{P0}"), cwd=TD)
    check(f"hide.sh [{sh}]: from an overlaid working directory", rc == 0 and out == ["none", "dot 127", "config read"],
          " / ".join(out))
    rc, out, said = hide(sh, "../hide.sh unshare", "relcmd", env=envw(PATH=f":bin:{P0}"), cwd=os.path.join(WORK, "rel"))
    check(f"hide.sh [{sh}]: relative and empty entries", rc == 0 and out == ["relcmd ran"], " / ".join(out))
    rc, out, said = hide(sh, "hide.sh unshare", 'command -v unshare || echo none; echo "${PATH%%:*}"',
                         env=envw(PATH=f"{WORK}/fakebin:{P0}"))
    check(f"hide.sh [{sh}]: failing grep and mktemp on PATH", rc == 0 and out == ["none", f"{WORK}/fakebin"], " / ".join(out))
    rc, out, said = hide(sh, "hide.sh unshare", 'command -v unshare || echo none; unshare > /dev/null 2>&1; echo "run $?"',
                         env=envw(PATH=f"~/hbin:{P0}", HOME=os.path.join(WORK, "home")))
    check(f"hide.sh [{sh}]: a ~ entry in PATH, as bash reads it", rc == 0 and out == ["none", "run 127"], " / ".join(out))
    rc, out, said = hide(sh, "hide.sh unshare", "exit 7", env=envw())
    check(f"hide.sh [{sh}]: CMD's status passes through", rc == 7 and len(said) == 1 and RUNNING.fullmatch(said[0]) is not None,
          f"rc {rc}")
    rc, out, said = hide(sh, "hide.sh unshare", "exit 4", env=envw())
    check(f"hide.sh [{sh}]: CMD's own 4, told from NOT PROBED by the verdict", rc == 4 and len(said) == 1
          and RUNNING.fullmatch(said[0]) is not None, " / ".join(said))
    got = [shell(sh, f"{sh} hide.sh {a}", env=envw()) for a in ("unshare", "-n unshare", "")]  # H3: no command
    check(f"hide.sh [{sh}]: no command, or nothing, is NOT PROBED", [rc for rc, _ in got] == [4, 4, 4]
          and all("hide: NOT PROBED: usage" in o for _, o in got), str(got))
    runs = [hide(sh, f"hide.sh {a} kill", '[ -e /usr/bin/kill ] && echo there || echo gone', env=envw()) for a in ("", "-n")]
    check(f"hide.sh [{sh}]: a builtin's file hidden (H10)", runs[0][:2] == (0, ["gone"]) and runs[1][:2] == (0, ["there"]),
          f"{runs}")
    rc, out = shell(sh, f"""unshare -m sh -c 'mkdir -p "$0/ne" && mount -t tmpfs -o noexec none "$0/ne" &&
printf "#!/bin/sh\\necho ran\\n" > "$0/ne/other" && cp "$0/ne/other" "$0/ne/unshare" && chmod +x "$0/ne/"* &&
for a in "" -n; do PATH="$0/ne:$PATH" {sh} "$0/hide.sh" $a unshare sh -c "other 2>/dev/null; echo \\$?"; done &&
mount -o remount,ro "$0/ne" && PATH="$0/ne:$PATH" {sh} "$0/hide.sh" unshare sh -c "( : > \\"\\$0\\" ) 2>/dev/null; echo \\$?" "$0/ne/w"' "{WORK}" 2>/dev/null""",
                    env=envw())  # BT2-H7: the lower mount's noexec and ro kept by the overlay, in both runs
    check(f"hide.sh [{sh}]: a noexec or read-only PATH directory stays so (BT2-H7)", out.splitlines() == ["126", "126", "2"],
          f"rc {rc}: {out!r}")
    rootfile = next((n for n in sorted(os.listdir("/")) if os.path.isfile(os.path.join("/", n))
                     and not os.path.islink(os.path.join("/", n))), None)  # R35-F1: / on PATH, a file there hidden
    if rootfile:
        rc, out = shell(sh, f"PATH=/:$PATH {sh} hide.sh {rootfile} true", env=envw())
        check(f"hide.sh [{sh}]: / as a PATH directory is NOT PROBED (R35-F1)", rc == 4
              and "hide: NOT PROBED: the PATH entry / is /, which this script will not overlay" in out, f"rc {rc}: {out!r}")
    else:
        check(f"hide.sh [{sh}]: / as a PATH directory is NOT PROBED (R35-F1)", None, "no plain file in /")
    bashsh = found["hide.sh"].replace('exec "$_hide_u" -m /bin/sh -c', 'exec "$_hide_u" -m /bin/bash -c')
    write_text(os.path.join(WORK, "hide-bashsh.sh"), bashsh)  # R36-F1: a system whose /bin/sh is bash
    for script in ("hide.sh", "hide-bashsh.sh"):
        rc1, out1 = shell(sh, f'unshare -m sh -c \'mount --bind "$1/h7/factor" /usr/bin/factor && PATH=//usr/bin /bin/sh '
                          f'"$1/{script}" unshare /usr/bin/factor 6\' sh "{WORK}"', env=envw())
        rc2, out2 = (shell(sh, f"PATH=//:$PATH {sh} {script} {rootfile} true", env=envw()) if rootfile else (4, "/"))
        inner = "/bin/bash" if "bash" in script else f"/bin/sh as written, here {os.path.realpath('/bin/sh')}"  # R82-F4
        check(f"hide.sh [{sh}]: //usr/bin and //, the inner shell {'/bin/bash' if 'bash' in script else '/bin/sh as written'} (R36-F1)",
              None if not rootfile else bashsh != found["hide.sh"] and rc1 == 4 and "a mount at /usr/bin/factor, inside /usr/bin" in out1
              and rc2 == 4 and "is /, which this script will not overlay" in out2,
              "no plain file in /" if not rootfile else f"inner shell {inner}: {rc1}: {out1!r}; {rc2}: {out2!r}")
    rc, out = shell(sh, f"{sh} hide.sh mount true", env=envw())
    check(f"hide.sh [{sh}]: refuses to hide mount", rc == 4 and "hide: NOT PROBED" in out, f"rc {rc}")
    rc, out = shell(sh, f"unset S; {sh} {WORK}/hide.sh unshare true", env=envw())
    check(f"hide.sh [{sh}]: S not exported is NOT PROBED", rc == 4 and "S is not set" in out, f"rc {rc}: {out}")
    rc, out = shell(sh, f'unshare -m sh -c \'mount --bind "$1/h7/factor" /usr/bin/factor && {sh} "$1/hide.sh" unshare '
                    f'factor 6\' sh "{WORK}"', env=envw())
    check(f"hide.sh [{sh}]: a mount inside an overlaid directory is NOT PROBED",
          rc == 4 and "a mount at /usr/bin/factor" in out, f"rc {rc}: {out}")
    rc, out, said = hide(sh, "hide.sh unshare", "echo ran", env=envw(PATH=f"{SP}:{P0}"))  # R7-F1
    check(f"hide.sh [{sh}]: a PATH directory with a space, holding the tool, is NOT PROBED",
          rc == 4 and out == [] and said == [f"hide: NOT PROBED: the directory {SP} has a space, tab, newline, "
                                             "backslash, comma, colon or double quote in its name"], f"rc {rc}: {' / '.join(said + out)}")
    rc, out = shell(sh, f'unshare -m sh -c \'mount --bind "$1/h7/factor" "$1/My Tools/factor" && PATH="$1/My Tools:$PATH" '
                    f'{sh} "$1/hide.sh" unshare "$1/My Tools/factor"\' sh "{WORK}"', env=envw())  # R7-F1, as GPT wrote it
    check(f"hide.sh [{sh}]: a file bound inside such a directory is not uncovered", rc == 4 and "under factor" not in out
          and "NOT PROBED" in out, f"rc {rc}: {out}")
    rc, out, said = hide(sh, "hide.sh unshare", "echo ran", env=envw(PATH=f"{WORK}/nl\n:{P0}"))  # R8-F1
    check(f"hide.sh [{sh}]: a PATH directory whose name ends in a newline is NOT PROBED", rc == 4 and out[-1:] != ["ran"]
          and "NOT PROBED" in " ".join(said) and f"{WORK}/nl" in said[0], f"rc {rc}: {' / '.join(said + out)}")
    rc, out, said = hide(sh, "../hide.sh unshare", 'cat marker.txt; command -v unshare || echo none', env=envw(),
                         cwd=os.path.join(WORK, "wd\n"))  # R8-F1: the working directory, a trailing newline kept
    check(f"hide.sh [{sh}]: a working directory whose name ends in a newline is kept", rc == 0
          and out == ["in wd-newline", "none"], f"rc {rc}: {' / '.join(said + out)}")
    rc, out, said = hide(sh, f"{WORK}/hide.sh unshare", 'command -v unshare || echo none; echo "${PATH%%:*}"',
                         env=envw(PATH=f"{WORK}/link/..:{P0}"), cwd=os.path.join(WORK, "rel"))  # R8-F2
    check(f"hide.sh [{sh}]: link/.. in PATH, overlaid where the kernel resolves it", rc == 0
          and out == ["none", f"{WORK}/link/.."], f"rc {rc}: {' / '.join(said + out)}")
    rc, out, said = hide(sh, f"{WORK}/hide.sh unshare", 'command -v unshare || echo none',
                         env=envw(PATH=f"bin:{P0}", CDPATH=f"{WORK}/cdp"), cwd=os.path.join(WORK, "cdrel"))  # CDPATH
    check(f"hide.sh [{sh}]: CDPATH set, a relative entry is the working directory's", rc == 0 and out == ["none"],
          f"rc {rc}: {' / '.join(said + out)}")
    for a in ("", "-n"):  # R9-F1: nothing to hide is NOT PROBED, in the control as well
        rc, out = run([f"/bin/{sh}", "-c", f"/bin/{sh} hide.sh {a} unshare /usr/bin/unshare --version"],
                      env=envw(PATH=f"{WORK}/empty"))
        said, out = [l for l in out.splitlines() if l.startswith("hide: ")], [l for l in out.splitlines() if not l.startswith("hide: ")]
        check(f"hide.sh [{sh}]: no PATH directory holds the tool, {a or 'hidden'}: NOT PROBED", rc == 4 and out == []
              and said == ["hide: NOT PROBED: no PATH directory holds unshare: nothing to hide"], f"rc {rc}: {said + out}")
    rc, out, said = hide(sh, "hide.sh unshare", 'command -v unshare || echo none',
                         env=envw(PATH=f"-:{P0}", OLDPWD=os.path.join(WORK, "other")))  # R9-F3
    check(f"hide.sh [{sh}]: a PATH entry -, the directory, not OLDPWD", rc == 0 and out == ["none"]
          and len(said) == 1 and RUNNING.fullmatch(said[0]) is not None, f"rc {rc}: {' / '.join(said + out)}")
    lists = [hide(sh, f"hide.sh {a} unshare", 'for d in "$W/la" "$W/lb"; do grep -c " $d .* - overlay " /proc/self/mountinfo; done',
                  env=envw(W=WORK, PATH=f"{WORK}/la:{WORK}/lb:{P0}")) for a in ("", "-n")]  # R10-F1
    check(f"hide.sh [{sh}]: a link to the tool later on PATH, the same overlays in the control",
          all(rc == 0 and out == ["1", "1"] for rc, out, _ in lists) and lists[0][2][0].split(";")[0].split()[1]
          == lists[1][2][0].split(";")[0].split()[1], f"hidden {lists[0]}; control {lists[1]}")
    for a in ("", "-n"):  # R10-F2: a directory of the tool's name, before the tool on PATH
        rc, out, said = hide(sh, f"hide.sh {a} unshare", 'cat "$W/dc/unshare/config"', env=envw(W=WORK, PATH=f"{WORK}/dc:{WORK}/da:{P0}"))
        check(f"hide.sh [{sh}]: a directory of the tool's name, {a or 'hidden'}: NOT PROBED", rc == 4 and out == []
              and said == [f"hide: NOT PROBED: {WORK}/dc/unshare is a directory, not a command"], f"rc {rc}: {said + out}")
    if not os.path.lexists(os.path.join(WORK, "selfloop")):
        os.symlink("selfloop", os.path.join(WORK, "selfloop"))
    for a in ("", "-n"):  # R13-F1: a loop in a PATH directory's own path
        rc, out, said = hide(sh, f"hide.sh {a} unshare", "echo ran", env=envw(PATH=f"{TD}:{WORK}/selfloop:{P0}"))
        check(f"hide.sh [{sh}]: a PATH directory that is a link loop, {a or 'hidden'}: NOT PROBED", rc == 4 and out == []
              and len(said) == 1 and said[0].startswith(f"hide: NOT PROBED: the PATH entry {WORK}/selfloop cannot be searched")
              and "Too many levels of symbolic links" in said[0], f"rc {rc}: {said + out}")
    rc, out, said = hide(sh, "hide.sh unshare", "command -v unshare || echo none",
                         env=envw(PATH=f"/no/such/dir:{TD}:{P0}"))  # an ENOENT entry goes on
    check(f"hide.sh [{sh}]: a missing PATH directory passes", rc == 0 and out == ["none"], f"rc {rc}: {said + out}")
    for a in ("", "-n"):  # R14-F2: a file used as a PATH directory is ENOTDIR, which a run by name can answer
        rc, out, said = hide(sh, f"hide.sh {a} unshare", "echo ran", env=envw(PATH=f"{TD}:{P0}:{TD}/cfgtool"))
        check(f"hide.sh [{sh}]: a file as a PATH directory, {a or 'hidden'}: NOT PROBED", rc == 4 and out == [] and len(said) == 1
              and said[0].startswith(f"hide: NOT PROBED: the PATH entry {TD}/cfgtool cannot be searched") and "Not a directory" in said[0],
              f"rc {rc}: {said + out}")
    TL = os.path.join(WORK, "tl")  # R14-F1: ~/bin, read literally, a link loop in the working directory
    for d in ("real", "home/bin", "~"):
        os.makedirs(os.path.join(TL, d), exist_ok=True)
    if not os.path.lexists(os.path.join(TL, "real", "unshare")):
        write_text(os.path.join(TL, "real", "unshare"), "#!/bin/sh\n"); os.chmod(os.path.join(TL, "real", "unshare"), 0o755)
    if not os.path.lexists(os.path.join(TL, "~", "bin")):
        os.symlink("bin", os.path.join(TL, "~", "bin"))
    for a in ("", "-n"):
        rc, out, said = hide(sh, f"../hide.sh {a} unshare", "echo ran", env=envw(PATH=f"real:~/bin:{P0}", HOME=os.path.join(TL, "home")), cwd=TL)
        check(f"hide.sh [{sh}]: ~/bin a loop when read literally, {a or 'hidden'}: NOT PROBED", rc == 4 and out == [] and len(said) == 1
              and said[0].startswith("hide: NOT PROBED: the PATH entry ~/bin cannot be searched"), f"rc {rc}: {said + out}")
    TL2 = os.path.join(WORK, "tl2")  # the tool in a directory named ~, read literally: hidden as well
    os.makedirs(TL2, exist_ok=True)
    for a in ("", "-n"):  # R15-F1: a ~ entry with HOME unset: bash would read the account's home
        for e in ("~", "~/bin"):
            env = envw(PATH=f"{e}:{TD}:{P0}"); env.pop("HOME", None)
            rc, out, said = hide(sh, f"../hide.sh {a} unshare", "echo ran", env=env, cwd=TL2)
            check(f"hide.sh [{sh}]: {e} with HOME unset, {a or 'hidden'}: NOT PROBED", rc == 4 and out == []
                  and said == [f"hide: NOT PROBED: the PATH entry {e} starts with ~ and HOME is not set"], f"rc {rc}: {said + out}")
    os.makedirs(os.path.join(TL2, "~", "bin"), exist_ok=True); os.makedirs(os.path.join(TL2, "home"), exist_ok=True)
    write_text(os.path.join(TL2, "~", "bin", "unshare"), "#!/bin/sh\necho literal\n"); os.chmod(os.path.join(TL2, "~", "bin", "unshare"), 0o755)
    PYRUN = ('python3 -c "import subprocess\ntry:\n    print(subprocess.run([\\"unshare\\"], capture_output=True, text=True).stdout.strip())'
             '\nexcept OSError as e:\n    print(e.errno)"')
    runs = [hide(sh, f"../hide.sh {a} unshare", PYRUN, env=envw(PATH=f"~/bin:{P0}", HOME=os.path.join(TL2, "home")), cwd=TL2) for a in ("", "-n")]
    check(f"hide.sh [{sh}]: the tool under a directory named ~, read literally: hidden, and run in the control",
          runs[0][:2] == (0, ["2"]) and runs[1][:2] == (0, ["literal"]), f"hidden {runs[0]}; control {runs[1]}")
    for n in ("loopdir", "dangdir"):  # R12-F1: a link loop, or a dangling link, of the tool's name later on PATH
        runs = [hide(sh, f"hide.sh {a} unshare", 'python3 -c "import shutil, subprocess\ntry:\n    subprocess.run([\\"unshare\\", '
                     '\\"-V\\"], capture_output=True); print(\\"ran\\")\nexcept OSError as e:\n    print(shutil.which(\\"unshare\\"), '
                     'e.errno)"; grep -c " $W/' + n + ' .* - overlay " /proc/self/mountinfo', env=envw(W=WORK, PATH=f"{TD}:{WORK}/{n}:{P0}"))
                for a in ("", "-n")]
        check(f"hide.sh [{sh}]: a {n[:-3]} link of the tool's name: ENOENT, and overlaid in both runs",
              runs[0][:2] == (0, ["None 2", "1"]) and runs[1][:2] == (0, ["ran", "1"]), f"hidden {runs[0]}; control {runs[1]}")
    if not os.path.lexists(os.path.join(WORK, "lnkwd")):
        os.symlink("rel", os.path.join(WORK, "lnkwd"))
    names = {n: n.upper() for n in ("neutral", "tool", "orig", "u", "m", "k", "d", "t", "here", "rest", "n", "hidden",
                                    "p", "dir", "point", "x", "fail")}
    base = envw(PATH=f"{TD}:{P0}", OLDPWD=os.path.join(WORK, "other"), CDPATH=os.path.join(WORK, "cdp"),
                PWD=os.path.join(WORK, "lnkwd"), **names)
    envs = []
    for args in (None, "", "-n"):  # R11-F1: the command's environment, direct, hidden and in the control
        cmd = [sh, "-c", "env"] if args is None else [sh, f"{WORK}/hide.sh"] + ([args] if args else []) + ["unshare", "env"]
        rc, out = run(cmd, env=base, cwd=os.path.join(WORK, "lnkwd"))
        envs.append((rc, sorted(l for l in out.splitlines() if not l.startswith(("SHLVL=", "_=", "hide: ")))))
    diff = [sorted(set(e[1]) ^ set(envs[0][1])) for e in envs[1:]]
    check(f"hide.sh [{sh}]: the command's environment as given, hidden and in the control",
          all(rc == 0 for rc, _ in envs) and diff == [[], []] and f"PWD={WORK}/lnkwd" in envs[0][1], f"{diff}")
    rc, out, said = hide(sh, "hide.sh unshare", "echo ran", env=envw(NOTE="line one\n_hide_example"))  # R17-F2
    check(f"hide.sh [{sh}]: a value with a newline then _hide_ is not a name", rc == 0 and out == ["ran"], f"rc {rc}: {said + out}")
    rc, out = shell(sh, f"{sh} hide.sh unshare true", env=envw(_hide_x="1"))
    check(f"hide.sh [{sh}]: a _hide_ name in the environment is NOT PROBED", rc == 4 and "starts _hide_" in out,
          f"rc {rc}: {out}")
    write_text(os.path.join(WORK, "mount-private"), '#!/bin/sh\n[ "$1" = --make-rprivate ] && exec mount "$@"\nexit 1\n')
    os.chmod(os.path.join(WORK, "mount-private"), 0o755)  # makes the mounts private, and fails at the next one
    for name, var, said_want, by in (("mknod", "k", "make the whiteout for unshare", "/bin/false"),  # R9-F2: each says so
                                     ("mkdir", "d", "make the overlay's directories under ", "/bin/false"),
                                     ("mount", "m", "make its mounts private", "/bin/false"),
                                     ("mount after the first", "m", "mount its tmpfs", f"{WORK}/mount-private")):
        variant = found["hide.sh"].replace(f"_hide_{var}=$(command -v {name.split()[0]})", f"_hide_{var}={by}")
        write_text(os.path.join(WORK, "hide-fail.sh"), variant)
        rc, out, said = hide(sh, "hide-fail.sh unshare", "echo ran", env=envw())
        check(f"hide.sh [{sh}]: a failing {name} is a 'could not' verdict", rc == 3 and out == [] and len(said) == 1
              and said[0].startswith("hide: could not " + said_want) and variant != found["hide.sh"], f"rc {rc}: {said + out}")
    codes = []
    for tool in ("unshare", "mount", "mknod", "mkdir"):
        variant = found["hide.sh"].replace(f"command -v {tool})", f"command -v no-such-{tool})")
        assert variant != found["hide.sh"]
        write_text(os.path.join(WORK, "hide-miss.sh"), variant)
        codes.append(shell(sh, f"{sh} hide-miss.sh unshare true", env=envw())[0])
    check(f"hide.sh [{sh}]: a missing unshare, mount, mknod or mkdir is NOT PROBED", codes == [4, 4, 4, 4], str(codes))
# --- the third break test, on 415d8dc (BT3)
rc, out = run(["setarch", "i686", "python3", "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); from errno0 import errno0\n"
               "try:\n    errno0(217, 6)\nexcept OSError as e:\n    print('refused', e)\nelse:\n    print('installed')", WORK])
check("errno0: a 64-bit interpreter under setarch i686 is not refused (BT3-H3)", rc == 0 and out == "installed", repr(out))
rc0, out0 = shell("sh", "sh errno0_check.sh", env=envw())
rc, out = shell("sh", "setarch i686 sh errno0_check.sh", env=envw())
check("errno0: and the filter answers there as elsewhere (BT3-H3)", (rc, out) == (rc0, out0) and rc == 0, f"{out!r} vs {out0!r}")
os.makedirs(os.path.join(WORK, "bt3h2", "a"), exist_ok=True)
os.makedirs(os.path.join(WORK, "bt3h2", "b"), exist_ok=True)
for f in ("a", "b"):
    if os.path.exists(os.path.join(WORK, "bt3h2", f, "prctl.log")):
        os.remove(os.path.join(WORK, "bt3h2", f, "prctl.log"))
H2C = ("import sys, subprocess, ctypes; sys.path.insert(0, sys.argv[1]); import prctl_shim as shim\n"
       "ctypes.CDLL(None).prctl(4, 1, 0, 0, 0)\n"
       "code = 'import sys, ctypes; sys.path.insert(0, %r); import prctl_shim as s; ctypes.CDLL(None).prctl(4, 1, 0, 0, 0); "
       "print(s.LOG_LOST)' % sys.argv[1]\n"
       "subprocess.run([sys.executable, '-I', '-c', code], cwd=sys.argv[2], check=True)\nprint(shim.LOG_LOST)")
rc, out = run(["python3", "-I", "-c", H2C, WORK, os.path.join(WORK, "bt3h2", "b")], env=envw(BT_PRCTL_LOG="prctl.log"),
              cwd=os.path.join(WORK, "bt3h2", "a"))
logs = [sum("answered" in l for l in open(os.path.join(WORK, "bt3h2", f, "prctl.log"))) for f in ("a", "b")]
check("shim: a child in another working directory writes a log of its own, as the text says (BT3-H2)", rc == 0
      and [l for l in out.splitlines() if not l.startswith("prctl_shim: ")] == ["0", "0"] and logs == [1, 1]
      and "imports the shim itself, so it reads a relative name there and writes a whole log of its own"
      in " ".join(text["recipes"].split()), f"{out!r} {logs}")
for case, setup in (("a, a read-only bind stacked on the mount", "mount --bind d d && mount -o remount,bind,ro d"),
                    ("b, a read-only filesystem under a rw mount", "mount -o remount,ro d && mount -o remount,bind,rw d")):
    if not ROOT:
        check(f"hide.sh: ro kept, case {case}, hidden and in the control (BT3-H1)", None, NOT_ROOT)  # R82-F1: the run's name
        continue
    got = []
    for args in ("", "-n"):
        d = os.path.join(WORK, f"bt3h1{case[0]}{args}")
        os.makedirs(d, exist_ok=True)
        rc, out = shell("sh", f"cd {d} && mkdir -p d && unshare -m sh -c 'mount -t tmpfs none d && "
                        "printf \"#!/bin/sh\\necho foo\\n\" > d/foo && chmod +x d/foo && " + setup + " && "
                        f"touch d/y 2>/dev/null; echo before $?; PATH=$PWD/d:/usr/bin:/bin sh {WORK}/hide.sh {args} foo "
                        "/bin/sh -c \"touch $PWD/d/x 2>/dev/null; echo under \\$?\"'", env=envw())
        got.append([l for l in out.splitlines() if not l.startswith("hide: ")])
    check(f"hide.sh: ro kept, case {case}, hidden and in the control (BT3-H1)", got == [["before 1", "under 1"]] * 2, str(got))
UVPY = os.environ.get("BT_RELOC_PY", "")  # a relocatable interpreter's directory (python-build-standalone), for BT3-H5
if not ROOT or not UVPY:
    check("namespace run: /mnt a link, the interpreter where it leads, is NOT PROBED (BT3-H5)", None,
          NOT_ROOT if not ROOT else "no relocatable interpreter given (BT_RELOC_PY)")
else:
    r = os.path.join(WORK, "bt3h5")  # chroot from sbin, which env -i's PATH need not hold (a probe defect, fixed)
    CHROOT = shutil_which("chroot", path=os.environ.get("PATH", "") + ":/usr/sbin:/sbin")
    os.makedirs(r, exist_ok=True)
    rc, out = shell("sh", f"cd {r} && unshare -m --propagation private sh -c 'mount -t tmpfs none . && cd {r} && "
                    "mkdir -p usr etc proc dev tmp/s var/mnt/py sys && for d in usr etc dev sys; do mount --rbind /$d $d; done && "
                    "for l in bin lib lib64 sbin; do [ -L /$l ] && ln -s $(readlink /$l) $l; done; ln -s var/mnt mnt && "
                    f"cp -a {UVPY}/. var/mnt/py/ && cp {WORK}/ns_check.sh tmp/ && {CHROOT} . /bin/sh -c "
                    "\"mount -t proc proc /proc; export S=/tmp/s PATH=/var/mnt/py/bin:/usr/bin:/bin; sh /tmp/ns_check.sh\"'",
                    env=envw())
    check("namespace run: /mnt a link, the interpreter where it leads, is NOT PROBED (BT3-H5)", rc == 4
          and out == "NOT PROBED: /var/mnt/py/bin/python3 is under /mnt, which this run mounts over", f"rc {rc}: {out!r}")
if not ROOT:
    check("namespace run: no interpreter path is NOT PROBED (BT3-H5)", None, NOT_ROOT)
else:
    os.makedirs(os.path.join(WORK, "nopy"), exist_ok=True)
    write_text(os.path.join(WORK, "nopy", "python3"), "#!/bin/sh\nexit 0\n")
    os.chmod(os.path.join(WORK, "nopy", "python3"), 0o755)
    rc, out = shell("sh", 'PATH="$S/nopy:$PATH" sh ns_check.sh', env=envw())
    check("namespace run: no interpreter path is NOT PROBED (BT3-H5)", rc == 4
          and out == "NOT PROBED: no interpreter path ('')", f"rc {rc}: {out!r}")
r43 = os.path.join(WORK, "r43")  # R43-F1: the name is kept, not the file: a renamed directory loses nothing, says nothing
for sub in ("a", "b"):
    if os.path.exists(os.path.join(r43, sub, "log")):
        os.remove(os.path.join(r43, sub, "log"))
    if os.path.isdir(os.path.join(r43, sub)):
        os.rmdir(os.path.join(r43, sub))
os.makedirs(os.path.join(r43, "a"))
R43 = ("import ctypes, os, sys; d = sys.argv[1]; sys.path.insert(0, sys.argv[2])\nimport prctl_shim as s\n"
       "l = ctypes.CDLL(None); l.prctl(4, 0, 0, 0, 0)\nos.chdir(d); os.rename('a', 'b'); os.mkdir('a')\n"
       "l.prctl(4, 0, 0, 0, 0); print(s.LOG_LOST)")
rc, out = run(["python3", "-I", "-c", R43, r43, WORK], env=envw(BT_PRCTL_LOG="log"), cwd=os.path.join(r43, "a"))
check("shim: the log is a path name, not a file, as the text says (R43-F1)", rc == 0
      and [l for l in out.splitlines() if not l.startswith("prctl_shim: ")] == ["0"]
      and [len(open(os.path.join(r43, x, "log")).read().splitlines()) for x in ("b", "a")] == [1, 1]
      and "it stays that path name, not that file" in " ".join(text["recipes"].split()), repr(out))
# --- the fourth break test, on c7ed202 (BT4), and R44-F1
check("shim: the comment says a path name, not a file (R44-F1)", "the same file for the whole process"
      not in text["recipes"] and "the same pathname for the whole process" in text["recipes"])
if not ROOT:
    for n in ("owner and mode kept, hidden and in the control, umask 022 and 077 (BT4-H1)",  # BT8-H5: the run's names
              "a covered mount's options not taken, ro kept, hidden and in the control (BT4-H2)",
              "a colon in the directory's name is NOT PROBED, hidden and in the control (BT4-H3)",
              "a missing chown or chmod is NOT PROBED (BT4-H1)"):
        check("hide.sh: " + n, None, NOT_ROOT)
else:
    d1 = os.path.join(WORK, "bt4d1")
    os.makedirs(d1, exist_ok=True)
    write_text(os.path.join(d1, "mytool"), "#!/bin/sh\necho mytool\n")
    os.chmod(os.path.join(d1, "mytool"), 0o755)
    os.chown(d1, 1000, 1000)
    os.chmod(d1, 0o2775)
    got = []
    for um in ("022", "077"):
        for args in ("", "-n"):
            rc, out = shell("sh", f"umask {um}; PATH={d1}:$PATH sh {WORK}/hide.sh {args} mytool sh -c "
                            f"\"stat -c %u:%g:%a {d1}\"", env=envw())
            got.append((rc, [l for l in out.splitlines() if not l.startswith("hide: ")]))
    check("hide.sh: owner and mode kept, hidden and in the control, umask 022 and 077 (BT4-H1)",
          got == [(0, ["1000:1000:2775"])] * 4, str(got))
    x = os.path.join(WORK, "bt4x")
    st = os.path.join(WORK, "bt4stage")
    os.makedirs(x, exist_ok=True)
    os.makedirs(st, exist_ok=True)
    got = []
    for args in ("", "-n"):
        rc, out = shell("sh", f"unshare -m --propagation private sh -c 'mount -t tmpfs a {x} && mkdir {x}/bin && "
                        f"mount -t tmpfs c {x}/bin && mount -t tmpfs b {st} && mkdir {st}/bin && "
                        f"printf \"#!/bin/sh\\n\" > {st}/bin/mytool && chmod 755 {st}/bin/mytool && "
                        f"mount -o remount,ro {st} && mount --move {st} {x} && touch {x}/bin/w 2>/dev/null; echo before $?; "
                        f"PATH={x}/bin:$PATH sh {WORK}/hide.sh {args} mytool sh -c \"touch {x}/bin/w 2>/dev/null; echo under \\$?\"'",
                        env=envw())
        got.append([l for l in out.splitlines() if not l.startswith("hide: ")])
    check("hide.sh: a covered mount's options not taken, ro kept, hidden and in the control (BT4-H2)",
          got == [["before 1", "under 1"]] * 2, str(got))
    c = os.path.join(WORK, "bt4c:d", "bin")
    os.makedirs(c, exist_ok=True)
    os.makedirs(os.path.join(WORK, "bt4c"), exist_ok=True)
    os.makedirs(os.path.join(WORK, "bt4w", "d", "bin"), exist_ok=True)
    write_text(os.path.join(c, "mytool"), "#!/bin/sh\n")
    os.chmod(os.path.join(c, "mytool"), 0o755)
    open(os.path.join(WORK, "bt4w", "d", "bin", "stranger"), "w").close()
    if not os.path.lexists(os.path.join(WORK, "bt4L")):
        os.symlink(c, os.path.join(WORK, "bt4L"))
    got = [shell("sh", f"PATH={WORK}/bt4L:$PATH sh {WORK}/hide.sh {a} mytool sh -c \"ls {c}\"",
                 env=envw(), cwd=os.path.join(WORK, "bt4w")) for a in ("", "-n")]
    check("hide.sh: a colon in the directory's name is NOT PROBED, hidden and in the control (BT4-H3)",
          [rc for rc, _ in got] == [4, 4] and all("comma, colon or double quote in its name" in o for _, o in got), str(got))
    codes = []
    for tool in ("chown", "chmod"):
        variant = found["hide.sh"].replace(f"command -v {tool})", f"command -v no-such-{tool})")
        if variant == found["hide.sh"]:
            codes.append(f"{tool} not used")
            continue
        write_text(os.path.join(WORK, "hide-miss.sh"), variant)
        codes.append(shell("sh", "sh hide-miss.sh unshare true", env=envw())[0])
    check("hide.sh: a missing chown or chmod is NOT PROBED (BT4-H1)", codes == [4, 4], str(codes))
flat45 = " ".join(text["recipes"].split())
if not ROOT:
    check("hide.sh: running CMD is a try, not a start: 127 and 126 from the shell, as the text says (R45-F1)", None, NOT_ROOT)
else:
    got = [shell("sh", f"sh {WORK}/hide.sh -n unshare {c}", env=envw()) for c in ("/missing45", "/tmp", "/bin/false")]
    check("hide.sh: running CMD is a try, not a start: 127 and 126 from the shell, as the text says (R45-F1)",
          [rc for rc, _ in got] == [127, 126, 1] and all("running CMD" in o for _, o in got)
          and "so it says the command was tried, not that it started" in flat45
          and "(not found: 127, not executable: 126)" in flat45, str(got))
check("hide.sh: the text lists all five commands it will not hide (R45-F2)",
      "refuses to hide `mount`, `mknod`, `mkdir`, `chown` or `chmod`" in flat45)
if not ROOT or not UVPY:
    check("namespace run: /mnt a link to a name ending in a newline is NOT PROBED (R46-F1)", None,
          NOT_ROOT if not ROOT else "no relocatable interpreter given (BT_RELOC_PY)")
else:
    r = os.path.join(WORK, "r46root")
    os.makedirs(r, exist_ok=True)
    rc, out = shell("sh", f"cd {r} && unshare -m --propagation private sh -c 'mount -t tmpfs none . && cd {r} && "
                    "mkdir -p usr etc proc dev tmp/s sys && for d in usr etc dev sys; do mount --rbind /$d $d; done && "
                    "for l in bin lib lib64 sbin; do [ -L /$l ] && ln -s $(readlink /$l) $l; done; N=\"var/mnt\n\" && "
                    "mkdir -p \"$N/py\" && ln -s \"$N\" mnt && "
                    f"cp -a {UVPY}/. \"$N/py/\" && cp {WORK}/ns_check.sh tmp/ && export N && {CHROOT} . /bin/sh -c "
                    "\"mount -t proc proc /proc; export S=/tmp/s PATH=/\\\"\\$N\\\"/py/bin:/usr/bin:/bin; sh /tmp/ns_check.sh\"'",
                    env=envw())
    check("namespace run: /mnt a link to a name ending in a newline is NOT PROBED (R46-F1)", rc == 4
          and out == "NOT PROBED: /var/mnt\n/py/bin/python3 is under /mnt, which this run mounts over", f"rc {rc}: {out!r}")
if not ROOT:
    check("hide.sh: an inherited descriptor 9 kept, hidden and in the control (R47-F1)", None, NOT_ROOT)
else:
    got = [shell("sh", f"sh {WORK}/hide.sh {a} unshare sh -c 'cat <&9' 9< {WORK}/tooldir/config.txt", env=envw()) for a in ("", "-n")]
    check("hide.sh: an inherited descriptor 9 kept, hidden and in the control (R47-F1)",
          [(rc, [l for l in o.splitlines() if not l.startswith("hide: ")]) for rc, o in got] == [(0, ["config read"])] * 2, str(got))
if not ROOT or not UVPY:
    check("namespace run: the physical working directory, by its repr, where /mnt is a link (R47-F2)", None,
          NOT_ROOT if not ROOT else "no relocatable interpreter given (BT_RELOC_PY)")
else:
    r = os.path.join(WORK, "r47root")
    os.makedirs(r, exist_ok=True)
    rc, out = shell("sh", f"cd {r} && unshare -m --propagation private sh -c 'mount -t tmpfs none . && cd {r} && "
                    "mkdir -p usr etc proc dev tmp/s sys opt/py var/mnt && for d in usr etc dev sys; do mount --rbind /$d $d; done && "
                    "for l in bin lib lib64 sbin; do [ -L /$l ] && ln -s $(readlink /$l) $l; done; ln -s var/mnt mnt && "
                    f"cp -a {UVPY}/. opt/py/ && cp {WORK}/ns_check.sh tmp/ && {CHROOT} . /bin/sh -c "
                    "\"mount -t proc proc /proc; export S=/tmp/s PATH=/opt/py/bin:/usr/bin:/bin; sh /tmp/ns_check.sh\"'",
                    env=envw())
    check("namespace run: the physical working directory, by its repr, where /mnt is a link (R47-F2)",
          ns_ok(rc, out, "/var/mnt")
          and "`'/var/mnt/tree'` for ostree's" in " ".join(text["recipes"].split()), f"rc {rc}: {out!r}")
# --- the fifth break test, on f532f0b (BT5), and R48-F1
R48 = ("import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
       "ctypes.CDLL(None).prctl(4, 0, 0, 0, 0)\npid = os.fork()\n"
       "if pid == 0:\n    print('child', s.LOG_LOST, flush=True); os._exit(0)\nos.waitpid(pid, 0); print('parent', s.LOG_LOST)")
rc, out = run(["python3", "-I", "-c", R48, WORK], env=envw(BT_PRCTL_LOG="/dev/full"))
check("shim: a forked child starts from its parent's LOG_LOST, as the text says (R48-F1)", rc == 0
      and [l for l in out.splitlines() if not l.startswith("prctl_shim: ")] == ["child 1", "parent 1"]
      and "a forked child starting from its parent's count" in " ".join(text["recipes"].split()), repr(out))
if not ROOT:
    for n in ("nosymfollow kept, hidden and in the control (BT5-H1)",  # BT8-H5: the run's names
              "a double quote in a name is NOT PROBED, hidden and in the control (BT5-H3)", "an S with a comma is NOT PROBED (BT5-H3)"):
        check("hide.sh: " + n, None, NOT_ROOT)
else:
    ns5 = os.path.join(WORK, "bt5ns")
    os.makedirs(os.path.join(ns5, "d"), exist_ok=True)
    os.makedirs(os.path.join(ns5, "t"), exist_ok=True)
    write_text(os.path.join(ns5, "t", "f"), "hi\n")
    if not os.path.lexists(os.path.join(ns5, "d", "link")):
        os.symlink("../t/f", os.path.join(ns5, "d", "link"))
    write_text(os.path.join(ns5, "d", "zz"), "#!/bin/sh\n")
    os.chmod(os.path.join(ns5, "d", "zz"), 0o755)
    got = []
    for args in ("", "-n"):
        rc, out = shell("sh", f"cd {ns5} && unshare -m sh -c 'mount --bind d d && mount -o remount,bind,nosymfollow d && "
                        "cat d/link > /dev/null 2>&1; echo before $?; "
                        f"PATH={ns5}/d:/usr/bin:/bin sh {WORK}/hide.sh {args} zz sh -c \"cat {ns5}/d/link > /dev/null 2>&1; echo under \\$?\"'",
                        env=envw())
        got.append([l for l in out.splitlines() if not l.startswith("hide: ")])
    check("hide.sh: nosymfollow kept, hidden and in the control (BT5-H1)", got == [["before 1", "under 1"]] * 2, str(got))
    q = os.path.join(WORK, "bt5q", 'a"b')
    os.makedirs(q, exist_ok=True)
    write_text(os.path.join(q, "zz"), "#!/bin/sh\n")
    os.chmod(os.path.join(q, "zz"), 0o755)
    got = [run(["sh", f"{WORK}/hide.sh"] + ([a] if a else []) + ["zz", "true"], env=envw(PATH=f"{q}:/usr/bin:/bin")) for a in ("", "-n")]
    check("hide.sh: a double quote in a name is NOT PROBED, hidden and in the control (BT5-H3)",
          [rc for rc, _ in got] == [4, 4] and all("colon or double quote in its name" in o for _, o in got), str(got))
    sc = os.path.join(WORK, "bt5S,x")
    os.makedirs(sc, exist_ok=True)
    rc, out = run(["sh", f"{WORK}/hide.sh", "unshare", "true"], env=dict(envw(), S=sc))
    check("hide.sh: an S with a comma is NOT PROBED (BT5-H3)", rc == 4
          and out == "hide: NOT PROBED: S has a space, tab, newline, backslash, comma, colon or double quote in its name", f"rc {rc}: {out!r}")
# --- the sixth break test, on 277fed1 (BT6), and R49-F1
flat49 = " ".join(text["recipes"].split())
H61 = ("import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
       "l = ctypes.CDLL(None); l.prctl(4, 0, 0, 0, 0); pid = os.fork()\n"
       "if pid == 0:\n    l['prctl'](4, 0, 0, 0, 0); print('child', s._Prctl.answered, l['prctl'](3, 0, 0, 0, 0), flush=True); os._exit(0)\n"
       "os.waitpid(pid, 0); print('parent', s._Prctl.answered)")
rc, out = run(["python3", "-I", "-c", H61, WORK], env=envw(BT_PRCTL_LOG=os.path.join(WORK, "bt6.log")))
check("shim: a forked child starts from its parent's answered count, as the text says (BT6-H1)", rc == 0
      and out.splitlines() == ["child 1 0", "parent 1"]
      and "a forked child starting from its parent's count: read a child's answers from the log, by its pid" in flat49, repr(out))
r49 = os.path.join(WORK, "r49")
os.makedirs(os.path.join(r49, "sub"), exist_ok=True)
for f in ("run.log", "sub/run.log"):
    if os.path.exists(os.path.join(r49, f)):
        os.remove(os.path.join(r49, f))
R49 = ("import ctypes, os, sys; sys.path.insert(0, sys.argv[1]); import prctl_shim as s\n"
       "os.environ['BT_PRCTL_LOG'] = 'run.log'; l = ctypes.CDLL(None); l.prctl(4, 0, 0, 0, 0)\n"
       "os.chdir('sub'); l.prctl(4, 0, 0, 0, 0); print(s.LOG_LOST)")
e49 = envw()
e49.pop("BT_PRCTL_LOG", None)
rc, out = run(["python3", "-I", "-c", R49, WORK], env=e49, cwd=r49)
check("shim: a relative name set after import follows each line's working directory, as the text says (R49-F1)", rc == 0
      and out == "0" and [len(open(os.path.join(r49, f)).read().splitlines()) for f in ("run.log", "sub/run.log")] == [1, 1]
      and "(one named only later, or another, is read in the working directory of each line)" in flat49, repr(out))
FUNCS = [("mktemp", "echo /nonexistent-hide"), ("command", "echo /nonexistent-hide"), ("grep", "return 1"), ("echo", "return 0"),
         ("unshare", "return 1"), ("printf", "return 0"), ("exec", "return 0"), ("[", "return 0"), ("read", "return 1")]
got = []
for fn, body in FUNCS:  # R50-F1: each function marks that it ran, then does what it says; none may run, the run goes ahead
    for runner in ("bash", "bash --posix", "sh"):
        rc, out = run(["bash", "-c", f'{fn}() {{ builtin printf "FUNCRAN\\n" >&2; {body}; }}; export -f -- "{fn}"; '
                       f'{runner} "$0" -n unshare sh -c "echo cmd-ran"', f"{WORK}/hide.sh"],
                      env=envw(PATH="/usr/bin:/bin"))
        got.append((fn, runner, rc, out))
bad = [g for g in got if "FUNCRAN" in g[3] or (not (g[1] == "bash --posix" and "is a special builtin" in g[3]) and (
       (g[2] != 0 or "cmd-ran" not in g[3]) and (ROOT or g[2] != 4)))]  # posix bash refuses to define those
check("hide.sh: an exported function named like a command it runs never runs, by bash, bash --posix or sh (BT6-H2, R50-F1)",
      bad == [], str(bad[:3]))
rc, out = run(["bash", "-c", 'f9() { :; }; export -f f9; bash "$0" -n unshare bash -c "declare -F f9 || builtin echo f9 gone"',
               f"{WORK}/hide.sh"], env=envw(PATH="/usr/bin:/bin"))
check("hide.sh: a function of another name is not dropped by that step (R50-F1 control)",
      (rc == 0 and "f9 gone" in out) if ROOT else None, f"rc {rc}: {out!r}")  # the inner dash drops it, as the text says
# --- round 51
rc, out = run(["sh", f"{WORK}/hide.sh", "a\\c/b", "true"], env=envw())
check("hide.sh: a refusal with a backslash in the text says it whole (R51-F2)", rc == 4
      and out == "hide: NOT PROBED: 'a\\c/b' is not a command name this script can hide", f"rc {rc}: {out!r}")
if not ROOT:
    check("hide.sh: with /bin/sh as bash, an exported type function or BASH_ENV does not answer the last lookup (R51-F1)", None, NOT_ROOT)
else:
    d51 = os.path.join(WORK, "r51bin")
    os.makedirs(d51, exist_ok=True)
    write_text(os.path.join(d51, "zz"), "#!/bin/sh\n")
    os.chmod(os.path.join(d51, "zz"), 0o755)
    write_text(os.path.join(WORK, "r51env"), "type() { builtin printf 'FUNCRAN\\n' >&2; }\n")
    dash = os.path.realpath("/bin/sh")
    got = []
    for setup in ("type() { builtin printf 'FUNCRAN\\n' >&2; }; export -f type", f"export BASH_ENV={WORK}/r51env"):
        rc, out = run(["unshare", "-m", "bash", "-c", f'mount --bind /usr/bin/bash {dash} && {setup} && '
                       f'PATH={d51}:/usr/bin:/bin sh {WORK}/hide.sh zz sh -c "echo cmd-ran"'], env=envw())
        got.append((rc, out))
    check("hide.sh: with /bin/sh as bash, an exported type function or BASH_ENV does not answer the last lookup (R51-F1)",
          all(rc == 0 and "FUNCRAN" not in o and "cmd-ran" in o.splitlines() for rc, o in got), str(got))
# --- round 52
fs52 = " ".join(text["SKILL.md"].split())
check("SKILL.md: an unresolved cause comes before the newly exposed finding (R52-F2)",
      0 < fs52.find("cannot be reproduced there, the cause is unresolved: say so in the report, and treat the failure as new.")
      < fs52.find("If it passes, or fails for another cause, the fix's failure is new."))
check("SKILL.md: a newly exposed check is given the state the earlier one leaves under the fix, by one rule (FB-F5)",
      "and with the state it leaves under the fix" in fs52
      and "until it is shown that the earlier check's" not in fs52)
gen106 = {"old": "echo good > config; exit 1", "fix": "echo bad > config; exit 0"}  # the fix mends the status, and writes a wrong file
chk106 = 'grep -q good config || { echo "config is wrong"; exit 1; }'
with tempfile.TemporaryDirectory(dir=WORK) as d106:
    own106 = shell("sh", f"( {gen106['old']} ); {chk106}", cwd=d106)
    fix106 = shell("sh", f"( {gen106['fix']} ); {chk106}", cwd=d106)  # the state the fix leaves, met by the same check
check("SKILL.md: a newly exposed failure is judged with the untouched code's own state as well as the fix's (R106-P1-F3)",
      own106[0] == 0 and fix106 == (1, "config is wrong") and "run it there twice: with the state that check leaves on the untouched code" in fs52
      and "If it fails there each time, for the same cause" in fs52 and "If it fails only with the fix's state, what the fix writes is in question" in fs52,
      f"{own106} {fix106}")
if not ROOT:
    check("hide.sh: a tool whose name starts with a hyphen is hidden, not read as an option (R52-F1)", None, NOT_ROOT)
else:
    d52 = os.path.join(WORK, "r52bin")
    os.makedirs(d52, exist_ok=True)
    write_text(os.path.join(d52, "-a"), "#!/bin/sh\necho dash-a ran\n")
    os.chmod(os.path.join(d52, "-a"), 0o755)
    got = []
    for sh in ("sh", "bash"):
        for a in ("", "-n"):
            rc, out = run([sh, f"{WORK}/hide.sh"] + ([a] if a else []) + ["-a", "sh", "-c", f"ls {d52}; echo cmd"],
                          env=envw(PATH=f"{d52}:/usr/bin:/bin"))
            got.append((sh, a, rc, [l for l in out.splitlines() if not l.startswith("hide: ")]))
    check("hide.sh: a tool whose name starts with a hyphen is hidden, not read as an option (R52-F1)",
          [g[2:] for g in got] == [(0, ["cmd"]), (0, ["-a", "cmd"])] * 2, str(got))
# --- round 53
if not ROOT:
    check("hide.sh: a tool named -n, after --, hidden and in the control (R53-F1)", None, NOT_ROOT)
else:
    d53 = os.path.join(WORK, "r53bin")
    os.makedirs(d53, exist_ok=True)
    write_text(os.path.join(d53, "-n"), "#!/bin/sh\n")
    os.chmod(os.path.join(d53, "-n"), 0o755)
    got = []
    for sh in ("sh", "bash"):
        for pre in (["--"], ["-n", "--"]):
            rc, out = run([sh, f"{WORK}/hide.sh"] + pre + ["-n", "sh", "-c", f"ls {d53}; echo cmd"],
                          env=envw(PATH=f"{d53}:/usr/bin:/bin"))
            got.append((rc, [l for l in out.splitlines() if not l.startswith("hide: ")]))
    check("hide.sh: a tool named -n, after --, hidden and in the control (R53-F1)",
          got == [(0, ["cmd"]), (0, ["-n", "cmd"])] * 2
          and 'A tool named `-n`, or `--`, goes after `--`' in " ".join(text["recipes"].split()), str(got))
# --- round 54
d54 = os.path.join(WORK, "r54bin")
os.makedirs(d54, exist_ok=True)
write_text(os.path.join(d54, "--"), "#!/bin/sh\necho ran; exit 42\n")
os.chmod(os.path.join(d54, "--"), 0o755)
write_text(os.path.join(d54, "zz"), "#!/bin/sh\n")
os.chmod(os.path.join(d54, "zz"), 0o755)
dash54 = os.path.realpath("/bin/sh")
got = []
for bind in ("", f"mount --bind /usr/bin/bash {dash54} && "):
    if bind and not ROOT:
        continue
    for cmd in ("--", "-x"):
        rc, out = run(["unshare", "-m", "sh", "-c", f'{bind}PATH={d54}:/usr/bin:/bin sh {WORK}/hide.sh -n zz {cmd}']
                      if bind else ["sh", f"{WORK}/hide.sh", "-n", "zz", cmd], env=envw(PATH=f"{d54}:/usr/bin:/bin"), cwd=d54)
        got.append((bool(bind), cmd, rc, out))
check("hide.sh: a command starting with - is NOT PROBED, under dash and bash as /bin/sh (R54-F1)",
      all(rc == 4 and out == f"hide: NOT PROBED: the command '{c}' starts with -: give it by its path (./{c})" for _, c, rc, out in got)
      and "A command whose name starts with `-` is NOT PROBED" in " ".join(text["recipes"].split()), str(got))
if not ROOT:
    check("hide.sh: such a command by its path runs, its status passed through (R54-F1)", None, NOT_ROOT)
else:
    rc, out = run(["sh", f"{WORK}/hide.sh", "-n", "zz", "./--"], env=envw(PATH=f"{d54}:/usr/bin:/bin"), cwd=d54)
    check("hide.sh: such a command by its path runs, its status passed through (R54-F1)", rc == 42 and "ran" in out.splitlines(),
          f"rc {rc}: {out!r}")
# --- the seventh break test, on 602084b (BT7)
flat7 = " ".join(text["recipes"].split())
h7 = os.path.join(WORK, "bt7home")
os.makedirs(h7, exist_ok=True)
write_text(os.path.join(h7, ".bashrc"), "type() { return 1; }\n")
look = [l for l in found["hide.sh"].splitlines() if "type -P" in l][0]
look = look[:look.index("> /dev/null")].strip()  # the lookup as written, with its own assignments and options
e7 = {k: v for k, v in envw(HOME=h7, SSH_CLIENT="10.0.0.1 1 22", PATH="/usr/bin:/bin").items() if k != "SHLVL"}
rc, out = run(["sh", "-c", f'_hide_tool=ls; {look}'], env=e7)
rc_c, out_c = run(["sh", "-c", f'_hide_tool=ls; {look.replace(" --norc", "")}'], env=e7)  # BT8-H3: the control
NAME_BT7H1 = "hide.sh: the last lookup reads no bashrc, under ssh with SHLVL unset (BT7-H1)"
if " --norc" not in look:
    check(NAME_BT7H1, False, f"no --norc in the lookup: {look!r}")
elif rc_c == 0 and out_c.endswith("/ls"):  # without --norc the bashrc's type did not answer: the case is not made here
    check(NAME_BT7H1, None, f"this bash reads no bashrc under ssh (without --norc: rc {rc_c}: {out_c!r})")
else:
    check(NAME_BT7H1, rc == 0 and out.endswith("/ls") and "no bashrc (`--norc`" in flat7, f"rc {rc}: {out!r} from {look!r}"
          f"; without --norc: rc {rc_c}: {out_c!r}")
rc, out = run(["bash", f"{WORK}/hide.sh", "-n", "unshare", "true"], env=dict(envw(), POSIXLY_CORRECT="1", **{"BASH_FUNC_exec%%": "() { :; }"}))
check("hide.sh: bash refusing its environment leaves no hide: line, read as NOT PROBED, as the text says (BT7-H2)",
      rc == 2 and not any(l.startswith("hide:") for l in out.splitlines())
      and "A run that ends with no `hide:` line never reached the script" in flat7, f"rc {rc}: {out!r}")
if not ROOT:
    check("shim: children in PID namespaces of their own log the same pid, as the text says (BT7-H3)", None, NOT_ROOT)
else:
    l7 = os.path.join(WORK, "bt7.log")
    if os.path.exists(l7):
        os.remove(l7)
    for n in (1, 2):
        run(["unshare", "-pf", "python3", "-I", "-c", f"import ctypes, sys; sys.path.insert(0, {WORK!r}); import prctl_shim; "
             f"l = ctypes.CDLL(None); [l.prctl(4, 0, 0, 0, 0) for _ in range({n})]"], env=envw(BT_PRCTL_LOG=l7))
    pids = [l.split()[0] for l in open(l7)]
    check("shim: children in PID namespaces of their own log the same pid, as the text says (BT7-H3)",
          pids == ["1", "1", "1"] and "children each in a PID namespace of its own, `unshare -p`, can log the same pid" in flat7, str(pids))
# --- round 56: the kept wrapper passes on the command's status
rcw = os.path.join(TREE, "research", "2026-12-20-pr5-break-test-gate", "run-contained.sh")


def left_behind(rc, out, mark):  # R60-F1: a 9 for a process left, not a refusal before the command ran
    m = re.search(r"^rc=0 left=(\d+) ", out, re.M)
    return (rc == 9 and m is not None and int(m.group(1)) > 0 and "LEFT RUNNING" in out
            and "NOT RUN CONTAINED" not in out and os.path.exists(mark))


check("run-contained.sh: a refusal before the run is not taken for a process left (R60-F1)",
      not left_behind(9, "NOT RUN CONTAINED: /x holds 1 processes already, in it or in a cgroup below it", "/")
      and left_behind(9, "rc=0 left=1 peak=3\nLEFT RUNNING (in /x itself; the rest are in cgroups below it):\nsleep 30", "/"))
R56 = "run-contained.sh: the command's status, 9 for a process left, the command having run (R56-F1, R60-F1)"
if not os.path.exists(rcw):  # BT8-H5: the same name in every branch, and the block's other rows NOT PROBED by skip()
    check(R56, False, "not in this tree")
    skip("run-contained.sh: ", "not in this tree")
elif "BT_CGROUP" not in open(rcw).read():  # one that ignores it would run these in the cgroup the gate runs in
    check(R56, False, "it takes no BT_CGROUP: not run")
    skip("run-contained.sh: ", "it takes no BT_CGROUP: not run")
elif not ROOT:
    check(R56, None, NOT_ROOT)
    skip("run-contained.sh: ", NOT_ROOT)
else:
    cg = f"/sys/fs/cgroup/pids/btgate-selftest-{os.getpid()}-{os.urandom(4).hex()}"  # R57-F1: its own, made here
    try:
        os.mkdir(cg)  # fails if it exists: never a cgroup this check did not make
    except OSError as error:
        check(R56, None, f"no cgroup of its own: {error}")
    else:
        def settled():  # pids.current drops a moment after a process is reaped: wait for 0 before each run
            for _ in range(50):
                if open(os.path.join(cg, "pids.current")).read().strip() == "0":
                    return
                time.sleep(0.1)
        mark = os.path.join(WORK, "left-ran")
        outs = []
        try:  # BT8-H4: a cgroup made but not usable (no pids.current) is NOT PROBED, not a crash
            for c in ("exit 0", "exit 1", "exit 7", 'echo ran > "$0"; sleep 30 & exit 0'):
                settled()
                outs.append(run(["sh", rcw, os.devnull, "sh", "-c", c, mark], env=envw(BT_CGROUP=cg)))  # argv: as they are
        except OSError as error:
            outs = error
        got = [rc for rc, _ in outs[:3]] + [left_behind(*outs[3], mark)] if isinstance(outs, list) else [f"{outs}"]
        try:
            for p in open(os.path.join(cg, "cgroup.procs")).read().split():
                os.kill(int(p), 9)  # the sleep this check started, in the cgroup it made
            for _ in range(50):
                if not open(os.path.join(cg, "cgroup.procs")).read().split():
                    break
                time.sleep(0.1)
            os.rmdir(cg)
        except OSError as error:
            got.append(f"cleanup: {error}")
        if isinstance(outs, list):
            check(R56, got == [0, 1, 7, True], f"{got} {outs[3]!r}")
        else:
            check(R56, None, f"its cgroup {cg} is not usable: {outs}")
    fake = os.path.join(WORK, "fakecg")  # R57-F2, R57-F3, R58-F1: a directory standing in for the cgroup files
    for sub in ("f2", "f3", "f4", "f5", "f6", "f7", "f8"):
        os.makedirs(os.path.join(fake, sub), exist_ok=True)
        for f, v in (("pids.max", ""), ("pids.current", "0\n"), ("cgroup.procs", "")):
            with open(os.path.join(fake, sub, f), "w") as fh:
                fh.write(v)
    q = shlex.quote  # R58-F2: every path given to a shell, quoted
    f2 = os.path.join(fake, "f2")
    rc2, out2 = run(["sh", rcw, os.devnull, "sh", "-c", 'mv "$0/cgroup.procs" "$0/moved"', f2], env=envw(BT_CGROUP=f2))
    f3 = os.path.join(fake, "f3")
    ran = os.path.join(fake, "f3-ran")
    rc3, out3 = run(["unshare", "-m", "sh", "-c", 'mount --bind "$1/cgroup.procs" "$1/cgroup.procs" && '
                     'mount -o remount,bind,ro "$1/cgroup.procs" && BT_CGROUP=$1 sh "$0" /dev/null sh -c \'echo RAN > "$0"\' "$2"',
                     rcw, f3, ran], env=envw())
    f4 = os.path.join(fake, "f4")
    with open(os.path.join(f4, "pids.max"), "w") as f:
        f.write("42\n")
    with open(os.path.join(f4, "cgroup.procs"), "w") as f:
        f.write("12345\n")
    rc4, out4 = run(["sh", rcw, os.devnull, "true"], env=envw(BT_CGROUP=f4))
    check("run-contained.sh: a process list it cannot read after the run is 9 (R57-F2)", rc2 == 9
          and "cannot read" in out2, f"rc {rc2}: {out2!r}")
    check("run-contained.sh: a command that cannot join the cgroup is 9, and never runs (R57-F3)", rc3 == 9
          and not os.path.exists(ran) and "could not join" in out3, f"rc {rc3}: {out3!r}")
    f5 = os.path.join(fake, "f5")  # R59-F1: a process only in a cgroup below it, which pids.current counts
    with open(os.path.join(f5, "pids.max"), "w") as f:
        f.write("42\n")
    with open(os.path.join(f5, "pids.current"), "w") as f:
        f.write("1\n")
    os.makedirs(os.path.join(f5, "child"), exist_ok=True)
    with open(os.path.join(f5, "child", "cgroup.procs"), "w") as f:
        f.write("12345\n")
    rc5, out5 = run(["sh", rcw, os.devnull, "true"], env=envw(BT_CGROUP=f5))
    check("run-contained.sh: a cgroup in use only below it is refused, its limit left as it was (R59-F1)", rc5 == 9
          and "in it or in a cgroup below it" in out5 and open(os.path.join(f5, "pids.max")).read() == "42\n", f"rc {rc5}: {out5!r}")
    f6 = os.path.join(fake, "f6")  # R59-F1: after the run, one left only below it
    rc6, out6 = run(["sh", rcw, os.devnull, "sh", "-c", 'echo 1 > "$0/pids.current"; : > "$0/cgroup.procs"', f6],
                    env=envw(BT_CGROUP=f6))
    check("run-contained.sh: a process left only below it is 9 (R59-F1)", rc6 == 9 and "left=1" in out6, f"rc {rc6}: {out6!r}")
    f7 = os.path.join(fake, "f7")  # R61-F1: a count that drops a moment after the run is not a process left
    shim7 = os.path.join(fake, "countshim")  # R64-F1: no timing; once the command has run, the first count read is
    os.makedirs(shim7, exist_ok=True)       # 1 and every later one 0, and each is counted
    with open(os.path.join(shim7, "cat"), "w") as f:
        f.write('#!/bin/sh\n'
                'case $1 in */pids.current) if [ -e "$BT_RAN" ]; then\n'
                '  echo x >> "$BT_READS"; if [ "$(/bin/cat "$BT_READS" | /usr/bin/wc -l)" -eq 1 ]; then echo 1; else echo 0; fi\n'
                '  exit 0; fi ;; esac\n'
                'exec /bin/cat "$@"\n')
    os.chmod(os.path.join(shim7, "cat"), 0o755)
    ran7, reads7 = os.path.join(fake, "ran7"), os.path.join(fake, "reads7")
    rc7, out7 = run(["sh", rcw, os.devnull, "sh", "-c", ': > "$0"; : > "$1/cgroup.procs"; exit 7', ran7, f7],  # as the
                    env=envw(BT_CGROUP=f7, BT_RAN=ran7, BT_READS=reads7, PATH=f"{shim7}:/usr/bin:/bin"))
    nreads7 = len(open(reads7).read().splitlines()) if os.path.exists(reads7) else 0
    check("run-contained.sh: a count that drops within the grace period gives the command's status (R61-F1, R64-F1)",
          rc7 == 7 and "left=0" in out7 and "LEFT RUNNING" not in out7 and nreads7 >= 2, f"rc {rc7}, {nreads7} reads: {out7!r}")
    f8 = os.path.join(fake, "f8")  # R62-F1: a process list it cannot read while it waits for the count is 9
    shim8 = os.path.join(fake, "catshim")  # R63-F1: no timing; a cat that fails exactly one read, the one meant
    os.makedirs(shim8, exist_ok=True)
    with open(os.path.join(shim8, "cat"), "w") as f:  # while the flag exists: the list's read fails once, the
        f.write('#!/bin/sh\n'  # flag goes, and the count is 0 for every later read
                'case $1 in */cgroup.procs) if [ -e "$BT_ONCE" ]; then\n'
                '  /bin/rm -f "$BT_ONCE"; echo 0 > "${1%/cgroup.procs}/pids.current"\n'
                '  echo "cat: $1: Input/output error" >&2; exit 1; fi ;; esac\n'
                'exec /bin/cat "$@"\n')
    os.chmod(os.path.join(shim8, "cat"), 0o755)
    once = os.path.join(fake, "once")
    rc8, out8 = run(["sh", rcw, os.devnull, "sh", "-c", 'echo 1 > "$0/pids.current"; : > "$1"', f8, once],
                    env=envw(BT_CGROUP=f8, BT_ONCE=once, PATH=f"{shim8}:/usr/bin:/bin"))
    check("run-contained.sh: a process list it cannot read while it waits is 9 (R62-F1, R63-F1)",
          rc8 == 9 and "NOT RUN CONTAINED" in out8 and not os.path.exists(once), f"rc {rc8}: {out8!r}")
    check("run-contained.sh: a cgroup in use is refused, its limit left as it was (R58-F1)", rc4 == 9
          and "holds processes already" in out4 and open(os.path.join(f4, "pids.max")).read() == "42\n", f"rc {rc4}: {out4!r}")
# --- round 72: a recipe not found, or found twice, stops the gate with its summary, exit 1
got72 = []
for case, edit in (("missing", lambda s: s.replace("import prctl_shim as shim", "import prctl_shim  as shim")),
                   ("twice", lambda s: s + "\n```sh\n# $S/hide.sh [-n] \n```\n")):
    mt = os.path.join(WORK, f"tree72-{case}")
    msk = os.path.join(mt, "break-test-20261006T054659Z-1-001", "break-test")
    if not os.path.exists(msk):
        shutil.copytree(SK, msk)
    pr = os.path.join(msk, "references", "contract-recipes.md")
    with open(pr, encoding="utf-8") as f:
        body = f.read()
    with open(pr, "w", encoding="utf-8") as f:
        f.write(edit(body))
    rc, out = run(["/usr/bin/python3", "-I", os.path.abspath(sys.argv[0]), mt, os.path.join(WORK, f"work72-{case}")],
                  timeout=300)
    last = out.splitlines()[-1] if out else ""
    got72.append((case, rc, last, "Traceback" in out))
got73 = []
for case, edited, edit in (  # R73-F1: no history heading (and a broken marker, to stop early); no frontmatter (the class)
        ("nohist", ("references/history.md", "references/contract-recipes.md"),
         lambda s: s.replace("## What #179's break tests taught", "## Gone").replace("import prctl_shim as shim", "x")),
        ("nofm", ("SKILL.md",), lambda s: s.replace("---", "", 2))):
    mt = os.path.join(WORK, f"tree73-{case}")
    msk = os.path.join(mt, "break-test-20261006T054659Z-1-001", "break-test")
    if not os.path.exists(msk):
        shutil.copytree(SK, msk)
    for name in edited:
        body = read_text(os.path.join(msk, name))
        write_text(os.path.join(msk, name), edit(body))
    rc, out = run(["/usr/bin/python3", "-I", os.path.abspath(sys.argv[0]), mt, os.path.join(WORK, f"work73-{case}")],
                  timeout=300)
    got73.append((case, rc, out.splitlines()[-1] if out else "", out))
check("gate: no history heading is a FAIL, not an error, and the summary follows (R73-F1)",
      None if not PANDOC else got73[0][1] == 1 and "CHECK history table: there, a header, its separator and rows, two columns "
      "each: FAIL" in got73[0][3] and got73[0][2].startswith("GATE: ") and "Traceback" not in got73[0][3],
      NO_PANDOC if not PANDOC else str(got73[0][:3]))
check("gate: an error it did not expect is a FAIL, with the summary, exit 1 (R73-F1)",
      got73[1][1] == 1 and "CHECK gate: ran to its end: FAIL" in got73[1][3]
      and got73[1][2].endswith("(stopped: the gate itself failed)"), str(got73[1][:3]))
wf = os.path.join(WORK, "work-is-a-file")  # R74-F1: WORK an existing regular file, an error in the setup itself
with open(wf, "w") as f:
    f.write("x\n")
rc74, out74 = run(["/usr/bin/python3", "-I", os.path.abspath(sys.argv[0]), TREE, wf], timeout=120)
check("gate: an error in its own setup is a FAIL, with the summary, exit 1 (R74-F1)", rc74 == 1
      and "CHECK gate: ran to its end: FAIL FileExistsError" in out74
      and out74.splitlines()[-1].endswith("(stopped: the gate itself failed)"), repr(out74[-200:]))
mark_to = os.path.join(WORK, "timeout-marker")  # Codex P2: a timed-out command's descendants end with it
t0 = time.time()
rc_to, out_to = run(["sh", "-c", '(sleep 2; echo done > "$0") & sleep 100', mark_to], timeout=1)
time.sleep(2.5)
check("gate: a command that times out is stopped with its descendants (Codex P2)",
      (rc_to, out_to) == (124, "timed out") and time.time() - t0 < 8 and not os.path.exists(mark_to),
      f"{rc_to} {out_to!r}, marker {'written' if os.path.exists(mark_to) else 'not written'}")
seen31 = run(["git", "-C", "/", "config", "--list", "--show-origin", "--name-only"])[1]  # every scope (BT34-H4)
check("gate: nothing of the caller's git reaches its fixtures, and its home is its own (BT31-H1, H2, H3)", os.environ["HOME"].startswith(WORK + "/") and [k for k in os.environ if k.startswith("GIT_")] == ["GIT_CONFIG_NOSYSTEM"] and "XDG_CONFIG_HOME" not in os.environ
      and {l.split("\t")[0] for l in seen31.splitlines()} == {"file:" + os.path.join(os.environ["HOME"], ".gitconfig")}, seen31)
plain31 = os.path.join(WORK, "plain31")
os.makedirs(plain31, exist_ok=True)
end31 = run(["sh", rcw, os.devnull, "true"], env=envw(BT_CGROUP=os.path.join(plain31, "btgate"))) if os.path.exists(rcw) and shutil_which("flock") else None
check("run-contained.sh: where the cgroup cannot count processes it is 9, and nothing that it made stays (BT31-H9)", None if end31 is None else end31[0] == 9 and "that counts processes" in end31[1] and os.listdir(plain31) == [], "no flock here" if end31 is None else str(end31))
log31 = os.path.join(plain31, "log")
os.makedirs(log31, exist_ok=True)
for f, v in (("pids.max", ""), ("pids.current", "0\n"), ("cgroup.procs", "")):
    with open(os.path.join(log31, f), "w") as fh:
        fh.write(v)
log31s = [run([sh, rcw, os.path.join(plain31, "no-such-directory", "log"), "touch", os.path.join(plain31, "ran")], env=envw(BT_CGROUP=log31)) for sh in dict.fromkeys(filter(None, (shutil_which("dash"), shutil_which("bash"))))] if end31 else []
check("run-contained.sh: a LOG it cannot write is 9, said as such, and CMD never runs (BT31-H9)", None if not log31s else all(rc == 9 and "NOT RUN CONTAINED: cannot write " in out for rc, out in log31s) and not os.path.exists(os.path.join(plain31, "ran")), str(log31s) if log31s else "no flock here")
src34 = read_text(os.path.abspath(sys.argv[0]))
harness34 = os.path.join(plain31, "ended.py")
write_text(harness34, "import os, signal, subprocess, sys, time\nresults, CHECKED = [], []\nWORK = os.getcwd()\nsys.argv = sys.argv[:1]\n" + "".join(re.search(r"\ndef %s\(.*?\n\n\n" % f, src34, re.S).group(0) for f in ("check", "finish", "crashed", "own_cgroup", "ancestors", "others_left", "run", "ended"))
           + "sys.excepthook = crashed\nrun(['sh', '-c', 'echo $$ > pid34; exec sleep 60'])\n")
def end34(argv, ready, env=None):  # (exit status, output) of argv, in a group of its own that gets a SIGTERM once the file ready has a line
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, cwd=plain31, start_new_session=True, encoding="utf-8", errors="replace")
    for _ in range(300):
        if os.path.exists(ready) and read_text(ready).endswith("\n"):
            break
        time.sleep(0.1)
    os.killpg(p.pid, signal.SIGTERM)
    try:
        return p.returncode, p.communicate(timeout=30)[0], p.returncode
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9)
        return None, p.communicate()[0], None
pid34 = os.path.join(plain31, "pid34")
a34 = end34(["/usr/bin/python3", "-I", harness34], pid34)
time.sleep(0.2)
runs34 = os.path.exists(pid34) and os.path.exists("/proc/" + read_text(pid34).strip()) and "sleep" in read_text("/proc/" + read_text(pid34).strip() + "/cmdline")
write_text(os.path.join(log31, "cgroup.procs"), ""); write_text(os.path.join(log31, "pids.current"), "0\n")
b34 = end34(["sh", rcw, os.devnull, "sh", "-c", ': > "$0/cgroup.procs"; trap "exit 5" TERM; echo r > "$0/ready"; sleep 30 & wait', log31], os.path.join(log31, "ready"), env=envw(BT_CGROUP=log31)) if end31 else None
check("gate: ended from outside, it ends its command and gives the summary, and the wrapper still reports (BT34-H1)", a34[2] == 1 and "GATE: 0 PASS, 1 FAIL" in a34[1] and "signal 15" in a34[1] and not runs34 and (b34 is None or (b34[2] == 5 and "rc=5 left=0" in b34[1])), f"{a34} {runs34} {b34}")
long_cg = "/sys/fs/cgroup/pids/" + "r80" * 100  # R80-F2: a lock file name too long to make (ENAMETOOLONG)
got80 = []
for sh80 in ("dash", "bash"):
    if shutil_which(sh80):
        got80.append((sh80,) + run([sh80, rcw, os.devnull, "true"], env=envw(BT_CGROUP=long_cg)))
check("run-contained.sh: a lock it cannot open is 9, NOT RUN CONTAINED, under dash and bash (R80-F2)",
      len(got80) >= 1 and all(rc == 9 and "NOT RUN CONTAINED: cannot open the lock" in out for _, rc, out in got80)
      if os.path.exists(rcw) else None, str(got80) if os.path.exists(rcw) else "not in this tree")
d80 = os.path.join(WORK, "r80f3")  # R80-F3: a setup that fails stops the namespace run, NOT PROBED
os.makedirs(os.path.join(d80, "shim"), exist_ok=True)
for tool, body in (("chown", 'echo "chown: refused" >&2; exit 1'), ("unshare", "echo REACHED-UNSHARE; exit 0")):
    with open(os.path.join(d80, "shim", tool), "w") as f:
        f.write(f"#!/bin/sh\n{body}\n")
    os.chmod(os.path.join(d80, "shim", tool), 0o755)
os.makedirs(os.path.join(d80, "s"), exist_ok=True)  # there, so the failure is chown's
rc80, out80 = shell("sh", "sh ns_check.sh", env=envw(S=os.path.join(d80, "s"), PATH=os.path.join(d80, "shim") + ":" + os.environ["PATH"]))
check("namespace run: a setup that fails is NOT PROBED, exit 4, and runs nothing after it (R80-F3)",
      rc80 == 4 and "chown: refused" in out80 and "NOT PROBED: cannot make" in out80 and "REACHED" not in out80
      and "as are an empty path and a setup that failed" in " ".join(text["recipes"].split()),
      f"rc {rc80}: {out80!r}")
CONTAINED = [  # Codex P2, run contained: (name, command, under a waiting parent shell, its judge on (rc, log))
    ("gate: a timed-out command that left its session stops the gate, run contained (Codex P2)",
     "setsid sleep 30 & sleep 100", False,
     lambda rc, log: "CHECK gate: a command that timed out left nothing running: FAIL" in log
     and log.rstrip().endswith("(stopped: a timed-out command left processes)") and rc == 9),
    ("gate: a timed-out command that moved into a cgroup below the gate's stops it too, run contained (Codex on e8a8dd1)",
     """mkdir "$BT_IN_CGROUP/below" && setsid sh -c 'echo $$ > "$BT_IN_CGROUP/below/cgroup.procs" && exec sleep 30' & sleep 100""", False,
     lambda rc, log: "CHECK gate: a command that timed out left nothing running: FAIL" in log
     and log.rstrip().endswith("(stopped: a timed-out command left processes)") and rc == 9),
    ("gate: its own parents in the cgroup are not leftovers of a timed-out command (Codex P2, uid run)",
     "sleep 100", True,
     lambda rc, log: rc == 0 and "left nothing running" not in log and "(124, 'timed out')" in log)]


CONTAINED_CAN_RUN = ROOT and os.path.exists(rcw) and "BT_CGROUP" in open(rcw).read()
CONTAINED_NEEDS = "needs root with CAP_SYS_ADMIN and the kept run-contained.sh"


def contained_checks(cgroot):  # R77-F1, R77-F2: one (name, ok, detail) for every CONTAINED check, whatever is missing
    if not CONTAINED_CAN_RUN:
        return [(n, None, CONTAINED_NEEDS) for n, *_ in CONTAINED]
    src = open(os.path.abspath(sys.argv[0]), encoding="utf-8").read()  # the gate's own run() and helpers, in a cgroup of their own
    parts = [re.search(r"\ndef %s\(.*?\n\n\n" % n, src, re.S).group(0) for n in
             ("check", "finish", "own_cgroup", "ancestors", "others_left", "run")]
    out = []
    for i, (name, cmd, wrap, judge) in enumerate(CONTAINED):
        harness = os.path.join(WORK, f"timeout-harness-{i}.py")
        with open(harness, "w") as f:
            f.write("import os, subprocess, sys, time\nresults, CHECKED = [], []\nWORK = os.getcwd()\n" + "".join(parts) +
                    f"print(run(['sh', '-c', {cmd!r}], timeout=1))\n")
        cgs = os.path.join(cgroot, f"rc-selftest-{os.getpid()}-{os.urandom(4).hex()}")  # BT8-H1: not named btgate
        try:
            os.mkdir(cgs)  # fails if it exists: never a cgroup this check did not make
        except OSError as error:
            out.append((name, None, f"no cgroup of its own: {error}"))
            continue
        argv = ["/usr/bin/python3", "-I", harness]
        if wrap:  # BT8-H6: two parents in the same cgroup that wait for the gate, so one level is not enough
            argv = ["sh", "-c", 'sh -c \'"$@"; exit $?\' sh "$@"; exit $?', "sh"] + argv
        logp = os.path.join(WORK, f"timeout-harness-{i}.log")
        said = ""
        try:  # BT8-H4: a cgroup made but not usable, or a wrapper that refused before its log, is NOT PROBED, not a crash
            rc_s, said = run(["sh", rcw, logp] + argv, env=envw(BT_CGROUP=cgs), timeout=60)
            for d, _, _ in os.walk(cgs):
                for q in open(os.path.join(d, "cgroup.procs")).read().split():
                    os.kill(int(q), 9)  # what the harness left, in the cgroup made here or below it
            for _ in range(50):
                if open(os.path.join(cgs, "pids.current")).read().strip() == "0":
                    break
                time.sleep(0.1)
            log = open(logp).read()
        except OSError as error:
            out.append((name, None, f"not run contained in {cgs}: {error}; the wrapper said {said[-200:]!r}"))
            continue
        finally:
            for d, _, _ in list(os.walk(cgs, topdown=False)):
                try:
                    os.rmdir(d)
                except OSError:
                    pass
        out.append((name, judge(rc_s, log), f"rc {rc_s}: {log[-200:]!r}"))
    return out


for name, ok, detail in contained_checks("/sys/fs/cgroup/pids"):
    check(name, ok, detail)
nocg_root = os.path.join(WORK, "no-cgroup-hierarchy-here")
nocg = contained_checks(nocg_root)
check("gate: each contained timeout check is recorded, NOT PROBED with its reason when it cannot run (R77-F1, R77-F2)",
      [n for n, *_ in nocg] == [n for n, *_ in CONTAINED] and all(ok is None for _, ok, _ in nocg)
      and all(d.startswith("no cgroup of its own: [Errno 2] ") and f"'{nocg_root}/rc-selftest-" in d
              if CONTAINED_CAN_RUN else d == CONTAINED_NEEDS for _, _, d in nocg), str(nocg))  # R78-F1: the reason too
plain_root = os.path.join(WORK, "a-plain-directory")  # BT8-H4: a cgroup root that exists and is not one
os.makedirs(plain_root, exist_ok=True)
plain = contained_checks(plain_root)
check("gate: a cgroup it makes but cannot use is NOT PROBED for each contained check, with the reason (BT8-H4)",
      [n for n, *_ in plain] == [n for n, *_ in CONTAINED] and all(ok is None for _, ok, _ in plain)
      and all(f"not run contained in {plain_root}/rc-selftest-" in d and "NOT RUN CONTAINED: no cgroup at" in d
              if CONTAINED_CAN_RUN else d == CONTAINED_NEEDS for _, _, d in plain), str(plain))
NAME_NOCG = "gate: a btgate cgroup a namespace hides is no cgroup, so a timeout cannot stop the gate on it (the no-cgroup run)"
if not ROOT or own_cgroup() is None:
    check(NAME_NOCG, None, "needs root with CAP_SYS_ADMIN and a cgroup it runs in (run contained, BT_IN_CGROUP)")
else:  # the gate's own own_cgroup(), in a mount namespace whose /sys/fs/cgroup is an empty tmpfs
    src_oc = re.search(r"\ndef own_cgroup\(.*?\n\n\n", open(os.path.abspath(sys.argv[0]), encoding="utf-8").read(), re.S).group(0)
    rc_n, out_n = run(["unshare", "-m", "sh", "-c", 'mount -t tmpfs none /sys/fs/cgroup && exec "$@"', "sh",
                       "/usr/bin/python3", "-I", "-c", "import os\n" + src_oc + "print(own_cgroup())"])
    check(NAME_NOCG, (rc_n, out_n) == (0, "None"), f"{rc_n} {out_n!r}")
check("gate: a recipe not found once stops it, its summary printed, exit 1 (R72-F1)",
      all(rc == 1 and last.startswith("GATE: ") and last.endswith("(stopped: a recipe not found once)") and not tb
          for _, rc, last, tb in got72), str(got72))
check("hide.sh: nothing left mounted here", open("/proc/self/mountinfo").read().count(" overlay ") == overlays_before
      and os.stat("/usr/bin").st_dev == HOST_DEV and run(["factor", "6"])[1] == "6: 2 3")

NAME_ENVI = "gate: started with env -i in the default btgate cgroup, it still finds it (the env -i run of BT8-H1's fix)"
here = own_cgroup()
if not here or not os.path.basename(here).startswith("btgate") or "/sys/fs/cgroup/pids/" not in here:
    check(NAME_ENVI, None, f"not run contained in a btgate cgroup on /sys/fs/cgroup/pids ({here})")
else:  # the gate's own own_cgroup(), with no environment at all: BT_IN_CGROUP gone
    src_oc = re.search(r"\ndef own_cgroup\(.*?\n\n\n", open(os.path.abspath(sys.argv[0]), encoding="utf-8").read(), re.S).group(0)
    rc_e, out_e = run(["env", "-i", "/usr/bin/python3", "-I", "-c", "import os\n" + src_oc + "print(own_cgroup())"])
    check(NAME_ENVI, (rc_e, out_e) == (0, here), f"{rc_e} {out_e!r}, want {here!r}")
NAME_H7 = "run-contained.sh: a second run on a cgroup a run holds is refused, and the first's result is its own (BT8-H7)"
NAME_H8 = "run-contained.sh: a count left by tasks exited and not reaped is said so, not as a process running (BT8-H8)"
cg7 = f"/sys/fs/cgroup/pids/rc-selftest-{os.getpid()}-{os.urandom(4).hex()}"
cg8 = f"/sys/fs/cgroup/pids/rc-selftest-{os.getpid()}-{os.urandom(4).hex()}"
h78 = CONTAINED_NEEDS
if CONTAINED_CAN_RUN:
    try:  # BT8-H4, the class: cgroups of its own, or NOT PROBED with the reason
        os.mkdir(cg7)
        try:
            os.mkdir(cg8)
        except OSError:
            os.rmdir(cg7)
            raise
        h78 = None
    except OSError as error:
        h78 = f"no cgroup of its own: {error}"
if h78:
    check(NAME_H7, None, h78)
    check(NAME_H8, None, h78)
else:
    d7 = os.path.join(WORK, "bt8h7")
    os.makedirs(os.path.join(d7, "shim"), exist_ok=True)
    fifo, ready = os.path.join(d7, "fifo"), os.path.join(d7, "ready")
    for f in (fifo, ready):
        if os.path.lexists(f):
            os.unlink(f)
    os.mkfifo(fifo)
    with open(os.path.join(d7, "shim", "mktemp"), "w") as f:  # run A waits here, past its checks, until B has tried
        f.write(f'#!/bin/sh\n: > {shlex.quote(ready)}\ncat {shlex.quote(fifo)} > /dev/null\nexec /usr/bin/mktemp "$@"\n')
    os.chmod(os.path.join(d7, "shim", "mktemp"), 0o755)
    a7 = subprocess.Popen(["sh", rcw, os.path.join(d7, "a.log"), "true"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="surrogateescape", stdin=subprocess.DEVNULL, start_new_session=True,
                          env=envw(BT_CGROUP=cg7, PATH=os.path.join(d7, "shim") + ":" + os.environ["PATH"]))
    for _ in range(300):
        if os.path.exists(ready) or a7.poll() is not None:
            break
        time.sleep(0.05)
    rc_b, out_b = run(["sh", rcw, os.path.join(d7, "b.log"), "sleep", "3"], env=envw(BT_CGROUP=cg7), timeout=30)
    if os.path.exists(ready):
        with open(fifo, "w") as f:
            f.write("go\n")
    out_a = a7.communicate(timeout=60)[0]
    for q in open(os.path.join(cg7, "cgroup.procs")).read().split():
        os.kill(int(q), 9)  # B's sleep, had B run anyway
    for _ in range(50):
        if open(os.path.join(cg7, "pids.current")).read().strip() == "0":
            break
        time.sleep(0.1)
    os.rmdir(cg7)
    check(NAME_H7, os.path.exists(ready) and rc_b == 9 and "is in use by another run" in out_b
          and a7.returncode == 0 and "rc=0 left=0" in out_a, f"B: {rc_b} {out_b!r}; A: {a7.returncode} {out_a!r}")
    init8 = os.path.join(WORK, "bt8h8-init.py")
    with open(init8, "w") as f:  # a PID 1 that waits only for its own child: the orphan that exits stays unreaped
        f.write("import os, sys\npid = os.fork()\nif pid == 0:\n    os.execvp('sh', ['sh', sys.argv[1], os.devnull, "
                "'sh', '-c', '(sleep 0.2 &); sleep 1; exit 0'])\n_, st = os.waitpid(pid, 0)\n"
                "print('exit', os.waitstatus_to_exitcode(st))\n")
    rc8, out8 = run(["unshare", "-pf", "--mount-proc", "/usr/bin/python3", "-I", init8, rcw], env=envw(BT_CGROUP=cg8), timeout=60)
    try:
        os.rmdir(cg8)
    except OSError as error:
        out8 += f" (cleanup: {error})"
    check(NAME_H8, "COUNTED, NOT LISTED: 1 task(s)" in out8 and "LEFT RUNNING" not in out8 and out8.endswith("exit 9"),
          f"{rc8} {out8!r}")


def written_in(src):  # BT34-H5: is there a check of that name in the source: a text, or an f-string, whose own letters are most of
    texts, tree = set(), ast.parse(src)  # the row's name (its head can be a loop's, and what stands in braces is not known)
    no = {id(m) for n in ast.walk(tree) for o in ([n.left] + n.comparators if isinstance(n, ast.Compare) else n.args[1:] if isinstance(n, ast.Call)
          and isinstance(n.func, ast.Name) and n.func.id == "check" else []) for m in ast.walk(o)}  # BT35-H8: nor what a check only compares or says
    for n in ast.walk(tree):
        if id(n) in no:
            continue
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            texts.add((n.value,))
        elif isinstance(n, ast.JoinedStr):
            texts.add(tuple(p.value for p in n.values if isinstance(p, ast.Constant)))
    found = [(sum(map(len, t)), re.compile(".*".join(map(re.escape, t)), re.S)) for t in texts]
    return lambda row: any(2 * k > len(row) >= k and f.search(row) for k, f in found)


def reconcile(rows, names, skipped, written=lambda row: True):  # BT8-H5, R82-F1: (row, the record it gets) for each row no check printed; every
    out = []  # row is one concrete name, each shell's own, so a variant skipped is never covered by another that ran
    for row in rows:
        if row in names:
            continue
        head = row[:row.index(": ") + 2] if ": " in row else row
        why = [(h, r) for h, r in skipped if h == head and written(row)]
        out.append((row, [(row, r) for _, r in why] or None))
    return out


def parse_inventory(md):  # R84-F1, R85-F1/F2, R91: the inventory's one table (read_table), its header | Check | Found |
    _, rows, bad = read_table(md, header=["Check", "Found"])
    return [r[0] for r in rows or []], bad


NAME_I84 = "gate: the inventory is read whatever a row's spacing, and a row of another shape is refused (R84-F1)"
NAME_I85 = ("gate: an inventory row with no outer pipe, after the table or in it, no separator, an extra pipe or another "
            "header is refused (R85-F1, R85-F2)")
if not PANDOC:
    check(NAME_I84, None, NO_PANDOC)
    check(NAME_I85, None, NO_PANDOC)
else:
    inv_test = parse_inventory("| Check | Found |\n|---|---|\n| a: x | R1 |\n|a: x|R2|\n|  b: y  |   R3   |\n| c | d | e |\n")
    check(NAME_I84, inv_test == (["a: x", "a: x", "b: y"], [(6, "| c | d | e |")]), str(inv_test))
    T85 = "| Check | Found |\n|---|---|\n| a: x | R1 |\n"  # R85-F1, R85-F2: each of these is refused, by its line
    bad85 = [parse_inventory(t)[1] for t in (T85 + "a: x | dup |\n", T85 + "\na: x | dup |\n", T85.replace("|---|---|\n", ""),
                                            T85.replace("| a: x | R1 |", "|| a: x | R1 |"), T85.replace("| a: x | R1 |", "| a: x | R1 ||"),
                                            T85.replace("| Check | Found |", "| Name | Found |"))]
    check(NAME_I85, all(bad85) and parse_inventory(T85) == (["a: x"], []), str(bad85))
ID88 = re.compile(r"\(([^()]*\b(?:R\d+(?:-P\d+)?-F\d+[a-z]?|BT\d+-H\d+[a-z]?|BT-\d+|H\d+[a-z]?|Codex P\d+|FB\d*-F\d+)\b[^()]*)\)\s*$")  # R88-F3,
# R89-F2: a kept one, a letter suffix (BT2-H9b) included


def static_names(path):  # R89-F3: every check name the gate's own source gives, run or not: a literal, a NAME_ constant,
    import ast           # or an f-string over {sh} alone (bash, sh); others are counted, not known
    tree = ast.parse(open(path, encoding="utf-8").read())  # R93-F5
    consts = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
              and isinstance(n.value.value, str) for t in n.targets if isinstance(t, ast.Name)}
    known, other = set(), 0
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "check" and node.args):
            continue
        a = node.args[0]
        if isinstance(a, ast.Constant) and isinstance(a.value, str):
            known.add(a.value)
        elif isinstance(a, ast.Name) and a.id in consts:
            known.add(consts[a.id])
        elif isinstance(a, ast.JoinedStr) and all(isinstance(v, ast.Constant) or (isinstance(v, ast.FormattedValue)
                                                   and isinstance(v.value, ast.Name) and v.value.id == "sh") for v in a.values):
            for sh_ in ("bash", "sh"):
                known.add("".join(v.value if isinstance(v, ast.Constant) else sh_ for v in a.values))
        else:
            other += 1
    return known, other


st89 = static_names(os.path.abspath(sys.argv[0]))[0]
check("gate: the names from its own source include a skipped block's, and a suffixed identifier counts (R89-F2, R89-F3)",
      "hide.sh [sh]: a builtin's file hidden (H10)" in st89 and "run-contained.sh: a process left only below it is 9 (R59-F1)"
      in st89 and bool(ID88.search("x (BT2-H9b)")) and bool(ID88.search("x (BT2-H9a, BT3-H4)")), f"{len(st89)} names")
inv_path = os.path.join(TREE, "research", "2026-12-20-pr5-break-test-gate", "inventory.md")
NAME_INV = "gate: every inventory row printed a record, PASS, FAIL or NOT PROBED with its reason (BT8-H5)"
NAME_WHY = "gate: every NOT PROBED record says why (R79-F1)"
NAME_LIST = "gate: every check named by a finding is in the inventory, and its count is the rows' (R88-F3)"


def has_reason(x):  # R81-F1: None is no reason (str(None) is "None"), nor is an empty or blank text
    return x is not None and bool(str(x).strip())


def unreasoned(records):  # R79-F1: the NOT PROBED records with no reason
    return [n for n, ok, d in records if ok is None and not has_reason(d)]


def skip_detail(reason):  # R80-F1: a skipped block's reason, checked before its prefix: none stays empty
    return f"not run: {reason}" if has_reason(reason) else ""


why_test = unreasoned([("a", None, NOT_ROOT), ("b", None, ""), ("c", None, "  "), ("d", True, ""), ("e", False, ""),
                       ("f", None, None)])  # R81-F1: None too
check("gate: a NOT PROBED record with no reason is found, one with a reason is not (R79-F1)", why_test == ["b", "c", "f"],
      str(why_test))
via_skip = unreasoned([(n, None, skip_detail(r)) for n, r in (("x", ""), ("y", "   "), ("z", NOT_ROOT), ("w", None))])
check("gate: a skipped block's empty reason stays empty through its prefix, and is found (R80-F1)",
      via_skip == ["x", "y", "w"], str(via_skip))  # R81-F1: a reason of None, as "not run: None", passed before
gone34 = reconcile(["h: a check that is there (A)", "h: a check that is gone (B)"], [], [("h: ", NOT_ROOT)], written_in('check("h: a check that is there (A)", "h: a check that is gone (B)" in x, "h: a check that is gone (B)")'))
check("gate: a row of a skipped block whose check is gone from the source is a FAIL, not NOT PROBED (BT34-H5)", [bool(w) for _, w in gone34] == [True, False], str(gone34))
rec_test = reconcile(["a: x (A)", "h [bash]: y (B)", "h [sh]: y (B)", "q: w (D)"], ["a: x (A)", "h [bash]: y (B)"],
                     [("h [sh]: ", NOT_ROOT)])  # R82-F1: one shell's run, the other's skipped
check("gate: the inventory reconciliation finds a row with no record, and one a skipped block covers (BT8-H5)",
      rec_test == [("h [sh]: y (B)", [("h [sh]: y (B)", NOT_ROOT)]), ("q: w (D)", None)], str(rec_test))
NAME_ONE = "gate: every inventory row names one check, no placeholder (R82-F1)"
if not os.path.exists(inv_path) or not PANDOC:
    for name in (NAME_ONE, NAME_INV):
        check(name, None, "no inventory.md in this tree" if PANDOC else NO_PANDOC)
else:
    all_rows, bad_rows = parse_inventory(read_text(inv_path))  # R83-F1: every row, these two included
    rows = [r for r in all_rows if r not in (NAME_INV, NAME_WHY, NAME_LIST)]  # reconciled: not these, which print after it

    def rows_ok(rs):  # R82-F1, R83-F1: one concrete check per row, none twice
        return not any("<" in r and ">" in r for r in rs) and len(set(rs)) == len(rs)
    dup_test = [rows_ok(all_rows + [n]) for n in (NAME_INV, NAME_WHY, NAME_LIST)] + [rows_ok(["a: x", "b: y"])]
    check(NAME_ONE, rows_ok(all_rows) and not bad_rows
          and dup_test == [False, False, False, True], f"{[r for r in all_rows if '<' in r and '>' in r]}; "
          f"twice: {sorted({r for r in all_rows if all_rows.count(r) > 1})}; a second NAME_INV, NAME_WHY row: {dup_test}; "
          f"not rows of the table: {bad_rows}")
    missing = reconcile(rows, [n for n, _, _ in CHECKED], SKIPPED, written_in(read_text(os.path.abspath(sys.argv[0]))))
    for row, records in missing:
        for name, reason in records or []:
            check(name, None, skip_detail(reason))
    check(NAME_INV, len(rows) > 0 and all(records for _, records in missing),
          f"{len(rows)} rows; no record and no skipped block: {[r for r, rec in missing if not rec]}")
if not os.path.exists(inv_path) or not PANDOC:
    check(NAME_LIST, None, "no inventory.md in this tree" if PANDOC else NO_PANDOC)
else:
    declared = re.findall(r"^(\d+) checks\.$", read_text(inv_path), re.M)
    static, dynamic = static_names(os.path.abspath(sys.argv[0]))
    unlisted = sorted({n for n in {n for n, _, _ in CHECKED} | static if ID88.search(n) and n not in all_rows})
    check(NAME_LIST,
          not unlisted and declared == [str(len(all_rows))], f"not listed: {unlisted}; declared {declared}, rows {len(all_rows)}; "
          f"{len(static)} names from the source, {dynamic} built at run time")
no_why = unreasoned(CHECKED)  # every record of this run, the inventory's NOT PROBED ones above included
check(NAME_WHY, no_why == [], f"{sum(ok is None for _, ok, _ in CHECKED)} NOT PROBED; with no reason: {no_why}")

finish()
