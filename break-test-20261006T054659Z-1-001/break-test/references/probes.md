# Recipes for the environment probes

Each runs in the box, in a clone that is set up, `fresh` first. Words in capitals are the project's own (`PREPARE`, `GENERATOR`), and
vitest stands for its test runner. Read the section of the probe you are at.

## Order and flakiness

The order probe has a clone of its own (`mkclone order/clone`) where a plugin does the shuffling: pytest-randomly shuffles every later
run of the environment that it is installed in, the control's too.

```sh
# --retry=0: a configured retry would hide the failures looked for here; so does one written on a test itself: switch it
# off in the clone too, or say that it was on
fresh && npx vitest run --retry=0 --sequence.shuffle --sequence.seed=1
fresh && npx vitest run --retry=0 --sequence.shuffle --sequence.seed=20261003
mkdir "$L" && {  # L: a new directory under $S/logs, or nothing is run or counted; summarize.py: the one above
  for i in $(seq 1 10); do rc=0
    fresh && npx vitest run tests/a.test.ts tests/b.test.ts --retry=0 --reporter=json --outputFile="$L/t$i.json" || rc=$?
    python3 -I "$S/summarize.py" "$L/t$i.json" "$L/flaky$i.txt" || rc="$rc, no report"
    [ "$rc" = 0 ] || [ -s "$L/flaky$i.txt" ] || echo "(the run itself: exit $rc)" > "$L/flaky$i.txt"; done
  echo "$(ls "$L" | grep -c '^flaky') of 10 runs are on record; how many of them each failure appeared in:"
  for f in "$L"/flaky*.txt; do sort -u "$f"; done | sort | uniq -c | sort -rn; }
```

Run one suite at a time on the machine. If two must overlap, any new failure is reproduced alone before it counts.

Whether a check that runs only sometimes now runs less often (`rare-cases.md`, *A check that runs only sometimes*): how often
chance alone would give a fall at least this large if the change made no difference, from the four counts (a one-sided
Fisher exact test):

```sh
python3 -I -c 'import sys; from math import comb
a, n, b, m = map(int, sys.argv[1:])  # it ran in A of N runs of the untouched code, and in B of M of the changed
if not (0 <= a <= n > 0 and 0 <= b <= m > 0): sys.exit("not counts: A of N, B of M")
p = sum(comb(m, k) * comb(n, a + b - k) for k in range(b + 1) if k <= a + b) / comb(n + m, a + b)
print(round(p, 4), "weakened" if p <= 0.05 else "not shown")' 20 30 10 30
```

It prints `0.0097 weakened`: with no real change, a fall this large or larger comes about 1 time in 100. At 0.05 or less,
before rounding, it says `weakened`: treat the gate so. That is evidence that the check runs less often, not proof, and it does not say why. The test
takes the runs to be independent and alike but for the change, so alternate the two, give each run a fresh state, and
look for what else differs between them (a warm cache, the machine's load, the time of day) before blaming the change.
`2 3 1 3` gives `0.5`, `20 30 18 30` gives `0.3946` (a fall, unresolved), and `3 3 0 3` gives `0.05`, the least that
three runs of each can give.

Extended once, to 60 of each, when the first 30 leave a fall unresolved, the comparison finds a true fall from 9 in 10
to 1 in 2, or from 2 in 3 to 1 in 3, more than 19 times in 20, and one from 5 in 10 to 4 in 10 about 3 times in 10
(computed exactly). A check that did not change is called weakened about 1 time in 20 and left unresolved about 1 time
in 4. That is for each such check: with three of them, about 6 in 10 fixes that change nothing leave at least one
unresolved. No fall in the counts is therefore no proof that there is none: report the counts.

## Timezone, locale, bare environment, limits

```sh
# +1400, then -0330 or -0230: +0000 is a zone that is missing here, but for programs with zones of their own (Node)
for z in Pacific/Kiritimati America/St_Johns; do TZ=$z date +%z; done
locale -a | grep -iE '^de_DE\.utf-?8$' || echo "no de_DE here: NOT PROBED, but for programs with locales of their own (Node)"
fresh && TZ=Pacific/Kiritimati LANG=C LC_ALL=C npx vitest run
fresh && TZ=America/St_Johns LANG=de_DE.UTF-8 LC_ALL=de_DE.UTF-8 npx vitest run
# HOME below a file: not even root can make it. A read there answers ENOTDIR, where a missing home answers ENOENT: a
# failure that a HOME which is only absent does not give is this probe's own. TMPDIR stays, or the tests write in /tmp
fresh && env -i PATH="$PATH" TMPDIR="$TMPDIR" CI="$CI" COMPOSE_PROJECT_NAME="$COMPOSE_PROJECT_NAME" HOME="${S:?}/layout.sh/none" npx vitest run
fresh && ( ulimit -n 256 && NODE_OPTIONS=--max-old-space-size=512 npx vitest run )
```

## No network, loopback up

`unshare -rn` gives a network namespace with no external route, but its loopback interface starts **down**. Tests that use a local fake server then fail for a reason the project does not have. Bring `lo` up first (no `ip` binary needed):

Script: `scripts/lo-up.py`

```sh
fresh && ( newhome || exit 2  # a download that an earlier run kept would hide here.
# Where the install step keeps things at home (Go, Cargo, Maven, a browser for the tests), run it again at this line, while
# still online: without them, or without a tool of yours that lives at home, the run fails for the probe's reason.
# Use a clone that has had its install and nothing else: where the gate ran, a step that fetches once has its file already
unshare -rn bash -c "python3 $S/lo-up.py || exit 2
  command -v curl >/dev/null || { echo 'NOT PERFORMED: no curl for the control'; exit 2; }
  if curl -sS --max-time 5 https://registry.npmjs.org/ >/dev/null 2>&1; then echo 'NOT PERFORMED: the network is reachable'; exit 2; fi
  echo offline: the report goes to $TMPDIR/offline.json; PREPARE && npx vitest run --reporter=json --outputFile=$TMPDIR/offline.json" )
```

For an ordinary user these tests run as root of a namespace, who may read a file of mode 000, and whom a test can skip: run
what fails or is skipped here alone again under `unshare -r`, which leaves the network. What stays is this probe's own.

`PREPARE` is each set-up step of the project's but the install. The `curl` line is the control that the probe is actually offline: if it reaches the registry, nothing else runs. `npm ci --offline --cache "$S/emptycache"` fails for every project (`ENOTCACHED`) and is not informative; what matters is whether provisioning and tests work once dependencies are installed.

## Another toolchain

The oldest version that a CI job uses, for example `( export UV_PYTHON=3.10 UV_PYTHON_INSTALL_DIR="$S/py" UV_CACHE_DIR="$S/uv-cache" UV_PYTHON_INSTALL_BIN=0; uv python install 3.10 && JOB )`, JOB being that job's commands: inside the `( )`, since a uv command without these variables can put a Python in the user's own store, and one that has them outside it would take this Python for every later gate.

Why the newest release and pre-release: a later runtime can change what the tests rely on with no change to the project, for example by deciding once at import what a test changes later, or by importing a module of its own later than before. A failure on a pre-release alone is classified by its cause, once the control has shown it is that version's: where the project's code relies on something the pre-release changes on purpose (its changelog or documentation says so, an external fact), it is a finding of likelihood Unlikely until that version ships; where the pre-release itself is at fault, or its documentation does not say, it is a prospective risk under *Remaining risks*.

```sh
# a version outside package.json#engines; the clone is named, since npm ci anywhere else replaces the node_modules there
(cd "${S:?}/node22/clone" && export PATH="/opt/node22/bin:$PATH" && node --version && npm ci --cache "$S/npm-cache" && ... full gate ...)
```

Success here is a finding (the constraint is not enforced). The fix, `engine-strict=true` in a repository `.npmrc`, stops the install of everyone who has another version: it is the user's to decide (SKILL.md, section 4, step 2). Report it with its verification, both ways: the unsupported version must then fail at install with `EBADENGINE`, and the declared version must still install, twice.

## Generated files and line endings

```sh
fresh && true > "$TMPDIR/at" && was=$(git rev-parse HEAD) && sleep 1 && {  # in the throwaway clone, or nothing is run
  g() { git -c core.excludesFile=/dev/null "$@"; }  # with the project's ignore rules alone: CI does not have yours
  GENERATOR && OTHER_GENERATOR; rc=$?
  find . -path ./.git -prune -o ! -type d -cnewer "$TMPDIR/at" -print | g check-ignore --stdin | sed 's/^/WRITTEN, BUT IGNORED: /'
  [ "$rc" = 0 ] && g diff --exit-code "$was" && st=$(g status --porcelain --untracked-files=normal) && [ -z "$st" ] ||
    { g status --porcelain --untracked-files=normal; echo "DRIFT, or a generator that failed" >&2; false; }; }  # against
  # the commit it started from: a generator can commit what it writes
```

A file that the project has git ignore is not drift, since it is not meant to be committed, and does not change the
status: it is named because no new clone has it, and the clean-checkout probe shows whether the build needs it.

```sh
git -C "$S/autocrlf/clone" ls-files --eol | awk '{print $2}' | sort | uniq -c   # how many files became CRLF
```

Then run, in the autocrlf clone, every check that hashes or byte-compares committed files.
