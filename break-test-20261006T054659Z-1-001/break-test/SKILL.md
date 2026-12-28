---
name: "break-test"
description: Adversarially probe a project for realistic build and test failures (clean-checkout builds, lockfile and dependency drift, stale generated code, missing env vars, toolchain mismatches, order-dependent or flaky tests, races, timezone and locale assumptions, offline installs, permissions, resource limits) and, for a change with runtime behaviour, test what the changed code claims. Prove each failure with a repro command, then apply minimal fixes as separate commits, keeping only fixes that demonstrably remove the failure and keep the build green. Use whenever the user asks to break-test or harden a build, to test a branch or pull request before a merge or release, to hunt flaky tests, or asks "what could break our CI / our build" or "is this safe to merge", even if they never say "break-test". Not for load or performance testing, chaos tests of running services, debugging one known bug, or a review by reading alone.
compatibility: An agent with a shell and file access, git and Python 3 (a fallback for projects without git is described). The scripts are for Linux with GNU tools and util-linux; on macOS and in most containers the protected environment that they make (the box) cannot be made, and the section "Where the box cannot be made" says what is done then. gh is needed for pull requests alone.
---

# Break Test

## Purpose

Identify the realistic ways this project's build or test suite can fail, demonstrate each failure with a reproducible command, and apply the smallest fix that removes it. A fix is retained only if it removes the demonstrated failure and leaves the build and tests at least as healthy as the recorded baseline. Everything that cannot be fixed under those conditions is reported as a risk.

Two kinds of probe serve that purpose. Environment probes (section 3) change the conditions the project runs under. Contract probes (section 3A) test what the changed code claims, such as that a process is still owned, that a tree is empty, or that a signal was sent, by building the counterexample that would make the claim false. A gate that is green in every environment does not show the code's reasoning is sound, and a doubt raised by reading code is not a failure until it has been reproduced.

Breaking things on purpose is safe only because of section 0: everything runs in throwaway clones, inside a box in which a run cannot write the user's files and tools. Complete section 0 before any probe or fix. Where the box cannot be made, that protection is missing, and *Where the box cannot be made* says what to do.

## Sizes

Choose one, tell the user in a sentence which and why, and go on; their word wins. The report's first line names it, and *Not probed* lists what it left out.

- **Quick:** a small change that is to be merged and that has no process, concurrency, cleanup, persistence or security code in it.
- **Standard:** everything else. The default.
- **Full:** a release, a change with such code in it, or when the user asks for it.

| | Quick | Standard | Full |
|---|---|---|---|
| Baseline (section 2) | 2 runs | 3 runs | 3 runs |
| Environment probes (section 3) | 1, 2 and 3, and each whose subject the change touches | all; 4 with the declared version and CI's oldest; 7 with ten repeats of the time-sensitive files | all, as written |
| Contract probes (section 3A), where the section applies | the five hypotheses with the worst consequences | all | all |

No size leaves out: the pinned commit, throwaway clones, the box or the user's yes, the control before a failure counts, the comparison by what failed *and* by what ran, the recheck of each fix, the kept script of each counterexample that was reproduced, the final gate in a new clone with an empty home directory, and the look at the user's checkout at the end.

## An ordinary run

The whole procedure in the order it is done. `SKILL` is the directory of this file. The sections below say what each step means; `references/session.md` has its commands.

1. Choose the size.
2. `sh SKILL/scripts/pin.sh start CHECKOUT ...` pins the commit and makes the scratch directory `$S`, with a copy of every script and a `layout.sh` that is filled in (section 0, item 1).
3. Begin every shell with `. "$S/layout.sh"`. It defines `mkclone`, `boxed`, `fresh`, `newhome`, `recheck` and `outside`.
4. Map the build (section 1), by reading alone, and write its commands into the `step` lines of `$S/gate.sh`. Then ask, in one message, all that *Decisions that are the user's* wants asked before the first run.
5. `mkclone probe/clone`, and set the clone up in the box: `boxed` with a script on its input.
6. Baseline (section 2): the gate, as often as the size says; `summarize.py` writes what failed and what ran.
7. Environment probes (section 3), one at a time, `fresh` before each. Append each limit you meet to `$S/limits.md`.
8. For each failure that the baseline does not have: the control first. Then it is a finding or a probe defect.
9. Contract probes (section 3A), where the change has runtime behaviour: the hypotheses from a fresh reader.
10. For each finding that is yours to fix (section 4): the smallest fix, the repro, the gate, a commit, `recheck`, the hand-over.
11. The final gate (section 5): a new clone, an empty home, compared with the baseline and with probe 1.
12. Look at the user's checkout: nothing of the run's may be in it.
13. `sh "$S/pin.sh" end` reads the commit again and says whether the result still belongs to it.
14. Write the report from the template, `$S/limits.md` in it, and hand it over with the branch.
15. Remove the scratch directory, but not the kept counterexamples, nor a login that `renewed` names.

| Read | When |
|---|---|
| `references/session.md` | before step 2: the scratch directory, clones, box, gate script, hand-over |
| `references/probes.md` | at step 7: tested commands for the environment probes |
| `references/contract-probes.md`, then `references/contract-recipes.md` | at step 9: the method, then its scripts |
| `references/process-probes.md` | for code that starts, watches or signals processes, or has platform branches (probes 7 and 8) |
| `references/rare-cases.md` | when a check runs only sometimes, when a fix lets the gate reach a check for the first time, and when the session's rules send you there: a machine without the box, Docker, build daemons, uv, pip and Cargo settings, another user's checkout |
| `references/pinned-branch.md` | when the environment allows no new branch |
| `references/fetchproof.md` | when a cause or a recommendation rests on how a third-party tool behaves |
| `references/history.md` | never during a run: where the rules come from |

## Principles

1. **Reproduce before reporting.** A failure counts only after it has been reproduced with a command whose output you observed. A problem suspected from reading code is a risk marked *unverified*, never a finding.
2. **A probe can manufacture a failure.** Probes change the environment, and the change itself can break tests the project never claimed to support under that change. Before a failure under a probe becomes a finding, run the control described in section 3; a failure that disappears when the probe's own setup is corrected is a *probe defect*, reported as such.
3. **Never damage the user's work.** Probes and fix attempts run in an isolated copy. The user's checkout, uncommitted changes, and environment outside the project are never modified except by the fix commits described in section 0, the corpus and report commits, and, where the user chose to keep them there, the kept counterexamples (section 3A, step 5).
4. **Minimal change.** Each fix is the smallest edit that removes the root cause. No new dependencies, refactors, or behaviour changes without the user's decision.
5. **Verified means both checks passed.** A fix is verified only when the repro passes, in a new clone too (section 4, step 6), *and* the gate shows no new failures against the baseline. A green gate alone proves nothing was broken, not that anything was fixed.
6. **Null results are results.** A probe that finds nothing is evidence of coverage and goes in the report with its command. A run whose findings are all Low, or empty, is a legitimate outcome; do not promote a severity or invent a risk to make the run look productive.
7. **External facts are fetched, not recalled.** The build's own behaviour is observed by running it. How a third-party tool behaves (what a package manager's policy does, what a runtime's default is, what an advisory covers, what a flag enforces) is an external fact: when a finding's cause, a remaining risk's recommendation or a *Not probed* justification rests on one, that fact is closed through Fetchproof so it traces to a fetched page, and the report cites the evidence row. With no kit available the claim is written as *unverified* and never promoted. See *External facts* below.
8. **Report exactly what was done.** See *Reporting standards*. The report must not claim more coverage, more certainty, or more success than the evidence supports.
9. **Test the claim, not the code path.** A test that calls an API and sees it succeed has not tested whether the object it acted on is still the one the code means. When code says something is owned, identified, alive, absent, terminated or verified, find the observation that is meant to establish it, and probe the case where that observation is true and the claim is false. Reaching a line is not testing its guarantee.

## Definitions

- **Gate:** the set of commands that must pass for a change to be retained, normally install, build, typecheck/lint, and tests.
- **Fast gate:** a subset of the gate (build plus the tests covering the touched area) used per fix when the full gate is slow.
- **Baseline:** the gate's results on the untouched code, recorded before any change, as the *set of failing test identifiers* and the set of what ran, not as counts.
- **Probe:** a controlled attempt to trigger a specific class of failure.
- **Control:** a rerun of the failing tests that changes one thing, to decide whether a failure belongs to the project or to the probe: the probe's own setup corrected with its condition kept (a failure that then vanishes is a probe defect), or the probe's mechanism kept with its condition removed (a failure that then remains is not the condition's).
- **Finding:** a reproduced failure with a recorded repro command, root cause, severity, and likelihood.
- **Probe defect:** a failure caused by the probe's own setup, shown by a control. Recorded in the report, never as a finding.
- **Claim:** something the code, its comments, its documentation, its tests or its messages say is true at run time, written as a statement that could be false ("no signal goes to the group's id after its leader is reaped").
- **Hypothesis:** one specific way a claim could fail, with its preconditions and a way to force them. A hypothesis becomes a finding only once a contract probe has reproduced it.
- **Checkout:** the user's own working copy. **Scratch directory** (`$S`): the one directory outside it that holds all that the run makes.
- **Box:** the protected environment that `boxed` makes on Linux. What runs in it can write in the scratch directory and in the machine's temporary directories, but not in the checkout or in the user's tools; what it writes in the home directory goes to a layer of its own; what it starts ends with it. It answers `NO BOX` where the system cannot make one.
- **Disposable machine:** a machine or container that holds nothing of the user's (no files, tools or logins they would miss) and is thrown away after the run.
- **Weakened gate:** a gate that checks less than it did at the baseline, whatever its exit status.
- **Void run:** a run that shows nothing, neither green nor failed: its setup cut it short, or the commit it was for has moved.
- **Kept counterexample:** the script of a reproduced finding, stored where the next run finds it (section 3A, step 5).
- **Kit, evidence row, corpus:** Fetchproof; one row `E-nn` of its table, which ties a statement to a fetched page; and the pages it fetched, with their ledger.

## Decisions that are the user's

Ask the user and wait for an answer before:

- Any run, the baseline's too, that could reach real external services: deployments, package publishing, production databases, paid APIs, email or messaging. If unsetting an environment variable could make the code fall back to a production URL or real credentials, do not run the probe; record it under *Not probed*, with the variable and what it could reach, and as a remaining risk: nothing was reproduced.
- Copying a local file with credentials (`.env`) into a clone. Say how many runs will use it (20 to 30 in a standard run), and, by the names of its variables, what it points at. Prefer test values.
- Any fix that requires a decision the user should own (section 4, step 2).
- Any single probe, or comparison of counts taken as a whole (section 2), expected to run longer than approximately 15 minutes.
- The first run on this machine of a project the user has not run here before, unless the machine is disposable: its install scripts, build and tests run with the user's permissions and can write wherever the user can, a clone or not. So too the first run of a change to those scripts, or to what they run, that the user has not seen: read that part of the diff first, and name it when you ask.
- Any run in a clone where the box cannot be made (`NO BOX`), unless the machine is disposable: a clone's install can then reach the user's own tools. *Where the box cannot be made* has the question.
- Any step that uses Docker, or a service of the user's that is there already, unless the machine is disposable (`references/rare-cases.md`, *Docker*, and `references/session.md`, *Clones and the box*, say what to tell them).
- Working on a project that is not under version control.

When nobody can answer (an unattended or scheduled session), do not assume consent and do not block: skip the item, finish everything that does not depend on it, and record it under *Not probed* or *Remaining risks* with the decision that is needed.

## Procedure

### 0. Isolate the work

Isolation serves two purposes: probes must not affect the user's work, and every retained fix must be individually reviewable and revertible. Choose the setup that satisfies both in the current environment.

1. **Pin the commit under test, first of all.** A result belongs to one commit. `pin.sh start` reads that commit from its source (the pull request's head and base from one response of the host's API; for a branch without one, `git ls-remote` of the host; or the checkout's own branch), never by typing an identifier. It makes the scratch directory, checks that the fetched commit is the one it read, and records it in `$S/provenance.txt`. Where the checkout has commits on top of this head (`pin.sh start` says `NOT TESTED: the checkout has N commits of its own`), ask the user which is meant; without an answer test the checkout's own branch, so that their unpushed work is what is tested. Where it says `APART`, ask too; without an answer go on with this head, since the other can be one that the host has replaced, and say so in the report. `pin.sh end` reads the source again and records HEAD UNCHANGED, HEAD MOVED or HEAD NOT READ. That says nothing about the build. If the head moved, the run is void for the new one (section 5, *When to stop*); the run's own recorded fix commits are no such move. If it cannot be read, the run is unverified, not passed. A result is for that head, not for its merge with a base that moved since.
2. Run `git --no-optional-locks status`, which writes nothing. If there are uncommitted changes, tell the user they are excluded from testing and ask whether they want to commit first (then pin again: the head is another).
3. **Default setup:** perform all work in throwaway clones, and commit each retained fix, as its own commit, on a new branch `break-test/<YYYY-MM-DD>` of one of them. After every commit on it that passed the recheck of section 4, step 6, and every revert, corpus or report commit, hand that branch to the user's repository with a `git fetch` from the clone, which adds or fast-forwards the branch, runs no hook from a hooks directory, and changes no file, hook or configuration there (as a bundle file for the user to fetch, where the checkout belongs to another user than the one you run as). The commands are in `references/session.md`, "Session layout". Not a git worktree: it shares the checkout's hooks and configuration, and an install script that writes either writes the user's own.
4. **Pinned-branch setup:** if the environment restricts the session to a single branch or does not permit new branches, `references/pinned-branch.md` says how each fix is verified in a clone and committed to the current branch as a patch, alone, with no hook run.
5. Keep every throwaway clone, cache, and temporary directory under one absolute path outside the checkout, and refer to it by that path. Make every clone of the checkout with the recipe's `mkclone`, not a plain `git clone`, which hard-links the checkout's object files, can share its hooks directory, and starts at whatever the checkout has checked out. A clone is not a sandbox: what runs in it can write wherever you can. `mkclone` rejects a clone with a link that leads out of it: run nothing in a rejected clone. State-changing git commands (`checkout -- <file>`, `reset`, `clean`, `stash`) are run only after confirming the current directory is a throwaway copy. In the user's checkout, the only git operations during the run are `status`, `diff`, `log`, `merge-base`, `rev-parse`, reading `config user.name` and `user.email`, what `pin.sh` reads, and the `fetch` of item 3; in the pinned-branch setup, the recipe's commands that commit a fix, or undo one, instead of the `fetch`. No setup, install or build step runs there.
6. A clone lacks local-only files (`.env`, credentials, build output, installed dependencies). If the gate cannot run without them, record that as a clean-checkout finding. Copy such files in only with the user's confirmation and never commit them.
7. Run probes that deliberately corrupt state (lockfiles, caches, generated files) in a separate throwaway clone, and go on in a new one: `git reset --hard` and `git clean -ffdx` do not make a clone new, since they leave what is in its submodules and its `.git`. In the user's checkout these commands delete work that nothing brings back: never run them there, and name the clone where you run them (`git -C "$S/CLONE"`), whatever directory the shell is in.
8. Do not modify anything outside the project: no global installs, no changes to shell profiles, `~/.npmrc`, global git configuration, system permissions, or network settings, and no clearing of shared caches. Simulate conditions per command instead: inline environment variables, a temporary cache directory, offline flags, `ulimit` in a subshell. If a probe requires a tool the project does not have (a random-order plugin, the declared toolchain version), install it into a session-local directory, never into the project's manifest or the machine's global state, and record that the environment lacked it. All that runs in a clone, its setup, build and tests, and each git command that can run a hook (`commit`, `revert`, `switch`, `bisect`), runs in the recipe's box (`boxed`), where the user's files and tools cannot be written. A step of the gate can itself install into the home directory, or beside the user's toolchain (`mvn install`, Gradle's `publishToMavenLocal`, `cargo install`, `go install`, `npm link`, `npm install -g`, `gem install`), and replace what the user has there: run every gate that has such a step with an empty home directory (the recipe's `newhome`), the baseline's and each fix's too.
9. **No version control:** with the user's confirmation, copy the project to a temporary directory and initialise a git repository there so the rest of the procedure applies. Deliver fixes as a patch file rather than commits.

### 1. Map the build

Record the following before probing:

- Build system, package manager, and declared toolchain versions (`.nvmrc`, `.node-version`, `engines`, `.python-version`, `go.mod`, `rust-toolchain`, Dockerfile base images), together with the versions CI actually uses and the versions present in your environment. A gap between declared and present is itself the first toolchain probe: run the gate on the declared version, installed session-locally if necessary, and note whether the project *detects* the wrong one.
- The environment you are in: operating system, whether you run as root, CPU count, and which CI steps cannot run on it (another operating system, a GPU, a signing identity). These go in the report, because they bound what the run could show.
- Exact commands for install, build, typecheck/lint, code generation or formatting checks, and each test tier. Prefer the CI configuration over the README as the source of truth, and record any drift between them as a finding. In a monorepo, record per-package commands and whether the root command covers all packages.
- Services the tests depend on (databases, caches, containers, emulators), whether the suite can run without them, whether one of the user's own is there already where the tests look for it (they would write to it), and which steps use Docker, which the box does not hold (`references/rare-cases.md`, *Docker*).
- Approximate duration of the full suite, and the disk that one clone takes with its install and build: a run keeps five or more of them, so compare it with `df -h "$S"`.

Define the gate from these commands, with the environment that CI gives them (`CI=true`, and what its configuration sets): where `CI` is unset vitest, for one, writes a missing snapshot and passes. Read first what the project does only where `CI` is set: a step meant for CI's own throwaway machine (one that writes a global configuration, publishes or deploys) is not part of the gate here: leave it out and say so, or ask the user. Tests alone are insufficient because a change can pass the tests and still break the build or the type checker. If the full gate exceeds approximately 10 minutes, also define a fast gate for per-fix checks, and run the full gate at checkpoints and at the end.

### 2. Record the baseline

Run the full gate on the untouched code as often as the size says, and save for each run **the set of failing test identifiers** and **the set of what ran**. Every later decision to keep or to revert is a comparison with these two sets. `gate.sh` and `summarize.py` do most of this; the rules behind them:

1. **Sets, not counts.** Use the test runner's machine-readable report. An unchanged count can hide one test that started failing while another started passing.
2. **What ran, too.** Save what each run executed (the tests run, the checks reached), compare it with what CI executes, and compare it again in every later decision (section 4, step 5, and section 5): an unchanged failing set can hide checks that no longer run. A check that ran in every baseline run must run in every later one. One that did not is a matter for `references/rare-cases.md`, *A check that runs only sometimes*.
3. **Nothing from a result cache.** A result replayed from a cache did not run: switch result caches off for every run, probes included (`go test -count=1`, or the like option of Turborepo, Nx, Gradle or Bazel). Such an option can still store what the run built: switch a cache that others read (a remote one) off altogether, by its own option, or a probe's build is replayed for them; where that cannot be done, ask the user.
4. **Nothing from an earlier run in the clone.** A file that an earlier run left can let a test pass. `fresh`, before each run, gives it a new and empty temporary directory, and lists what changed in the clone since its first run, in ignored directories too. (It prints the number of files under each top entry, then the directories, and the name of the file that lists them all, to be read where the print was cut; a later install and your own edits show too, and an install that hard-links from a cache, as uv's and pnpm's do, in any clone.) Where the runs left more than a test runner's own cache, a pass of the next run counts only if a new clone of the same commit gives it too, alone in a directory of its own (`mkclone NAME/clone`), since a run can leave files beside its clone as well. `fresh` does not look there, nor in the clone's `.git`. `gate.sh` says `NOT A NEW CLONE` from the second baseline run on: that is expected.
5. **Nothing from the home directory** (`~/.cache`). Nobody looks there, so the clean-checkout and offline probes, the recheck of a fix (section 4, step 6) and the final gate take an empty one.
6. **Nothing from fixed places outside the clone** (`/tmp/x`, a local service's data). Search the tests for them. Before the clean-checkout probe and the final gate, move away what the runs made there (`outside` lists what is new or changed in `/tmp`, `/var/tmp` and `/dev/shm`, three levels deep), never a running service's files, or say in the report that a pass can rest on it, as it can on what was there before the run, which `outside` does not list.
7. **All that CI runs.** A gate that stops at its first failure can be stopped before its later checks by something only a fresh clone lacks, such as the project's hooks or local configuration. Set up each copy as the project's own setup does (section 0, items 6 and 8 still hold) until the full gate executes everything CI does (but for what section 1 leaves out). A run that the setup cut short is void, neither green nor a baseline. A run that stops early at a failure of the project's own, one CI would meet too, is not void: that failure is a finding, and the checks after it are recorded as not executed, never as passed.
8. **The fast gate has a baseline of its own scope,** where section 1 defined one: recorded the same way, with everything section 1 defined for it.
9. **One suite at a time on the machine.** A second suite running concurrently is a timing probe nobody asked for, and a failure it causes will be misattributed. Queue runs rather than overlapping them.
10. **In a containment** that its descendants cannot leave and whose processes can be counted: the box, a cgroup (`systemd-run --user --scope` on Linux), a container, or a Windows Job Object. A process group (`setsid -w`) is not enough when a descendant may start its own session. Stop the run through it and check that it holds no process before the next one starts; never stop a run with a pattern that can match another. Where there is none of these, *Where the box cannot be made* says what is run and what is not.
11. **An interrupted run is run again** from the start, once its containment holds no process, and the report says so: one that a restart of the machine or container, or a time limit on the job that ran it, cut off (not where the test itself waits for what the probe took away, as in the signal recorder's recipe: it would wait again).

What the runs show decides what a fix is judged by:

- **Stable and green:** retain a fix only if the gate remains green.
- **Consistent failures:** record them as findings (or, when the project documents and checks them elsewhere, as context). Retain a fix only if it introduces no failures beyond the baseline; otherwise every fix would be reverted for a cause it did not introduce.
- **Intermittent failures:** record them as findings with the observed failure rate. When such a test fails after a fix, rerun it twice before attributing the failure to the fix. If it fails in either rerun, compare how often it passes before and after the fix by the counts of `references/rare-cases.md`, *A check that runs only sometimes*: failing now and then before is no excuse for failing most of the time after.
- **Gate cannot run** (install or build broken): this is the primary finding. Report it and ask the user how to proceed, since no fix can be verified until it is resolved.

### 3. Probe

Work through the list in order; it is ordered approximately by how often each cause breaks real builds. Skip what does not apply and record each skip with its reason. Use the commands appropriate to the project's ecosystem; those in parentheses are examples, and `references/probes.md` has tested shell recipes. Record the exact command for every probe, including probes that found nothing, so the user can rerun them.

**The control, before any failure counts.** When a probe produces a failure the baseline did not have, rerun the failing tests under the same condition with the probe's own setup corrected (for example loopback brought up in the network namespace, the external network still absent). If the failure vanishes then, it is a probe defect: record it under *Probe defects*, fix the probe, run it again, and only then read the result. Where the probe imposes its condition through a mechanism of its own (a start-up shim, a wrapper), also rerun with the mechanism kept and the condition removed (the same shim removing nothing): a failure that remains there belongs to the mechanism or the project, not to the condition. A failure that vanishes only when the condition is removed (the timezone restored, the API put back) shows that the condition causes it, which a real finding and a probe defect both do; it is a finding when the failing code is a path a real environment with that condition takes (a test or branch that runs only where the condition cannot occur fails for the probe's reason). Known traps: a fresh network namespace has its loopback interface down, which breaks every test that uses a local fake server; two suites running at once produce timeouts; a shortened `PATH` hides the toolchain itself.

1. **Clean checkout.** Fresh clone, alone in a directory of its own (`mkclone clean/clone`), empty caches and an empty home directory (`HOME` and `XDG_CACHE_HOME` new ones), build and test: the full gate, its failure set and what it ran saved as the baseline's are, since the final gate is run the same way and compared with it. Detects uncommitted files the build depends on, gitignored generated files, and reliance on cached artifacts.
2. **Lockfile and install integrity.** Strict install from the lockfile (`npm ci`, `pnpm install --frozen-lockfile`, `uv sync --locked`, fresh virtualenv with `pip install --require-hashes`, `cargo build --locked`, `go mod verify` and `go mod tidy -diff`). Detects lockfiles out of sync with manifests, unpinned ranges, missing hashes. Read the installer's warnings as well as its exit code: install-script policies, engine warnings and deprecations are findings when they contradict what the repository says it does.
3. **Generated code and formatting.** Rerun every code generation and formatting step the project defines, then `git status --porcelain` and `git diff --exit-code`. Scripts the project labels "maintainer-only, never run in CI" are exactly the ones to run here, in the throwaway clone: they are the ones nothing else checks. Detects committed output that has drifted from its source, a frequent CI-only failure.
4. **Toolchain versions.** Compare declared, CI, and local versions. Build with the declared version, with the oldest version a CI job uses for each component it gates (installed and cached under the scratch directory, selected explicitly and its version recorded, running that job's commands), and with another version that is available or installable. Where the declared range has no upper bound, the other versions are the newest release and the newest pre-release of each component CI gates (`references/probes.md`, *Another toolchain*, says why, and how a failure on a pre-release alone is classified). If the gate *succeeds* under a version the project declares unsupported, that is a finding: the constraint is not enforced, and a contributor can get a green run that proves nothing about the shipped runtime.
5. **Environment variables and configuration.** Enumerate every environment variable and configuration value the build and tests read (search for the runtime's accessor, for example `process.env`, `os.environ`, `os.Getenv`). Run with the environment emptied to the minimum (`env -i PATH=... HOME=...`), then with each required value unset and empty, inline and per command, subject to the rules above. Detects crashes without a clear message, silent defaults, and tests that require secrets.
6. **Test isolation and order.** Run tests in random order with a recorded seed, at least twice with different seeds, and individually (`pytest -p randomly`, `jest --randomize`, `vitest --sequence.shuffle --sequence.seed=N`, `go test -shuffle=on`, `rspec --order random`), with the project's retries switched off, as in probe 7. pytest-randomly shuffles every later run of the environment that it is installed in: give this probe a clone of its own (`mkclone order/clone`). Detects shared state, leftover files or database rows, and leaking global mocks. A runner configured with isolation off is the prime candidate.
7. **Flakiness and races.** Repeat the suite or the timing-sensitive files many times (`go test -race -count=20`, `pytest --count=20`, or a shell loop of ten or more), one run at a time, and in parallel only where the project itself runs in parallel, with the retries that the project configures for its tests switched off: a test that passes on its second try reads as passed. Detects timing assertions, sleeps, unawaited asynchronous work, fixed ports. Report the rate numerically. For code that signals or kills processes, also record whom it would signal (`references/process-probes.md`, *Signal targets in process-supervision code*): the system reuses ids, so a late signal can reach an unrelated process.
8. **Locale, timezone, platform.** Run with a timezone far from UTC (`TZ=Pacific/Kiritimati`, `TZ=America/St_Johns`), with `LANG=C LC_ALL=C`, and with a non-English locale, once it is shown that the machine has that zone and that locale: a missing one is replaced without a word, and its run is NOT PROBED. Clone with `-c core.autocrlf=true` and rerun the checks that hash or compare committed bytes. Search for hardcoded path separators, imports whose case does not match the filename, line-ending assumptions, and shell-specific scripts. **Platforms CI runs and you cannot:** find the code's platform branches (`sys.platform`, `os.name`, `process.platform`, `hasattr` checks, `except AttributeError` or `ImportError` around an operating-system call) and run the tests that cover them with the session's own APIs removed (`references/process-probes.md`). Otherwise a fallback path that only another operating system takes is first run by that operating system's CI, after the review. This is not a run on that system, and the report says so.
9. **Network and registry.** `npm ci --offline` against an empty cache fails for every project and proves nothing; probe instead what must work *after* install: run every provisioning step and the whole test suite with external network removed, loopback up (`unshare -rn` plus bringing `lo` up, see the recipes) and an empty home directory, but for what the install step itself keeps there. Detects tests and setup scripts that silently reach the network, and provisioning that cannot explain what it needs. Search for build-time downloads: postinstall scripts, `curl` in Makefiles, unpinned container tags, `latest`.
10. **Permissions and filesystem.** Executable bits on committed scripts, writes to absolute or read-only paths, temporary files that are not cleaned up, very long paths, half-made state directories left by an interrupted run. If you are root, permission probes are void (permission bits are not enforced for root): record them as not probed with that reason rather than reporting a pass.
11. **Resource limits.** Constrain workers and memory where the runner supports it (`--maxWorkers=1`, `NODE_OPTIONS=--max-old-space-size=512`, `ulimit -n 256` in a subshell). Show that the limit reached the process that ran the tests (Node: print `v8.getHeapStatistics().heap_size_limit` there; a script that sets `NODE_OPTIONS` itself replaces yours); where it did not, the probe is not probed. Detects tests that pass only on large machines. Never run anything that could hang or exhaust the host.
12. **Dependency health.** The ecosystem's audit tool for known-vulnerable or deprecated packages, separately for production and development dependencies, duplicate or conflicting versions, circular imports. Normally report-only (section 4, step 2), with the proposed fix and whether it is a major change.

Stop when the list is complete. Do not describe the search as exhaustive; the report's *Not probed* section records where it was not.

### 3A. Contract probes

Run this for a change that adds or alters runtime behaviour or a runtime guarantee: process supervision, concurrency, cleanup, ownership of a resource, persistence, a security boundary, platform branches. Configuration counts when it sets such behaviour, for example a security policy, a limit, a timeout or retry setting, or an isolation setting. Skip it, and record the skip, when there is no change to test (the user asked to harden the build as it is), or when the change makes no material change to runtime behaviour, as a documentation-only change normally does.

`references/contract-probes.md` is the method, and what the reviewer of step 1 gets; `references/contract-recipes.md` has the scripts. In short:

1. **A fresh reader writes the hypotheses,** not you: you have already accepted the change's reasoning. It gets the files at the pinned commit, the diff and the method, and nothing of earlier reviews. It writes each claim of the change as a statement that could be false, and looks for the way it fails.
2. **One counterexample per hypothesis:** the smallest deterministic test that forces the hypothesis's preconditions on the pinned commit, and shows that the operation under test happened.
3. **The controls of section 3.** A test that only reaches the suspect code is not a counterexample: it must fail for the reason the hypothesis gives.
4. **Each hypothesis ends as exactly one of** REPRODUCED (a finding), NO REPRODUCTION (the preconditions were shown to hold and the claim held), PROBE DEFECT, UNVERIFIED (a remaining risk, with the experiment that would settle it) or NOT PROBED (with the reason).
5. **Each reproduced counterexample is kept** as a script that runs against any tree, where the next run finds it, and is run again on every later head of the same change.

### 4. Fix

For each finding, one at a time:

1. Record the repro command, root cause, severity, and likelihood. When the root cause is a tool's documented behaviour rather than something the repro shows, the cause names the Fetchproof evidence row that establishes it (section *External facts*); until then it reads "likely cause".
2. Decide whether the fix is yours to make. Apply it if the change is small, local to the repository, and does not require a decision the user should own. Report instead of fixing when the fix would add a dependency, bump or downgrade a version, change public behaviour or an API, change a security policy (which install scripts run, what is trusted), touch CI secrets or infrastructure outside the repository, or require a substantial refactor.
3. Apply the smallest change that removes the root cause.
4. Rerun the repro. If it still fails, the fix is ineffective: revert it and record the attempt. Where the fix states a limit (section 3A, step 4), the repro is the comparison of what the counterexample shows with what the code now says: it passes once the statement covers that outcome, while the counterexample, kept, still shows the limit.
5. Run the gate (fast or full) and compare what failed, and what ran, with the baseline's (for the fast gate, with a baseline run of the same scope).
   - A new failure: revert, and record which check failed. Where that test was intermittent at baseline, section 2's rule for intermittent failures decides first whether it is new.
   - The run executed less: find what no longer runs. A fix that stops a check from running weakens the gate (below) and is reverted.
   - A failure in a check that the baseline never reached, since an earlier failure stopped it, is newly exposed, not yet new: `references/rare-cases.md`, *A check that a fix lets the gate reach*, says how it is judged, and how that check gets its baseline.
   - A check that runs only sometimes is judged by its own rule there, for every fix, whatever this run executed.
6. If both the repro and the gate pass, and no check is left unresolved (or the user has accepted the one that is), commit, in the box, with a message naming the finding. Follow the repository's own commit convention when it defines one (AGENTS.md, CONTRIBUTING, recent history); the finding's repro and verification belong in the message body. Then recheck it: run the repro once more in a new clone of that commit, alone in a directory of its own, with an empty home directory (the recipe's `recheck` and `newhome`), since what earlier runs left can let it pass. The fix is verified, and in the default setup handed over, only once it passes there too; where it fails, and not for want of a tool or a set-up step that keeps things at home, revert the commit.

Do not retain a fix that works by weakening the checks: deleting, skipping, or marking a test as expected-failure; loosening an assertion; raising a timeout without showing why the previous value was wrong; adding retries to mask flakiness; disabling a lint rule or warning instead of fixing its cause; regenerating an entire lockfile to resolve one entry. Such changes pass the gate while making the build less trustworthy. If weakening a check is genuinely the correct outcome, report it as a recommendation for the user to decide.

### 5. Finish

1. Run the full gate on the final state (in the default setup, in a fresh clone of the fix branch, set up as section 2 says) as probe 1 ran it, the clone alone in its directory and the home directory empty, since what earlier runs left there can let it pass. Where the gate cannot run so, for want of something at home that no variable can give it, run it with the user's home and say in the report that a pass can rest on what is there (but not a gate that installs into the home, section 0, item 8: leave that step out, and say so).
2. Compare what failed and what ran with the baseline's, by the rules of section 4, step 5.
   - A failure that probe 1 had too, for the same cause, counts with the baseline's. So does a check that did not run there either; run such a check with the user's home as well, or a fix that breaks it is not seen.
   - A newly exposed failure that was confirmed as a finding of its own counts with the baseline's, not as new; one whose cause stayed unresolved counts as new.
   - A check that ran in every baseline run and does not run now fails the gate (unless it is shown to run only sometimes on the untouched code), whatever the command's exit status; so it does at every checkpoint where the full gate runs between fixes. A check that runs only sometimes and stays unresolved makes the final gate INCONCLUSIVE, not failed.
   - If it fails although each fix passed individually, bisect the fix commits to identify the combination that fails, revert it, and rerun.
3. Confirm that the user's checkout is unchanged apart from the commits section 0 allows (principle 3) and contains no probe artifacts, with the recipe's commands (end of "Session layout"), since `git status` does not show a changed ignored file. Write the report. Where it and the corpus are committed, commit them on the branch the fixes go on; in the pinned-branch setup, hand them over as files instead, since a commit there moves the head the run was for.
4. In the default setup, hand the branch over once more and check that the user's repository (or the bundle) has it at the clone's last commit: the one the final gate ran on, followed by nothing but the corpus and report commits. A check of the gate that reads every file of the tree (a lint, a docs build, a scan for secrets) is run on that last commit too, since those two came after the final gate. Leave it there for review, and state how to inspect and remove it (`git diff <base>...break-test/<date>`, `git branch -D break-test/<date>`).
5. Only then remove the temporary clones, caches, and probe artifacts: until the branch is handed over, the clone has its only copy, and the box's layer over the home directory can have the only valid copy of a login of the user's: it stays until what the recipe says of `renewed` ("Session layout") is done. Some tools leave directories that cannot be written (Go's module cache), so first `find "${S:?}" -type d ! -perm -700 -exec chmod u+rwx {} \;`: directories alone, since a file there can be a hard link to one of the user's. Leave the kept counterexamples (section 3A, step 5).

**When to stop.** A fix that is kept moves the head, and a fresh reader always finds something more to ask. So:

- After a head that moved by the run's own fixes alone, the next run is the full gate, every kept counterexample, and a fresh reader on the diff since the last run (section 3A). A whole run is made again only where the change itself has changed.
- A finding blocks a merge when it was made to happen, needs no rare setup (a setting, tool, combination or timing that most users of the project do not have), and either loses or changes something of the user's, or is a pass that is not true, or a failure in normal use, that this change causes or makes worse. The rest is reported, and the user decides what is fixed.
- Stop after the first run that finds nothing that blocks, or at the number of runs that the user sets.

## Where the box cannot be made

`boxed` answers `NO BOX` on macOS, in most containers, and on a Linux that restricts namespaces. A clone's install script can then write whatever the user can write. In this order:

1. **On a disposable machine,** `export BT_BOX=agreed` in each shell and go on.
2. **Elsewhere, ask first:** "I cannot keep this project's install scripts and tests away from your own files and tools on this machine. Run them all the same, or shall I leave out everything that runs in a clone?" With a yes, `export BT_BOX=agreed` and go on.
3. **Without a yes, or with nobody to ask,** run nothing in a clone. What is left is reading: section 1, the search parts of the probes, and section 3A's hypotheses, each UNVERIFIED. Say so in the report's first line.

With a yes, or on a disposable machine, still keep these: one run at a time; `ps` before and after each run, and nothing that a run started left before the next one starts (a new process is the run's where its working directory (`lsof -a -p PID -d cwd`, or `readlink /proc/PID/cwd`) or its command line is under `$S`: end it by its id as soon as you have looked; any other can be the user's own: leave it, and name it in the report); an install only after each installer was asked where it writes (`references/rare-cases.md`, *The user's own places for installs and builds*); no step that installs into the home directory, uses a login of the user's, or starts Docker. Leave out the offline probe where there is no other way to cut the network, and each probe that says it needs root or a namespace. The report's *Limits of this run* names this first: no box, and what was accepted instead.

## External facts: Fetchproof

Fetchproof (`https://github.com/StepenkoAnatoli/Fetchproof`) fetches and caches every cited page, keeps a ledger of where each capture came from, and gates on whether every stated unknown points at real evidence. The break test uses it for the facts the probes cannot observe: how a package manager treats an install script that its policy does not name, what a flag enforces.

The binding is a rule, not an option:

1. **Check the kit first.** `node "$HOME/.agents/fetchproof/bin/doctor.mjs"` from the root of the clone that rule 3 names must end with `READY`. If the kit is not deployed but the user's checkout of it is present, run it from there for the session (`FETCHPROOF_HOME=<checkout>/fetchproof`, `FETCHPROOF_TRANSPORT=http-keyless`) and say so in the report; do not install it into the user's machine or project without asking. If neither exists, every external fact in the report is marked *unverified* and the report says the kit was unavailable.
2. **Read doctor's whole verdict.** A blocker it raises about the repository itself (for example a private-key block in a test fixture) is a finding for the report even when the research can proceed.
3. **Research and cite as `references/fetchproof.md` says:** one nested research project per break test, in a clone made for it; a cause or recommendation that rests on an external fact names its `E-nn` row; the corpus is committed with its ledger, before the report.
4. **Do not use the kit for the project's own behaviour** (run the build), for facts the repro already shows, or for stable, uncontroversial facts (that `npm ci` needs a registry). Three to five unknowns is the normal size.

## Severity and likelihood

Severity:

- **Critical:** fails on a clean checkout or in CI today, or could ship a broken artifact or affect production data.
- **High:** fails under common conditions: a new development machine, a CI cache miss, a different timezone, a registry outage.
- **Medium:** fails under plausible but less common conditions, or fails intermittently at a low rate.
- **Low:** hygiene. Unlikely to cause a failure, but makes failures harder to diagnose, or lets a wrong setup pass silently.

Likelihood: **Likely** (expected within normal operation), **Possible** (requires a specific but realistic condition), **Unlikely** (requires an unusual combination of conditions). Rank remaining risks by severity, then likelihood. An all-Low result is reported as all-Low.

## Reporting standards
- Every statement about the build is supported by a command you ran and output you observed. Quote the relevant output lines; do not paraphrase error messages.
- Distinguish what was observed from what was inferred. Where the root cause is not certain, write "likely cause" and state what would confirm it.
- Report intermittent failures numerically (for example, "failed 3 of 20 runs"), not as fixed or passing.
- Describe a fix as verified only if the repro, its recheck in a new clone and the full gate passed. If only the fast gate was run, say so.
- Write repro commands relative to the repository root, without session-specific paths, so the user can run them.
- List every probe that was run, including those that found nothing. A null result is evidence of coverage.
- Name every probe defect and what corrected it; a report that silently drops a probe's false failures is also hiding how the probe was run.
- Every claim about a third-party tool's behaviour names its Fetchproof evidence row (`E-nn`), or is marked *unverified* with the kit's status (not deployed, not ready, no transport) stated once in the overview.
- Record where the environment differed from CI (operating system, root, toolchain installed for the run) and what that prevented.
- If the session ends early because of time, budget, or a blocker, state which steps did not run.
- Do not invent commit identifiers, command output, test counts, or durations. If a value was not captured, say that it was not captured.
- Do not inflate severity to make the report appear more useful, or understate it to make the build appear healthier.
- As the run goes, append to `$S/limits.md` each thing that a rule of this skill says the report must say (a pass that can rest on something, a step that did not run, a place that was not looked at). They are the report's *Limits of this run*.

## Report template

Use this structure. Keep entries brief and lead with the repro command. Write it to a file: committed on the fix branch in the default setup (section 5, step 3), else outside the checkout and `$S`, where the user can open it (in a cloud session, whose files go with it, sent to them), and named in your answer. What goes "with the report" (a patch, a bundle, an archive of counterexamples) goes beside it.

**First line:** the size of the run, the final gate's result, and whether there was a box.

**Overview:** stack, CI platform, gate commands and duration, environment used for the run, baseline result (consistent and intermittent failure sets, what each run executed, and for each check of intermittent execution what decides whether it runs, or both counts), isolation setup used, where the fix commits landed (branch and commit identifiers), and the Fetchproof project that holds the external facts (or the kit's status if none could be made). **Provenance:** the pull request's head and base as read at the start (or the branch's commit), the commit the final gate ran on and each fix commit apart from them, the end check's status (HEAD UNCHANGED, HEAD MOVED or HEAD NOT READ), the final gate's result (GREEN: no failure beyond the baseline's, and nothing the baseline executed left out, with the baseline's own failures named; FAILED; or INCONCLUSIVE, with the counts), and any run that a moved head voided, or that a restart or a time limit interrupted.

**Findings:** one entry each, in this form:

> **[F3] Tests fail when TZ is not UTC** (High, Likely)
> Repro: `TZ=Pacific/Kiritimati npm test -- src/billing`
> Observed: `expected "2026-10-03" to equal "2026-10-04"` in `invoice.test.ts:41`
> Cause: `invoiceDate()` constructs a date from local components; CI runs in UTC, developer machines do not. (When the cause is a tool's documented behaviour: "npm skips uncovered install scripts, E-08".)
> Action: Fixed, commit `a1b2c3d` (use `Date.UTC`).
> Verification: repro passes; full gate green, failure set identical to baseline.

**Contract probes** (when section 3A ran): who wrote the hypotheses (a fresh reviewer, or the executing agent); the claims examined and cleared without a hypothesis; then one row per hypothesis: claim (file:line), hypothesis, method, processes the probe reached, result (REPRODUCED, NO REPRODUCTION, PROBE DEFECT, UNVERIFIED, NOT PROBED), and the test or the missing experiment. Then the kept counterexamples: where they are, how many were rerun, and each outcome that changed since the last run, explained (or that none were found).

**Applied fixes:** commit, finding ID, files changed.

**Rejected fixes:** what was attempted and which check failed. Then each fix left out because a check's count stayed unresolved: where its patch is, and both counts.

**Remaining risks:** ranked, each with a recommended fix and the decision required from the user. Mark anything not reproduced as *unverified*.

**Probe defects:** each probe whose setup produced a false failure, what showed it, and the corrected result.

**Probes run:** a table of every probe, its command, and its result, null results included.

**Not probed:** each skipped probe and the reason (not applicable, requires another operating system, running as root, requires credentials, too slow, nobody to confirm, session ended).

**Limits of this run:** `$S/limits.md`, sorted: what a pass can rest on, what did not run, what was not looked at, no box.

**Summary:** two to four sentences on the current resilience of the build, the single most important open risk or decision, and how to review what was changed.

## Running this skill

The judgement steps (what counts as a finding, whether a failure belongs to the probe, whether a fix weakens a check, the report's wording) deserve the strongest reasoning available. Probe execution is mechanical and can be delegated to cheaper workers, one suite per machine at a time, each returning the exact command, exit code, failure set and what the run executed (the checks it ran) rather than a verdict. The Fetchproof project is judgement work too: the map, the unknowns and the rewritten findings decide what the report may claim. The hypotheses of section 3A come from a separate, fresh context, for the reason given there.
