# The session: scratch directory, clones, box, gate, hand-over

## Start and end: the commit under test

```sh
sh SKILL/scripts/pin.sh start CHECKOUT                       # the commit that the checkout has checked out
sh SKILL/scripts/pin.sh start CHECKOUT pr OWNER/REPO N       # a pull request, by gh
sh SKILL/scripts/pin.sh start CHECKOUT branch OWNER/REPO NAME  # or an address, or a full path, in place of OWNER/REPO
```

Script: `scripts/pin.sh`

It prints the head, the scratch directory and the line that every shell of the run begins with. In the scratch directory, `$S`, are
then a copy of every script, `layout.sh` with its four values filled in, `provenance.txt`, and `limits.md`, which is empty. `$S` is
in `/var/tmp`, with a short name, and closed to the machine's other accounts, which a copied `.env` must be. `BT_DIR=DIRECTORY`
before the command takes another place: not in the user's home, since tools read the settings of every directory above a clone.
Where the checkout lacks the commit, or the pull request's base, the host is cloned into `$S/clone`, and the clones are made from that one:
from `https://github.com`, or from what `BT_HOST=ssh://git@github.com` before the command names, where only ssh reaches the repository.

At the end of the run, `sh "$S/pin.sh" end` reads the source again and records one of these in `provenance.txt`:

- `HEAD UNCHANGED`: the result belongs to that head. In the pinned-branch setup the run's own fix commits are no move, pushed
  or not: they are in `$S/fixes.txt`, one to a line, where `apply_fix.sh` puts them.
- `HEAD MOVED to COMMIT`, exit 1: the run is void for the new head.
- `HEAD NOT READ`, exit 3: the result is unverified, not passed.

A result is for the recorded head, not for a later one, and not for the head's merge with a base that moved since.
Where the start says `NOT TESTED` of commits that the checkout has on top of this head, ask the user which head is meant, and
without an answer test the checkout's, and say in the report that the host does not have it. Where it says `APART` (a branch that was
amended or rebased, here or on the host), ask too, and without an answer go on with this head and say so. It gives the command for either.

## Session layout

Script: `scripts/layout.sh`

What it defines (the script says more at each):

| Function | What it does |
|---|---|
| `mkclone NAME/clone` | a clone of the head under test, alone in a directory of its own; rejected where a link leads out of it |
| `boxed RUN`, `endbox` | runs RUN, or the script on its input, in the box; ends the box that is open |
| `fresh` | before each run of tests or generators: a new temporary directory, and what earlier runs left in the clone |
| `(newhome && RUN)` | RUN with an empty home directory |
| `recheck REPO` | a new clone of the last commit on the fix branch, for the repro |
| `outside` | what is new or changed in the machine's temporary directories |
| `renewed`, `gitown` | which logins a run renewed; the checkout's hooks and configuration, to compare |
| `leadsout DIR` | the links in DIR that lead out of it |
| `undock [SUFFIX]` | removes what the run's own Compose project left in Docker |

### Clones and the box

```sh
mkclone probe/clone &&                                # probes
  mkclone node22/clone &&                             # a second toolchain
  mkclone autocrlf/clone -c core.autocrlf=true ||
  { echo "STOP: no setup, probe or gate until each clone is made" >&2; false; }
```

All that runs in a clone, its setup first of all, runs in the box:

```sh
. "$S/layout.sh" && boxed <<'END'
cd "$S/probe/clone" && npm_config_cache="$S/npm-cache" npm ci
END
```

`fresh`, `newhome` and the rest are there in such a script, and `fresh` and the gate script stop outside the box. A step
that ends on `Read-only file system` was about to change something outside `$S`: it needs a place of its own (below), or it
is not run, and the report says so. Never run it outside the box. Outside it runs only what writes to the checkout on
purpose (the hand-over, the fix commands of the pinned-branch setup, the report), and nothing of the project's but a step
that the user agreed to run in the checkout itself (`pinned-branch.md`).

One box at a time. It is the containment that section 2 asks for: what a script starts, a build's daemon too, ends with
it, so what must run together goes in one script. `BOX BUSY` names the process that has one open: wait for it, or end it
and all that is in it with `endbox`, not with `kill` and that number, which can name another process by then.

The box has the user's network and sockets. A service that a step of the gate uses there can be the user's, with their data:
a test writes to it, and passes on it though the run's own did not start. So before each run, not only the first, look
whether something is there already that the project's files, scripts and tests use, with the values that this shell gives
their variables: at each port (`bash -c 'exec 3<> /dev/tcp/localhost/PORT'` has status 0 where something listens) and each
socket file; where the project names none, or a probe unsets what names it, at the usual one of the client (PostgreSQL,
MySQL, Redis). Where something is there, the steps that use it are run only with the user's yes, told that they can change
it and empty it. Without it they are not run, and the report says so. Nor is a test run whose own service did not start:
`must`, in the gate script, ends the gate there, and with `free` where one of theirs has come up since the
look, or one that an earlier run left is still up: one gate to a box, and with Docker, `undock` after each.

The box does not hold Docker, nor a build daemon that runs already: a step that uses Docker (Compose, a tool that starts containers)
is run only with the user's yes, and Gradle, mvnd and Kotlin need a look first. Both are in `references/rare-cases.md`.

What a run meets only because of the box is not the project's failure: `Read-only file system`; `Invalid cross-device link`,
for a rename or a hard link between `/tmp` and `$S`, or of a directory that the user's home had before; a shell as process 1;
``Cannot set `cache` config``, from Turborepo at a step that has `--no-cache` (put `env -u TURBO_CACHE` before that step alone);
and, for an ordinary user, a program that needs its set-uid bit (`sudo`; `newuidmap`, which rootless Podman and Buildah
call): a step that needs one is not run, and the report says so; and root's files shown as nobody's, on which `ssh` can refuse the system's own settings (`Bad owner
or permissions`): this leaves those out, `export GIT_SSH_COMMAND="ssh -F $([ -e ~/.ssh/config ] && echo ~/.ssh/config || echo none)"`.
`$S/home-layer` takes a copy of each file of the user's home that a run changes or only touches, a whole Go build cache for one:
keep `$S` off a small tmpfs. So no step that uses a login of the user's (a cloud's or a host's command-line tool)
is run with their home: `references/rare-cases.md`, *Logins*.
A service that listens at a socket three or more directories down in the user's home is not reached (git's credential cache).

`NO BOX` comes where the system gives no mount namespace (macOS, most containers, a Linux that restricts them). Then
nothing but the rest of this section keeps a clone's install out of the user's own tools, and that does not see every way that
a tool can be set up: a known limit. Ask the user before anything runs in a clone, and tell them so. With their yes, or on
a disposable machine that holds nothing of theirs, `export BT_BOX=agreed` in each shell, which lets `fresh` and the gate
script run; without it nothing is run in a clone, and the report says so. `boxed` only starts RUN then: it neither ends what a
run leaves nor keeps two runs apart. SKILL.md, *Where the box cannot be made*, says what is kept then. Before the first
install, ask each installer where it writes: `references/rare-cases.md`, *The user's own places for installs and builds*.

### What each clone installs

Each clone gets its own install, with its cache under `$S` (`npm_config_cache="$S/npm-cache" npm ci` in the clone). Never link the checkout's `node_modules` into a clone: a link lets a probe or an install script write into the user's checkout, and lets a clean-checkout probe pass on the checkout's state. A project that installs into a Python environment gets one for each clone, made in it (`python3 -m venv .venv && echo '*' > .venv/.gitignore`, which keeps it out of `git status` as Python 3.13 does itself, before Poetry's first install too; with conda, unset `PIP_REQUIRE_VIRTUALENV` for it), never the user's.

`layout.sh` takes the user's environments and shared build directories out of the shell, and names each: `LEFT OUT`, `UNSET in this shell`,
`YOURS`, `NO PIP HERE`. Where it prints one of these, or there is no box, or the project uses Cargo, uv or Poetry, or a script names a place by its full path,
read `references/rare-cases.md`, *The user's own places for installs and builds*, before the first install.

A clone made so shares no object file, configuration or hooks directory with the checkout, where a worktree shares all
three, so an install script that sets `core.hooksPath` or writes a hook writes only the clone's. Do not work
in `$S/clone`, where `pin.sh` made one: it has not been through `mkclone`, which makes the clones from it.

A clone is not a sandbox, and the box is none for hostile code: what runs there has the permissions of this account, reads what it can
read, uses the network and the user's services, and writes in `/tmp`. A link that is named `LEADS OUT` leads a script that writes
through it to the file at its end, which the box protects only where that is not in one of those places. `mkclone`
then renames the clone and returns 1. It looks at the links as they are then: a setup step can bring more (submodules),
or turn a directory that a link leads to into a link of its own. Run `leadsout .` in the clone after such a step.
A link to a toolchain is no reason to stop (a virtual environment's `bin/python` is one, in every Python project); a new
link to anything else outside `$S` is: run nothing more in that clone. A filter that the user's global git configuration
names (git-lfs's, for one) runs at the checkout of a clone, as in any clone they make.

A checkout that another user owns is not worked on: `references/rare-cases.md`.

A gate that compares with `origin/main`, or a submodule with a relative address: `references/rare-cases.md`, *What a clone gets from the checkout*.

### The branch of the fixes, and its hand-over

The fixes go on a branch of a clone of their own, which starts at the head under test:

```sh
mkclone fix/clone && cd "$S/fix/clone" && git switch -q -c "$B" && git log -1 --format='fixes start at %H' &&
  for k in user.name user.email; do if v=$(git -C "$CHECKOUT" config "$k"); then git config "$k" "$v"; fi; done &&
  git config commit.gpgsign false  # a signature is the user's own to give: the report says that these commits have none
```

Commit there in the box too, `boxed git commit -m "..."`: a commit runs the hooks that the clone's setup can have put there.
So can `revert`, `switch`, `checkout`, `merge`, `rebase` and `bisect`: in a clone that is set up, each of them goes in the box.
So does every other git command there but the hand-over's and the bundle's: the setup can have given the clone filters and
drivers of its own, which `add`, `status`, `diff` and `reset` run. `recheck` is a function: `echo 'recheck "$S/fix/clone"' | boxed`.
A fix that changes a file which git-lfs keeps is not made: no fetch, bundle or `recheck` carries its content. It is reported,
with the changed file beside the report.

A later shell goes back to that clone with `cd`, not with `mkclone`. What earlier runs left can let a fix's repro
pass: in the clone, beside it, or in the home directory. So once the fix is committed there, `recheck "$S/fix/clone"`
(in the pinned-branch setup, `recheck "$CHECKOUT"`), set up the clone that it names, and run the repro in it with an
empty home: `fresh && (newhome && REPRO)`. A set-up step that keeps things at home (Maven's `install`, a browser for the
tests) goes in there too, after `newhome`. For a finding of the autocrlf clone, `recheck "$S/fix/clone" -c
core.autocrlf=true`. Where the repro fails there, and not for want of such a step or of something of the user's (see after
`final`, below), revert the fix. After each commit on that branch that passed so, and each revert, corpus or report
commit, hand it over. This adds or fast-forwards that
one branch, runs no hook from a hooks directory, and leaves the checkout's files, index, current branch, hooks and
configuration as they were (a hook that the user's git configuration defines as a command, where their git has such
hooks, may still run):

```sh
owned && git -C "$CHECKOUT" -c core.hooksPath=/dev/null fetch -q --no-tags --no-recurse-submodules --no-write-fetch-head \
  --no-auto-maintenance "$S/fix/clone" "${B:?}:${B:?}"
```

It fails, and changes nothing, where the user's repository has a branch of that name that is not an ancestor: choose
another name, never `+` or `--force`. So it does where the user has that branch checked out: give them the file described next.
Where `owned` stops it, or the checkout is a copy made for you, give the user a file instead, kept with the report, not
under `$S`: `git -C "$S/fix/clone" bundle create /path/to/fixes.bundle "$B"`, and the command that takes it, `git fetch
/path/to/fixes.bundle BRANCH:BRANCH`, or with that branch checked out, `git pull --ff-only /path/to/fixes.bundle BRANCH` (in the
pinned-branch setup, the fixes are in the copy: `git -C "$CHECKOUT" bundle create`). The final gate's fresh clone is of
the branch as handed over, or of `fix/clone` where a bundle was (where no fix was kept, there is none: `mkclone
clone-final/clone` gives the head under test):

```sh
final() (  # final REPO: a clone of REPO's branch $B; in ( ), so that later clones are still of the head under test
  FIX=$1; HEAD_SHA=$(git -C "$FIX" rev-parse --verify -q "refs/heads/$B^{commit}") &&
    { [ ! -e "$S/fix/clone" ] || [ "$HEAD_SHA" = "$(git -C "$S/fix/clone" rev-parse "refs/heads/$B")" ] ||
      { echo "$FIX has another $B, not the one of fix/clone" >&2; false; }; } && mkclone clone-final/clone &&
    git -C "$S/clone-final/clone" log -1 --format='the final gate runs on %H' || { echo "NO FINAL CLONE of $B" >&2; exit 1; }
)
final "$CHECKOUT"  # after a bundle: final "$S/fix/clone"
```

### The clean-checkout probe and the final gate

The clean-checkout probe and the final gate are the gate script (`$S/gate.sh`) with an empty home, each in
a clone alone in its directory, set up as every clone, but for the steps that keep things at home, which go after
`newhome`: `(newhome && { rc=0; L="$S/logs/clean" sh "$S/gate.sh" || rc=$?; ls -A "$HOME"; exit "$rc"; })`, and
`L="$S/logs/final"` for the final gate. What a run needs from the user's home, a tool or a git identity, give by a
variable of its own, set before `newhome` (`RUSTUP_HOME`; `GIT_AUTHOR_NAME` and its like). A tool that
keeps its runtimes at home, as uv does, can take another one there without failing: the install's log says which. Five
things still lead to the user's own:

- PATH, with the tools in the user's home (`~/.local/bin`, `~/.cargo/bin`), which come after the
new home's: ask `command -v`, in the ( ), for each command that the gate calls. A tool found in the user's home that the
project neither declares nor installs is a finding; one that a step of the gate installs must be found in the new home, or in the clone where the step installs it there:
where it is not (bun's go to `.cache/.bun/bin` there), run the gate again in a new clone with that directory of the new
home first on PATH, set after `newhome`;
- a program that asks the account for its home (ssh, for one; not a JVM, which `newhome` tells the new one, and which says so
on its standard error, `Picked up ...`: a test that fails on that line, or because it sets `user.home` itself, fails for
the probe's reason);
- a project that names a place itself
(`-Dmaven.repo.local`, or an `_JAVA_OPTIONS` of its own);
- a toolchain that installs beside itself, whatever the home is (`gem install`; npm's go to `.local` in the new home):
give it a place in the ( ), `export GEM_HOME="$HOME/.gem" PATH="$HOME/.gem/bin:$PATH"; unset GEM_PATH` (Ruby's own directory is read all the same, as `rake` and `minitest` are in it: a gem that the user installed there would do for the clone's, and `gem list` shows it);
- a variable that names a place for installs, downloads or
builds, other than Go's, Cargo's, Gradle's, npm's and pnpm's, which `newhome` sees to (`env | sed -n 's|^\([A-Za-z0-9_]*\)=/.*|\1|p'` names them).

Unset such a variable
or option in the ( ); where no step of the gate installs or builds there, it is enough to say in the report that a pass can rest on
what is there. The `ls` shows what the run kept in the new home (`.m2`,
`.gradle`). Where a tool that keeps things at home left nothing there, find the place it used, or say in the report that a
pass can rest on the user's own.

Before the clean-checkout probe and the final gate, see what is new at fixed places since the run began, and move away what
the project's runs made there (not what was there before, nor a running service's files): a pass can rest on it, new clone
or not. It can rest on what was there before the run too, which this does not name: a fixed place that the search of the
tests found goes in the report, whatever this prints.

```sh
outside
```

### The end: what changed in the checkout

At the end of the run, this names each file and directory of the checkout that changed since `layout.sh` was first read,
and each that is gone, ignored files and files the user had already edited included, which `git status` does not show
(in `.git`, only the hooks and the configuration are looked at); a newline in a name is shown as `?`. Each is explained
in the report: the run's doing, or the user's own.

```sh
find "$CHECKOUT/" -name .git -prune -o -cnewer "$S/started" -print0 | tr '\n\000' '?\n'
gitown > "$S/git-end"; diff "$S/git-was" "$S/git-end"  # < as it was, > as it is; nothing where nothing changed
! grep '^INCOMPLETE: ' "$S/git-was" "$S/git-end"  # one of these: not everything was compared, and the report says so
xargs -0 sh -c 'for f; do [ -e "$f" ] || [ -L "$f" ] || printf "GONE: %s\000" "$f"; done' sh < "$S/names" | tr '\n\000' '?\n'
renewed  # and again before `$S/home-layer` is removed, where a box was open since
```

For each name that `renewed` prints: `references/rare-cases.md`, *Logins*, before `$S/home-layer` is removed.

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

Script: `scripts/gate.sh`

## Baseline and comparison by failure set

Save the set of failing test identifiers per run, and the set of what ran, and compare sets, never counts. Where a runner
writes no report that `summarize.py` reads, make the two files from its log in the same form.

Script: `scripts/summarize.py`

```sh
# LC_ALL=C: the order summarize.py wrote them in
LC_ALL=C comm -13 baseline-fail.txt probe-fail.txt    # new failures under the probe
LC_ALL=C comm -23 baseline-fail.txt probe-fail.txt    # baseline failures the probe made pass (also a signal)
```

`diff` the files of the baseline runs; identical files mean that none was seen to be intermittent.
The sets hold failed tests and files. What else fails the test step (an unhandled error, a coverage threshold, a hook in a
file whose tests failed too) is only in the step's log: where the baseline fails already, compare the errors in the logs
as well, since the exit status is the same.
