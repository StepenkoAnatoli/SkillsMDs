# Contract probes: MoonAliza at 88bc16e (executor's results)

Executor only. Hypotheses came from four fresh reviewers (A1, A2, B1, B2). This report follows break-test SKILL.md section 3A, steps 2 to 4. No project file was changed. The only additions are the probe files under `repo/tests/probes/` and `node_modules` from `npm ci`.

Commands below are relative to `repo/`. `$WORK` is this work directory, and every run used `TMPDIR=$WORK/tmp`. Each file ran on its own, one at a time, under `timeout 900`. Logs are in `$WORK/out/`: `pN.log` holds the first full run of each probe, and `rerun-pN.json` holds a second run.

## (a) Results

Each counterexample test asserts the correct behaviour, so it fails on the pinned commit when the hypothesis holds. Each control test runs the same mechanism with the condition removed, and it must pass.

| id | reviewers | file:line | claim (as the code/docs state it) | method | result | probe file | exact command |
|---|---|---|---|---|---|---|---|
| P1 | A1 H3, A2 H1 | src/models/managed-ollama.ts:63-67 (nested() at :65) | Overlapping runtime/home/model directories are rejected with RUNTIME_STORAGE_OVERLAP before anything is created (managed-provider.md:17). | Called the real `ManagedOllamaRuntime.start` with `homeDirectory = <rt>/..home` and a stub lease; nothing is launched. Controls: `<rt>/home`, and a disjoint sibling. Also checked `path.posix/win32.relative`. | **REPRODUCED** | tests/probes/p1-storage-overlap.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p1-storage-overlap.test.ts --silent=false --reporter=verbose` |
| P2 | A1 H4 | src/main/commands.ts:51-58 with src/tools/commands.ts:90-94 | Command output that reaches the model holds no saved credential: publicResult passes it through vault.redact. | Wired as in src/main/index.ts:69-80: the real CommandBroker, the real spawnOwned (win32 stub plus a fake helper that prints a fixed stdout) and the real Vault (AES test cryptor) holding a fake secret. The secret starts 10 or 40 bytes before the 60000-byte cut. Control: the secret lies wholly before the cut. | **REPRODUCED** | tests/probes/p2-redaction-cut.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p2-redaction-cut.test.ts --silent=false --reporter=verbose` |
| P3 | A1 H5, B1 H5, B2 H6 | src/tools/commands.ts:29 (used at :13, :32, :83); src/models/hardware.ts:22 has the same default | The ownership proof and the launch come from the app's own native helper (managed-provider.md:9,19). | A child Node process (`node --import tsx tests/probes/p3-child.ts`; vitest worker threads cannot chdir) runs `chdir(D)`. D holds a planted `.build/native/MoonAlizaHost.exe` that answers `{"owned":true}` and a clean exit. The child then calls `ownedLoopbackFetcher` against an unrelated loopback server, and `spawnOwned`, both without helperPath. Controls: planted answers owned:false; nothing planted; an explicit app-owned helperPath. | **REPRODUCED** (mechanism). Latent in the app: no production caller omits helperPath (see below). | tests/probes/p3-cwd-helper.test.ts (+ p3-child.ts) | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p3-cwd-helper.test.ts --silent=false --reporter=verbose` |
| P4 | A1 H8, A2 H3, B1 H3, B2 H5 | native/host.cpp:177 -> src/tools/commands.ts:136 -> src/engine/operations.ts:133; src/engine/application.ts:436 | A helper "failed" status means the command never ran. Ambiguous outcomes are stored 'unknown' and stop the run (README.md:38; src/shared/commands.ts:18). | A fake helper (helperPath plus win32 stub, as tests/research-journeys-network.test.ts does) does what host.cpp does on that path: the started event (with --report-start), the child's effect (a marker file) and output, then `{"status":"failed","error":"JOB_QUERY_FAILED"}`. This ran (a) through spawnOwned with onStarted and (b) through the real `Operations.command`, with real Store and approval, whose executeCommand calls spawnOwned with the stored plan. Controls: the same run whose helper dies with no record; a genuine never-ran SPAWN_FAILED. | **REPRODUCED** (TS/engine chain). Native trigger (QueryInformationJobObject failing after resume) **UNVERIFIED**. | tests/probes/p4-failed-after-run.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p4-failed-after-run.test.ts --silent=false --reporter=verbose` |
| P5 | A2 H2 | src/models/managed-ollama.ts:82-83, :106-116; src/engine/scheduler.ts:125-137 | A failed start leaves the scheduler usable for the next lease (tests/managed-ollama.test.ts:76). Only an unknown/failed terminal state faults (managed-provider.md:21). | Real ManagedOllamaRuntime plus InferenceScheduler, win32 stub, and helperPath set to a missing file, so spawn fails with ENOENT. `child_process.spawn` is wrapped only to record the spawned pid. Then the next lease, maintenance, a later lease and shutdown. Supporting: the unchanged Linux path (WINDOWS_REQUIRED). Control: a helper that exists and reports exited without a start. | **REPRODUCED**. Latent in the app: the managed runtime is not wired into main. | tests/probes/p5-stop-unconfirmed.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p5-stop-unconfirmed.test.ts --silent=false --reporter=verbose` |
| P6 | B2 H1 | src/tools/commands.ts:93, :134; native/host.cpp:156, :179; src/main/review.ts:475 (freeze), :565 (packaging) | A truncated review child gets one more attempt, then REVIEW_PACKAGING_FAILED / KIT_OUTPUT_LIMIT (research-review.md:239). | (a) Real spawnOwned with stopOnOutputLimit and no signal. The fake helper models host.cpp's control thread: any stdin read return sets `cancelled`. (b) Real ReviewSupervisor over the real Store and ResearchJobs, with the engine double copied from research-review-main.test.ts and a ReviewKit double in place of the pinned kit. The double's run() calls the caller's guarded check, then returns `{status:'exited',code:1,truncated:true,cancelled:true}` (the shape tests/guarded-process.test.ts:51 asserts on Windows). Freeze and packaging were each bounded to 5 s. Controls: the same result with `cancelled:false`. | **REPRODUCED** (TS supervisor loop). The native result shape comes from code reading plus the repo's own Windows test, not run here. | tests/probes/p6-output-limit-cancelled.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p6-output-limit-cancelled.test.ts --silent=false --reporter=verbose` |
| P7 | A1 H2, B1 H4, B2 H4 (A2: cleared as documented) | src/main/commands.ts:112-117 -> native/host.cpp:140 (CreateProcessW by path) | "an executable modified after review is rejected before dispatch" (test name, tests/command-broker.test.ts:72); COMMAND_CHANGED. | Real CommandBroker. The Dependencies.context call at :116 (the second call carrying an operationId, after digest :112 and cwd :114) replaces node.exe, or npm-cli.js, by rename. execute() records the SHA-256 and inode of what it would launch. Controls: no swap; the same swap made before execute(). | **REPRODUCED** as behaviour. It is a **documented limitation**, not a contract violation: development-status.md:188, ARCHITECTURE.md:13, HANDOFF.md:46. A2's clearance stands, and the test name overclaims. | tests/probes/p7-swap-after-check.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p7-swap-after-check.test.ts --silent=false --reporter=verbose` |
| P8 | A2 H9 | src/models/managed-provider.ts:25-34 | The loaded configuration is verified, "only then" are project messages sent, and a second check must pass after the response (managed-provider.md:27-29). | Loopback fixture server only, with a hand-built session (plain fetch, stub lease). A third local client reloads with num_ctx 4096 / num_gpu 99 after the first /api/ps and restores before the second, deterministically, by holding the first /api/ps response as a barrier. The fixture can be set to honour the chat's own options or not. Controls: no third client; the change left in place; a runtime that honours request options. | **UNVERIFIED**. The TS code accepts the result in the non-honouring fixture, but whether Ollama 0.34.4 serves a chat that carries num_ctx 2048 / num_gpu 0 under a different loaded configuration is an external fact that could not be fetched here. | tests/probes/p8-loaded-snapshots.test.ts | `TMPDIR=$WORK/tmp timeout 900 npx vitest run tests/probes/p8-loaded-snapshots.test.ts --silent=false --reporter=verbose` |

Processes the probes reached: the vitest worker (Node 22, Linux), fake-helper child processes (Node scripts), the P3 child Node process and loopback HTTP servers. The native helper, Electron, a real Ollama and Windows were not reached by any probe.

Stability: every probe file was run twice (`$WORK/out/pN.log` and `$WORK/out/rerun-pN.json`). Both runs gave the identical pass/fail set.

## (b) Observed output, failing run and control

`$TMP` stands for `$WORK/tmp`.

### P1: REPRODUCED
Counterexample (home = rt/..home). `path.relative` returns `..home` in posix (`/s/rt` -> `/s/rt/..home`) and in win32 (`c:\s\rt` -> `c:\s\rt\..home`), and that test passed.
```
P1 observed {"home":"$TMP/probe-p1-ie5aEL/rt/..home","error":"RUNTIME_STARTUP_FAILED","cause":null,"homeCreatedInsideRuntime":true,"secondStart":"RUNTIME_STARTUP_FAILED"}
→ expected 'RUNTIME_STARTUP_FAILED' to be 'RUNTIME_STORAGE_OVERLAP'
```
The overlap check passed. `privateDirectory` created `rt/..home` inside the verified runtime directory, and the start went on to spawnOwned (WINDOWS_REQUIRED on Linux, surfaced as RUNTIME_STARTUP_FAILED). A2 predicted that a second start would fail RUNTIME_MANIFEST. It did not, because the created folder is empty and verifyFiles accepts an empty `..home` folder. A runtime that writes files into its home would make later starts fail the manifest; that was not observed here.

Controls:
```
P1 control observed {"home":"$TMP/probe-p1-KM5IxH/rt/home","error":"RUNTIME_STORAGE_OVERLAP","homeCreated":false}
P1 disjoint observed {"error":"RUNTIME_STARTUP_FAILED","homeCreated":true}
```

### P2: REPRODUCED
Counterexamples. The secret `sk-probe-0123456789abcdef0123456789abcdef` (41 bytes) is saved in the real Vault:
```
P2 observed {"k":10,"maxOutputBytes":60000,"rawBytes":60000,"rawTruncated":true,"publicBytes":60000,"publicTruncated":true,"publicTail":"xxx…xxxsk-probe-0","leakedPrefix":"sk-probe-0","leakedBytes":10,"vaultRedactsUncutText":true}
→ expected 'sk-probe-0' to be ''
P2 observed {"k":40,…,"rawTruncated":true,…,"publicTail":"xxxxxxxxxxsk-probe-0123456789abcdef0123456789abcde","leakedPrefix":"sk-probe-0123456789abcdef0123456789abcde","leakedBytes":40,"vaultRedactsUncutText":true}
→ expected 'sk-probe-0123456789abcdef0123456789ab…' to be ''
```
spawnOwned cut the raw output at 60000 bytes (`rawTruncated:true`) before publicResult called vault.redact. So 40 of the secret's 41 bytes reach the tool result. The same vault redacts the uncut text completely.

Control (the secret wholly before the cut, same helper, broker and vault):
```
P2 control observed {"rawTruncated":true,"publicBytes":59969,"containsRedactedMarker":true,"containsSecretStart":false,"leakedPrefix":""}
```

### P3: REPRODUCED (mechanism; latent)
Counterexample (no helperPath; the cwd holds a planted helper that answers owned:true):
```
P3 observed {"cwd":"$TMP/probe-p3-61PcZh","fetch":{"status":200,"body":"{\"unrelated\":true}"},"fetchError":null,
 "serverReceived":["POST /api/chat private-project-prompt-marker"],
 "spawn":{"code":0,"output":"","truncated":false,"cancelled":false,"timedOut":false,"status":"exited"},
 "plantedInvocations":[{"helper":"$TMP/probe-p3-61PcZh/.build/native/MoonAlizaHost.exe","argv":["--inspect-connection","1","1","41803","47288"]},
                       {"helper":"$TMP/probe-p3-61PcZh/.build/native/MoonAlizaHost.exe","argv":[]}]}
→ expected [ Array(1) ] to deeply equal []
```
The binary used was `<cwd>/.build/native/MoonAlizaHost.exe`. It answered the ownership proof, so the unrelated server received the prompt bytes. It also answered the launch with an `exited` terminal record, which spawnOwned accepted as the stop confirmation. The planted binary can therefore answer anything: ownership, exit status, path inspection, hardware.

Controls:
```
P3 control (owned:false) observed {"fetchError":"RUNTIME_OWNERSHIP","serverReceived":[],"plantedInvocations":2}
P3 control (absent) observed {"fetchError":"spawn $TMP/probe-p3-av0DEd/.build/native/MoonAlizaHost.exe ENOENT","fetchCode":"ENOENT","serverReceived":[],…"spawnCode":"ENOENT"}
P3 control (explicit helperPath) observed {"fetchError":"RUNTIME_OWNERSHIP","serverReceived":[],"plantedInvocations":0,"appOwnedInvocations":["--inspect-connection",null]}
```
Non-test callers that omit helperPath today (from `grep` over src/, scripts/, e2e/):
- `scripts/check-runtime-artifacts.ts:25` and `scripts/check-model-store.ts:37` (`new ManagedOllamaRuntime()`). These are opt-in developer scripts, documented to run from the repository root (README.md:81,85; HANDOFF.md:136-137), where the default resolves to the developer's own build.
- `ManagedOllamaProvider`'s options default to `{}` (managed-provider.ts:41-42).
- No src file outside src/models/managed-* constructs ManagedOllamaRuntime or ManagedOllamaProvider, so they are not wired into main ("main/IPC/setup integration" is remaining work, managed-provider.md:45).

src/main/index.ts passes an absolute helperPath (from `app.getAppPath()`/`resourcesPath`, :53) to the broker (:78), the kit (:60), inspectProjectPath (:62) and probeHardware (:222). No production path omits it today.

### P4: REPRODUCED (TS/engine chain); native trigger UNVERIFIED
Counterexamples:
```
P4a observed {"onStarted":[{"pid":4242,"createdAt":"1"}],"childRan":true,"result":{"code":null,"output":"child output: ran to completion\n","truncated":false,"cancelled":false,"timedOut":false,"status":"failed"}}
→ expected 'failed' to be 'unknown'
P4b observed {"mode":"ran-then-job-query-failed","childRan":true,"toolResultStatus":"failed","storedStatus":"failed","requiresReview":false,"recoveryPending":0,"wouldRaiseCommandUnknown":false}
→ expected 'failed' to be 'unknown'
```
spawnOwned returned 'failed' after it had itself reported the start to onStarted, and the child had run. Operations stored 'failed'. requiresReview is false, there is no recovery item, and the tool result's status is not 'unknown', so application.ts:436 would not raise COMMAND_UNKNOWN. The real exit code is dropped (`code:null`).

Controls:
```
P4b observed {"mode":"ran-then-died","childRan":true,"toolResultStatus":"unknown","storedStatus":"unknown","requiresReview":true,"recoveryPending":1,"wouldRaiseCommandUnknown":true}
P4b observed {"mode":"never-ran-spawn-failed","childRan":false,"toolResultStatus":"failed","storedStatus":"failed","requiresReview":false,"recoveryPending":0,"wouldRaiseCommandUnknown":false}
```
The engine gives "ran, then JOB_QUERY_FAILED" the same record as "never ran". The trigger itself (QueryInformationJobObject failing after ResumeThread, host.cpp:177) was not run. Settling it needs a test build of the helper on Windows that fails that call through an IAT hook, Detours or a compile-time hook, running `cmd /c echo ran> marker`.

### P5: REPRODUCED (latent: the managed runtime is not wired into main)
Counterexample (win32 stub, helperPath missing, spawn ENOENT). The recorded spawn has no pid:
```
P5 observed {"first":{"ok":false,"error":["RUNTIME_STOP_UNCONFIRMED","RUNTIME_STOP_UNCONFIRMED","spawn …/missing/MoonAlizaHost.exe ENOENT [ENOENT]"]},
 "next":{"ok":false,"error":["RUNTIME_STOP_UNCONFIRMED","RUNTIME_STOP_UNCONFIRMED","spawn … ENOENT [ENOENT]"]},
 "maintenance":{"ok":false,…},"later":{"ok":false,…},"shutdown":{"ok":false,…},
 "spawned":[{"file":"…/missing/MoonAlizaHost.exe"}]}            (pid undefined: no helper process existed)
→ expected { ok: false, error: [ …(3) ] } to deeply equal { ok: true, value: 'next lease' }
```
The error chain is: the scheduler's fault -> the runtime's fault -> spawn ENOENT. Every later lease, maintenance task and shutdown fails, and only a new process clears it. The user sees "stop unconfirmed" in place of the launch failure.

The unchanged Linux path is supporting evidence only, not a Windows path. It also explains the 11 baseline managed-ollama failures, which all read RUNTIME_STOP_UNCONFIRMED:
```
P5 linux observed {"first":{"ok":false,"error":["RUNTIME_STOP_UNCONFIRMED","RUNTIME_STOP_UNCONFIRMED","WINDOWS_REQUIRED"]},"next":{"ok":false,…},…,"spawned":[]}
```
Control (the helper process exists, reports exited and never reports a start):
```
P5 control observed {"first":{"ok":false,"error":["RUNTIME_EXITED"]},"next":{"ok":true,"value":"next lease"},"maintenance":{"ok":true,"value":"maintenance"},"later":{"ok":true,"value":"a later lease"},"shutdown":{"ok":true},"spawned":[{"file":"…/MoonAlizaHost.exe","pid":9658}]}
```
Which errors Node delivers on Windows as an 'error' event (ENOENT for a missing or quarantined helper, EACCES/EPERM for a blocked one) is an external fact and was not verified.

### P6: REPRODUCED (supervisor loop; native result shape from code plus the repo's Windows test)
(a) The result spawnOwned produces. There is no caller signal, so the stop is spawnOwned's own (commands.ts:93 cancel() -> stdin.end(); :134 copies the helper's flag):
```
P6a observed {"result":{"code":1,"output":"<262144 bytes>","truncated":true,"cancelled":true,"timedOut":false,"status":"exited"},"helperSawEof":true}
→ expected true to be false
P6a control observed {"result":{"code":1,"output":"<262144 bytes>","truncated":true,"cancelled":false,"timedOut":false,"status":"exited"},"helperSawEof":false}
```
The real helper sets `cancelled` on any return of its control-pipe read (host.cpp:156) and prints it (:179). The repo's own Windows test asserts exactly this shape for an output-limit stop with no signal: tests/guarded-process.test.ts:48-52, `toMatchObject({ status: 'exited', truncated: true, cancelled: true, timedOut: false })`. The brief cites :130, but the file has 78 lines and the test is at :48. That test fails on Linux (WINDOWS_REQUIRED, baseline) and was not run here.

(b) The loops. The retry delay was 10 ms, as in the repo's harness; the production default is 1000 ms (review.ts:137), which means about one relaunch per second with no end.
```
P6b freeze observed {"status":"reviewing","failure":null,"lastCause":"REVIEW_STARTED","launches":159,"waitedMs":5000}
→ expected { status: 'reviewing', …(4) } to match object { status: 'not_ready', …(3) }
P6b packaging observed {"status":"packaging","failure":null,"lastCause":"WORKSPACE_FROZEN","launches":150,"waitedMs":5000}
→ expected { status: 'packaging', …(4) } to match object { status: 'not_ready', …(3) }
```
Controls (identical, except `cancelled:false`):
```
P6b freeze control observed {"status":"not_ready","failure":"REVIEW_PACKAGING_FAILED","lastCause":"KIT_OUTPUT_LIMIT","launches":2,"waitedMs":5000}
P6b packaging control observed {"status":"not_ready","failure":"REVIEW_PACKAGING_FAILED","lastCause":"KIT_OUTPUT_LIMIT","launches":2,"waitedMs":5000}
```
review.ts:475 and :565 test `run.cancelled` before truncation, return null, and the driver re-reads and relaunches. Each pass of the real kit would also re-run verifyRetained, which is a full validation. To settle the whole chain on Windows, run a kit child that prints more than 256 KiB during the freeze, or more than 64 KiB during create, through the real spawnOwned and helper.

### P7: REPRODUCED as behaviour; documented limitation
Counterexamples (swap at the :116 context call):
```
P7 observed {"program":"node","swappedAt":"context call at src/main/commands.ts:116","error":null,"calls":["context(op)","context(op)"],
 "approvedSha256":"ac476f5d…","approvedIno":1198341,"dispatched":[{"file":"…/installed/node.exe","sha256":"5f64957f…","ino":1197818}]}
→ expected null to be 'COMMAND_CHANGED'
P7 observed {"program":"npm",…,"error":null,"approvedSha256":"459033c2…","dispatched":[{"file":"…/node_modules/npm/bin/npm-cli.js","sha256":"9be9e0de…","ino":1198959}]}
→ expected null to be 'COMMAND_CHANGED'
```
Controls:
```
P7 control (no swap) observed {…,"error":null,"approvedSha256":"ac476f5d…","dispatched":[{"sha256":"ac476f5d…","ino":1198404}]}
P7 control (swap before check) observed {…,"swappedAt":"before execute()","error":"COMMAND_CHANGED","calls":["context(op)"],"dispatched":[]}
```
I checked the spec that A2 cites:
- development-status.md:188: "JavaScript path/config rechecks do not provide a complete handle-relative defense against concurrent hostile filesystem changes ... Executable hashes do not freeze project scripts or their dependencies: approved commands read current files".
- ARCHITECTURE.md:13: guarded execution is opt-in; "Ordinary command execution retains its existing behavior".
- HANDOFF.md:46: "Native handle-relative path hardening" is listed as remaining work.

So the window between the digest check and the launch is documented. The test name's broader wording ("modified after review") holds only up to the check. On Windows the swapped bytes would run only if CreateProcessW opens the image by path at call time. That is read from host.cpp:140 and is an unverified external fact; this probe's execute() is a recorder.

### P8: UNVERIFIED
Counterexample (a runtime that does not reload on the chat's own options; a third client changes the configuration after the first snapshot and restores it before the second):
```
P8 observed {"result":{"outcome":"tool_calls","toolCalls":["read_file"]},"projectChatServedUnderMatchingConfiguration":false,"log":[
 …{"client":"session","route":"/api/ps","n":1,"reports":{"context_length":2048,"size_vram":0}},
 {"client":"third","route":"/api/chat (load)","options":{"num_ctx":4096,"num_gpu":99}},
 {"client":"session","route":"/api/chat (project messages)","requestOptions":{"num_ctx":2048,"num_gpu":0},"servedUnder":{"num_ctx":4096,"num_gpu":99}},
 {"client":"third","route":"/api/chat (load)","options":{"num_ctx":2048,"num_gpu":0}},
 {"client":"session","route":"/api/ps","n":2,"reports":{"context_length":2048,"size_vram":0}}]}
→ expected { outcome: 'tool_calls', …(1) } to deeply equal { error: 'MODEL_CONFIGURATION' }
```
Controls:
```
P8 control (no third client) observed {"result":{"outcome":"tool_calls",…},"projectChatServedUnderMatchingConfiguration":true,…}
P8 control (change after chat) observed {"result":{"error":"MODEL_CONFIGURATION"},…,"n":2,"reports":{"context_length":4096,"size_vram":42}}
P8 control (runtime honours request options) observed {"result":{"outcome":"tool_calls",…},"projectChatServedUnderMatchingConfiguration":true,… "requestOptions":{"num_ctx":2048,"num_gpu":0},"servedUnder":{"num_ctx":2048,"num_gpu":0} …}
```
The code takes two snapshots, and it accepts the chat in the counterexample. The project chat itself carries `num_ctx 2048, num_gpu 0` (inference.ts:223; requestOptions above). The verdict therefore depends on whether Ollama 0.34.4 reloads to a request's options, and the honouring-runtime control shows the window then closes for num_ctx/num_gpu. It also depends on whether /api/ps exposes a load identity. Both are external facts that could not be fetched here (no web, no Fetchproof). A tag replaced with other weights and restored between the snapshots is not covered by the request's options; it was not probed.

To settle it: run real Ollama 0.34.4 on loopback with a second client that reloads the tag with other options, and then with `ollama cp` of another model onto the tag, around a real `completeManagedOllama`. Log the runner's options per request, for example from the server debug log.

## (c) Environment and limits

- **Node: v22.23.5, npm 10.9.9**, not the pinned 24.21.0 (`.node-version`; package.json engines `>=24.20.0 <25`). I made two attempts to get Node 24.21.0 from the npm registry: installing `node-linux-x64@24.21.0` locally, and `npm exec --yes --package=node@24.21.0 -- node --version`. The session's permission system refused both, and I did not work around that. The repo's `.npmrc` sets `engine-strict=true`, so `npm ci --ignore-scripts` refused with EBADENGINE. I installed with `npm ci --ignore-scripts --engine-strict=false` (a command-line override, no file changed): 477 packages, with the npm audit warnings not examined. better-sqlite3 loaded from its bundled `prebuilds/`.
- **Baseline** (one run each, Linux, Node 22): commands 8/10 failed, command-broker 6/10, managed-ollama 11/12, owned-transport 7/7, guarded-process 7/7, scheduler 1/23. All of these failures are WINDOWS_REQUIRED or downstream of it, and the counts match AGENTS.md:61. operations 0/9 and research-journeys-network 0/8 failed. **research-review-main 44/44 failed**, at the harness's import validation (`expected … to match object { status: 'PASS' }`, research-review-main.test.ts:109), because the pinned Research Kit export `.build/research-kit-external` is absent. Preparing it (`scripts/prepare-research-kit.mjs`) clones from github.com, which this run may not reach (HANDOFF.md:77). P6 therefore uses a ReviewKit double in place of the real kit, and the review loop's real kit children never ran.
- **Platform:** Linux, running as root. No Windows, no MoonAlizaHost.exe (nothing in the native/ C++ was compiled or run), no Electron, no e2e, no real Ollama. spawnOwned was reached by stubbing `process.platform` to `win32` inside the test process only, as tests/research-journeys-network.test.ts does. `node:path` stays posix under that stub, so Windows path semantics were not exercised, apart from P1's direct `path.win32.relative` check.
- **Fake helpers:** Node scripts in `$WORK/tmp` stand in for MoonAlizaHost.exe. Their behaviour (P4's JOB_QUERY_FAILED after the run, P6's `cancelled` on stdin EOF) is modelled from reading host.cpp:156, :167-179 and :52. It is not observed from the native helper.
- **P3** runs in a child process (`node --import tsx`) because vitest worker threads cannot `chdir`.
- **P6** uses a 10 ms retry delay, the harness value; production uses 1000 ms.
- **External facts:** none was closed through Fetchproof (no web access in this run), so every one stays unverified:
  - CreateProcessW opening the image by path (P7);
  - Node's spawn failure delivery on Windows (P5);
  - when QueryInformationJobObject can fail (P4);
  - Ollama 0.34.4 reload-on-options behaviour and /api/ps load identity (P8);
  - the real helper's result for an output-limit stop. For this one the repo's own Windows test asserts the shape, but that test was not run (P6).
- **Probe defect PD-1 (P4, first run):** every mode returned `unknown` with no marker (`$WORK/out/p4-probe-defect-run.log`). The cause was the fake-helper body redeclaring `writeFileSync`, which the shared header already declares. Running the same two declarations by hand gave `SyntaxError: Identifier 'writeFileSync' has already been declared`, so the fake helper died at load. I removed the redeclaration and reran; the results above are from the corrected run, and both controls behaved as expected.
- **Cleanup:** all helper and child processes exited on their own; `ps` showed none left, and no signal was sent to any process. Temp folders were removed by each probe's afterEach (`$WORK/tmp` holds only Node/tsx caches).
- **Hypotheses not in the run list:** all need the native helper on Windows, so they are **NOT PROBED** here. The settling experiment for each is the one in its reviewer's record:
  - Cancel before ResumeThread still runs the child (A1 H1, B1 H1, B2 H2). Experiment: Windows, abort in the same tick, N=100, marker or exit code.
  - Single TerminateJobObject and an unbounded drain (A1 H9, A2 H4, B1 H2, B2 H3). Experiment: a Windows VM with a capped spawn-loop fixture and a watchdog. A1's Linux fake-helper part, showing the TS side has no bound, was not run either.
  - Directory guards opened with FILE_READ_ATTRIBUTES take no share access (A1 H6, B1 H7).
  - Guard dedupe by CharLowerBuffW in a case-sensitive folder (A1 H7; cleared by A2, B1 and B2).
  - A ResumeThread failure reported as an exited/cancelled run (A1 H10, A2 H6).
  - A process outside the job holding the output pipe (A2 H5).
  - Depth-3 Node breakaway (A2 H7).
  - A duplicated listening socket passing the TCP-table proof (A2 H8).
  - WMI/Task Scheduler processes surviving a Stop that reports 'exited' (B1 H6).
