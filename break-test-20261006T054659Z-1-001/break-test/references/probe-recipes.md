# Probe recipes

<!-- Modified by Fetchproof on 2026-10-20: the kit's old name, Research-Kit, is Fetchproof here, as are the paths and variables that spelled it (ADR-0186). Received baseline: StepenkoAnatoli/SkillsMDs at 3f2d2fc. -->

Shell recipes. Those before "Pinning the commit under test" were run, as written here, during the skill's first complete run (MoonAliza, Linux container, 2026-10-03). The three after it are generalized from the second run's scripts (Holdshort, 2026-12-01 and -02); each was run once as written in a Linux container on 2026-12-02, as a smoke test (the pinning recipe against a live pull request, the shim and its check, the recorder in both modes), not against every edge case. Adapt names and runners to the project; keep the shape. `$S` is one absolute scratch directory outside the checkout that holds every throwaway clone, cache and log.

## Session layout

```sh
S=/path/to/scratch; mkdir -p "$S/tmp" "$S/logs"
export TMPDIR="$S/tmp"                      # tests that use the OS temp dir stay inside the scratch area
git clone -q /path/to/checkout "$S/clone-probe"     # probes
git clone -q /path/to/checkout "$S/clone-node22"    # a second toolchain
git clone -q -c core.autocrlf=true /path/to/checkout "$S/clone-autocrlf"
```

A clone can share the checkout's installed dependencies when the toolchain is the same: `ln -s /path/to/checkout/node_modules "$S/clone-autocrlf/node_modules"`. A clone for another toolchain gets its own install.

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
unshare -rn bash -c "python3 $S/lo-up.py && \
  (curl -sS --max-time 5 https://registry.npmjs.org/ >/dev/null && echo 'network reachable: probe invalid' || echo 'offline') && \
  node scripts/prepare-fetchproof.mjs && npx vitest run --reporter=json --outputFile=$OUT"
```

The `curl` line is the control that the probe is actually offline. `npm ci --offline --cache "$S/emptycache"` fails for every project (`EAI_AGAIN`) and is not informative; what matters is whether provisioning and tests work once dependencies are installed.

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
checked, so a failed step or an inherited `GIT_DIR` never sends git to the user's checkout:

```bash
(
  set -euo pipefail
  unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR
  S=$(mktemp -d "${TMPDIR:-/tmp}/break-test.XXXXXX") || exit 2      # fresh: no leftover clone is reused
  # head and base from one response, so they describe one state of the pull request; read, never typed
  read -r HEAD_SHA BASE_SHA < <(gh api repos/OWNER/REPO/pulls/N --jq '"\(.head.sha) \(.base.sha)"') || exit 2
  git clone -q https://github.com/OWNER/REPO "$S/clone" || exit 2
  cd "$S/clone" || exit 2
  [ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || exit 2    # git works in this clone and nowhere else
  git fetch -q origin "refs/pull/N/head" || exit 2                   # works for a pull request from a fork too
  [ "$(git rev-parse FETCH_HEAD)" = "$HEAD_SHA" ] || { echo "VOID: the head moved before the checkout"; exit 1; }
  git checkout -q --detach "$HEAD_SHA" || exit 2
  [ "$(git rev-parse HEAD)" = "$HEAD_SHA" ] || exit 2
  echo "pull request head $HEAD_SHA, base $BASE_SHA" > "$S/provenance.txt" || exit 2
  # ... the baseline and the probes; each retained fix is recorded with its own commit, apart from the head ...
  END_SHA=$(gh api repos/OWNER/REPO/pulls/N --jq .head.sha) || { echo "UNVERIFIED" >> "$S/provenance.txt"; exit 3; }
  [ "$END_SHA" = "$HEAD_SHA" ] || { echo "VOID: the head moved to $END_SHA" >> "$S/provenance.txt"; exit 1; }
  echo "VERIFIED: the head is still $HEAD_SHA" >> "$S/provenance.txt"
)
```

A result is for the recorded head, not for a later one, and not for the head's merge with a base that moved since.

## Platforms CI runs and you cannot: removing the session's APIs

Python imports `sitecustomize` at start-up from the module search path, so a directory holding this file, put first on
`PYTHONPATH`, removes the named APIs from every Python the tests start that honours `PYTHONPATH`. One started with
`-E`, `-I` or `-S`, or with a cleaned environment, does not load it; and it shadows any other `sitecustomize` later on
the path (find one with `python3 -c "import sitecustomize; print(sitecustomize.__file__)"` before the probe). Each
process that loads it writes one line, so that the run itself shows where it took effect:

```python
# $S/no_waitid/sitecustomize.py: the process APIs Python on macOS lacks
import json, os, signal
REMOVE = ((os, "waitid"), (os, "pidfd_open"), (signal, "pidfd_send_signal"))
for module, name in REMOVE:
    if hasattr(module, name):
        delattr(module, name)
if os.environ.get("SHIM_LOG"):
    with open(os.environ["SHIM_LOG"], "a") as f:
        f.write(json.dumps({"pid": os.getpid(), "ppid": os.getppid(), "shim": __file__,
                            "still_present": [n for m, n in REMOVE if hasattr(m, n)]}) + "\n")
```

```bash
export SHIM_LOG="$S/shim.log"; : > "$SHIM_LOG"
PYTHONPATH="$S/no_waitid${PYTHONPATH:+:$PYTHONPATH}" python3 -m pytest tests/test_process_supervisor.py; RESULT=$?
# the result counts only if the process this shell started loaded this shim, and every process that did lacks every
# removed API (a child loading it while its parent skipped it is not enough)
python3 - "$SHIM_LOG" "$S/no_waitid/sitecustomize.py" "$$" <<'PY' && echo "probe performed, tests exit $RESULT" \
  || echo "NOT PERFORMED: the shim did not load as intended (the tests' result says nothing)"
import json, os, sys
rows = [json.loads(line) for line in open(sys.argv[1])]
same = lambda path: os.path.realpath(path) == os.path.realpath(sys.argv[2])
started_here = any(r["ppid"] == int(sys.argv[3]) for r in rows)
sys.exit(0 if started_here and all(same(r["shim"]) and not r["still_present"] for r in rows) else 1)
PY
```

A process that skipped the shim (`-E`, `-I`, `-S`) writes no line. The check requires the process the shell started
to be listed; if the tests start through a wrapper (`npm test`, `make`), name the process to look for instead, and
check that the others you expected are listed too.
Choose the APIs from the code's own platform branches (`grep -rn "hasattr(os\|sys.platform\|except AttributeError"`),
and remove one at a time where the branches allow it. The control keeps the start-up change and removes nothing: the
same file with `REMOVE = ()`, in its own directory, first on the path the same way. A failure with the API shim that
passes with the neutral one is the removed APIs' doing; then show that the fallback branch was reached (a log line,
coverage, or the traceback) before calling it a finding. A failure with both belongs to the start-up change or to the
project without the shim. This runs one platform's fallback path on another platform; it is not a run on that platform.

## Signal targets in process-supervision code

The defect this looks for is a signal to an id whose owner is gone, and delivering it could reach an unrelated process
of the user's: a git clone does not isolate processes. Use the recorder in one of two ways, or record the probe as not
performed:

- **In a pid namespace** (`unshare --user --pid --fork --mount-proc <the test command>`, with `SIGNAL_DELIVER=1`):
  every signal is recorded and delivered, so the code behaves as it would, and a signal can reach only processes of
  the run.
- **Record-only, in a test harness whose every signalling call goes through the wrapped functions** (read the code
  first: a function reference taken before the wrapper was loaded, a child that does not load it, native code or
  another program can still deliver).

Signal 0 delivers nothing (it asks whether the process exists), so it always reaches the real function, and the code
sees the true answer.

```python
# loaded first in every Python of the run (a sitecustomize as above, or the test harness)
import json, os, signal, time
LOG, DELIVER = os.environ["SIGNAL_LOG"], os.environ.get("SIGNAL_DELIVER") == "1"
def _wrap(real, mechanism):
    def call(target, sig, *rest):
        delivered = DELIVER or int(sig) == 0
        with open(LOG, "a") as f:
            f.write(json.dumps({"t": time.time(), "from": os.getpid(), "mechanism": mechanism,
                                "target": target, "signal": int(sig), "delivered": delivered}) + "\n")
        if delivered:
            return real(target, sig, *rest)
    return call
os.kill = _wrap(os.kill, "kill")
if hasattr(os, "killpg"):
    os.killpg = _wrap(os.killpg, "killpg")
if hasattr(signal, "pidfd_send_signal"):
    signal.pidfd_send_signal = _wrap(signal.pidfd_send_signal, "pidfd")   # the target is a file descriptor
```

Then compare each recorded target with what the code could know at that moment: a pid it has already reaped, or a
process group id after the group may have emptied (its leader reaped and no member checked for), is a finding. A
group whose leader was reaped but which still has a member is not one: its id is not reused while a member remains.
Say which interfaces were wrapped. Whether the cleanup really ends the processes it should is checked with delivery
on, in the namespace.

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
| Section 2: queue runs; stop one through its process group and check nothing is left; rerun one a restart interrupted | A `pkill` whose pattern matched a queued run stopped it too (2026-12-01); a container restart stopped a run mid-gate (2026-12-02). |
| Probe 4: the oldest version any CI job uses | The package declared Python >=3.12 while a CI job ran the whole gate on 3.10 (finding F4); `uv python install 3.10` made the run possible in 1.6 s. |
| Probe 7: signal targets in process-supervision code | A review found that a watchdog's cleanup sent SIGTERM to the process group id of a command it had already reaped, when only a descendant outside that group was left, so the group was empty and its id free for reuse; a recorder in the project's test showed it as `[[<pid>, 15]]`. No probe had looked for it. No harm to another process was seen or claimed. |
| Probe 8: remove the session's APIs to run another platform's fallback paths | macOS CI failed a test because Python on macOS has no `os.waitid`, so the code took a fallback that no Linux run had taken. The test's scenario, run on Linux with `os.waitid` deleted, failed on the commit before the fix and passed on the fix. |
