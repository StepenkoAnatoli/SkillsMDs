---
name: "break-test"
description: Adversarially probe a project for realistic build and test failures (clean-checkout builds, lockfile and dependency drift, stale generated code, missing env vars, toolchain mismatches, order-dependent or flaky tests, races, timezone and locale assumptions, offline installs, permissions, resource limits) and, for a change with runtime claims, the claims themselves (contract probes from a fresh reader's hypotheses), prove each one with a repro command, then apply minimal fixes as separate commits, keeping only fixes that demonstrably remove the failure and keep the build green. Use whenever the user asks to break-test, chaos-test, stress-test or harden a build, run a pre-release reliability check, hunt flaky tests, or asks "what could break our CI / our build", even if they never say "break-test". Not for debugging a single known bug or reviewing a diff. Uses Fetchproof (github.com/StepenkoAnatoli/Fetchproof) for every fact about an external tool that a finding's cause or a recommendation rests on.
compatibility: Any coding agent with shell and file access. No vendor-specific tools are assumed. Git is required for the default workflow; a non-git fallback is described. Runnable recipes for the probes are in references/probe-recipes.md; the Fetchproof binding is in references/fetchproof.md.
---
<!-- Modified by Fetchproof on 2026-10-20: the kit's old name, Research-Kit, is Fetchproof here, as are the paths and variables that spelled it (ADR-0186). Received baseline: StepenkoAnatoli/SkillsMDs at 3f2d2fc. -->

# Break Test

## Purpose

Identify the realistic ways this project's build or test suite can fail, demonstrate each failure with a reproducible command, and apply the smallest fix that removes it. A fix is retained only if it removes the demonstrated failure and leaves the build and tests at least as healthy as the recorded baseline. Everything that cannot be fixed under those conditions is reported as a risk.

Two kinds of probe serve that purpose. Environment probes (section 3) change the conditions the project runs under. Contract probes (section 3A) test what the changed code claims, such as that a process is still owned, that a tree is empty, or that a signal was sent, by building the counterexample that would make the claim false. A gate that is green in every environment does not show the code's reasoning is sound, and a doubt raised by reading code is not a failure until it has been reproduced.

This procedure deliberately breaks things while guaranteeing that nothing is left broken. The isolation steps in section 0 are what make both possible; complete them before any probe or fix.

## Principles

1. **Reproduce before reporting.** A failure counts only after it has been reproduced with a command whose output you observed. A problem suspected from reading code is a risk marked *unverified*, never a finding.
2. **A probe can manufacture a failure.** Probes change the environment, and the change itself can break tests the project never claimed to support under that change. Before a failure under a probe becomes a finding, run the control described in section 3; a failure that disappears when the probe's own setup is corrected is a *probe defect*, reported as such.
3. **Never damage the user's work.** Probes and fix attempts run in an isolated copy. The user's checkout, uncommitted changes, and environment outside the project are never modified except by the fix commits described in section 0.
4. **Minimal change.** Each fix is the smallest edit that removes the root cause. No new dependencies, refactors, or behaviour changes without the user's decision.
5. **Verified means both checks passed.** A fix is verified only when the repro passes *and* the gate shows no new failures against the baseline. A green gate alone proves nothing was broken, not that anything was fixed.
6. **Null results are results.** A probe that finds nothing is evidence of coverage and goes in the report with its command. A run whose findings are all Low, or empty, is a legitimate outcome; do not promote a severity or invent a risk to make the run look productive.
7. **External facts are fetched, not recalled.** The build's own behaviour is observed by running it. How a third-party tool behaves (what a package manager's policy does, what a runtime's default is, what an advisory covers, what a flag enforces) is an external fact: when a finding's cause, a remaining risk's recommendation or a *Not probed* justification rests on one, that fact is closed through Fetchproof so it traces to a fetched page, and the report cites the evidence row. With no kit available the claim is written as *unverified* and never promoted. See *External facts* below.
8. **Report exactly what was done.** See *Reporting standards*. The report must not claim more coverage, more certainty, or more success than the evidence supports.
9. **Test the claim, not the code path.** A test that calls an API and sees it succeed has not tested whether the object it acted on is still the one the code means. When code says something is owned, identified, alive, absent, terminated or verified, find the observation that is meant to establish it, and probe the case where that observation is true and the claim is false. Reaching a line is not testing its guarantee.

## Definitions

- **Gate:** the set of commands that must pass for a change to be retained, normally install, build, typecheck/lint, and tests.
- **Fast gate:** a subset of the gate (build plus the tests covering the touched area) used per fix when the full gate is slow.
- **Baseline:** the gate's results on the untouched code, recorded before any change, as the *set of failing test identifiers*, not a count.
- **Probe:** a controlled attempt to trigger a specific class of failure.
- **Control:** a rerun of the failing tests that changes one thing, to decide whether a failure belongs to the project or to the probe: the probe's own setup corrected with its condition kept (a failure that then vanishes is a probe defect), or the probe's mechanism kept with its condition removed (a failure that then remains is not the condition's).
- **Finding:** a reproduced failure with a recorded repro command, root cause, severity, and likelihood.
- **Probe defect:** a failure caused by the probe's own setup, shown by a control. Recorded in the report, never as a finding.
- **Claim:** something the code, its comments, its documentation, its tests or its messages say is true at run time, written as a statement that could be false ("no signal goes to the group's id after its leader is reaped").
- **Hypothesis:** one specific way a claim could fail, with its preconditions and a way to force them. A hypothesis becomes a finding only once a contract probe has reproduced it.

## Decisions that are the user's

Ask the user and wait for an answer before:

- Any probe that could reach real external services: deployments, package publishing, production databases, paid APIs, email or messaging. If unsetting an environment variable could make the code fall back to a production URL or real credentials, do not run the probe; record it as a finding.
- Any fix that requires a decision the user should own (section 4, step 2).
- Any single probe expected to run longer than approximately 15 minutes.
- Working on a project that is not under version control.

When nobody can answer (an unattended or scheduled session), do not assume consent and do not block: skip the item, finish everything that does not depend on it, and record it under *Not probed* or *Remaining risks* with the decision that is needed.

## Procedure

### 0. Isolate the work

Isolation serves two purposes: probes must not affect the user's work, and every retained fix must be individually reviewable and revertible. Choose the setup that satisfies both in the current environment.

1. Run `git status`. If there are uncommitted changes, tell the user they are excluded from testing and ask whether they want to commit first.
2. **Default setup:** perform all work in a separate git worktree on a new branch: `git worktree add ../<repo>-break-test -b break-test/<YYYY-MM-DD>`. Commit each retained fix there as its own commit. The user's checkout is not modified.
3. **Pinned-branch setup:** if the environment restricts the session to a single branch or does not permit new branches, run every probe and fix attempt in a temporary clone. Apply each fix that passed there to the current branch by copying the verified file and checking `git diff` before committing, as its own commit with a message naming the finding. Do not squash fixes. Before reporting, run the full gate again in the real checkout, because a fix can behave differently in the clone and in the checkout; if it fails there, revert that commit.
4. Keep every throwaway clone, cache, and temporary directory under one absolute path outside the checkout, and refer to it by that path. State-changing git commands (`checkout -- <file>`, `reset`, `clean`, `stash`) are run only after confirming the current directory is a throwaway copy. In the user's checkout, the only git operations during the run are `status`, `diff`, `add`, and `commit`.
5. A worktree or clone lacks local-only files (`.env`, credentials, build output, installed dependencies). If the gate cannot run without them, record that as a clean-checkout finding. Copy such files in only with the user's confirmation and never commit them.
6. Run probes that deliberately corrupt state (lockfiles, caches, generated files) in a separate throwaway clone, or restore your worktree or clone with `git reset --hard && git clean -fd` before continuing. These commands are acceptable in your own worktree or clone and never in the user's checkout.
7. Do not modify anything outside the project: no global installs, no changes to shell profiles, `~/.npmrc`, global git configuration, system permissions, or network settings, and no clearing of shared caches. Simulate conditions per command instead: inline environment variables, a temporary cache directory, offline flags, `ulimit` in a subshell. If a probe requires a tool the project does not have (a random-order plugin, the declared toolchain version), install it into a session-local directory, never into the project's manifest or the machine's global state, and record that the environment lacked it.
8. **No version control:** with the user's confirmation, copy the project to a temporary directory and initialise a git repository there so the rest of the procedure applies. Deliver fixes as a patch file rather than commits.
9. **Pin the commit under test.** A result belongs to one commit. Read that commit from its source (the pull request's head and base from one response of the host's API, or the branch after a fresh `git fetch`), never by typing an identifier; check that the fetched ref and the clone's `HEAD` are that commit before the first probe; record it, and separately the commit of each retained fix, with the results; and read the source again when the run ends, recording VERIFIED, VOID or UNVERIFIED. If it moved (a fix, or the base branch merged in), the run is void for the new head; if it cannot be read, the run is unverified, not passed. A result is for that head, not for its merge with a base that moved since. The run on the head that replaces a void one repeats section 3A with a fresh reviewer, on the change since the void run as well as on the whole diff, and reruns every counterexample the earlier runs kept (section 3A, step 5). The recipe is in `references/probe-recipes.md`.

### 1. Map the build

Record the following before probing:

- Build system, package manager, and declared toolchain versions (`.nvmrc`, `.node-version`, `engines`, `.python-version`, `go.mod`, `rust-toolchain`, Dockerfile base images), together with the versions CI actually uses and the versions present in your environment. A gap between declared and present is itself the first toolchain probe: run the gate on the declared version, installed session-locally if necessary, and note whether the project *detects* the wrong one.
- The environment you are in: operating system, whether you run as root, CPU count, and which CI steps cannot run on it (another operating system, a GPU, a signing identity). These go in the report, because they bound what the run could show.
- Exact commands for install, build, typecheck/lint, code generation or formatting checks, and each test tier. Prefer the CI configuration over the README as the source of truth, and record any drift between them as a finding. In a monorepo, record per-package commands and whether the root command covers all packages.
- Services the tests depend on (databases, caches, containers, emulators) and whether the suite can run without them.
- Approximate duration of the full suite.

Define the gate from these commands. Tests alone are insufficient because a change can pass the tests and still break the build or the type checker. If the full gate exceeds approximately 10 minutes, also define a fast gate for per-fix checks, and run the full gate at checkpoints and at the end.

### 2. Record the baseline

Run the full gate on the untouched code three times. Use the test runner's machine-readable reporter and save the **set of failing test identifiers** for each run; every later retain-or-revert decision is a set comparison against this record, because an unchanged count can hide one test that started failing while another started passing. Save also what each run executed (the tests run, the checks reached), compare it with what CI executes, and compare it again in every later decision (section 4, step 5, and section 5): an unchanged failing set can hide checks that no longer run. A check that did not run in every baseline run (one that runs only on some condition) is compared as an intermittent one, below. A gate that stops at its first failure can be stopped before its later checks by something only a fresh clone lacks, such as the project's hooks or local configuration. Set up each clone as the project's own setup does until the gate executes everything CI does, and treat a run that the setup cut short as void, neither green nor a baseline. A run that stops early at a failure of the project's own, one CI would meet too, is not void: that failure is a finding, and the checks after it are recorded as not executed, never as passed. Run one test suite at a time on the machine: a second suite running concurrently is a timing probe nobody asked for, and a failure it causes will be misattributed. Queue runs rather than overlapping them. Start each in a containment its descendants cannot leave and whose processes can be counted (a cgroup, for example `systemd-run --user --scope` on Linux, a container, or a Windows Job Object); a process group (`setsid -w`) is not enough when a descendant may start its own session. Stop the run through it and check that it holds no process before the next one starts; never stop a run with a pattern that can match another. Where no such containment is available, record that limitation and skip each run (baseline, probe or final gate) whose safe execution or cleanup cannot then be established. Rerun from the start a run that a restart of the machine or container, or a time limit on the job that ran it, interrupted, once its containment holds no process, and say so in the report.

- **Stable and green:** retain a fix only if the gate remains green.
- **Consistent failures:** record them as findings (or, when the project documents and checks them elsewhere, as context). Retain a fix only if it introduces no failures beyond the baseline; otherwise every fix would be reverted for a cause it did not introduce.
- **Intermittent failures:** record them as findings with the observed failure rate. When such a test fails after a fix, rerun up to twice before attributing the failure to the fix.
- **Gate cannot run** (install or build broken): this is the primary finding. Report it and ask the user how to proceed, since no fix can be verified until it is resolved.

### 3. Probe

Work through the list in order; it is ordered approximately by how often each cause breaks real builds. Skip what does not apply and record each skip with its reason. Use the commands appropriate to the project's ecosystem; those in parentheses are examples, and `references/probe-recipes.md` has tested shell recipes. Record the exact command for every probe, including probes that found nothing, so the user can rerun them.

**The control, before any failure counts.** When a probe produces a failure the baseline did not have, rerun the failing tests under the same condition with the probe's own setup corrected (for example loopback brought up in the network namespace, the external network still absent). If the failure vanishes then, it is a probe defect: record it under *Probe defects*, fix the probe, run it again, and only then read the result. Where the probe imposes its condition through a mechanism of its own (a start-up shim, a wrapper), also rerun with the mechanism kept and the condition removed (the same shim removing nothing): a failure that remains there belongs to the mechanism or the project, not to the condition. A failure that vanishes only when the condition is removed (the timezone restored, the API put back) shows that the condition causes it, which a real finding and a probe defect both do; it is a finding when the failing code is a path a real environment with that condition takes (a test or branch that runs only where the condition cannot occur fails for the probe's reason). Known traps: a fresh network namespace has its loopback interface down, which breaks every test that uses a local fake server; two suites running at once produce timeouts; a shortened `PATH` hides the toolchain itself.

1. **Clean checkout.** Fresh clone, empty caches, build and test. Detects uncommitted files the build depends on, gitignored generated files, and reliance on cached artifacts.
2. **Lockfile and install integrity.** Strict install from the lockfile (`npm ci`, `pnpm install --frozen-lockfile`, `uv sync --locked`, fresh virtualenv with `pip install --require-hashes`, `cargo build --locked`, `go mod verify` and `go mod tidy -diff`). Detects lockfiles out of sync with manifests, unpinned ranges, missing hashes. Read the installer's warnings as well as its exit code: install-script policies, engine warnings and deprecations are findings when they contradict what the repository says it does.
3. **Generated code and formatting.** Rerun every code generation and formatting step the project defines, then `git status --porcelain` and `git diff --exit-code`. Scripts the project labels "maintainer-only, never run in CI" are exactly the ones to run here, in the throwaway clone: they are the ones nothing else checks. Detects committed output that has drifted from its source, a frequent CI-only failure.
4. **Toolchain versions.** Compare declared, CI, and local versions. Build with the declared version, with the oldest version a CI job uses for each component it gates (installed and cached under the scratch directory, for example `UV_PYTHON_INSTALL_DIR=$S/py UV_CACHE_DIR=$S/uv-cache uv python install 3.10`, selected explicitly and its version recorded, running that job's commands), and with another version that is available or installable. Where the declared range has no upper bound, the other versions are the newest release and the newest pre-release of each component CI gates: a later runtime can change what the tests rely on with no change to the project, for example by deciding once at import what a test changes later, or by importing a module of its own later than before. A failure on a pre-release alone is classified by its cause, once the control has shown it is that version's: where the project's code relies on something the pre-release changes on purpose (its changelog or documentation says so, an external fact), it is a finding of low likelihood until that version ships; where the pre-release itself is at fault, or its documentation does not say, it is a prospective risk under *Remaining risks*. If the gate *succeeds* under a version the project declares unsupported, that is a finding: the constraint is not enforced, and a contributor can get a green run that proves nothing about the shipped runtime.
5. **Environment variables and configuration.** Enumerate every environment variable and configuration value the build and tests read (search for the runtime's accessor, for example `process.env`, `os.environ`, `os.Getenv`). Run with the environment emptied to the minimum (`env -i PATH=... HOME=...`), then with each required value unset and empty, inline and per command, subject to the rules above. Detects crashes without a clear message, silent defaults, and tests that require secrets.
6. **Test isolation and order.** Run tests in random order with a recorded seed, at least twice with different seeds, and individually (`pytest -p randomly`, `jest --randomize`, `vitest --sequence.shuffle --sequence.seed=N`, `go test -shuffle=on`, `rspec --order random`). Detects shared state, leftover files or database rows, and leaking global mocks. A runner configured with isolation off is the prime candidate.
7. **Flakiness and races.** Repeat the suite or the timing-sensitive files many times (`go test -race -count=20`, `pytest --count=20`, or a shell loop of ten or more), one run at a time, and in parallel only where the project itself runs in parallel. Detects timing assertions, sleeps, unawaited asynchronous work, fixed ports. Report the rate numerically. In code that signals or kills processes, also record the targets without sending the signals, in a harness that routes every signalling call through the recorder (see the recipes), and flag a pid signalled after it was reaped, or a process group id signalled after the group may have emptied: the system reuses ids, so such a signal can reach an unrelated process. Say which signalling interfaces the record covers. Whether the cleanup really ends what it should is checked under real signals only inside an existing isolation verified for the purpose (a disposable virtual machine or container whose only workload is the run).
8. **Locale, timezone, platform.** Run with a timezone far from UTC (`TZ=Pacific/Kiritimati`, `TZ=America/St_Johns`), with `LANG=C LC_ALL=C`, and with a non-English locale. Clone with `-c core.autocrlf=true` and rerun the checks that hash or compare committed bytes. Search for hardcoded path separators, imports whose case does not match the filename, line-ending assumptions, and shell-specific scripts. **Platforms CI runs and you cannot:** find the code's platform branches (`sys.platform`, `os.name`, `process.platform`, `hasattr` checks, `except AttributeError` or `ImportError` around an operating-system call) and run the tests that cover them with the session's own APIs removed (see the recipes: the probe covers only the processes shown to have run with the APIs removed, and those that run the code under study must be among them; a neutral control shows whether a failure is the removal's doing, and its traceback whether the path is one that platform takes). Otherwise a fallback path that only another operating system takes is first run by that operating system's CI, after the review. This is not a run on that system, and the report says so.
9. **Network and registry.** `npm ci --offline` against an empty cache fails for every project and proves nothing; probe instead what must work *after* install: run every provisioning step and the whole test suite with external network removed and loopback up (`unshare -rn` plus bringing `lo` up, see the recipes). Detects tests and setup scripts that silently reach the network, and provisioning that cannot explain what it needs. Search for build-time downloads: postinstall scripts, `curl` in Makefiles, unpinned container tags, `latest`.
10. **Permissions and filesystem.** Executable bits on committed scripts, writes to absolute or read-only paths, temporary files that are not cleaned up, very long paths, half-made state directories left by an interrupted run. If you are root, permission probes are void (permission bits are not enforced for root): record them as not probed with that reason rather than reporting a pass.
11. **Resource limits.** Constrain workers and memory where the runner supports it (`--maxWorkers=1`, `NODE_OPTIONS=--max-old-space-size=512`, `ulimit -n 256` in a subshell). Detects tests that pass only on large machines. Never run anything that could hang or exhaust the host.
12. **Dependency health.** The ecosystem's audit tool for known-vulnerable or deprecated packages, separately for production and development dependencies, duplicate or conflicting versions, circular imports. Normally report-only (section 4, step 2), with the proposed fix and whether it is a major change.

Stop when the list is complete. Do not describe the search as exhaustive; the report's *Not probed* section records where it was not.

### 3A. Contract probes

Run this for a change that adds or alters runtime behaviour or a runtime guarantee: process supervision, concurrency, cleanup, ownership of a resource, persistence, a security boundary, platform branches. Configuration counts when it sets such behaviour, for example a security policy, a limit, a timeout or retry setting, or an isolation setting. Skip this section only when the change makes no material change to runtime behaviour, as a documentation-only change normally does, and record the skip. `references/probe-recipes.md` has the recipes (*Contract probes*).

This section is provisional. A pilot on two old heads of the pull request it came from recovered 4 of 7 known defects: 2 of 2 on one head, 2 of 5 on the other. The acceptance bar is at least 80% overall and at least 50% per head, and it is for a seven-head benchmark run with separate hypothesis authors and executors. That benchmark has not been run. The pilot and the plan are in the skills repository, `research/2026-12-03-pilot-benchmark/`.

1. **Hypotheses from a fresh reader.** Give the hypothesis step to a reviewer with a fresh context, such as a sub-agent or another model. The executing agent has already accepted the change's reasoning, so it should not write its own. The reviewer gets the files at the pinned commit, the diff against the base, and this section. It does not get the pull request's conversation, earlier reviews, later commits, or your conclusions. The reviewer reads the changed code and its callers, docstrings, comments, the ADRs they cite, test names, and the strings in results and errors. It writes each important claim as a statement that could be false. Then it checks each claim against the six reasoning failures below and writes one record per hypothesis: file and line, the claim, the preconditions, the counterexample, the behaviour that would be correct, where to inject it, the external facts it rests on, and whether it is safe to run. It also lists every claim it examined without finding a plausible failure. The report can then tell three cases apart: a claim examined and cleared, a claim with a hypothesis, and a claim not examined. The reviewer does not declare findings. If no separate reviewer is available, write the records yourself and say in the report that review and execution were done by the same agent.
   1. *A reusable id taken as identity.* A pid, process group id, path, port, lock name or resource name can come to name a different object by the time the code uses it. A later lookup by the same id does not restore the original identity. Trace each such id's life:
      - where the code first obtains it;
      - when the original object can cease to exist;
      - when, if ever, the code turns the id into a stable handle (a descriptor, a held lock, a reference);
      - whether reuse can happen before that.

      A stable handle acquired by the id after the original may be gone, such as a descriptor opened by name or by number, binds to whatever holds the id then.
   2. *Check then act.* The checked state can change before the action that relies on it. Ask what makes the pair atomic: a stable reference, a held lock, or an invariant the code itself enforces.
   3. *A snapshot taken as proof over time.* One observation can be taken as covering the whole interval it is relied on. For example, a lease that was valid when a long operation started need not still be valid at its end, and a scan that found nothing does not exclude an entry created during the scan.
   4. *A library's view taken as the system's state.* The API read may not expose all the state the decision needs. An ORM's cached row is not the database's row, and a wrapper's `is_alive()` is not the operating system's process table.
   5. *Platform semantics.* On another supported operating system, architecture or runtime version, the API may be missing, the fallback may not be reachable, an error code may mean something else, or a native structure may have a different layout. For each platform branch, name the process that runs it.
   6. *"Attempted" reported as "verified".* For each status, message or return value, ask whether it says what was observed or what was hoped. Attempted, accepted by the system, completed, verified and unknown are five different outcomes.

   For every operation that can fail, follow each fallback to its end. A fallback needs its own proof: being rare does not make it safe, and it must keep the caller's guarantee or report a weaker outcome.
2. **One counterexample per hypothesis.** Write the smallest deterministic test that forces the hypothesis's preconditions on the pinned commit and observes the outcome. Prefer the narrowest means:
   - an error or state injected at a seam the code already has (patch the symbol the module calls, not another copy of it);
   - an outer policy's answer to one call, given where the code makes that call: an errno, or success without the call (a seccomp filter returning `SECCOMP_RET_ERRNO` with 0 does that). A real filter binds the thread that installs it and every thread and process that thread starts afterwards, not threads already running, so match it on the call's arguments, or install it once those processes have started, and show that it answered (a call it must answer, answered so);
   - an interleaving forced with events or barriers, never with a sleep alone;
   - the calls recorded rather than sent (the signal recorder);
   - real system behaviour in a disposable namespace (for example, deterministic pid reuse in a PID namespace);
   - an API removed in every process that runs the code (probe 8).

   Many claims say that something did not happen: no unrelated process was signalled, no entry in use was removed. For these, the test needs an observer on the side that must stay untouched, and a way to show the observation is complete, so that nothing sent before the end of the observation can arrive after it. A quiet interval is not enough, and neither is a probe whose operation never ran: the test also asserts that the operation under test happened. A simulated errno or a missing attribute tests which branch the code selects, not what a real kernel does. Where the hypothesis rests on how the kernel, libc or a runtime behaves, that is an external fact (see *External facts*).

   A test that stands in for a condition the run cannot create (an API removed, a call refused, a resource hidden or absent) makes a claim of its own: that the code under test meets what it would meet under the real condition. Compare the two on four points. The stand-in is reached: it replaces what a code path calls, not a name nothing calls. It covers every interface the code could use for the same thing, and state taken before it was put in place, such as a module that read the API when it was imported. It answers as the real condition does, with the same error and the same partial results. It changes no more than the real condition does: what stays visible to the code under the real condition stays visible. Probe it with the regressions it exists to catch: those within its declared scope (the calls it says it covers, the guarantee its test checks), written as the code would realistically be changed. Show first that the unchanged code passes, and that each changed version, under the test's preconditions, breaks the guarantee the test checks (where the test's case for the real condition can run, it fails the change). A changed version need not call what the stand-in replaces: one that drops the check altogether breaks the guarantee too, and must fail. Then run each where that case is unavailable, as on a runner where it skips. Each must fail the stand-in; one that passes it is a false pass. A change that gets past the stand-in only through an interface its declared scope excludes shows that limit, not a false pass; if the scope does not say so, the limit is wider than stated (step 4).
3. **Controls.** Use the controls in section 3: the same mechanism with the condition removed, and the probe's setup corrected. A test that only reaches the suspect code is not a counterexample: it must fail for the reason the hypothesis gives, which the assertion, the traceback or the record shows. A counterexample that reproduces becomes a finding. Section 4 then uses its test as the repro, so the test fails on the pinned commit and passes with the fix.
4. **Classify each hypothesis as exactly one of:**
   - **REPRODUCED:** a finding.
   - **NO REPRODUCTION:** the preconditions were shown to hold and the claim held.
   - **PROBE DEFECT:** the setup was at fault.
   - **UNVERIFIED:** plausible, but it could not be run safely or the preconditions could not be established. Record it under *Remaining risks* with the experiment that would settle it.
   - **NOT PROBED:** not run, with the reason.

   A process that the probe did not reach, or a platform the session lacks, is UNVERIFIED or NOT PROBED, never NO REPRODUCTION.

   A counterexample can show that a limit the code states (in a comment, a docstring or a message) is wider than it says. That is REPRODUCED, and what fixes it depends on what the limit is. Where it is a limit the code means to have (a test's stand-in that cannot model a kernel, a platform it does not cover) and the change cannot close it, the fix states the limit as wide as the counterexample showed. Where the counterexample breaks a guarantee the code promises (to its callers, or a security property), stating it is not a fix: narrowing a guarantee is the user's decision (section 4, step 2), and the finding stays open until they make it. Either way the counterexample is kept (step 5).
5. **Keep the counterexamples.** Each reproduced counterexample, and each repro an earlier review or run left, stays a script that runs against any tree. Keep them in a directory of their own outside the throwaway clones, one script each, or one check each in a runner they share, each named by a stable identifier, with an inventory listing each one's identifier, the head it was found on, its command and the outcome expected on a fixed head; section 5's cleanup leaves that directory alone. The next head may be tested in another session or container, where this one's scratch directory is gone, so the directory must be somewhere that run can reach: ask the user where (committed under the repository's research folder, or a store they name). When nobody can answer, keep it in the scratch directory and say in the report that it may not outlive the session. A run that cannot find the earlier counterexamples says so, as a limit of its coverage. On every later head of the same change, rerun them all and compare each outcome with the last run's mechanically: passed, skipped or failed, the reason's text, and what was left running. A fix for one finding can change another's outcome, and only the comparison shows it.

### 4. Fix

For each finding, one at a time:

1. Record the repro command, root cause, severity, and likelihood. When the root cause is a tool's documented behaviour rather than something the repro shows, the cause names the Fetchproof evidence row that establishes it (section *External facts*); until then it reads "likely cause".
2. Decide whether the fix is yours to make. Apply it if the change is small, local to the repository, and does not require a decision the user should own. Report instead of fixing when the fix would add a dependency, bump or downgrade a version, change public behaviour or an API, change a security policy (which install scripts run, what is trusted), touch CI secrets or infrastructure outside the repository, or require a substantial refactor.
3. Apply the smallest change that removes the root cause.
4. Rerun the repro. If it still fails, the fix is ineffective: revert it and record the attempt. Where the fix states a limit (section 3A, step 4), the repro is the comparison of what the counterexample shows with what the code now says: it passes once the statement covers that outcome, while the counterexample, kept, still shows the limit.
5. Run the gate (fast or full) and compare the failure set, and what the run executed, with the baseline's (for the fast gate, with a baseline run of the same scope). On a new failure, rerun up to twice if that test was intermittent at baseline; if it still fails, revert and record which check failed. A failure in a check the baseline never reached (an earlier failure stopped it) is newly exposed, not yet new: run it on the untouched code after what preceded it in the gate, in the same order, carried on past the earlier failure (`;` for `&&`, or the runner's option to continue after a failure), not alone, since a check before it can leave the state it fails on. If it fails there too, for the same cause (the same assertion and message, or the same error at the same place), and the cause is not unresolved (next sentence), it is a finding of its own and does not revert the fix; if it fails there for another cause, or passes, the fix's failure is new. Where that order or the state before it cannot be reproduced on the untouched code, or where the earlier check fails there and passes with the fix (it can then leave state the later check reads, such as a generator's output), the cause is unresolved, whatever the untouched code's run showed: say so in the report, and treat the failure as new until it is shown that the earlier check's changed outcome does not account for it (the later check fails the same way on the untouched code given the state the earlier check leaves under the fix). If the run executed less, find what no longer runs: a fix that stops a check from running weakens the gate (below) and is reverted.
6. If both the repro and the gate pass, commit with a message naming the finding. Follow the repository's own commit convention when it defines one (AGENTS.md, CONTRIBUTING, recent history); the finding's repro and verification belong in the message body.

Do not retain a fix that works by weakening the checks: deleting, skipping, or marking a test as expected-failure; loosening an assertion; raising a timeout without showing why the previous value was wrong; adding retries to mask flakiness; disabling a lint rule or warning instead of fixing its cause; regenerating an entire lockfile to resolve one entry. Such changes pass the gate while making the build less trustworthy. If weakening a check is genuinely the correct outcome, report it as a recommendation for the user to decide.

### 5. Finish

1. Run the full gate on the final state, and compare its failure set and what it executed with the baseline's. A check that ran in every baseline run and does not run now fails the gate, whatever the command's exit status; so it does at every checkpoint where the full gate runs between fixes. If it fails although each fix passed individually, bisect the fix commits to identify the combination that fails, revert it, and rerun.
2. Remove temporary clones, caches, and probe artifacts, but not the kept counterexamples (section 3A, step 5). Confirm that the user's checkout is unchanged apart from the fix commits (and the kept counterexamples, where the user chose to commit them there) and contains no other probe artifacts.
3. In the default setup, leave the worktree and branch in place for review and state how to inspect and remove them (`git diff <base>...break-test/<date>`, `git worktree remove <path>`).
4. Write the report.

## External facts: Fetchproof

Fetchproof (`https://github.com/StepenkoAnatoli/Fetchproof`) fetches and caches every cited page under `research/raw/`, keeps a hash-chained ledger of where each capture came from, and gates on whether every stated unknown points at real evidence. The break test uses it for the facts the probes cannot observe. In the first run those were: what npm 11 does with an install script its policy does not name, what esbuild's postinstall does and whether skipping it matters on another platform, and what `engine-strict` enforces. Each had shaped a finding's cause or a recommendation, and each was closed from the owner's pages in about fifteen minutes with a keyless transport that spent nothing.

The binding is a rule, not an option:

1. **Check the kit first.** `node "$HOME/.agents/fetchproof/bin/doctor.mjs"` from the repository root must end with `READY`. If the kit is not deployed but the user's checkout of it is present, run it from there for the session (`FETCHPROOF_HOME=<checkout>/fetchproof`, `FETCHPROOF_TRANSPORT=http-keyless`) and say so in the report; do not install it into the user's machine or project without asking. If neither exists, every external fact in the report is marked *unverified* and the report says the kit was unavailable.
2. **Read doctor's whole verdict.** A blocker it raises about the repository itself (for example a private-key block in a test fixture) is a finding for the report even when the research can proceed.
3. **One nested research project per break test,** under the repository's research convention (`docs/research/<YYYY-MM-DD>-break-test-external-facts/` unless the project records another), scaffolded with `new-project.mjs`, never at the repository root. Every kit command runs from inside that folder.
4. **The kit's loop, scoped to the facts the probes left open:** `decompose.mjs --dry-run`, mark every map row (dismissing with a reason is fine, omitting is not), one unknown `U-n` per external fact a cause or recommendation rests on, the owner's pages named directly in `plan.json` (official documentation, the tool's repository, the advisory), `research.mjs --dry-run` then collect, rewrite each `Finding` with a `[quote: ...]` copied from the capture on one line, `preflight.mjs` until `PASS`, `brief.mjs` and answer its two judgement sections.
5. **Cite.** A cause or recommendation that rests on an external fact names its `E-nn` row; the report's overview names the research project. `PASS` proves the pages were fetched and the claims point at them; it does not prove the claims true or the risk important. That judgement stays yours.
6. **Do not use the kit for the project's own behaviour** (run the build), for facts the repro already shows, or for stable, uncontroversial facts (that `npm ci` needs a registry). Three to five unknowns is the normal size.
7. **Commit the corpus with its ledger:** `git add <project>/` and `git add -f <project>/research/raw/.fetches.jsonl`, in a commit of its own, before the report commit that cites it.

`references/fetchproof.md` holds the tested recipe, including what to do when an owner's page renders client-side and the keyless capture holds only a title (take the documentation's source file from the tool's repository at the exact version tag), and how the kit's commands map to exit codes.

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
- Describe a fix as verified only if both the repro and the full gate passed. If only the fast gate was run, say so.
- Write repro commands relative to the repository root, without session-specific paths, so the user can run them.
- List every probe that was run, including those that found nothing. A null result is evidence of coverage.
- Name every probe defect and what corrected it; a report that silently drops a probe's false failures is also hiding how the probe was run.
- Every claim about a third-party tool's behaviour names its Fetchproof evidence row (`E-nn`), or is marked *unverified* with the kit's status (not deployed, not ready, no transport) stated once in the overview.
- Record where the environment differed from CI (operating system, root, toolchain installed for the run) and what that prevented.
- If the session ends early because of time, budget, or a blocker, state which steps did not run.
- Do not invent commit identifiers, command output, test counts, or durations. If a value was not captured, say that it was not captured.
- Do not inflate severity to make the report appear more useful, or understate it to make the build appear healthier.

## Report template

Use this structure. Keep entries brief and lead with the repro command.

**Overview:** stack, CI platform, gate commands and duration, environment used for the run, baseline result (consistent and intermittent failure sets, and what each run executed), isolation setup used, where the fix commits landed (branch and commit identifiers), and the Fetchproof project that holds the external facts (or the kit's status if none could be made). **Provenance:** the pull request's head and base as read at the start (or the branch's commit), the commit the final gate ran on and each fix commit apart from them, the end check's status (VERIFIED, VOID or UNVERIFIED), and any run that a moved head voided or a restart interrupted.

**Findings:** one entry each, in this form:

> **[F3] Tests fail when TZ is not UTC** (High, Likely)
> Repro: `TZ=Pacific/Kiritimati npm test -- src/billing`
> Observed: `expected "2026-10-03" to equal "2026-10-04"` in `invoice.test.ts:41`
> Cause: `invoiceDate()` constructs a date from local components; CI runs in UTC, developer machines do not. (When the cause is a tool's documented behaviour: "npm skips uncovered install scripts, E-08".)
> Action: Fixed, commit `a1b2c3d` (use `Date.UTC`).
> Verification: repro passes; full gate green, failure set identical to baseline.

**Contract probes** (when section 3A ran): who wrote the hypotheses (a fresh reviewer, or the executing agent); the claims examined and cleared without a hypothesis; then one row per hypothesis: claim (file:line), hypothesis, method, processes the probe reached, result (REPRODUCED, NO REPRODUCTION, PROBE DEFECT, UNVERIFIED, NOT PROBED), and the test or the missing experiment.

**Applied fixes:** commit, finding ID, files changed.

**Rejected fixes:** what was attempted and which check failed.

**Remaining risks:** ranked, each with a recommended fix and the decision required from the user. Mark anything not reproduced as *unverified*.

**Probe defects:** each probe whose setup produced a false failure, what showed it, and the corrected result.

**Probes run:** a table of every probe, its command, and its result, null results included.

**Not probed:** each skipped probe and the reason (not applicable, requires another operating system, running as root, requires credentials, too slow, nobody to confirm, session ended).

**Summary:** two to four sentences on the current resilience of the build, the single most important open risk or decision, and how to review what was changed.

## Running this skill

The judgement steps (what counts as a finding, whether a failure belongs to the probe, whether a fix weakens a check, the report's wording) deserve the strongest reasoning available. Probe execution is mechanical and can be delegated to cheaper workers, one suite per machine at a time, each returning the exact command, exit code, and failure set rather than a verdict. The Fetchproof project is judgement work too: the map, the unknowns and the rewritten findings decide what the report may claim. The hypotheses of section 3A come from a separate, fresh context, for the reason given there.

## Provenance

Revised on 2026-12-20 after three more break tests of Holdshort pull request #179 (on 77f09aa, f92b645 and 5b74ae4, 2026-12-16 to -19, each on the head about to be merged). Each found something in the pull request's own tests: four findings, three and one. Six of the eight came from a test's stand-in for a condition, or showed only on a newer Python than CI runs. The revision adds what each gate run executed, compared with CI; a run that a time limit stopped, rerun; the newest release and pre-release of a toolchain range with no upper bound; and a stand-in compared with the condition it replaces. Each addition names its observation in `references/probe-recipes.md`, section "What #179's break tests taught".

Revised on 2026-12-07 after the eleven break tests of Holdshort pull request #179 (2026-12-03 to -07, each on the head about to be merged). Every run found something, and each run's fixes moved the head, so each was void for the new one. After the first, which found a defect in the production change, the findings were all in the pull request's own tests: 39 in ten runs. The revision adds the run that follows a void one, an outer policy's answer given at the call, limits wider than stated counted as findings, and kept counterexamples rerun on every later head. Each addition names its observation in `references/probe-recipes.md`, section "What #179's break tests taught", which also lists the probe defects those runs met.

Revised on 2026-12-03 after the six review rounds of Holdshort pull request #175. The break tests of its heads passed while code-reading reviews kept finding real defects, each later reproduced by a test written red first. The revision adds principle 9 and section 3A, a shim that reaches Python started with `-I` or `-E -s`, and the recorder's fallback log path. Each addition names its observation in `references/probe-recipes.md`, section "What #175's reviews taught". The input was a GPT research answer (`research/2026-12-03-gpt-contract-probes.md` in the skills repository), condensed here.

Revised on 2026-12-02 after the break tests run on the Holdshort repository during the review of its pull requests #165 to #175. Each addition names its observation in `references/probe-recipes.md`, section "What the second run taught": pinning the commit under test, queued runs and restarts, the oldest CI toolchain, signal targets in process-supervision code, and the fallback paths of platforms CI runs and the session cannot.

Revised on 2026-10-03 after a complete run of the previous version on the MoonAliza repository (report: `docs/evidence/2026-10-03-break-test.md` there). Each addition in that revision names the observation behind it in `references/probe-recipes.md`, section "What the first run taught". The Fetchproof binding was added the same day after the run's two unverified facts were closed through the kit (`docs/research/2026-10-03-break-test-external-facts/` there, gate `PASS`).
