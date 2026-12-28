# Rare cases

Read a section when SKILL.md or `session.md` sends you to it.

## A check that runs only sometimes

A check that ran in some baseline runs and not others, or whose running depends on a condition, whatever those runs showed: a check that runs 9 times in 10 is in all three of them 73% of the time. List these from the gate's own sources (skips, optional tools, sampling, time limits, conditional discovery) as well as from the runs, and again from each fix's diff, which can make a check conditional. Then:

1. Find what decides whether the check runs, and hold that so it runs, in the baseline and in every later run (in a run of its own, where that stops another check). It must then run every time, as any other check. Where what decides is known but cannot be met here (another operating system, a credential), record the check as not executed, with what it needs, and compare no counts.
2. Where what decides cannot be found or held, compare counts, for each fix before it is retained, and for the final state, against the untouched code, whether or not the gate's own run executed the check: a fix can make it run less often, and one run, or three, cannot tell. Use the smallest command that keeps what decides whether the check runs (the gate's wrapper, the test discovery, what runs before it), or the full gate where that is not known. Run it 30 times on the untouched code and 30 on the changed, alternating. Compare only complete sets: finish one that was cut short first. A comparison not made, for its length or any other reason, leaves the check unresolved (step 4). The test is in `references/probes.md`, "Order and flakiness".
3. A fall at least as large as chance alone would give at most 1 time in 20 is treated as a weakened gate, unless something other than the change is shown to account for it (then compare again without it). Any other fall is unresolved: add 30 runs of each, once, and compare all 60 with 60.
4. For a fall still unresolved, report both counts, and do not retain the fix, or accept the final state, without the user's decision. When nobody can answer, leave the fix out and keep it as a patch with the report, so the user can still take it; for the final state, report the gate as INCONCLUSIVE, with the counts, and revert nothing for that alone.

A check that ran in every baseline run, and that nothing shows to be conditional, must run in every later run. One that is missing is first run on the untouched code, up to 30 times: missing there too, it is intermittent, and judged as above; otherwise the gate is weakened.

A check of intermittent execution is judged by this rule for every fix, whatever this run executed: a fix that makes it run less often is reverted too, and one left unresolved is not retained without the user's decision.

## A check that a fix lets the gate reach

A failure in a check the baseline never reached (an earlier failure stopped it) is newly exposed, not yet new. Run that check on the untouched code after what preceded it in the gate, in the same order, carried on past the earlier failure (`;` for `&&`, or the runner's option to continue after a failure), not alone, since a check before it can leave the state it fails on. Where the earlier check fails there and passes with the fix, as it usually does, run it there twice: with the state that check leaves on the untouched code, and with the state it leaves under the fix (a generator's output, for example). If it fails there each time, for the same cause (the same assertion and message, or the same error at the same place), it is a finding of its own and does not revert the fix. If it fails only with the fix's state, what the fix writes is in question: the failure is new, unless something other than this check shows that state to be right (the project's documentation, a known good copy), and then it is a finding of its own. Where that order or a state cannot be reproduced there, the cause is unresolved: say so in the report, and treat the failure as new. If it passes, or fails for another cause, the fix's failure is new.

A check that a fix lets the gate reach for the first time has no baseline yet. Once its failures are judged as above, run it three times with that fix in place, and compare every later fix, and the final state, with what it executed and failed there: on the untouched code a test that this fix repaired fails, and would hide what a later fix breaks. A test of it that fails in some of those runs is run on the untouched code in that way too, and judged by the counts above: if it was intermittent there, it takes back no fix by that alone. If it cannot run there at all, whatever state it is given, nothing
shows that the fix made it fail: it is a finding of its own, with its rate, and takes back no fix either. If it ran there and always passed, the fix's failure is new.

## Docker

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

## Build daemons that run already

The box hides the registries of Gradle's, mvnd's and Kotlin's daemons, so that a build there does not go
to one of the user's that runs already: in their usual places, and in those that `GRADLE_USER_HOME` and `XDG_DATA_HOME` name, not
where a property names another. So before the first build with one of these, in the clone:

```sh
{ env; cat ~/.m2/mvnd.properties "${GRADLE_USER_HOME:-$HOME/.gradle}/gradle.properties" gradle.properties; } 2> /dev/null |
  grep -E 'daemon\.registry\.base|mvnd\.(registry|daemonStorage)|runFilesPath'
```

Where that prints a line, build nothing until the user has ended those daemons (`gradle --stop`, `mvnd --stop`; Kotlin's by
its process), and say so in the report.

## The user's own places for installs and builds

A build directory that the user's Cargo configuration gives to all their checkouts (`build.target-dir`, `build.build-dir`) does
what the variables that `layout.sh` unsets do: a broken head's tests pass on another clone's build, and the user's own next
build runs a clone's code. So in each clone of a Cargo project, before its first build, `cargo metadata --no-deps
--format-version 1`, in the directory where the gate runs cargo, must name a `target_directory`, and a `build_directory` where it names one, inside the clone. Where
one is outside, export `CARGO_TARGET_DIR` and `CARGO_BUILD_BUILD_DIR`, both as `target` in the `workspace_root` that it
names, in every shell that works on that clone, after `layout.sh`. Any other variable of the user's that gives all their
checkouts one place for an install or a build (`env | sed -n 's|^\([A-Za-z0-9_]*\)=/.*|\1|p'` names those that hold a path) is unset there too, and so is any that leads into the
checkout (`env | grep -F "$CHECKOUT" | cut -d= -f1`: a `--require` in `NODE_OPTIONS`, say): a clone would run its code.

`UNSET in this shell` names each such variable that was set. Where the gate reads one of them, or calls a tool of the
environment by its name (`pytest`, not `uv run pytest`), each clone gets one of its own, in every shell that works on it,
after `layout.sh`: `export VIRTUAL_ENV="$PWD/.venv" UV_PROJECT_ENVIRONMENT="$PWD/.venv" PATH="$PWD/.venv/bin:$PATH"`, or
`export CARGO_TARGET_DIR="$PWD/target"`, in the project's directory of that clone. Where `UV_PYTHON` named the Python that
the project is to have, the clone's environment is made with it (`uv venv --python` and that path). `YOURS` says that
`python` still leads to an environment of the user's, by pyenv's shims, say: no clone is made until it does not. `NO PIP HERE`
is the answer of a bare `pip` where the clone's environment has none, as uv's have not (`uv venv --seed`, or `uv pip`).
A step that names the user's place by its path
(`/target/debug/app`) runs what is there, and passes on it: search the gate's commands and scripts for each path that
`UNSET` or `cargo metadata` named, and report such a step as not run. So too one that names the checkout by its own full path,
as projects that live in a container do (`/app/...`): before anything is installed there,
`git -C "$S/probe/clone" grep --no-index -nIwF -e "$CHECKOUT" -e "-I$CHECKOUT" -e "-L$CHECKOUT" -e "-C$CHECKOUT"` finds
it, in a copied `.env` and in submodules too, but not one spelled `~/...`, `$HOME/...` or through a link, nor straight after another
letter (`-o/app/x`); a relative `./app/...` is listed as well. `$CHECKOUT` has no slash at its end, as `pin.sh` writes it.

`layout.sh` looks at variables and PATH, not at what the user's tools' own configuration says (`uv.toml`, `pip.conf`,
`.yarnrc`). In the box, an install that would go to the user's stops, or, where that is in their home, goes to `$S/home-layer`. Without the box, ask each installer that the gate calls where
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

## A checkout that another user owns

Do not work on a checkout that another user owns (you are root, say): git refuses to read it, "dubious ownership", and
where it does not, even a `git status` can leave a file there that its owner cannot use. Work from a copy that you own:
the host's clone, or one that the user makes for you. `CHECKOUT` is that copy then, and the fixes go to the user as a
bundle (`session.md`, *The branch of the fixes, and its hand-over*). The end of the run then looks at the copy: look at the user's own checkout too, `find /their/checkout/
-name .git -prune -o -cnewer "$S/started" -print` (a deleted file shows as its directory), or say in the report that it
was not looked at.

## What a clone gets from the checkout

A clone's `origin/main` is the checkout's own `main`, which can be behind the host's or ahead of it. Where a step of the
gate compares with it (changed files, affected packages), give each clone the host's first: `git -C "$S/probe/clone" fetch
-q --no-tags https://github.com/OWNER/REPO +refs/heads/main:refs/remotes/origin/main`. A submodule whose `url` in
`.gitmodules` is relative (`../lib.git`) is looked for beside the checkout too, not on the host: give each clone the host's
address before its setup, `git -C "$S/probe/clone" remote set-url origin https://github.com/OWNER/REPO` (pushes stay closed).

## Logins

A login of the user's that a step renews is renewed in `$S/home-layer` alone, or nowhere where the box cannot
write its file, and theirs can be dead by then. So no step that uses such a login (a cloud's or a host's command-line tool)
is run with their home: it gets an empty one (`newhome`) and a login that the user makes for the run, or it is not run, and
the report says so.

`renewed` names what a step renewed all the same; it does not know every login. Show the user each name before `$S/home-layer`
is removed: the login in their home can be dead, and the file named has a newer one. They log in again, or take it from there
themselves: never copy the file over theirs, which can have a newer login than it, or other settings. With no answer, leave
`$S/home-layer` where it is, and say so in the report.
