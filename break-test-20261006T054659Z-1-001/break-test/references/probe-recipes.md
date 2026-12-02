# Probe recipes

<!-- Modified by Fetchproof on 2026-10-20: the kit's old name, Research-Kit, is Fetchproof here, as are the paths and variables that spelled it (ADR-0186). Received baseline: StepenkoAnatoli/SkillsMDs at 3f2d2fc. -->

Shell recipes. Those before "Pinning the commit under test" were run, as written here, during the skill's first complete run (MoonAliza, Linux container, 2026-10-03), except two parts changed on 2026-12-02 after a review: the session layout's install line, and the offline probe's control, which now stops the run when the network is reachable. The three after it are generalized from the second run's scripts (Holdshort, 2026-12-01 and -02); each was run as written in a Linux container on 2026-12-02, as a smoke test, not against every edge case: the pinning recipe against a live pull request and with its API answers made to fail or differ; the shim and its check with tests started directly and through `make`, a child or a re-executed process started with `-S` (named: not performed; not named: not claimed), a failing test under `set -e`, the neutral shim and a shim that kept an API; the recorder record-only and with its log unwritable; the namespace mode as root and as an unprivileged user, a second run, a test command that does not exist, the namespace refused, and the group check with and without the init's own session. Adapt names and runners to the project; keep the shape. `$S` is one absolute scratch directory outside the checkout that holds every throwaway clone, cache and log.

## Session layout

```sh
S=/path/to/scratch; mkdir -p "$S/tmp" "$S/logs"
export TMPDIR="$S/tmp"                      # tests that use the OS temp dir stay inside the scratch area
git clone -q /path/to/checkout "$S/clone-probe"     # probes
git clone -q /path/to/checkout "$S/clone-node22"    # a second toolchain
git clone -q -c core.autocrlf=true /path/to/checkout "$S/clone-autocrlf"
```

Each clone gets its own install, with its cache under `$S` (`npm_config_cache="$S/npm-cache" npm ci` in the clone). The first run linked the checkout's `node_modules` into a clone instead; a link lets a probe or an install script write into the user's checkout, and lets a clean-checkout probe pass on the checkout's state, so it is not used.

## The declared toolchain, installed session-locally

When the declared version is not on the machine and a version manager is available, install into a directory under `$S` and put it first on `PATH` for the run only. Nothing global changes.

```sh
export NVM_DIR="$S/nvm"; mkdir -p "$NVM_DIR"; . /path/to/nvm.sh
nvm install 24.21.0                              # the version in .node-version
export PATH="$NVM_DIR/versions/node/v24.21.0/bin:$PATH"
```

Record in the report that the environment lacked the version and that it was installed for the run.

## A gate script

One script runs the gate and leaves a per-step log and exit code, so the same command serves baseline, probes and the final check.

```sh
step() { name=$1; shift; printf '### %s: %s\n' "$name" "$*" | tee -a "$L/gate.log"
  "$@" > "$L/$name.log" 2>&1; rc=$?; printf '### %s rc=%s\n' "$name" "$rc" | tee -a "$L/gate.log"; return $rc; }
step install   npm ci
step prepare   node scripts/prepare-fetchproof.mjs
step typecheck npm run typecheck
step lint      npm run lint
step build     npm run build
step test1     npx vitest run --reporter=json --outputFile="$L/tests1.json" --reporter=default
```

## Baseline and comparison by failure set

Save the set of failing test identifiers per run and compare sets, never counts.

```python
# summarize.py <json> [out.txt]: prints totals, writes sorted "file::full test name" per failure
import json, sys
f = json.load(open(sys.argv[1])); names = []
for t in f["testResults"]:
    fn = t["name"].split("/tests/")[-1]
    names += [fn + "::" + a["fullName"] for a in t["assertionResults"] if a["status"] == "failed"]
print(f["numTotalTests"], f["numPassedTests"], f["numFailedTests"])
if len(sys.argv) > 2: open(sys.argv[2], "w").write("\n".join(sorted(names)) + "\n")
```

```sh
comm -13 baseline-fail.txt probe-fail.txt    # new failures under the probe
comm -23 baseline-fail.txt probe-fail.txt    # baseline failures the probe made pass (also a signal)
```

Run three baseline runs and `diff` the three files; identical files mean no intermittent test in the baseline.

## Order and flakiness

```sh
npx vitest run --sequence.shuffle --sequence.seed=1
npx vitest run --sequence.shuffle --sequence.seed=20261003
for i in $(seq 1 10); do npx vitest run tests/a.test.ts tests/b.test.ts --reporter=json --outputFile="$L/t$i.json"; done
cat "$L"/fail*.txt | sort | uniq -c | sort -rn      # how many of the runs each failure appeared in
```

Run one suite at a time on the machine. If two must overlap, any new failure is reproduced alone before it counts.

## Timezone, locale, bare environment, limits

```sh
TZ=Pacific/Kiritimati LANG=C LC_ALL=C npx vitest run
TZ=America/St_Johns LANG=de_DE.UTF-8 LC_ALL=de_DE.UTF-8 npx vitest run
env -i PATH="$PATH" HOME=/nonexistent npx vitest run
( ulimit -n 256; NODE_OPTIONS=--max-old-space-size=512 npx vitest run )
```

## No network, loopback up

`unshare -rn` gives a network namespace with no external route, but its loopback interface starts **down**. Tests that use a local fake server then fail for a reason the project does not have. Bring `lo` up first (no `ip` binary needed):

```python
# lo-up.py
import socket, fcntl, struct
IFF_UP, SIOCGIFFLAGS, SIOCSIFFLAGS = 1, 0x8913, 0x8914
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); ifr = struct.pack('16sh', b'lo', 0)
flags = struct.unpack('16sh', fcntl.ioctl(s, SIOCGIFFLAGS, ifr))[1]
fcntl.ioctl(s, SIOCSIFFLAGS, struct.pack('16sh', b'lo', flags | IFF_UP))
```

```sh
unshare -rn bash -c "python3 $S/lo-up.py || exit 2
  command -v curl >/dev/null || { echo 'NOT PERFORMED: no curl for the control'; exit 2; }
  if curl -sS --max-time 5 https://registry.npmjs.org/ >/dev/null 2>&1; then echo 'NOT PERFORMED: the network is reachable'; exit 2; fi
  echo offline; node scripts/prepare-fetchproof.mjs && npx vitest run --reporter=json --outputFile=$OUT"
```

The `curl` line is the control that the probe is actually offline: if it reaches the registry, nothing else runs. `npm ci --offline --cache "$S/emptycache"` fails for every project (`EAI_AGAIN`) and is not informative; what matters is whether provisioning and tests work once dependencies are installed.

## Another toolchain

```sh
PATH=/opt/node22/bin:$PATH npm ci && ... full gate ...      # a version outside package.json#engines
```

Success here is a finding (the constraint is not enforced). The fix, `engine-strict=true` in a repository `.npmrc`, is verified both ways: the unsupported version must now fail at install with `EBADENGINE`, and the declared version must still install, twice.

## Generated files and line endings

```sh
node scripts/generate-research-fixtures.mjs --inventory-only; node --import tsx scripts/capture-collector-golden.ts
git status --porcelain && git diff --exit-code                 # in the throwaway clone
git -C "$S/clone-autocrlf" ls-files --eol | awk '{print $2}' | sort | uniq -c   # how many files became CRLF
```

Then run, in the autocrlf clone, every check that hashes or byte-compares committed files.

## Fix application in the pinned-branch setup

Verify the fix in a clone, then copy the file into the checkout and read the diff before committing:

```sh
cp "$S/clone-probe/scripts/x.mjs" /path/to/checkout/scripts/x.mjs
git -C /path/to/checkout diff --stat && git -C /path/to/checkout add scripts/x.mjs && git -C /path/to/checkout commit -F msg.txt
```

Never run `git checkout -- <file>`, `stash`, `reset` or `clean` with the checkout as the working directory during the run. In the first run, one such command aimed at a clone ran in the checkout and reverted an uncommitted fix; it was restored from the clone's verified copy, which is why the copy-then-diff step above exists.

## Pinning the commit under test

Every step that matters is guarded with its own `|| exit`, because `set -e` is switched off inside a subshell that its
caller tests (`if ( ... )`, `( ... ) || handler`). Git's location overrides are cleared and the clone's top level is
checked, so a failed step or an inherited `GIT_DIR` never sends git to the user's checkout. Each API answer is captured
by a checked command substitution and must be a commit id, and the provenance file exists, marked UNVERIFIED, before
anything is fetched, so an interrupted run leaves that status:

```bash
(
  set -euo pipefail
  unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR
  S=$(mktemp -d "${TMPDIR:-/tmp}/break-test.XXXXXX") || exit 2      # fresh: no leftover clone is reused
  echo "work directory: $S" >&2
  sha() { [[ $1 =~ ^[0-9a-f]{40}$ ]]; }
  # head and base from one response, so they describe one state of the pull request; read, never typed
  PR=$(gh api repos/OWNER/REPO/pulls/N --jq '"\(.head.sha) \(.base.sha)"') || exit 2
  read -r HEAD_SHA BASE_SHA <<<"$PR" || exit 2
  { sha "$HEAD_SHA" && sha "$BASE_SHA"; } || exit 2
  status() { printf 'head %s\nbase %s\nstatus %s\n' "$HEAD_SHA" "$BASE_SHA" "$1" > "$S/provenance.tmp" \
    && mv -f "$S/provenance.tmp" "$S/provenance.txt"; }               # replaced whole, never left half-written
  status "UNVERIFIED: the run has not ended" || exit 2
  git clone -q https://github.com/OWNER/REPO "$S/clone" || exit 2
  cd "$S/clone" || exit 2
  [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || exit 2    # git works in this clone and nowhere else
  git fetch -q origin "refs/pull/N/head" || exit 2                   # works for a pull request from a fork too
  FETCHED=$(git rev-parse FETCH_HEAD) || exit 2
  [ "$FETCHED" = "$HEAD_SHA" ] || { status "VOID: the fetched head is $FETCHED" || exit 2; exit 1; }
  git checkout -q --detach "$HEAD_SHA" || exit 2
  [ "$(git rev-parse HEAD)" = "$HEAD_SHA" ] || exit 2
  # ... the baseline and the probes; each retained fix is recorded with its own commit, apart from the head ...
  END=$(gh api repos/OWNER/REPO/pulls/N --jq .head.sha) && sha "$END" \
    || { status "UNVERIFIED: the head could not be read again" || exit 2; exit 3; }
  [ "$END" = "$HEAD_SHA" ] || { status "VOID: the head moved to $END" || exit 2; exit 1; }
  status "VERIFIED: the head is still $END" || exit 2
)
```

The file keeps the head and base read at the start beside the status, and a VOID status names the commit seen instead.
Exit 2 means the run could not set up or record its status; the file then still says UNVERIFIED.
A result is for the recorded head, not for a later one, and not for the head's merge with a base that moved since.

## Platforms CI runs and you cannot: removing the session's APIs

Python imports `sitecustomize` at start-up from the module search path, so a directory holding this file, put first on
`PYTHONPATH`, removes the named APIs from every Python the tests start that honours `PYTHONPATH`. One started with
`-E`, `-I` or `-S`, or with a cleaned environment, does not load it; and it shadows any other `sitecustomize` later on
the path (find one with `python3 -c "import sitecustomize; print(sitecustomize.__file__)"` before the probe). Each
process that loads it writes one line, with the arguments it was started with:

```python
# $S/no_waitid/sitecustomize.py: the process APIs Python on macOS lacks
import json, os, signal, sys
REMOVE = ((os, "waitid"), (os, "pidfd_open"), (signal, "pidfd_send_signal"))
for module, name in REMOVE:
    if hasattr(module, name):
        delattr(module, name)
if os.environ.get("SHIM_LOG"):
    with open(os.environ["SHIM_LOG"], "a") as f:
        f.write(json.dumps({"pid": os.getpid(), "argv": getattr(sys, "orig_argv", sys.argv), "shim": __file__,
                            "still_present": [n for m, n in REMOVE if hasattr(m, n)]}) + "\n")
```

A process that skips the shim writes nothing, so the log cannot show what it missed: the probe covers the processes the
log lists and no others. Name, as patterns on their arguments, the processes the probe needs (the test runner, and each
process that runs the code under study, however the tests start them: directly or through `npm test` or `make`); the
check prints every process listed and fails if one of the named ones is missing or any listed one kept an API:

```bash
export SHIM_LOG="$S/shim.log"; : > "$SHIM_LOG"
RESULT=0
PYTHONPATH="$S/no_waitid${PYTHONPATH:+:$PYTHONPATH}" python3 -m pytest tests/test_process_supervisor.py || RESULT=$?
CHECK=0; python3 -I "$S/shim_check.py" "$SHIM_LOG" "$S/no_waitid/sitecustomize.py" 'pytest' || CHECK=$?
[ "$CHECK" = 0 ] && echo "the shim took effect in the processes listed (no others are known to); tests exit $RESULT" \
  || echo "NOT PERFORMED: a named process is not listed, or one kept an API (the tests' result says nothing)"
```

```python
# $S/shim_check.py SHIM_LOG SHIM PATTERN...: exit 0 if every record comes from SHIM with its APIs gone and each
# PATTERN (a regular expression on a process's arguments) matches a recorded process
import json, os, re, sys
log, shim, patterns = sys.argv[1], sys.argv[2], sys.argv[3:]
rows = [json.loads(line) for line in open(log)]
bad = [r for r in rows if os.path.realpath(r["shim"]) != os.path.realpath(shim) or r["still_present"]]
for r in rows:
    note = "" if r not in bad else f"  NOT VALID: shim {r['shim']}, kept {r['still_present']}"
    print("shim loaded:", r["pid"], " ".join(r["argv"])[:120] + note)
missing = [p for p in patterns if not any(re.search(p, " ".join(r["argv"])) for r in rows)]
print("named and not listed:", " ".join(missing) or "none")
sys.exit(0 if rows and patterns and not bad and not missing else 1)
```

Each line is one interpreter start: a process that replaces itself (`os.execv`) adds a line only if the new interpreter
loads the shim. Anchor a pattern (`^`) where an earlier image's or a parent's arguments could contain the same text.
Before the probe, read how the tests start Python (`subprocess` calls with `-E`, `-I`, `-S` or `env=`, a cleaned
environment, another interpreter) and name each process that runs the code under study; one that cannot load the shim
makes the probe not performed for that code. An exec trace (`strace -f -e trace=execve,execveat`) can list Python
processes the log lacks, but tracing changes timing and how processes are observed, so it is a separate run whose list
goes in the report, never the run whose result is read. A pass says nothing about code that ran in a process the log
does not list.
Choose the APIs from the code's own platform branches (`grep -rn "hasattr(os\|sys.platform\|except AttributeError"`),
and remove one at a time where the branches allow it. The neutral control keeps the start-up change and removes
nothing: the same file with `REMOVE = ()`, in its own directory, first on the path the same way, checked the same way. A
failure with the API shim that passes with the neutral one is the removal's doing; it is a finding only when its
traceback, a log line or coverage shows it in a listed process, on a path the platform without these APIs takes (a test
or branch that runs only where the APIs exist fails for the probe's reason: a probe defect). A failure with both belongs
to the start-up change or to the project without the shim. This runs one platform's fallback path on another platform;
it is not a run on that platform.

## Signal targets in process-supervision code

The defect this looks for is a signal to an id whose owner is gone, and forwarding it could reach an unrelated process
of the user's: a git clone does not isolate processes. Use the recorder in one of two modes, or record the probe as not
performed; never fall back to forwarding outside a namespace:

- **Forwarding, in a pid namespace of the run** (`SIGNAL_FORWARD=1`, under the init below): every signal is recorded
  and passed to the real function, so the code sees real return values and errors, and a signal can reach only
  processes of the run. The init gives the run a session and process group of its own inside the namespace: a signal to
  process group 0 goes to the sender's own group, and the group the run inherits also holds processes outside the
  namespace. The init is PID 1 itself, so the tests do not run with an init's signal handling (it ignores signals it has
  no handler for, and orphans are given to it); they do run without a controlling terminal. The run counts only if the
  namespace was made, the tests started and ended, the recorder loaded and no record was lost. If the namespace cannot
  be made (user namespaces disabled, no permission), the tests do not run, and the probe is not performed.
- **Record-only, in a test harness whose every signalling call goes through the wrapped functions** (read the code
  first: a function reference taken before the wrapper was loaded, a child that does not load it, native code or
  another program can still send). A nonzero signal is not forwarded and the call returns as if it had succeeded, even
  for a pid that no longer exists: the record shows what was targeted and when, and nothing about how the code behaves
  after a real signal or a real error. Conclusions about behaviour need the namespace mode.

Signal 0 sends nothing (it asks whether the process exists), so it always goes to the real function, and the code sees
the true answer. Each record says whether the call was forwarded and its outcome: `returned` (the call succeeded, which
does not mean the target ended), the exception's name, or `not forwarded`. The recorder never changes what the real
call returned or raised: a record it cannot write is reported on standard error and in a `.incomplete` file beside the
log, and the run's record is then incomplete. Each process that loads it writes a `loaded` line; signals sent by a
process without one are not in the record.

```python
# loaded first in every Python of the run (a sitecustomize as above, or the test harness)
import json, os, signal, sys, time
LOG, FORWARD = os.environ["SIGNAL_LOG"], os.environ.get("SIGNAL_FORWARD") == "1"
def _log(row):                          # never raises: a lost record is reported, not passed to the caller
    try:
        with open(LOG, "a") as f:
            f.write(json.dumps(row) + "\n")
    except Exception as e:
        try:
            os.close(os.open(LOG + ".incomplete", os.O_WRONLY | os.O_CREAT, 0o644))
            sys.stderr.write(f"signal recorder: a record was lost ({e!r})\n")
        except Exception:
            pass
def _wrap(real, mechanism):
    def call(target, sig, *rest):
        number = int(sig) if isinstance(sig, int) else None
        row = {"t": time.time(), "from": os.getpid(), "mechanism": mechanism, "target": target,
               "signal": number, "forwarded": FORWARD or number == 0, "outcome": "not forwarded"}
        try:
            if row["forwarded"]:
                try:
                    result = real(target, sig, *rest)
                except BaseException as e:
                    row["outcome"] = type(e).__name__
                    raise
                row["outcome"] = "returned"
                return result
        finally:
            _log(row)
    return call
_log({"loaded": os.getpid(), "argv": getattr(sys, "orig_argv", sys.argv)})
os.kill = _wrap(os.kill, "kill")
if hasattr(os, "killpg"):
    os.killpg = _wrap(os.killpg, "killpg")
if hasattr(signal, "pidfd_send_signal"):
    signal.pidfd_send_signal = _wrap(signal.pidfd_send_signal, "pidfd")   # the target is a file descriptor
```

```python
# $S/ns_init.py STAGES COMMAND...: PID 1 of the namespace, started with -I so that it loads no recorder; it gives the
# run a session of its own, starts the tests as its child, reaps orphans and writes each stage to STAGES
import os, signal, subprocess, sys
def stage(text):
    with open(sys.argv[1], "a") as f:
        f.write(text + "\n")
signal.signal(signal.SIGINT, signal.SIG_DFL)     # no KeyboardInterrupt: as PID 1 it ignores signals from the run
if os.getpid() != 1 or os.readlink("/proc/self") != "1":
    sys.exit("not PID 1 of a new pid namespace with its own /proc")
os.setsid()                                      # leave the caller's session and group, which reach outside
if os.getsid(0) != 1 or os.getpgrp() != 1:
    sys.exit("no session of its own inside the namespace")
stage("namespace made, session and group 1")
try:
    child = subprocess.Popen(sys.argv[2:], close_fds=False)    # default dispositions, inherited descriptors
except OSError as e:
    stage(f"tests not started: {e!r}")
    sys.exit(127)
stage(f"tests started as pid {child.pid}")
while True:                                      # reap orphans until the tests end
    pid, status = os.wait()
    if pid == child.pid:
        break
while True:
    try:
        if os.waitpid(-1, os.WNOHANG)[0] == 0:
            break
    except ChildProcessError:
        break
left = [p for p in os.listdir("/proc") if p.isdigit() and p != "1"]
code = os.waitstatus_to_exitcode(status)
code = code if code >= 0 else 128 - code
stage(f"tests ended with exit {code}; processes left in the namespace: {len(left)}")
sys.exit(code)
```

```bash
RUN=baseline    # a new name for each invocation: the baseline, the repro, each control, the run after a fix
rm -f "$S/$RUN.stages" "$S/$RUN.signals" "$S/$RUN.signals.incomplete"
NSUSER=; [ "$(id -u)" = 0 ] || NSUSER=--map-current-user      # the same uid inside (util-linux 2.38 or later)
RESULT=0
SIGNAL_LOG="$S/$RUN.signals" SIGNAL_FORWARD=1 PYTHONPATH="$S/recorder${PYTHONPATH:+:$PYTHONPATH}" \
  unshare $NSUSER --pid --fork --mount-proc --kill-child python3 -I "$S/ns_init.py" "$S/$RUN.stages" \
  python3 -m pytest tests/test_process_supervisor.py || RESULT=$?
cat "$S/$RUN.stages" 2>/dev/null || true
if grep -q '^tests ended' "$S/$RUN.stages" 2>/dev/null && grep -q '"loaded"' "$S/$RUN.signals" 2>/dev/null \
    && [ ! -e "$S/$RUN.signals.incomplete" ]; then
  echo "$RUN: performed in a pid namespace; tests exit $RESULT"
else
  echo "$RUN: NOT PERFORMED (no namespace, the tests did not start or end, no recorder, or a record was lost)"
fi
```

`unshare` ignores SIGTERM while it waits; stop a run with SIGKILL to `unshare`, and `--kill-child` then ends the init
and, with it, every process in the namespace. Once on each machine, check from a script that a group signal sent from
inside does not reach the shell outside (the shell and `unshare` share a process group there; an interactive shell
gives `unshare` a group of its own, and the check would prove nothing):

```bash
rm -f "$S/selftest.stages"
trap 'echo "REACHED THE SHELL OUTSIDE: do not use the namespace mode here"' WINCH
unshare $NSUSER --pid --fork --mount-proc --kill-child python3 -I "$S/ns_init.py" "$S/selftest.stages" \
  python3 -c 'import os, signal; os.kill(0, signal.SIGWINCH); os.killpg(0, signal.SIGWINCH)'
trap - WINCH
grep -q '^tests ended with exit 0' "$S/selftest.stages" 2>/dev/null || echo "the check did not run"
```

Then compare each recorded target with what the code could know at that moment: a pid it has already reaped, or a
process group id after the group may have emptied (its leader reaped and no member checked for), is a finding. A
group whose leader was reaped but which still has a member is not one: its id is not reused while a member remains.
Say which interfaces were wrapped. Whether the cleanup really ends the processes it should is read from the forwarded
records' outcomes, the tests' own checks and the count the init writes.

## What the first run taught

Each rule added to SKILL.md on 2026-10-03, and the observation behind it.

| Rule | Observation (MoonAliza, 2026-10-03) |
|------|-------------------------------------|
| Principle 2 and the control step: a probe can manufacture a failure | `unshare -rn npx vitest run` produced 3 new failures in `research-collector-protocol`; with loopback up and the network still unreachable, all 706 tests matched the baseline. The 3 were the probe's. |
| Baseline is a set of identifiers, compared with `comm` | The baseline had 74 documented failures; "still 74" would not have shown a swap. Every comparison was done on names. |
| One suite at a time | Vitest runs were timed at 91 to 99 s alone; the flakiness loop and offline run were kept in separate clones and never overlapped with a comparison run. |
| Section 0 item 4: state-changing git only in throwaway paths; copy-then-diff when applying fixes | A `git checkout -- scripts/prepare-fetchproof.mjs` meant for a clone ran in the checkout and discarded an uncommitted fix. |
| Section 0 item 7: install the declared toolchain session-locally and say so | The container had Node 22.22.0; `.node-version` says 24.21.0. Node 24.21.0 was installed under the scratch nvm directory for the run. |
| Section 1: record the environment and what CI steps it cannot run | 74 tests need the Windows native helper; running as root made permission probes void; e2e needs Electron on Windows. |
| Probe 2: read installer warnings | `npm ci` under npm 11 warned that `esbuild` and `electron-winstaller` install scripts were "not yet covered by allowScripts"; under npm 10 the policy does not exist and `EBADENGINE` is only a warning. |
| Probe 3: run the maintainer-only regeneration scripts in the throwaway clone | `generate-research-fixtures.mjs --inventory-only` and `capture-collector-golden.ts` are documented as never-in-CI; both reproduced byte-identical output, which nothing else was checking. |
| Probe 4: success under an unsupported version is a finding | The whole gate passed identically under Node 22. Fixed with `engine-strict=true`. |
| Probe 9: offline install proves nothing; probe provisioning and tests offline instead | `npm ci --offline` failed with `EAI_AGAIN` as expected; the informative results were the kit-preparation script's raw stack without a pin and the clean pass with one. |
| Probe 10: half-made state directories; root voids permission probes | An empty `.build/fetchproof-pin` made every later preparation fail with "not a git repository". Read-only probes were recorded as not probed (root). |
| Probe 12: audit production and development separately | `npm audit`: 8 high; `npm audit --omit=dev`: 0. The decision is about packaging tooling, not the shipped app. |
| Severity: an all-Low result is reported as all-Low | All four findings were Low; the report says so. |
| Report: probe defects, environment, probes-run table, repo-relative repro commands | The first offline result would otherwise have been reported as three findings; scratch paths in commands were useless to the reader. |
| Principle 7 and the *External facts* section: a tool's behaviour is fetched through Fetchproof, not recalled | Two facts the probes could not settle (what npm 11 does with an uncovered install script; whether esbuild's skipped postinstall matters on Windows) had shaped a recommendation. Closed from the owner's pages in a nested kit project (`docs/research/2026-10-03-break-test-external-facts/`, gate PASS, keyless); see `references/fetchproof.md`. |
| Fetchproof rule 2: read doctor's whole verdict | `doctor` at the repository root raised a critical the research did not need: a private-key block in `tests/fixtures/github-tls/leaf.key`. |
| Fix step 6: follow the repository's commit convention | AGENTS.md prescribes a five-part body ("What changed / Why / ... / What you got wrong and fixed"); the fix commits use it. |

## What the second run taught

Each rule added to SKILL.md on 2026-12-02, and the observation behind it (Holdshort, the break tests run during the
review of pull requests #165 to #175).

| Rule | Observation (Holdshort, 2026-12-01 and -02) |
|------|-------------------------------------|
| Section 0 item 9: pin the commit under test, read it from its source, check it at the end | A run was queued with a hand-typed commit id that did not exist, and main moved three times under open pull requests that day: each move needed a new run before the merge. |
| Section 2: queue runs; stop one through a containment its descendants cannot leave and check it is empty; rerun one a restart interrupted | A `pkill` whose pattern matched a queued run stopped it too (2026-12-01); a container restart stopped a run mid-gate (2026-12-02). |
| Probe 4: the oldest version any CI job uses | The package declared Python >=3.12 while a CI job ran the whole gate on 3.10 (finding F4); `uv python install 3.10` made the run possible in 1.6 s. |
| Probe 7: signal targets in process-supervision code | A review found that a watchdog's cleanup sent SIGTERM to the process group id of a command it had already reaped, when only a descendant outside that group was left, so the group was empty and its id free for reuse; a recorder in the project's test showed it as `[[<pid>, 15]]`. No probe had looked for it. No harm to another process was seen or claimed. |
| Probe 8: remove the session's APIs to run another platform's fallback paths | macOS CI failed a test because Python on macOS has no `os.waitid`, so the code took a fallback that no Linux run had taken. The test's scenario, run on Linux with `os.waitid` deleted, failed on the commit before the fix and passed on the fix. |
