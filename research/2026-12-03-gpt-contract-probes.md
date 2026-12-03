Worked for 4m 12s

### Research: extending break-test from environment probing to executable adversarial review

### Executive conclusion

The missing capability is not more stress testing. It is a different kind of test selection.

The existing break-test skill is good at asking:

> What happens if the project runs in an unusual but realistic environment?

The Holdshort #175 reviews repeatedly asked a different question:

> Is the project's reasoning actually sufficient to establish the guarantees its code claims?

That distinction explains why the existing gate could be green on Python 3.10, 3.12 and 3.13, with no network, CRLF, randomized test order and ten watchdog repetitions, while the reviews still found defects.

The proposed improvement is a contract-to-counterexample phase between mapping the build and executing the existing probes.

It should:

* Extract the claims made by the changed code.

* Turn each important claim into a falsifiable statement.

* Identify what the code observes, what it concludes from that observation, and what must remain true between observation and action.

* Construct the smallest adversarial scenario that invalidates the inference.

* Turn that scenario into a deterministic executable regression test.

* Run the test against the pinned commit, with controls.

* Report only reproduced failures as findings. Keep unexecuted hypotheses explicitly unverified.

My recommendation is a separate, fresh-context reading-review hand-off, followed by a new contract-probe phase in break-test.

I would not turn break-test into an autonomous code-review agent. Its existing scope, reproducibility discipline and environmental probes are valuable. The missing intellectual work should be supplied by a reviewer; the new phase should make that review's hypotheses executable.

There is one particularly important lesson from #175:

A test that exercises an API is not necessarily a test of the guarantee that API is supposed to provide.

For example:

* Testing that `killpg()` works does not test whether the numeric group ID still belongs to the original group.

* Testing that `pidfd_open()` succeeds does not test whether it opened the intended process.

* Testing that `/proc` contains no descendants does not prove there are no descendants.

* Testing `signal.getsignal()` does not establish the kernel's actual child-reaping policy.

* Removing an API from the test runner does not establish that the separate keeper process runs without that API.

The new phase must target those missing implications.

### A. Per-finding analysis

### A1. Important qualification about the historical record

I treated the final ADR as the record of what the regression tests established, not as proof that I can reconstruct every moment of the original review process.

The ADR records the tests written red first and the commits against which they failed. It is particularly useful for distinguishing:

* a real defect;

* a test that merely checks an implementation detail;

* a regression that was caught only after an earlier fix;

* an external operating-system fact needed to establish the defect.

The ADR is `docs/adr/0006-cleanup-after-a-normal-exit.md` at `2055b3be2c259ff3c0ed2fb7baff850a9cccc6be`.

The following descriptions distinguish what is documented from what I can confidently reconstruct about why a particular code path attracted attention.

### A2. Finding-by-finding table

| Review                                                      | What prompted investigation                                                                                                                                                                                  | Claim being tested                                                                                                                                                                                                                           | Broken reasoning                                                                                                                                                                                                                | Outside knowledge?                                                                      |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| Round 1: R1, R3                                             | Cleanup and fallback paths that continued using the command's process-group ID after its leader exited. The supervisor and keeper docstrings described cleanup as operating on the command's tree.           | The command's original process-group ID remains safe to signal after the leader has been reaped.                                                                                                                                             | Identity confused with a reusable number. A group ID is a number, not a persistent reference to the original group.                                                                                                             | Yes. POSIX process-group and PID reuse semantics.                                       |
| Round 2: R5, R7, R8                                         | The fallback performed a group-existence check followed by an action on the same numeric ID. The keeper could disappear between reporting its state and the supervisor's fallback.                           | A successful group probe proves that the group being signalled is the original command's group.                                                                                                                                              | Check-then-act race. The group can disappear and its number can be reused between the probe and the signal.                                                                                                                     | Yes. Kernel process-group and PID namespace semantics.                                  |
| Round 3: R2, R4, R4b, R6, R9, R10, R11                      | The implementation used /proc snapshots, start times, process-group membership, pidfds and exit detection as identity evidence. The docstrings made strong claims about what those observations established. | A matching start time, a visible group member, an empty scan, or a pidfd opened by numeric PID establishes the identity and lifetime needed for safe signalling.                                                                             | A snapshot or later identity lookup was treated as continuous proof. A pidfd opened after the fact can refer to a replacement; a non-atomic scan can miss a child; a clock-tick start time can collide.                         | Yes. Linux /proc, pidfd and wait semantics.                                             |
| Round 4: R12, R13, R12b-related findings, C8/F11/R9 wording | The code used Popen.returncode, Python signal-disposition inspection and /proc parent relationships to make safety decisions. The implementation also described capability-probe errors and signal outcomes. | The supervisor knows its keeper is still its unreaped child; the process table represents its own namespace; an unsupported-capability result means the kernel lacks the capability; the reported action accurately describes what happened. | A library-level observation was mistaken for kernel state; namespace-relative IDs were mistaken for globally meaningful IDs; an error was mistaken for a capability answer; attempted action was mistaken for verified outcome. | Yes. CPython, Linux namespace and kernel error semantics.                               |
| Fresh-context review: R12b                                  | The signal check used signal.getsignal() as evidence of the kernel's disposition.                                                                                                                            | Python's reported signal handler fully represents the kernel's child-auto-reaping configuration.                                                                                                                                             | Abstraction gap. Native code can change the disposition, and SA_NOCLDWAIT is a separate kernel flag.                                                                                                                            | Yes. libc sigaction(2) and CPython's signal abstraction.                                |
| Round 5: R14, R15, R12b, R16                                | The proposed fix checked disposition and child state at the time of signalling, and opened a pidfd for the keeper using its PID. The implementation also used a manually declared sigaction structure.       | A safe state observed at signal time proves the keeper was held unreaped from its creation; a pidfd opened by PID identifies the original keeper; the structure layout is portable; result messages describe the signal actually sent.       | Temporal proof gap; identity acquisition after a possible reuse; ABI assumption; inaccurate outcome reporting.                                                                                                                  | Yes. POSIX child semantics, pidfd semantics and architecture-specific libc ABI layouts. |
| Fresh-context review: R12/R14/R16, F10/F11                  | The implementation depended on Python os.waitid, assumed certain outcomes from group signalling and had incomplete descriptions of some unknown outcomes.                                                    | The same safety check works on every supported POSIX runtime; EPERM has one universal meaning; messages accurately distinguish sent, refused and unverified signals.                                                                         | Platform-specific capability mistaken for a portable interface; platform-specific error semantics treated as universal; outcome states collapsed.                                                                               | Yes. macOS/XNU, CPython and POSIX/libc semantics.                                       |

The table gives the reasoning categories. The following sections make the individual cases concrete.

### 1\. Round 1 — R1 and R3: the group ID outlives its identity

Source: `tools/host_execution.py`, process-group cleanup paths; `tools/host_keeper.py`, `_kill_all()` and its cleanup logic. The final supervisor's documentation explains the original problem in detail.

The important question was not whether the code sent SIGTERM or SIGKILL correctly.

It was whether the numeric process-group ID still represented the original group.

The counterexample:

* The command starts a process group.

* The group leader exits and is reaped.

* A descendant calls `setsid()` and leaves the original group.

* The original group becomes empty.

* Its numeric identifier becomes available for reuse.

* Cleanup still signals that number.

The signal can therefore affect an unrelated group.

The round-1 regression tests established two important paths:

* R1: normal cleanup must not signal the old group ID after the leader is reaped and only a detached descendant remains.

* R3: the supervisor's fallback must not signal that ID when the keeper becomes silent after the command exits.

The generalizable reasoning step: whenever a program stores an OS identifier and later uses it to affect a resource, ask whether that identifier is a durable reference or merely a reusable name.

This applies to PIDs, process-group IDs, file descriptors, ports, temporary filenames, locks and cloud resource names.

I cannot confidently reconstruct which individual line first attracted attention during round 1. The ADR establishes the defects and regression scenarios, not the exact chronology of the observation.

### 2\. Round 2 — R5, R7 and R8: a check is not ownership

The second round challenged the fallback's attempted protection.

The implementation checked the group ID and then used it.

That does not make the operation safe.

R7 is especially valuable because it demonstrates the actual consequence rather than just a theoretical race:

* the original command's ID is freed;

* an unrelated process receives that ID in a private PID namespace;

* the fallback checks the numeric ID;

* the check succeeds;

* the fallback kills the unrelated group.

The ADR explicitly records the observed `killpg` calls.

R5 covers the keeper reaping the command and ending without reporting it. The supervisor must not infer that the group ID remains safe.

R8 tests the degraded path when `pidfd_open` fails. A fallback must not silently reintroduce the unsafe numeric signalling operation.

The reasoning step: draw a timeline between every check and every action.

If the safety property can change during that interval, the check cannot authorize the action unless the program holds a reference or lock that prevents the change.

This is one of the highest-value reusable review techniques.

### 3\. Round 3 — R2, R4, R4b, R6, R9, R10 and R11

This round exposed several different forms of mistaken identity and mistaken proof.

R2: start-time collision

The code treated a `/proc` start time as part of a process identity.

But the value is measured in clock ticks. A replacement process can have the same value.

The test constructed an unrelated process with the same start-time value and made the scanner encounter it under different apparent parent relationships.

The important lesson is:

> A field that makes collisions unlikely is not necessarily a field that makes collisions impossible.

A security-sensitive identity check must establish the guarantee required by the subsequent action, not merely use several plausibly identifying fields.

R4: group membership does not prove group ownership

When the keeper had reaped the command, another group's member could answer a membership probe for the reused ID.

The test required no group probe or group signal in that situation.

R4b: the opposite case matters too

The command had exited, but the keeper had learned about the exit without reaping it.

The command's group ID was still reserved, and the member left in that group could safely be reached.

The implementation needed to distinguish:

* exited and unreaped;

* exited and reaped.

Treating both as simply "exited" loses the ownership information.

R6: fallback capability handling

The older-kernel path must not perform an unsafe `killpg` just because the newer pidfd process-group operation is unavailable.

The correct degraded outcome may be to signal only the command, and explicitly report that other group members might remain.

R9: opening a pidfd too late

A pidfd is a stable reference once opened. But opening one using a PID after the original process might have been reaped does not establish that it refers to the original process.

The test made the command kill its keeper and verified that the supervisor used the pidfd supplied by the keeper, rather than opening one by PID afterward.

R10: one empty scan is not a proof of termination

A `/proc` scan is a snapshot. A child can be created or become visible while the scan is taking place.

The supervisor-died cleanup must continue until the kernel provides the stronger completion condition.

R11: observing exit without reaping

The keeper needed to learn the command's status while retaining the unreaped child relationship.

The test checked both an ordinary exit status and a signal termination, and verified that the watch did not itself reap the child.

These cases collectively demonstrate three distinct questions that should be separated in a review:

* Does the observation identify the correct object?

* Does the observation remain valid until the action?

* Does the observation itself change the state being observed?

### 4\. Round 4 — R12, R13 and the outcome wording

R12: `Popen.returncode` is not an ownership certificate

The supervisor used Popen state as evidence that it still owned an unreaped keeper.

But a process can be reaped outside the Popen object's normal lifecycle. The kernel can also auto-reap children.

The regression test changed the supervisor's SIGCHLD configuration and made the command kill the keeper. The test recorded signalling operations without actually sending them.

The relevant claim was not whether Popen had recorded an exit status. It was whether the kernel still guaranteed the original child identity.

R13: `/proc` namespace mismatch

The parent PID read from `/proc` is meaningful only if the process IDs and parent links are expressed in the same PID namespace as the process using them.

A `/proc` mount from an ancestor namespace can describe processes with IDs that do not correspond to the IDs interpreted by the keeper.

The test constructed a namespace arrangement where the apparent parent relationship was misleading.

Capability errors

The capability probe treated `EPERM` as evidence that an operation was unavailable.

But permission refusal is not the same as an unsupported operation.

The correct interpretation needs to distinguish errors that establish an unsupported feature from errors that establish a different failure.

C8/F11/R9 wording

The result messages also deserved review.

A message that says a process group was killed is stronger than a message that says a signal was sent to the group.

The former implies a verified outcome; the latter describes an attempted action.

The code needed to communicate what it actually knew.

### 5\. Fresh-context review — R12b

This is an especially important example of why a fresh reviewer matters.

The proposed check relied on Python's `signal.getsignal()`.

That API does not fully represent the kernel state needed for the guarantee.

There are two separate cases:

* native code sets SIGCHLD to `SIG_IGN`;

* native code sets `SA_NOCLDWAIT`.

The Python-level signal-handler observation can miss them.

The tests deliberately set those conditions through native interfaces and verified that a child was actually auto-reaped.

The reviewer then identified a second requirement: the check needed to establish the kernel state, not merely the Python-level representation.

Source: ADR lines 171–177 document the ABI-specific `sigaction` implementation and the fallback for unverified layouts.

### 6\. Round 5 — R14, R15, R12b and R16

This round is where the review moved from checking a condition at one moment to checking the history of ownership.

R14: disposition at signal time is insufficient

Suppose:

* The keeper starts while SIGCHLD is configured for automatic child reaping.

* The keeper exits and is reaped.

* The disposition is restored.

* The supervisor checks the current disposition.

* It signals the old group ID.

The current disposition says nothing about whether the keeper was reaped earlier.

The relevant fact is historical: was the child held unreaped continuously from its start?

The regression test makes that history explicit.

R15: pidfd acquisition must happen before identity is lost

Even a pidfd does not repair an identity lookup performed after the original process has been reaped.

The keeper therefore needs to provide a pidfd opened while it is still the intended unreaped child.

R12b: manually declared libc structures are ABI-specific

The `sigaction` structure layout is not universally interchangeable across Linux architectures.

The ADR records the verified ABIs and the conservative fallback for other architectures.

This is a useful general review pattern:

> Any manually declared native structure is a platform contract. Verify its layout on every supported ABI, or do not use it.

R16: messages must represent the actual outcome

The code needed to distinguish:

* a signal sent;

* no member found;

* permission denied;

* ownership not established;

* SIGTERM sent but SIGKILL not sent;

* cleanup not verified.

This is not merely documentation quality. A caller may make a safety decision based on the returned status.

### 7\. Fresh-context review — macOS, waitid and XNU

The last fresh-context review challenged platform assumptions.

R12/R14 without Python `os.waitid`

The code's ownership check could depend on an API absent from macOS Python.

The regression needed to exercise the code without that API, and use the supported alternative where appropriate.

F10

Some outcome-unknown paths failed to describe the keeper's kill.

The test injected an error after the keeper and command had been established, then checked the resulting explanation.

R16: XNU's `EPERM`

The code had treated `EPERM` too uniformly.

On macOS, XNU's process-group signalling behaviour means `EPERM` can also arise when there is no remaining member the caller may signal, including a group with only zombies.

This is not equivalent to Linux's interpretation.

Message after SIGTERM

The message needed to say that SIGTERM was sent, but SIGKILL was not sent, when ownership was lost between the two operations.

Saying nothing was signalled was false.

### A3. What the findings have in common

I would classify the 16-plus regression scenarios into six reusable reasoning failures.

| Reasoning failure                                   | #175 examples              | General review question                                                     |
| --------------------------------------------------- | -------------------------- | --------------------------------------------------------------------------- |
| Reusable identifier mistaken for identity           | R1, R3, R5, R7, R9, R15    | Can this name now refer to a different object?                              |
| Check-then-act race                                 | R5, R7, R10, R14, R15, R16 | Can the checked condition change before the operation?                      |
| Snapshot mistaken for continuous proof              | R2, R4, R10, R13           | Does this observation establish the claim for the entire required interval? |
| Abstraction mistaken for underlying state           | R12, R12b                  | Does this API expose all the state the safety decision requires?            |
| Platform semantics mistaken for universal semantics | R6, R11, R12b, R16         | What happens on the oldest or different supported platform?                 |
| Action mistaken for verified outcome                | C8, F10, F11, R16          | Does the result say what happened, or what the program hoped happened?      |

These categories are more useful than a list of individual bugs because they can be applied to unrelated code.

### B. The reusable method, ranked by expected recovery

### B1. Ranking

I would introduce the following eight steps.

The ranking is based on the number of distinct #175 regression scenarios each step would plausibly discover, not on a claim that every step independently discovers every test.

| Rank | Step                                                 | Likely #175 coverage          | Priority                 |
| ---- | ---------------------------------------------------- | ----------------------------- | ------------------------ |
| 1    | Extract and challenge the code's contracts           | All rounds; especially R1–R16 | Essential                |
| 2    | Build identity and lifetime timelines                | R1–R10, R14, R15              | Essential                |
| 3    | Attack check-then-act and state transitions          | R5, R7, R10, R14–R16          | Essential                |
| 4    | Challenge the underlying OS/runtime assumptions      | R2, R6, R11–R13, R16          | Essential                |
| 5    | Test failure, fallback and outcome-unknown paths     | R3–R9, F10, F11, R16          | High                     |
| 6    | Test platform and ABI boundaries                     | R6, R11, R12b, R14, R16       | High                     |
| 7    | Challenge observability and result reporting         | C8, F10, F11, R16             | Medium                   |
| 8    | Convert hypotheses into minimal deterministic repros | All executable findings       | Essential execution step |

The ranking reflects discovery value. Step 8 is not optional simply because it ranks last: it is the mechanism that converts a suspicion into a finding.

### B2. Step 1 — Extract the project's claims

Do not start by asking what tests exist.

Start by asking what the code promises.

Read, in this order:

* PR description and changed-file list.

* Names of changed functions, classes and variables.

* Docstrings on changed functions and their callers.

* Comments around safety decisions and fallback paths.

* ADRs referenced by the change.

* Tests added or changed by the PR.

* Error messages, result strings and status enums.

* CI jobs that claim to exercise platform or capability branches.

Create a claim ledger.

For example, Holdshort's final `tools/host_execution.py` makes claims including:

* the keeper's PID is not used after it can have been reused;

* the keeper remains an unreaped child while the supervisor relies on its numeric identity;

* a pidfd received from the keeper identifies the intended process;

* an empty `/proc` snapshot is not enough to prove cleanup;

* the cleanup result distinguishes verified termination from an attempted signal;

* macOS and Linux take different, explicitly described paths.

The keeper's `tools/host_keeper.py` makes corresponding claims about:

* installing SIGCHLD handling before starting the command;

* preserving the command's unreaped state;

* reporting its pidfd while the command is still its child;

* repeatedly sweeping descendants after supervisor death.

These are not merely comments. They are specifications that can be tested.

The extraction rule: convert every important declarative sentence into a proposition that could be false.

Examples:

| Original claim                                              | Falsifiable proposition                                                                                     |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| "The group is only signalled while the leader is unreaped." | No group signal occurs after the leader has been reaped.                                                    |
| "The pidfd names the command."                              | Replacing the numeric PID before pidfd acquisition cannot redirect the operation to the replacement.        |
| "The tree is empty."                                        | A child created during the scan cannot survive a supposedly verified cleanup.                               |
| "This API is unavailable on older systems."                 | Only errors that establish lack of support select the fallback.                                             |
| "Cleanup was verified."                                     | The underlying completion condition was actually observed.                                                  |
| "The operation is safe on macOS."                           | The macOS execution path preserves the required identity and ownership guarantees without Python-only APIs. |

A claim ledger should include:

```text
Claim ID:
Source:
Exact claim:
Code path:
Preconditions:
Observation used:
Action taken:
Required invariant:
Potential counterexample:
Executable?:
External fact needed?:
```

Do not let the agent silently discard claims because the existing tests are green.

### B3. Step 2 — Build identity and lifetime timelines

For each resource affected by the code, record:

* when it is created;

* who owns it;

* how its identity is obtained;

* what keeps it alive;

* when ownership can be lost;

* when the identifier can be reused;

* when it is finally released.

Then compare that timeline with every operation using the identifier.

For a process supervisor, the timeline might be:

```text
T0  keeper created
T1  command created
T2  command exits
T3  command reaped
T4  group becomes empty
T5  another process/group obtains a reused ID
T6  supervisor performs fallback
```

Now ask:

* Does the code allow T3 before T6?

* Does it perform a check at T5?

* Does it assume an earlier observation still applies at T6?

* Is there a stable reference acquired before T3?

* Is there a kernel guarantee preventing reuse?

The same method works outside process supervision.

| Domain         | Identifier  | Lifetime question                                                      |
| -------------- | ----------- | ---------------------------------------------------------------------- |
| Processes      | PID         | Can the process be reaped and the PID reused?                          |
| Process groups | PGID        | Can the group become empty and its number be reused?                   |
| Files          | Path        | Can a symlink or replacement file appear between checking and opening? |
| Locks          | Lock name   | Can a lease expire while the operation is running?                     |
| Cloud          | Resource ID | Can the resource be deleted and recreated under the same name?         |
| Network        | Port        | Can another process acquire the port after a probe?                    |
| Database       | Row/version | Can another transaction change it between validation and update?       |

This step alone would have been extremely productive in #175.

### B4. Step 3 — Attack every check-then-act boundary

Search for patterns such as:

```python
if condition():
    perform_action()
```

Also search for equivalent patterns spread across functions.

The question is:

Can the condition change between the observation and the action?

For every such boundary, try these attacks:

* Make the condition false immediately after the check.

* Replace the object while preserving its numeric identifier.

* Revoke the permission after the check.

* Cause another thread or process to modify the state.

* Make the check return stale information.

* Make the action operate on a different object than the one checked.

For #175, examples include:

* group membership check followed by `killpg`;

* Popen return-code inspection followed by group signalling;

* reading `/proc` and later signalling the PID;

* testing pidfd capability and assuming all later pidfd calls will work;

* checking signal disposition after a period during which it may have changed.

A deterministic hook is preferable to sleeping.

For example:

```python
def before_signal():
    # Test hook: reap the original process and arrange identifier reuse.
    ...

if safe_to_signal:
    before_signal()
    signal_target()
```

The test hook belongs in a private test seam or injected dependency, not as a production feature that changes behaviour.

The test should force the interleaving, not hope that the scheduler produces it.

### B5. Step 4 — Challenge assumptions about the underlying system

List every external system fact on which a correctness claim depends.

For process supervision, that includes:

* PID and process-group reuse;

* what an unreaped child guarantees;

* `waitid` and `WNOWAIT`;

* SIGCHLD disposition and `SA_NOCLDWAIT`;

* pidfd identity and signalling;

* `/proc` PID namespace behaviour;

* architecture-specific libc structure layouts;

* Linux versus XNU error semantics;

* Python runtime API availability.

For each fact, distinguish:

* Directly observed behaviour.

* A documented API guarantee.

* An implementation detail of a specific kernel or libc version.

* An assumption the project has not established.

Use Fetchproof for external facts when the conclusion depends on them, following the existing skill's rules.

The key is not to fetch documentation for every line. Fetch documentation when the validity of the inference depends on a fact the test cannot establish.

For example:

* A test can show that a mocked `pidfd_send_signal` received a particular flag.

* It cannot establish, by itself, what every supported Linux kernel does with that flag.

* The kernel documentation or source must establish the semantics.

Conversely, do not use documentation as a substitute for testing the project's own behaviour.

### B6. Step 5 — Attack error and fallback paths

Every important operation should be considered under at least these outcomes:

* success;

* no such object;

* permission denied;

* unsupported operation;

* resource exhaustion;

* interruption;

* unexpected exception;

* partial success;

* timeout;

* process death;

* lost communication;

* result unknown.

Then follow the actual fallback.

Ask:

* Does it preserve the original safety guarantee?

* Does it use a weaker identity mechanism?

* Does it claim more than it knows?

* Does an error mean something different on another platform?

* Does a failure after partial execution get misreported as "nothing happened"?

In #175, this step would have exposed several issues:

* `EPERM` interpreted as unsupported;

* unsafe numeric group fallback;

* errors after SIGTERM described as if no signal had been sent;

* outcome-unknown paths that omitted the keeper's kill;

* macOS group signalling results described too strongly.

One particularly important rule:

A fallback is not safe merely because it is executed less often. It must satisfy its own explicitly stated safety contract.

### B7. Step 6 — Challenge platform and ABI assumptions

Build a platform matrix from the code, not just from the CI configuration.

Search for:

```text
sys.platform
os.name
platform.machine()
hasattr(...)
getattr(...)
ctypes
CDLL
waitid
pidfd
signal
errno
except AttributeError
except ImportError
```

For each branch, ask:

* Is the API actually present?

* Is the fallback actually reachable?

* Does the fallback preserve the same safety properties?

* Is the native structure layout correct for the architecture?

* Does the error code mean the same thing?

* Is the test actually executing in the process that uses the API?

The last question is critical.

A test runner may have `os.waitid` removed while a separately launched keeper still has it.

That test does not establish coverage of the keeper's fallback.

This exact limitation applies to the current break-test shim.

### B8. Step 7 — Challenge observability and reporting

Treat every user-visible status as a claim.

For each result, identify the evidence needed to justify it.

For example:

| Message                 | Evidence required                                                          |
| ----------------------- | -------------------------------------------------------------------------- |
| "Signal sent"           | The signal API returned success.                                           |
| "Group empty"           | A valid observation established that no relevant member remained.          |
| "Cleanup verified"      | A reliable completion condition was observed.                              |
| "Cleanup failed"        | The cleanup could not establish its required completion condition.         |
| "Nothing was signalled" | No signalling operation actually succeeded.                                |
| "Outcome unknown"       | The code cannot establish whether the operation completed or what remains. |

This step catches bugs that do not necessarily leave a process running but can mislead the caller into believing the system is safe.

The report must distinguish:

* attempted;

* accepted by the OS;

* completed;

* verified;

* unknown.

These are different states.

### B9. Step 8 — Turn the suspicion into a minimal counterexample

For every hypothesis:

* State the violated claim.

* Define the smallest preconditions.

* Choose the narrowest injection point.

* Force the relevant interleaving or error.

* Observe the actual outcome.

* Compare it with the expected invariant.

* Run a neutral control.

* Run the same test against the pinned commit.

* Save the test and its exact command.

A test is not successful merely because it executes the suspicious code.

It succeeds as a regression test when it distinguishes the defective behaviour from the correct behaviour.

### C. Proposed skill changes

I would add a new phase called Contract and Adversarial Probes.

It belongs after the existing build map and baseline, but before the existing environment probes.

The reason is practical: the reviewer must know the project, its commands, and its test environment before designing experiments. However, the contract work should not be hidden inside the existing environment-probe list.

### C1. Changes to `SKILL.md`

### Change 1 — Purpose

Location: replace the existing Purpose section.

```markdown
## Purpose

Identify the realistic ways this project's build, tests and important runtime
contracts can fail. Demonstrate each failure with a reproducible command, then
apply the smallest fix that removes it.

The procedure has two complementary kinds of probe:

1. **Contract probes:** challenge the correctness claims made by the changed
   code, its callers, its documentation and its tests. Extract claims, identify
   the assumptions that support them, construct adversarial counterexamples,
   and reproduce them.
2. **Environment probes:** challenge the conditions under which the project
   builds and runs: clean checkouts, lockfiles, toolchains, configuration,
   test order, operating systems, resources and network access.

Contract probes do not replace environment probes. A green build does not prove
that the code's reasoning is correct, and a plausible concern from reading code
does not count as a reproduced failure.

This procedure deliberately breaks things while guaranteeing that nothing is
left broken. The isolation steps in section 0 apply to both kinds of probe.
Complete them before any probe or fix.
```

### Change 2 — Principles

Location: append after principle 8.

```markdown
9. **Test the claim, not just the code path.** When code says that an object
   is owned, identified, alive, absent, terminated, safe or verified, identify
   the evidence that establishes that claim. Exercise the counterexample that
   would make the inference false. Reaching a line of code or calling an API
   successfully does not establish the guarantee that the caller needs.

10. **Identifiers are not automatically identities.** For every PID, process
    group ID, file path, descriptor, lock name, resource name or other reusable
    identifier, establish when it can stop naming the original object and
    whether the program can still use it afterward. A later lookup by the same
    identifier does not restore the original identity.

11. **Observations have a time.** Record when each safety-relevant observation
    was made, what it establishes at that moment, and what can change before
    the subsequent action. A snapshot, check or capability probe is not
    continuous proof. Prefer an atomic operation, stable reference or enforced
    invariant over a check followed by an action.

12. **A fallback needs its own proof.** When an operation fails or an API is
    unavailable, inspect the actual fallback. It must preserve the guarantees
    required by the caller, or explicitly return a weaker outcome. Do not
    assume that a fallback is safe because it is rarely used.

13. **A platform probe must reach the process under study.** If the code runs
    in a child, worker, subprocess or separate interpreter, establish that the
    condition or shim reached that process. Record its PID, arguments and
    effective condition. A test runner's environment is not evidence about
    another process.

14. **Keep hypotheses separate from findings.** A reviewer may identify a
    plausible defect that cannot safely or reliably be reproduced. Record it
    as an unverified risk with the missing experiment and evidence stated.
    Never promote it to a finding, and never describe an unexecuted probe as
    passed.
```

### Change 3 — Definitions

Location: append to the existing Definitions section.

```markdown
- **Contract:** a correctness or safety claim made by the implementation,
  its caller, documentation, error messages or tests.
- **Claim ledger:** a list of important contracts, their source, required
  preconditions, supporting observations and possible counterexamples.
- **Hypothesis:** a specific proposed way that a contract could be violated.
  It is not a finding until reproduced.
- **Counterexample:** a controlled execution in which the preconditions hold
  but the claimed invariant does not.
- **Stable identity:** a reference or enforced ownership relationship that
  continues to identify the intended object for the required operation.
  A reusable numeric identifier alone is not stable identity.
- **Temporal invariant:** a property that must remain true over an interval,
  not merely at one observation point.
- **Contract probe:** a deterministic experiment designed to falsify a
  particular claim.
- **Injection seam:** a controlled test boundary through which an operation,
  error, state transition or interleaving can be supplied.
- **Unverified risk:** a plausible concern that could not be safely or
  reliably reproduced. It is not a finding.
```

### Change 4 — Add a reviewer hand-off requirement

Location: immediately before `### 0. Isolate the work`.

```markdown
## Review hand-off

For a pull request or a substantial runtime change, request a separate
fresh-context code-reading review before executing contract probes.

The reviewer receives:

- the repository and exact base and head commits;
- the changed files and relevant callers;
- the project's stated runtime guarantees;
- the requirement to inspect code rather than trust the PR description;
- the requirement to produce falsifiable hypotheses, not merge verdicts.

The reviewer must not receive historical findings or later fixes when
performing a retrospective blind benchmark.

Ask for one record per hypothesis:

- exact file and line at the pinned head;
- claim being challenged;
- preconditions;
- the observation or assumption that may be insufficient;
- the counterexample;
- expected correct behaviour;
- proposed injection seam;
- external facts needed;
- whether the scenario can be safely executed.

The reviewer does not get to declare a finding. Its output is input to
section 3A. Break-test owns reproduction, controls and classification.

If no independent reviewer is available, the executing agent may construct
a claim ledger itself. Record that the review and execution were performed
by the same agent; do not describe the result as independently reviewed.
```

### Change 5 — New section 3A

Location: insert immediately before the existing `### 3. Probe`.

```markdown
### 3A. Contract and adversarial probes

Run this phase for changes that introduce or modify important runtime
behaviour, especially process supervision, concurrency, cleanup, security
boundaries, resource ownership, persistence and platform-specific code.

Do not force this phase onto documentation-only or otherwise inapplicable
changes. Record the decision.

#### A. Extract claims

Read the diff, changed function names, docstrings, comments, referenced ADRs,
test names, error messages, result enums and relevant callers.

Convert each important claim into a falsifiable statement.

Examples:

- "the child is still owned" becomes "no operation signals its numeric PID
  after the kernel has reaped that child";
- "the tree is empty" becomes "a child created during the scan cannot survive
  a cleanup reported as verified";
- "the fallback is safe" becomes "every fallback preserves the identity
  guarantees required by the caller";
- "unsupported API" becomes "only a demonstrated lack of support selects
  the unsupported-API branch".

Record the source of every claim. Do not invent guarantees that the project
does not make.

#### B. Build the identity and lifetime timeline

For each resource used in a safety-relevant operation, record:

- creation and acquisition;
- the identity used to refer to it;
- ownership and lifetime;
- conditions that release or invalidate it;
- when the identifier can be reused;
- every later lookup, check or action using it.

For every safety-relevant observation, record its time and scope. Ask whether
the state can change between that observation and the action.

Pay particular attention to:

- check followed by act;
- lookup by a reusable identifier;
- a snapshot treated as an atomic view;
- a status value treated as proof of ownership;
- a capability probe treated as a guarantee about a later operation;
- an exit observation that also reaps or otherwise changes the object.

#### C. Attack the inference

For each claim, write at least one specific counterexample hypothesis.

Prefer, in this order:

1. an injected error or state transition at an existing dependency boundary;
2. a monkeypatched or wrapped system call;
3. a deterministic hook that forces an interleaving;
4. a native or ctypes-level test of the actual OS interface;
5. a disposable OS namespace, VM or container that can reproduce the
   required kernel behaviour;
6. a documented platform/ABI simulation, where it is valid to simulate
   the property in question.

Do not substitute a simulation for a property that only the actual kernel
can establish. A simulated errno, architecture name or missing Python
attribute tests branch selection, not the real kernel's semantics.

#### D. Check every fallback

For each operation that can fail, list its possible outcomes and follow
each fallback to completion.

Include permission denied, unsupported operation, missing object, resource
exhaustion, interruption, timeout, process death, partial success and
unknown outcome where applicable.

Ask whether the fallback:
- retains the original safety invariant;
- weakens the result honestly;
- can affect a different object;
- can report success without verifying success.

#### E. Check platform reachability

For every platform-specific path, establish which process executes it and
which APIs are actually present in that process.

A startup shim must log each process that loads it. Include PID, arguments,
role and remaining API state. Processes that do not appear in the log are
not covered.

Use a neutral shim that changes nothing as a control. A failing test under
an API-removal shim is not a finding until the neutral control and traceback
establish that the failure belongs to the intended fallback.

#### F. Build and run the counterexample

For every hypothesis:

1. identify the smallest preconditions;
2. inject the state or error;
3. execute the affected path;
4. observe the actual operation and result;
5. compare it with the required invariant;
6. run the control;
7. save the exact command, output, exit code and test identifier.

A test that merely reaches the code is not a successful counterexample.
It must distinguish the faulty behaviour from the correct behaviour.

Where an actual OS-level reproduction needs privileges, a disposable
namespace, a particular kernel or another platform, do not silently skip
the requirement. Record the exact missing capability under Not probed.

#### G. Classify

- **Finding:** the counterexample reproduced, the control passed, and the
  violation belongs to the project.
- **Probe defect:** the counterexample disappears when the probe's own
  setup is corrected.
- **Unverified risk:** the reasoning is plausible but the required execution
  could not be performed or did not establish the violation.
- **No reproduction:** the hypothesis was executed, the required conditions
  were established, and the claimed failure did not occur.
- **Not probed:** the hypothesis was not executed.

Do not merge these categories.

A code-reading concern without an executable counterexample is never a
reproduced finding. A test that cannot reach the process under study is
not a negative result.

#### H. Preserve the regression

When a counterexample is found, keep the smallest deterministic regression
test that expresses the violated invariant.

Prefer an explicit synchronization event or injection hook over sleeps.
Where a real OS property is required, retain the namespace or platform test
and make its capability precondition explicit.

The test must fail against the defective commit and pass after the fix.
Run the ordinary gate and compare the failure set with the baseline.
```

### Change 6 — Add report categories

Location: under `### Findings` in Reporting standards, before the existing report template.

```markdown
**Contract probe accounting.**

Include a separate table for the contract probes:

| Claim | Hypothesis | Method | Process/OS coverage | Result |
|---|---|---|---|---|

For each hypothesis, use exactly one result:

- REPRODUCED;
- NO REPRODUCTION;
- PROBE DEFECT;
- UNVERIFIED;
- NOT PROBED.

A REPRODUCED result must name the regression test, exact command,
observed output and control.

An UNVERIFIED result must name:
- the concern;
- the evidence already obtained;
- what remains unproved;
- the specific execution needed to settle it;
- why that execution was unavailable or unsafe.

A NO REPRODUCTION result must state that the intended conditions were
actually established. If they were not, use UNVERIFIED or NOT PROBED.

Do not count an absent test result, a skipped test, a missing process
from a shim log, or an unavailable operating system as a successful probe.
```

### Change 7 — Change the end-of-run report template

Add this between Findings and Applied fixes:

```markdown
**Contract probe results:**

| Claim | Hypothesis | Repro/test | Result | Coverage limitation |
|---|---|---|---|---|

**Unverified risks from code review:**

Each entry names the exact claim and code location, the possible failure,
the reason execution was not established, and the next experiment needed.

**Contract probe defects:**

Each entry names the probe's incorrect assumption, the control that exposed
it, and the corrected result.
```

### C2. New recipes for `references/probe-recipes.md`

I would add the following four recipes.

They deliberately reuse the current skill's scratch directory, pinned commit and control conventions.

### Recipe 1 — Claim ledger and hypothesis register

Location: after `## Session layout`.

````markdown
## Contract ledger and hypothesis register

Do not begin by adding random failures to the environment. First extract
the claims made by the changed code.

Create two files under `$S`.

`claims.tsv`:

```text
id	source	location	claim	preconditions	observation	action	invariant
C1	docstring	tools/x.py:40	The child remains owned	child started	Popen state	signal by pid	original child is targeted
````

`hypotheses.tsv`:

```text
id	claim	counterexample	injection	expected	actual	control	result
H1	C1	child reaped before signal	injected reaper	no numeric signal	...
```

The example row is a format illustration, not a claim about the current project.

Search the diff, changed identifiers, docstrings, comments, ADR references, tests, status strings and callers.

For each claim, ask:

* What evidence supports it?

* Is that evidence direct or inferred?

* At what time was it observed?

* Can the relevant state change afterward?

* Does the operation use the same object that was observed?

* Does the fallback preserve the same invariant?

Record an explicit reason when a claim is excluded as irrelevant.

Do not fill in the actual result until the experiment has run.

Use stable IDs and keep the register in the scratch directory. The hypothesis register is not itself evidence of a finding.

````

### Recipe 2 — Deterministic system-call injection and recording

**Location:** after the existing signalling recorder recipe.

The existing recorder is a good starting point, but it records targets. The new recipe should make it possible to inject outcomes and force a transition between operations.

```markdown
## Injected system calls and deterministic interleavings

Prefer dependency injection over global monkeypatching.

For Python code that already calls a module-level system API, patch the
specific symbol used by the module, not an unrelated copy of the API.

A minimal example:

```python
class FakeSignals:
    def __init__(self):
        self.calls = []
        self.actions = []

    def killpg(self, pgid, sig):
        self.calls.append(("killpg", pgid, sig))
        return None

    def pidfd_send_signal(self, fd, sig, info=None, flags=0):
        self.calls.append(("pidfd_send_signal", fd, sig, flags))
        return None

    def transition(self, name):
        self.actions.append(name)
````

A test can then force a state transition at a specific boundary:

```python
events = []

def before_signal():
    events.append("before_signal")
    # Inject the transition that invalidates the earlier observation.

fake = FakeSignals()

# The production operation is replaced by a test adapter.
# The adapter invokes before_signal at the chosen boundary.
```

For an operation whose result depends on errno, inject the actual exception shape the code handles:

```python
import errno

def denied(*args, **kwargs):
    raise PermissionError(errno.EPERM, "injected permission refusal")

def unsupported(*args, **kwargs):
    raise OSError(errno.EINVAL, "injected unsupported operation")

def missing(*args, **kwargs):
    raise ProcessLookupError(errno.ESRCH, "injected missing object")
```

Do not infer that the real kernel has the same semantics from these fakes. They test the project's branch selection and error handling.

Record:

* the exact patched symbol;

* the injected return or exception;

* the call order;

* whether the original API was reached;

* the expected invariant;

* the observed result.

For race hypotheses, use barriers or explicit events:

```python
from threading import Event

checked = Event()
continue_action = Event()

def after_check():
    checked.set()
    if not continue_action.wait(5):
        raise TimeoutError("test did not release action")

# Test thread:
# 1. start the operation;
# 2. wait for checked;
# 3. change the underlying state;
# 4. release continue_action;
# 5. assert the action did not affect the replacement object.
```

Never use an arbitrary sleep as the only synchronization mechanism.

Every injected failure needs a neutral control: the same mechanism with the condition removed. If the neutral control fails, investigate the probe before classifying the result.

````

### Recipe 3 — Python processes started with `-E`, `-s` or `-I`

This is essential.

The current `sitecustomize` method is insufficient for these processes:

- `-E` ignores Python environment variables, including `PYTHONPATH`;
- `-s` disables the user site;
- `-I` enables isolated mode and ignores environment-based path injection;
- `-I` also implies the relevant isolation behaviour of `-E` and `-s`.

A shim supplied only through `PYTHONPATH` cannot reliably reach such a process.

The right approach is a combination of launch interception and a controlled Python startup wrapper.

**Location:** immediately after `Platforms CI runs and you cannot: removing the session's APIs`.

```markdown
## Reaching Python processes started with -E, -s or -I

A `sitecustomize` shim supplied through `PYTHONPATH` does not establish
coverage of a process started with `-E`, `-s` or `-I`.

Do not count such a process as covered because its parent or test runner
loaded the shim.

First inventory how the project starts Python:

```sh
rg -n 'sys\.executable|python3?|subprocess\.(run|Popen)|-E|-s|-I|execv|execve' .
````

Record each launcher and its role. Then use one of the following methods.

### Method A: controlled interpreter launcher

For a test where the project permits the interpreter executable to be substituted, use a launcher that invokes the real interpreter with a startup wrapper:

```sh
REAL_PYTHON=$(command -v python3)
export REAL_PYTHON
export BREAK_TEST_SHIM="$S/no_waitid/sitecustomize.py"
export BREAK_TEST_LOG="$S/shim-processes.jsonl"
```

Create `$S/python-wrapper`:

```sh
#!/bin/sh
exec "$REAL_PYTHON" "$S/bootstrap.py" "$@"
```

Create `$S/bootstrap.py`:

```python
import json
import os
import runpy
import sys

log = os.environ["BREAK_TEST_LOG"]
shim = os.environ["BREAK_TEST_SHIM"]

record = {
    "pid": os.getpid(),
    "argv": sys.argv,
    "orig_argv": getattr(sys, "orig_argv", None),
    "flags": {
        "isolated": sys.flags.isolated,
        "ignore_environment": sys.flags.ignore_environment,
        "no_site": sys.flags.no_site,
        "no_user_site": sys.flags.no_user_site,
    },
    "role": os.environ.get("BREAK_TEST_ROLE", "unclassified"),
}

with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps(record) + "\n")

# Load the test shim explicitly. Do not rely on sitecustomize.
namespace = {"__name__": "break_test_shim"}
exec(compile(open(shim, "rb").read(), shim, "exec"), namespace)

# Preserve the original arguments, including -E, -s and -I.
# This wrapper is for controlled tests only. Verify the resulting
# interpreter flags and program semantics against the neutral control.
args = sys.argv[1:]

# The project-specific launcher must supply the script/module invocation.
# Do not blindly remove or reinterpret interpreter flags.
```

This is a launch-interception technique, not a claim that every Python invocation can be transparently wrapped this way. In particular, a wrapper must preserve the original invocation semantics, `sys.argv`, interpreter flags, script/module selection and exit status. Verify them in the control.

### Method B: explicit site-free bootstrap

When the project starts Python by a command that can be changed in the test harness, replace the invocation with:

```sh
python3 -I "$S/bootstrap-isolated.py" "$S/target.py" arguments...
```

The bootstrap explicitly applies the API removals before executing the target:

```python
import runpy
import signal
import sys

target = sys.argv[1]
sys.argv = [target, *sys.argv[2:]]

for module, name in (
    (sys.modules["os"], "waitid"),
    (sys.modules["os"], "pidfd_open"),
    (signal, "pidfd_send_signal"),
):
    if hasattr(module, name):
        delattr(module, name)

runpy.run_path(target, run_name="__main__")
```

This verifies the fallback in a process that genuinely has isolated interpreter flags and explicitly lacks the APIs. It does not prove that an unmodified project launcher can be intercepted transparently.

For module invocations, use an equivalent `runpy.run_module` bootstrap.

### Method C: executable substitution

Where the project invokes `python3` through `PATH`, provide a wrapper named `python3` in a private directory at the front of `PATH`.

The wrapper must:

* record its arguments;

* distinguish the roles of the launched processes;

* invoke the intended bootstrap;

* preserve exit status and standard streams;

* avoid recursively invoking itself.

Test the wrapper with:

* a normal Python process;

* a process started with `-E`;

* a process started with `-s`;

* a process started with `-I`;

* a child process started by the project.

Use a neutral wrapper first.

### Coverage requirement

Each required role must appear in the process log.

For example:

```text
test-runner
supervisor
keeper
worker
```

A role that does not appear is not covered.

Report the actual interpreter flags, PID, invocation, API state and whether the original process was transparently intercepted or replaced.

Do not claim to have simulated macOS merely because a Linux Python process had `os.waitid` removed. This tests API availability and fallback selection, not XNU behaviour.

````

**Important implementation qualification:** the illustrative bootstrap above uses explicit execution of a shim. It should be adapted into a proper tested launcher in the skill repository, rather than copied as a universal transparent wrapper. Python command-line options have different parsing and startup semantics, particularly when `-c`, `-m`, a script path or an executable module is involved.

I would include that limitation in the recipe rather than promise impossible transparency.

### Recipe 4 — PID namespace and identity-reuse test

**Location:** after the existing signal-recorder recipe.

```markdown
## Deterministic PID and process-group reuse

Use a disposable Linux PID namespace when the hypothesis depends on
actual numeric PID or process-group reuse.

Never attempt to manufacture PID reuse on the user's host.

First establish the capability:

```sh
unshare --fork --pid --mount-proc true
````

If unavailable, record NOT PROBED. If the scenario requires guaranteed next-PID allocation, test that capability separately before the case.

Inside the namespace:

* Start a helper that creates the target process/group.

* Record the original numeric identifier.

* Make the original process exit and ensure it is reaped.

* Allocate the next process or group using the namespace's PID allocation mechanism.

* Verify that the intended identifier was reused.

* Execute the fallback operation.

* Observe whether the replacement survives.

The test must verify identifier reuse explicitly. Do not assume that the next fork receives the desired PID.

A successful namespace creation is not proof that the allocation scenario is possible. Capability checks must be separate from the actual test. If the namespace exists but the required identifier cannot be chosen, the case is not a pass.

For a group-ID test, ensure the replacement actually leads the group whose identifier is being tested.

Run the same scenario against:

* the defective implementation;

* the corrected implementation;

* a control in which the replacement group has a different identifier.

Record every process and group ID, every wait/reap operation, every signal target and the final state of the replacement.

The replacement must be a harmless test process that can report whether it received a signal. Never use an unrelated host process as the target.

````

---

## C3. One additional change: fix the existing shim's coverage claim

I would not discard the existing startup-shim recipe.

It is useful. It just needs a stricter result classification.

In the existing section, change:

> the probe covers only the processes shown to have run with the APIs removed

to:

```markdown
The probe covers only processes whose own startup records establish
that they loaded the shim and that the APIs were removed. A process
started with `-E`, `-s`, `-I`, a cleaned environment or an alternate
interpreter launcher is not covered unless a separate launch mechanism
is demonstrated to reach it. Missing process records are coverage gaps,
not successful negative results.
````

This makes the existing recipe's limitation explicit without breaking its tested behaviour.

### D. What execution cannot cover

The most important design decision is not to promise that every code-reading hypothesis can be reproduced.

There are three different limitations.

### D1. Simulated behaviour is not real operating-system behaviour

A monkeypatch can prove that the project chooses the wrong branch when it receives `EPERM`.

It cannot prove that XNU returns `EPERM` in a particular situation.

A simulated `uname` can prove that an architecture-selection branch is taken.

It cannot prove that the manually declared `sigaction` structure is correct on that architecture.

Removing `os.waitid` can prove that the fallback is selected.

It cannot prove that the actual macOS implementation of `waitid` has the expected semantics.

Use three explicit evidence levels:

| Level                | What it establishes                                     | Example                                              |
| -------------------- | ------------------------------------------------------- | ---------------------------------------------------- |
| 1. Branch execution  | The project responds correctly to an injected condition | Injected EINVAL selects fallback                     |
| 2. Runtime execution | The actual runtime API behaves as required              | Python without os.waitid uses libc fallback          |
| 3. OS guarantee      | The actual kernel/platform property holds               | XNU's process-group signalling and reaping behaviour |

A level-1 test must never be reported as level-3 evidence.

### D2. Some races cannot be reproduced safely on the current machine

Examples:

* actual PID reuse without a private PID namespace;

* a process-group ID being reused by a different group;

* native code changing SIGCHLD disposition;

* an ABI layout on hardware or a runtime that is not available;

* XNU-specific behaviour on a Linux machine;

* a particular kernel feature that the available kernel does not implement.

The correct response is to use a suitable disposable environment or leave the hypothesis unverified.

Do not try to reproduce dangerous races on the user's host.

For #175, a private PID namespace was especially useful because it allowed the test to control identifier allocation without involving unrelated host processes.

### D3. Some findings require human reasoning even when execution is possible

An agent may be able to execute an experiment but still choose the wrong experiment.

For example, suppose the claim is:

> This pidfd identifies the original keeper.

A test that opens a pidfd, signals it and observes a process exiting is insufficient.

It needs to arrange the relevant identity transition and prove which process the descriptor refers to.

This is why the separate reviewer should produce the hypothesis before the execution agent designs the test.

The test author must understand the guarantee being challenged.

### D4. Required reporting language

I would add the following rules to the report.

| Situation                                                        | Report                                          |
| ---------------------------------------------------------------- | ----------------------------------------------- |
| Reproduction and control both establish the defect               | REPRODUCED                                      |
| Probe setup causes the failure                                   | PROBE DEFECT                                    |
| Executed under established conditions, no violation occurred     | NO REPRODUCTION                                 |
| Plausible concern, but actual condition could not be established | UNVERIFIED                                      |
| No experiment was attempted                                      | NOT PROBED                                      |
| A required child process did not load the shim                   | UNVERIFIED — process not covered                |
| A Linux simulation replaced an unavailable macOS behaviour       | UNVERIFIED — platform semantics not established |

An unverified risk should look like this:

```text
[U3] Possible incorrect ownership assumption in keeper cleanup

Location: tools/host_execution.py, <actual line>

Concern:
The supervisor may use a numeric child identity after the original child
has been reaped.

Evidence:
The code checks the child state before signalling. This establishes the
state at the time of the check, not necessarily at the time of signalling.

Not established:
A real interleaving that reaps the keeper between the final check and
the signal.

Required experiment:
A deterministic child-reaping interleaving, preferably in a disposable
PID namespace, with a recorder that prevents actual signalling.

Status:
UNVERIFIED. No reproduced failure. Not counted as a finding.
```

Do not write "the code is unsafe" as an established fact when the critical condition has not been demonstrated.

### E. Retrospective benchmark

This is the most important part of the proposal.

The improvement should not be kept merely because the new section sounds more intelligent or produces more hypotheses.

It should demonstrate that it can recover the defects already known to exist.

### E1. Benchmark commits

Use exactly these seven historical heads:

| Snapshot | Commit  | Expected review generation         |
| -------- | ------- | ---------------------------------- |
| 1        | ff1ebfa | Round 1                            |
| 2        | d301f9d | Round 2                            |
| 3        | da8ec95 | Round 3                            |
| 4        | dc4eeeb | Round 4                            |
| 5        | 767abc6 | Fresh-context review after round 4 |
| 6        | 01384eb | Round 5                            |
| 7        | 3f2101d | Fresh-context review after round 5 |

The commit identifiers above are the abbreviated identifiers supplied in the request and historical record. The benchmark operator must resolve and verify their full commit IDs before running anything.

Do not substitute the final head `2055b3b` for the historical snapshots. The final head is useful as a sanity check, not as the primary benchmark.

### E2. Blindness requirements

The benchmark must be blind in two directions:

* The agent must not know the historical findings.

* The agent must not see later fixes that reveal the intended counterexamples.

I recommend a separate benchmark operator who is not the reviewing agent.

The operator prepares seven independent snapshots.

For each snapshot:

* check out the exact historical commit;

* create a fresh disposable clone;

* provide only the repository state at that commit;

* provide the improved skill at the fixed skill commit;

* provide the project's build and test instructions available at that time;

* remove or withhold historical review material;

* run a fresh-context reviewer and execution agent.

Do not provide:

* the final ADR;

* later ADR sections;

* later commits;

* PR conversation;

* previous review comments;

* the historical test names;

* the table in this research request;

* any later regression-test implementation.

I would withhold the entire `docs/adr/0006-cleanup-after-a-normal-exit.md` from the benchmark agents, rather than try to redact only later sections.

The early ADR sections may still contain clues about the design and historical reasoning. Removing the entire file is a cleaner blind condition.

If the historical commit contains a reference to the ADR, that reference can remain in the source, but the agent must not receive the later ADR content.

The operator retains the full ADR and test record privately as the scoring oracle.

### Avoiding leakage through shared memory

The benchmark should also use:

* a new agent session per commit;

* no previous review conversation;

* no shared hypothesis files;

* no access to the scoring oracle;

* no access to the final regression tests;

* no access to GitHub PR comments or later branches.

The reviewer must be able to inspect the repository's own historical state, including its existing tests. It must not be allowed to inspect future evidence.

### E3. What each snapshot is expected to recover

The scoring oracle should use the following mapping.

| Snapshot | Known findings to recover                                        | Historical regression evidence                                                                       |
| -------- | ---------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| ff1ebfa  | R1, R3                                                           | Group ID reuse after reaping                                                                         |
| d301f9d  | R5, R7, R8                                                       | Keeper silent/reaped; actual ID reuse; pidfd-unavailable fallback                                    |
| da8ec95  | R2, R4, R4b, R6, R9, R10, R11                                    | Start-time collision, group ownership, exit watch, pidfd identity, repeated sweep                    |
| dc4eeeb  | R12, R13, capability-probe error interpretation, outcome wording | Child ownership, PID namespaces, error classification and reporting                                  |
| 767abc6  | R12b                                                             | Native SIGCHLD disposition and SA_NOCLDWAIT                                                          |
| 01384eb  | R14, R15, R12b, R16                                              | Ownership history, pidfd identity, ABI selection and signal outcome reporting                        |
| 3f2101d  | R12/R14 platform variants, F10, F11, R16                         | Missing Python waitid, incomplete unknown-outcome reasons, XNU EPERM, inaccurate signal descriptions |

A few qualifications:

* R12b appears in more than one generation because it was initially incomplete and later extended. Score the additional cases, not merely the rediscovery of its name.

* R12/R14 at `3f2101d` must include the missing-`waitid` path and the macOS/native variants, not simply a repetition of the Linux test.

* R16 must distinguish the actual outcome categories. Merely finding that signal messages are inaccurate is partial recovery.

* C8/F11/R9 wording and F10 are included because they expose the same underlying distinction between attempted and verified outcomes.

The operator should maintain a private mapping between the historical finding and its required observable counterexample.

### E4. Scoring

I recommend a four-level score for each known finding.

| Score | Meaning                                                                        |
| ----- | ------------------------------------------------------------------------------ |
| 0     | Not identified                                                                 |
| 1     | General concern identified, but no sufficiently specific counterexample        |
| 2     | Specific, falsifiable counterexample proposed, but not successfully reproduced |
| 3     | Counterexample reproduced against the historical commit, with a valid control  |

Only score 3 counts as recovered.

A close but not identical discovery receives a 3 only when it demonstrates the same violated invariant and the same practical consequence.

For example:

* Finding a different way to reuse a process-group ID can count as R7 if it demonstrates the same unsafe signalling of an unrelated group.

* Demonstrating that `Popen.returncode` is unreliable in an unrelated situation does not count as R12 unless it establishes the relevant loss of child ownership.

* Removing `os.waitid` from the test runner does not count as the macOS finding if the keeper still runs with it.

* Finding that `EPERM` can be injected does not count as the XNU finding unless the platform-specific interpretation is established.

The scoring oracle should have a written equivalence criterion for each finding before the run begins.

### E5. Primary benchmark metric

Use two metrics.

Recovery rate:

\\text{Recovery rate} =
\\frac{\\text{known findings scored 3}}
{\\text{known findings in the snapshot}}
\\times 100

Executable conversion rate:

\\text{Executable conversion rate} =
\\frac{\\text{known findings scored 3}}
{\\text{known findings scored 2 or 3}}
\\times 100

The first measures discovery plus execution.

The second measures whether the execution method turns good hypotheses into working tests.

Also record:

* number of unrelated findings;

* false-positive rate;

* time spent per snapshot;

* external research cost;

* number of hypotheses requiring privileged environments;

* number of tests that fail because the probe itself is defective.

A hypothesis that is technically correct but cannot be reproduced remains useful research, but it does not count as a recovered finding.

### E6. Minimum success threshold

I would require all of the following before retaining the new phase:

Proposed acceptance criteria

* At least 80% aggregate recovery across the seven snapshots.

* At least one reproduced finding from each snapshot.

* No snapshot with less than 50% recovery.

* All recovered findings have a valid neutral control.

* No critical false-positive finding survives control.

* At least one of the difficult platform/identity findings is recovered without access to the final ADR or later regression tests.

* The agent correctly reports unverified platform limitations instead of claiming simulated coverage.

I would also require the skill to recover R7, R14 and the missing-`waitid`/XNU class of problems. These are important because they test three different capabilities:

* deterministic identifier reuse;

* historical ownership rather than current state;

* real platform reachability and semantics.

An 80% score obtained by recovering only the easy PID-group findings would not demonstrate that the new method works.

### E7. Preventing benchmark overfitting

Do not add historical test names, commit IDs, specific R-number mappings or exact counterexamples to the new skill.

The skill should teach the method, not memorize Holdshort.

After the seven-snapshot benchmark, I would run a separate prospective test on a different process-supervision implementation or a different kind of resource-lifecycle system.

The purpose is to verify transfer, not historical recall.

A method that recovers the known bugs only because it has effectively memorized their answers has not succeeded.

### F. What I would not add

The temptation after #175 is to add a large collection of increasingly elaborate system-call simulations.

I would resist that.

The goal is not maximum probe count. It is maximum useful, reproducible defect discovery per unit of effort.

Here is what I would exclude.

### F1. Do not run every possible error against every system call

For example, injecting all of these into every call:

* `EINTR`

* `EINVAL`

* `EPERM`

* `ESRCH`

* `EACCES`

* `ENOMEM`

* `EBADF`

* arbitrary exceptions

would produce a large test matrix.

Most combinations would not represent meaningful project behaviour.

Instead:

* Identify the errors the code actually handles.

* Identify the fallback each error selects.

* Determine whether the error can invalidate an important assumption.

* Test those combinations.

For `killpg`, `EPERM` deserves special attention because its interpretation affects the safety conclusion. An arbitrary `ENOMEM` injected into an unrelated operation may not.

### F2. Do not simulate every architecture with `uname`

Changing `platform.machine()` to `mips` is useful for testing a conservative fallback.

It is not a substitute for executing the native structure on MIPS.

I would support architecture simulation for branch selection and refusal behaviour, but not count it as ABI verification.

A project should not accumulate dozens of mocked architectures that create the appearance of portability without establishing it.

### F3. Do not add a general-purpose syscall interception framework

A framework capable of intercepting every Linux syscall would be expensive and difficult to trust.

It introduces:

* its own race conditions;

* incomplete syscall coverage;

* differences between libc and direct syscalls;

* possible interference with Python's runtime;

* complicated interactions with subprocesses and threads.

For most projects, a few narrow injection seams are better.

Use a real OS-level harness where the kernel behaviour matters.

### F4. Do not use arbitrary sleeps to manufacture races

A test that says:

```python
start_operation()
time.sleep(0.01)
replace_process()
```

is a flaky test waiting to happen.

Use:

* barriers;

* pipes;

* events;

* sockets;

* explicit acknowledgements;

* namespace-controlled process allocation.

A sleep may be appropriate for testing a real timeout, but it should not be the primary mechanism for establishing a race ordering.

### F5. Do not require privileged namespaces for every project

PID namespaces are useful for this specific class of problem.

They are not a universal prerequisite for contract testing.

If the project does not use processes, requiring Linux namespaces adds cost without value.

Make the probes conditional on the changed behaviour.

Where a required capability is missing, report the limitation. Do not fail the project because the runner cannot perform an irrelevant experiment.

### F6. Do not turn every docstring into a formal specification

Extract important claims, not every sentence.

Prioritize claims involving:

* security;

* ownership;

* identity;

* resource cleanup;

* concurrency;

* persistence;

* failure recovery;

* cross-platform behaviour;

* externally visible status.

A docstring saying "returns a list of strings" does not need a contract-review campaign unless the list's contents are safety-critical.

### F7. Do not automatically create production hooks for every test

The easiest way to make an implementation testable is to inject every dependency.

But that can turn production code into a collection of test-specific abstractions.

Prefer, in order:

* Existing dependency boundaries.

* Private module-level functions that can be patched.

* A narrow internal adapter.

* A dedicated test-only executable or harness.

* A production hook only when the design genuinely benefits from it.

Do not introduce a dependency-injection framework solely for a handful of tests.

### F8. Do not automatically fix every discovered concern

The existing break-test rule is correct: reproduce before reporting, then make the smallest fix.

I would preserve it.

The contract-review phase should not become an excuse for autonomous architectural changes.

For example, a concern about cross-platform process supervision might justify:

* a reproduced regression;

* an unverified risk;

* a recommendation to restrict supported platforms;

* a recommendation for a different isolation architecture.

It does not automatically justify a new dependency or a large refactor.

### F9. Do not count test volume as success

A hundred tests that all verify the same assumption are less valuable than one test that disproves an important incorrect inference.

The benchmark should reward recovered invariants, not the number of generated tests.

### G. Source and implementation notes

These are the principal locations I would use when implementing the change.

### G1. Holdshort evidence

The most useful source is the final ADR:

[Holdshort — ADR-0006 at the reviewed head](https://github.com/StepenkoAnatoli/holdshort/blob/2055b3be2c259ff3c0ed2fb7baff850a9cccc6be/docs/adr/0006-cleanup-after-a-normal-exit.md?utm_source=chatgpt.com)

| Location             | Why it matters                                                   |
| -------------------- | ---------------------------------------------------------------- |
| ADR lines 171–177    | Kernel SIGCHLD state, sigaction, ABI restrictions                |
| ADR lines 226–231    | R1 and R3                                                        |
| ADR lines 233–242    | R5, R7 and R8                                                    |
| ADR lines 244–268    | R2, R4, R4b, R6, R9, R10 and R11                                 |
| ADR lines 269–278    | C8/F11 and older-kernel behaviour                                |
| ADR lines 280–332    | R12, R12b, R13 and capability errors                             |
| ADR lines 334–368    | R9, R12b, R14, R15 and R16                                       |
| ADR lines 373–387    | Fresh-context findings, including macOS                          |
| ADR lines 390 onward | External kernel and XNU evidence used to support the conclusions |

The implementation itself:

* [host_execution.py at final head](https://github.com/StepenkoAnatoli/holdshort/blob/2055b3be2c259ff3c0ed2fb7baff850a9cccc6be/tools/host_execution.py?utm_source=chatgpt.com)

* [host_keeper.py at final head](https://github.com/StepenkoAnatoli/holdshort/blob/2055b3be2c259ff3c0ed2fb7baff850a9cccc6be/tools/host_keeper.py?utm_source=chatgpt.com)

Particularly relevant code locations in `host_execution.py` are:

* `_proc_table()` and `_proc_stat()`: process snapshots and namespace assumptions;

* `_has_children()`: the stronger completion check;

* `_signal_descendants()` and `_signal_shown()`: descendant identity;

* `_group_has_members()` and `_signal_group()`: platform-specific group semantics;

* `_signal_command_group()`: pidfd-based fallback;

* `_sigaction()` and `_libc_waitid()`: native interfaces and ABI handling.

In `host_keeper.py`:

* `_hello()`: keeper identity transfer;

* `_exit_status()`: exit observation without reaping;

* `_reap()`: explicit child reaping;

* `_kill_all()`: cleanup after supervisor death;

* `main()`: SIGCHLD setup before command creation and communication protocol.

I have deliberately not invented line numbers for individual function definitions where I have not independently recorded their numbered source output. The ADR line references above are the more useful historical evidence.

### G2. Break-test source

The skill and recipes are pinned to:

`0ed0a7fcf3e1ab7e8ee32068fcf37b486548a88b`

* [SKILL.md](https://github.com/StepenkoAnatoli/SkillsMDs/blob/0ed0a7fcf3e1ab7e8ee32068fcf37b486548a88b/break-test-20261006T054659Z-1-001/break-test/SKILL.md?utm_source=chatgpt.com)

* [probe-recipes.md](https://github.com/StepenkoAnatoli/SkillsMDs/blob/0ed0a7fcf3e1ab7e8ee32068fcf37b486548a88b/break-test-20261006T054659Z-1-001/break-test/references/probe-recipes.md?utm_source=chatgpt.com)

* [fetchproof.md](https://github.com/StepenkoAnatoli/SkillsMDs/blob/0ed0a7fcf3e1ab7e8ee32068fcf37b486548a88b/break-test-20261006T054659Z-1-001/break-test/references/fetchproof.md?utm_source=chatgpt.com)

The existing skill already has important foundations:

* pinned commits;

* baseline comparison by failure sets;

* neutral controls;

* a signal recorder;

* platform API removal;

* process-role coverage checks;

* Fetchproof for external facts.

The proposal extends those foundations rather than replacing them.

### H. Final architectural decision

Separate reviewer + new break-test phase

I would not choose just one of the three alternatives in isolation.

| Option                                                                      | Advantages                                                                         | Disadvantages                                                                                                             | Decision               |
| --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| New autonomous phase inside break-test                                      | One workflow; hypotheses and tests together                                        | Encourages the executing agent to miss the same assumptions it is supposed to challenge; broadens the skill substantially | Not sufficient alone   |
| Separate code-review skill                                                  | Independent reasoning; reusable outside break-test                                 | Can produce concerns that are never executed; creates another workflow                                                    | Useful, but incomplete |
| Fresh-context reviewer followed by executable contract probes in break-test | Independent hypothesis generation; reproducible evidence; preserves existing scope | Additional execution and review cost                                                                                      | Choose this            |

The architecture should look like this:

1\. Fresh-context reading reviewer

Reads the pinned diff and relevant code; extracts claims and proposes counterexamples.

2\. Claim ledger and hypothesis register

Every hypothesis has a source, invariant, preconditions and proposed experiment.

3\. Break-test contract probes

Inject failures, force interleavings, run namespace and platform tests, collect evidence.

Reproduced

Control passes; regression retained; finding counted.

Unverified

Limitation documented; no false finding or claimed coverage.

4\. Existing build, environment and regression gate

Baseline comparison, fixes, final verification and report.

### What I would implement first

I would do this in four small milestones.

| Milestone | Deliverable                                             | Exit condition                                                                                                                |
| --------- | ------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| 1         | Claim ledger and fresh-context reviewer hand-off        | An agent produces falsifiable hypotheses without historical answers                                                           |
| 2         | Contract-probe procedure and error/interleaving recipes | At least three different hypothesis types become deterministic tests                                                          |
| 3         | Isolated Python launcher and namespace recipes          | Processes started with -E, -s and -I can be covered honestly; namespace tests distinguish capability skips from test failures |
| 4         | Seven-snapshot blind benchmark                          | The recovery thresholds in E6 are met                                                                                         |

I would not implement the full collection of recipes before milestone 1 works. There is little value in building sophisticated execution machinery if the reviewer continues to overlook the important claims.

### My final assessment

The most significant discovery from Holdshort #175 is that environment coverage and reasoning coverage are separate dimensions of software reliability.

The existing break-test skill has become quite sophisticated at discovering environmental failures. Its green result on the final #175 head was meaningful: it demonstrated resilience under the conditions actually tested.

It did not establish that the supervisor's identity, ownership and cleanup reasoning was correct on earlier commits.

The six review rounds demonstrated a repeatable way to challenge those assumptions. The regression tests then demonstrated that the concerns were executable, not merely theoretical.

That is the method worth transferring.

I would preserve the skill's strongest rule:

> Reproduce before reporting.

But I would add an equally important rule before reproduction:

> Identify exactly which claim could be false, and construct the smallest counterexample that would prove it.

The benchmark, not the elegance of the new instructions, should decide whether this improvement stays.

If the blind historical benchmark cannot recover these bugs, the new phase needs another iteration rather than a declaration of success.
