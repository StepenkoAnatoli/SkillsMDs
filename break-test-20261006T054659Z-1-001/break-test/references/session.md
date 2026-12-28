# The session: scratch directory, clones, box, gate, hand-over

## Session layout

Script: `scripts/layout.sh`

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
that the user agreed to run in the checkout itself (SKILL.md, section 0, item 3).

One box at a time. It is the containment that section 2 asks for: what a script starts, a build's daemon too, ends with
it, so what must run together goes in one script. `BOX BUSY` names the process that has one open: wait for it, or end it
and all that is in it with `endbox`, not with `kill` and that number, which can name another process by then.

The box has the user's network and sockets. A service that a step of the gate uses there can be the user's, with their data:
a test writes to it, and passes on it though the run's own did not start. So before each run, not only the first, look
whether something is there already that the project's files, scripts and tests use, with the values that your shell gives
their variables: at each port (`bash -c 'exec 3<> /dev/tcp/localhost/PORT'` has status 0 where something listens) and each
socket file; where the project names none, or a probe unsets what names it, at the usual one of the client (PostgreSQL,
MySQL, Redis). Where something is there, the steps that use it are run only with the user's yes, told that they can change
it and empty it. Without it they are not run, and the report says so. Nor is a test run whose own service did not start:
`must`, in the gate script, ends the gate there, and with `free` where one of theirs has come up since the
look, or one that an earlier run left is still up: one gate to a box, and with Docker, `undock` after each.

The box does not hold Docker. What its daemon does for a run is done outside, where the user's containers, volumes and files
are. So, unless the machine is disposable, a step that uses Docker (Compose, a tool that starts containers) is run only with
the user's yes, asked before the first run, as where there is no box. Tell them what the project's files, scripts and tests
give Docker that can be theirs too:
- each port, and each name of a container, a volume, a network or an image;
- each name of a Compose project that wins over the run's: `-p`, a `COMPOSE_PROJECT_NAME` that a script or a Makefile sets,
  and, where a tool empties the environment of the tests (tox), the file's `name`, or if it has none, the name of the directory
  that the compose file is in: `docker` for `docker/compose.yml`, as in the user's checkout, `clone` for one at a clone's top;
- each directory outside the clone that a container mounts: it is written to, and made in their real home if it is missing.

Without the yes these steps are not run, and the report says so. Say there too what a pass can rest on: for a new clone
Docker still has its build cache and the images it fetched, and in the offline probe it still has its network.

After each run with Docker, outside the box, `undock` removes what the run's own compose project has there, an image that
the next clone would take for its own too, and nothing else. What else a run made there (`docker run`, `docker build`, a
project of another name, an `image` with a name of its own that an older builder made) is removed by its id, once the user
has seen it: the next clone would run its images. A gate that starts two projects gives the second a name of its own,
`COMPOSE_PROJECT_NAME=${COMPOSE_PROJECT_NAME}b` for that step, and has `undock b` too. An empty home
has none of the user's Docker contexts, so before `newhome`:
`export DOCKER_HOST="$(docker context inspect -f '{{.Endpoints.docker.Host}}')"`.

The box hides the registries of Gradle's, mvnd's and Kotlin's daemons, so that a build there does not go
to one of yours that runs already: in their usual places, and in those that `GRADLE_USER_HOME` and `XDG_DATA_HOME` name, not
where a property names another. So before the first build with one of these, in the clone:

```sh
{ env; cat ~/.m2/mvnd.properties "${GRADLE_USER_HOME:-$HOME/.gradle}/gradle.properties" gradle.properties; } 2> /dev/null |
  grep -E 'daemon\.registry\.base|mvnd\.(registry|daemonStorage)|runFilesPath'
```

Where that prints a line, build nothing until the user has ended those daemons (`gradle --stop`, `mvnd --stop`; Kotlin's by
its process), and say so in the report.

What a run meets only because of the box is not the project's failure: `Read-only file system`; `Invalid cross-device link`,
for a rename or a hard link between `/tmp` and `$S`, or of a directory that your home had before; a shell as process 1;
and, for an ordinary user, a program that needs its set-uid bit (`sudo`; `newuidmap`, which rootless Podman and Buildah
call): a step that needs one is not run, and the report says so; and root's files shown as nobody's, on which `ssh` can refuse the system's own settings (`Bad owner
or permissions`): this leaves those out, `export GIT_SSH_COMMAND="ssh -F $([ -e ~/.ssh/config ] && echo ~/.ssh/config || echo none)"`.
`$S/home-layer` takes a copy of each file of your home that a run changes or only touches, a whole Go build cache for one:
keep `$S` off a small tmpfs. A login of yours that a step renews is renewed there alone, or nowhere where the box cannot
write its file, and yours can be dead by then. So no step that uses such a login (a cloud's or a host's command-line tool)
is run with your home: it gets an empty one (`newhome`) and a login that the user makes for the run, or it is not run, and
the report says so.
A service that listens at a socket three or more directories down in your home is not reached (git's credential cache).

`NO BOX` comes where the system gives no mount namespace (macOS, most containers, a Linux that restricts them). Then
nothing but the rest of this section keeps a clone's install out of your own tools, and that does not see every way that
a tool can be set up: a known limit. Ask the user before anything runs in a clone, and tell them so. With their yes, or on
a disposable machine that holds nothing of theirs, `export BT_BOX=agreed` in each shell, which lets `fresh` and the gate
script run; without it nothing is run in a clone, and the report says so. `boxed` only starts RUN then: it neither ends what a
run leaves nor keeps two runs apart. Section 2 of SKILL.md says what a run without a containment needs.

Each clone gets its own install, with its cache under `$S` (`npm_config_cache="$S/npm-cache" npm ci` in the clone). The first run linked the checkout's `node_modules` into a clone instead; a link lets a probe or an install script write into the user's checkout, and lets a clean-checkout probe pass on the checkout's state, so it is not used. A project that installs into a Python environment gets one for each clone, made in it (`python3 -m venv .venv && echo '*' > .venv/.gitignore`, which keeps it out of `git status` as Python 3.13 does itself, before Poetry's first install too; with conda, unset `PIP_REQUIRE_VIRTUALENV` for it), never yours.

A build directory that your Cargo configuration gives to all your checkouts (`build.target-dir`, `build.build-dir`) does
what the variables that `layout.sh` unsets do: a broken head's tests pass on another clone's build, and your own next
build runs a clone's code. So in each clone of a Cargo project, before its first build, `cargo metadata --no-deps
--format-version 1`, in the directory where the gate runs cargo, must name a `target_directory`, and a `build_directory` where it names one, inside the clone. Where
one is outside, export `CARGO_TARGET_DIR` and `CARGO_BUILD_BUILD_DIR`, both as `target` in the `workspace_root` that it
names, in every shell that works on that clone, after `layout.sh`. Any other variable of yours that gives all your
checkouts one place for an install or a build (`env | grep '=/'`) is unset there too, and so is any that leads into the
checkout (`env | grep -F "$CHECKOUT"`: a `--require` in `NODE_OPTIONS`, say): a clone would run its code.

`UNSET in this shell` names each such variable that you had. Where the gate reads one of them, or calls a tool of the
environment by its name (`pytest`, not `uv run pytest`), each clone gets one of its own, in every shell that works on it,
after `layout.sh`: `export VIRTUAL_ENV="$PWD/.venv" UV_PROJECT_ENVIRONMENT="$PWD/.venv" PATH="$PWD/.venv/bin:$PATH"`, or
`export CARGO_TARGET_DIR="$PWD/target"`, in the project's directory of that clone. Where `UV_PYTHON` named the Python that
the project is to have, the clone's environment is made with it (`uv venv --python` and that path). `YOURS` says that
`python` still leads to an environment of yours, by pyenv's shims, say: no clone is made until it does not. `NO PIP HERE`
is the answer of a bare `pip` where the clone's environment has none, as uv's have not (`uv venv --seed`, or `uv pip`).
A step that names your place by its path
(`/target/debug/app`) runs what is in yours, and passes on it: search the gate's commands and scripts for each path that
`UNSET` or `cargo metadata` named, and report such a step as not run. So too one that names the checkout by its own full path,
as projects that live in a container do (`/app/...`): before anything is installed there,
`git -C "$S/probe/clone" grep --no-index -nIwF -e "$CHECKOUT" -e "-I$CHECKOUT" -e "-L$CHECKOUT" -e "-C$CHECKOUT"` finds
it, in a copied `.env` and in submodules too, but not one spelled `~/...` or through a link; `./app/...` is listed as well.

`layout.sh` looks at variables and PATH, not at what your tools' own configuration says (`uv.toml`, `pip.conf`,
`.yarnrc`). In the box, an install that would go to yours stops, or, where that is in your home, goes to `$S/home-layer`. Without it, ask each installer that the gate calls where
it would write, with the options that the gate's own step gives it (`--system`), and go on only where all that it names is
in this clone, or in the new home:
- in each clone, once its environment is made and before anything is installed:
  `uv pip install --dry-run -v -r /dev/null` (an `environment at`, a `--target`, a `--prefix`), `pip config list` (any
  setting that is a path), `poetry env info -p`;
- in the ( ), after `newhome`, for what the gate installs globally: `npm prefix -g`, `yarn global dir` and
  `yarn global bin`, `pnpm root -g` and `pnpm bin -g`, `gem env`.

For uv, `export UV_PYTHON="$PWD/.venv/bin/python"` in that clone sends it there (it holds for every uv command after it:
not where a part of the project pins another Python); any other gets its place by an option or a variable of its own. Where
that cannot be, the step is not run, and the report says so.

A clone made so shares no object file, configuration or hooks directory with the checkout, where a worktree shares all
three, so an install script that sets `core.hooksPath` or writes a hook writes only the clone's. The clone that "Pinning
the commit under test" makes from the host has not been through `mkclone`: run `settle "$S/clone"` after its
`git checkout --detach`, before any setup in it.

A clone is not a sandbox, and the box is none for hostile code: what runs there has your permissions, reads what you can
read, uses the network and your services, and writes in `/tmp`. A link that is named `LEADS OUT` leads a script that writes
through it to the file at its end, which the box protects only where that is not in one of those places. `mkclone`
then renames the clone and returns 1. It looks at the links as they are then: a setup step can bring more (submodules),
or turn a directory that a link leads to into a link of its own. Run `leadsout .` in the clone after such a step.
A link to a toolchain is no reason to stop (a virtual environment's `bin/python` is one, in every Python project); a new
link to anything else outside `$S` is: run nothing more in that clone. A filter that the user's global git configuration
names (git-lfs's, for one) runs at the checkout of a clone, as in any clone they make.

Do not work on a checkout that another user owns (you are root, say): git refuses to read it, "dubious ownership", and
where it does not, even a `git status` can leave a file there that its owner cannot use. Work from a copy that you own:
the host's clone, or one that the user makes for you. `CHECKOUT` is that copy then, and the fixes go to the user as a
bundle (below). The end of the run then looks at the copy: look at the user's own checkout too, `find /their/checkout/
-name .git -prune -o -cnewer "$S/started" -print` (a deleted file shows as its directory), or say in the report that it
was not looked at.

A clone's `origin/main` is the checkout's own `main`, which can be behind the host's or ahead of it. Where a step of the
gate compares with it (changed files, affected packages), give each clone the host's first: `git -C "$S/probe/clone" fetch
-q --no-tags https://github.com/OWNER/REPO +refs/heads/main:refs/remotes/origin/main`. A submodule whose `url` in
`.gitmodules` is relative (`../lib.git`) is looked for beside the checkout too, not on the host: give each clone the host's
address before its setup, `git -C "$S/probe/clone" remote set-url origin https://github.com/OWNER/REPO` (pushes stay closed).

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
pass: in the clone, beside it, or in your home directory. So once the fix is committed there, `recheck "$S/fix/clone"`
(in the pinned-branch setup, `recheck "$CHECKOUT"`), set up the clone that it names, and run the repro in it with an
empty home: `fresh && (newhome && REPRO)`. A set-up step that keeps things at home (Maven's `install`, a browser for the
tests) goes in there too, after `newhome`. For a finding of the autocrlf clone, `recheck "$S/fix/clone" -c
core.autocrlf=true`. Where the repro fails there, and not for want of such a step or of something of yours (see after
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
another name, never `+` or `--force`. So it does where the user has that branch out: give them the file described next.
Where `owned` stops it, or the checkout is a copy made for you, give the user a file instead, kept with the report, not
under `$S`: `git -C "$S/fix/clone" bundle create /path/to/fixes.bundle "$B"`, and the command that takes it, `git fetch
/path/to/fixes.bundle BRANCH:BRANCH`, or with that branch out, `git pull --ff-only /path/to/fixes.bundle BRANCH` (in the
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

The clean-checkout probe and the final gate are the gate script (below, saved as `$S/gate.sh`) with an empty home, each in
a clone alone in its directory, set up as every clone, but for the steps that keep things at home, which go after
`newhome`: `(newhome && { rc=0; L="$S/logs/clean" sh "$S/gate.sh" || rc=$?; ls -A "$HOME"; exit "$rc"; })`, and
`L="$S/logs/final"` for the final gate. What a run needs of yours from your home, a tool or a git identity, give by a
variable of its own, set before `newhome` (`RUSTUP_HOME`; `GIT_AUTHOR_NAME` and its like). A tool that
keeps its runtimes at home, as uv does, can take another one there without failing: the install's log says which. Five
things still lead to your own: PATH, with the tools in your home (`~/.local/bin`, `~/.cargo/bin`), which come after the
new home's: ask `command -v`, in the ( ), for each command that the gate calls. A tool found in your home that the
project neither declares nor installs is a finding; one that a step of the gate installs must be found in the new home, or in the clone where the step installs it there:
where it is not (bun's go to `.cache/.bun/bin` there), run the gate again in a new clone with that directory of the new
home first on PATH, set after `newhome`; a
program that asks the account for its home (ssh, for one; not a JVM, which `newhome` tells the new one, and which says so
on its standard error, `Picked up ...`: a test that fails on that line, or because it sets `user.home` itself, fails for
the probe's reason); a project that names a place itself
(`-Dmaven.repo.local`, or an `_JAVA_OPTIONS` of its own); a toolchain that installs beside itself, whatever the home is (`gem install`; npm's go to `.local` in the new home):
give it a place in the ( ), `export GEM_HOME="$HOME/.gem" PATH="$HOME/.gem/bin:$PATH"; unset GEM_PATH` (Ruby's own directory is read all the same, as `rake` and `minitest` are in it: a gem that you installed there would do for the clone's, and `gem list` shows it); and a variable that names a place for installs, downloads or
builds, other than Go's, Cargo's, Gradle's, npm's and pnpm's, which `newhome` sees to (`env | grep '=/'` shows them). Unset such a variable
or option in the ( ); where no step of the gate installs or builds there, it is enough to say in the report that a pass can rest on
what is there. The `ls` shows what the run kept in the new home (`.m2`,
`.gradle`). Where a tool that keeps things at home left nothing there, find the place it used, or say in the report that a
pass can rest on your own.

Before the clean-checkout probe and the final gate, see what is new at fixed places since the run began, and move away what
the project's runs made there (not what was there before, nor a running service's files): a pass can rest on it, new clone
or not. It can rest on what was there before the run too, which this does not name: a fixed place that the search of the
tests found goes in the report, whatever this prints.

```sh
outside
```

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

`renewed` names what a step renewed all the same; it does not know every login. Show the user each name before `$S/home-layer`
is removed: the login in their home can be dead, and the file named has a newer one. They log in again, or take it from there
themselves: never copy the file over theirs, which can have a newer login than it, or other settings. With no answer, leave
`$S/home-layer` where it is, and say so in the report.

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

Save the set of failing test identifiers per run and compare sets, never counts.

Script: `scripts/summarize.py`

```sh
# LC_ALL=C: the order summarize.py wrote them in
LC_ALL=C comm -13 baseline-fail.txt probe-fail.txt    # new failures under the probe
LC_ALL=C comm -23 baseline-fail.txt probe-fail.txt    # baseline failures the probe made pass (also a signal)
```

Run three baseline runs and `diff` the three files; identical files mean that none was seen to be intermittent.
The sets hold failed tests and files. What else fails the test step (an unhandled error, a coverage threshold, a hook in a
file whose tests failed too) is only in the step's log: where the baseline fails already, compare the errors in the logs
as well, since the exit status is the same.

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
  S=$(mktemp -d /var/tmp/bt.XXXXXX) || exit 2                       # fresh: no leftover clone is reused;
  # short, wherever TMPDIR is; layout.sh, written after this, gets it as its S
  echo "work directory: $S" >&2
  sha() { [[ $1 =~ ^[0-9a-f]{40}$ ]]; }
  # head and base from one response, so they describe one state of the pull request; read, never typed
  PR=$(gh api repos/OWNER/REPO/pulls/N --jq '"\(.head.sha) \(.base.sha)"') || exit 2
  read -r HEAD_SHA BASE_SHA <<<"$PR" || exit 2
  { sha "$HEAD_SHA" && sha "$BASE_SHA"; } || exit 2
  status() { printf 'head %s\nbase %s\nstatus %s\n' "$HEAD_SHA" "$BASE_SHA" "$1" > "$S/provenance.tmp" \
    && mv -f "$S/provenance.tmp" "$S/provenance.txt"; }               # replaced whole, never left half-written
  status "UNVERIFIED: the run has not ended" || exit 2
  mkdir -p "$S/git-template/hooks" "$S/git-template/info" || exit 2  # not the user's git template, as in mkclone
  git clone -q --origin origin --template="$S/git-template" https://github.com/OWNER/REPO "$S/clone" || exit 2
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
Exit 2 means the run could not set up or record its status; a provenance file, if one was written, still says
UNVERIFIED.
A result is for the recorded head, not for a later one, and not for the head's merge with a base that moved since.
For a branch without a pull request, read the head at both ends with `git ls-remote https://github.com/OWNER/REPO
refs/heads/BRANCH`: a `git fetch` in a clone that `mkclone` made reads the checkout's copy of the branch, not the
host's. Where the checkout's branch has commits that the host's lacks, or there is no host, ask the user which head is
meant, and without an answer test the checkout's: read it with `git -C "$CHECKOUT" rev-parse refs/heads/BRANCH` at both
ends, and say in the report that the host does not have it. Where the run's own fixes went on that branch, the end is
VERIFIED when `git -C "$CHECKOUT" log --format=%H HEAD_SHA..BRANCH` lists the recorded fix commits and nothing else, and
`git -C "$CHECKOUT" merge-base --is-ancestor HEAD_SHA BRANCH` holds: a branch that was set back has lost that head.
