# Ordinary Worker live collector qualification

This increment starts at `e4ac30788ab2a9f9e3d7d42ef3dae6e65a05d2f9` on
`feature/chain-hia-native`. The new eight-function HIA continuation selects the
ordinary Worker's next live collection effect. Its explicit selector is
`worker-collector-candidate` together with
`TRNM_WORKER_COLLECTOR_PROFILE=selfhost` on native Linux x86_64.

The original Rust owners still hold the process, both pipe descriptors, output
allocations, original errors and deadlines. The default collection body and
the subsequent cleanup/reap arbitration remain byte-preserved. Details of the
private byte interface and effect order are in the
[collector contract](../../platform/worker_collector_v1/CONTRACT.md).

## Executed evidence

| Observation | Actual result | Scope |
| --- | --- | --- |
| Pinned native compiler bootstrap | PASS; 673,903 bytes, SHA256 `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54` | Compiler reproduced from the locked Hepta checkout |
| Direct and selfhost native collector tests | Five test methods passed; 192 admitted cases and 26 atomic refusals per backend | Actual emitted native code, real dual-stream children, timeout and idle-sleep cases |
| Complete linked HIA text in the static C consumer | Exactly one unchanged 10,347-byte sequence, SHA256 `bbc7d5e32ea7eefb8e0c6960afe457e6c16a400e63810531ae97a7b8682797c6` | C consumer; this observation alone does not establish Rust linkage |
| Current-source publication helpers | 17 focused checks passed | Binding transformations, source-union preservation, exact install, source/destination drift refusal, and rollback of this invocation's own bytes |
| Existing integrated Node publisher controls | Five tests passed in 7.21 seconds | Six retained validators, receipt projection, path and alias refusals, immutable roster and duplicate-JSON checks; no native Node archive was emitted by these tests |
| Current-source input census | 1,626 inputs and 44 outputs admitted | Read-only input check; the genuine 14-carrier production has separate results |
| First complete default Cargo attempt | Unit binary: 419 passed, one failed, zero ignored | The journal concurrency case reached its existing 500 ms lock deadline; Cargo stopped before remaining integration binaries |
| Isolated rerun of that retained journal case on the same host | Failed again | This was not an exclusive host interval: Cargo package-cache contention remained observable |
| Complete default execution on the quiet cloud host | FAIL; all 430 original cases ran unfiltered in 89.395 seconds | Unit: 378 passed / 42 failed; flush integration: 4 passed / 1 failed; private stdio integration: 5 passed / 0 failed. All 43 failures reported the original descendant cleanup deadline; the eight-worker journal concurrency test passed |
| Complete four-profile execution on native x230 | PASS; 1,743 original cases | Default 430, feature-only 430, collector 430 and all-five 453; zero filters or ignored cases, with original deadlines and internal concurrency. These executions bind the preserved ELFs before ARM/Node publication; the final source rebuild and ELF equality remain separate gates |
| Corrected-source x64 publication | PASS in 153.62 seconds; fourteen carriers and all 44 files installed | Complete 1,626-input source interval and original archive identities verified; full external evidence archive read back |
| Four-profile Rust compilation checkpoint | All four strict Clippy checks and all four no-run links passed | Default, feature-only, selected collector and simultaneous five-profile configuration; complete test execution is recorded separately |
| Fresh ARM Process / Clock / Shell leaf / Decisions | PASS; 8 / 2 / 1 / 30 native objects | All four original archive identities and source-name sets retained; the leaf's two Rust executables passed all 5 + 1 tests |
| Fresh ARM Task owner | PASS | Original bounded emission and all four C11/C++17 O0/O2 consumers executed |
| Fresh ARM Ack/Log object production | PASS | Five actual HIA constructors, all eight complete original object identities, both ordered archives and the native clock fixture |
| Fresh ARM consumer matrix | PASS | Twenty distinct consumer ELFs executed twenty-four times; nine additional semantic observer/caller ELFs inspected |
| Original ARM Rust references | PASS | Three reference executables built with actual Rust 1.95.0 on AArch64; original 180-second fetch and 60-second compiler limits retained |
| ARM two-MiB linker control | PASS | Actual old-layout ADR range failure plus the new complete real-clock consumer; all fourteen commands and 156-source interval retained |
| Complete original ARM Ack/Log semantic comparison | PASS | All six retained Ack methods and the retained Log comparisons; 209 actual observation processes, four public caller processes and all 64 semantic events |
| Exact ARM Task archive layout successor | PASS | Fixed predecessor/successor pair, complete 32,316-byte text and both embedded Journal sections preserved, all 55 symbols and 41 relocations equivalent; five negative controls passed |
| Guarded current ARM publication | PASS; seven carriers and 23 generated files | Six complete prior archive identities preserved; Task alone uses the explicitly qualified layout successor. All installed bytes and modes were reread on the native publication host |
| Six integrated Node archives on the final source roster | PASS; six original builders, 49 archive members and 18 generated files | Two actual productions preserved the same 5,470 inputs, pinned compiler and six complete archive identities. The complete root-produced set was guardedly installed and independently reread |
| Final-source four-profile reconstruction | PASS; four no-run builds, four strict Clippy checks and formatting | All 16 resulting test ELFs match the corresponding binaries used by the earlier native x230 execution of 1,743 cases; this reconstruction does not claim a second runtime execution |
| Final-source actual Cargo refusal controls | PASS | The final controller completed compilation, Clippy, formatting and genuine Cargo negative controls with exit code zero in 178.2018 seconds; exact committed-source graph/link checks remain separate |

The [native test log](collector-native-final.log),
[publication helper result](collector-publisher-focused-attempt1.json), and
[CI trigger review](collector-ci-trigger-final.json) record their individual
subjects. The trigger review is a static workflow check, not a GitHub Actions
execution result.

The actual corrected [fourteen-carrier production result](collector-fourteen-production-r2.json),
its complete [1,626-input source map](collector-fourteen-inputs-r2.json), and the
[verified forty-four-file synchronization](collector-fourteen-sync-r2.json)
record the produced bytes installed into the shared checkout. Synchronization
reuses those actual artifacts and does not claim another native execution.

The actual [seven-carrier ARM publication](collector-arm-seven-production-v2.json)
captures a complete [1,571-input publication interval](collector-arm-seven-inputs-v2.json),
including the additional qualification inputs beyond the plain 1,538-input
source admission. Its [Ack generated-metadata transition](collector-arm-ack-transition-v2.json)
keeps the qualified predecessor inputs separate from the subsequently published
metadata. The [verified 23-file synchronization](collector-arm-seven-sync-r1.json)
records the exact bytes and modes installed into this checkout, including the
Task-only layout successor described below.
The [complete ARM evidence catalogue](collector-arm-complete-evidence-v3.json)
records the verified native and Mac archive containing all 1,571 production
inputs, the additional namespace README, and the retained execution and failure
observations. Archiving those records does not imply another native execution.

The [native four-profile runtime report](native-x230-runtime-v1/native-x230-four-mode-runtime-r1.json)
and its [independent review](native-x230-runtime-v1/root-review.json) retain all
24 commands and 48 original streams. The review reconciles every listed test,
inventory and result count, and verifies all 16 ELF before/after identities.
These results apply to the source phase before ARM23 and Node18 publication.
The subsequent final-source Cargo reconstruction passed all four no-run builds,
all four strict Clippy checks and formatting in 123.9209 seconds. All 16 test
ELFs match the corresponding binaries in the retained x230 runtime record.
This establishes the exact executable correspondence across source phases;
it does not record another execution of the 1,743 cases.

The [actual linked-ELF report](native-x230-elf-v1/result.json) and its
[independent review](native-x230-elf-v1/root-review.json) verify the entire
10,347-byte emitted HIA text, the entry's read-execute mapping and six real Rust
bridge symbols in each of four selected unit/Worker ELFs. They also verify HIA
absence in the two feature-only ELFs. All six executable identities match the
successful runtime records above. This inspection uses the pre-ARM23/Node18
source phase, and the final-source reconstruction preserves the corresponding
executable bytes.

The [selected Node production](node-six-publication-v1/original-production.json)
and [execution controller](node-six-publication-v1/root-controller.json) record
the six original builders completing in 80.7938 seconds with exit code zero.
The complete [source map](node-six-publication-v1/source-map.json.xz) contains
5,470 physical inputs, including V58's six additional source dependencies and
the 24 preexisting README files. All input bytes and canonical modes remained
unchanged. The [guarded installation](node-six-publication-v1/installation.json)
uses all 18 files from that one production. It preserves the six unchanged
machine-archive hex files and all 23 already installed ARM outputs.

The [independent review](node-six-publication-v1/review.json) reapplies each
original archive validator to both private and published manifests, checks
all 49 archive members and 134 actual compiler-output receipts, reproduces
the six typed bindings, and rereads the 18 installed files. The original
[desktop production](node-six-publication-v1/desktop-production.json) completed
separately in 91.3531 seconds. Both productions bind the same source map,
native compiler and six archive identities. Sixteen publication files are
identical; the path manifest records each host's actual four binutils
identities, and its corresponding binding carries that manifest identity.
Those two execution-specific metadata files were kept with their respective
complete production sets. Neither archive production nor this read-only
review executes the ordinary Node program or closes whole-Node qualification.

The original default collection closure is 1,588 bytes with SHA256
`2d00cbf0ac415a7b9a73c5aefd40b0e9ef26ba3bd103e5658ce9b4d690de963c`.
The following cleanup/reap tail is 1,877 bytes with SHA256
`3dd2de7d6f783a1e3113e50edf84c75395c110f5280df102f6d93a8695409e0e`.
These are source-preservation observations, separate from runtime tests.

## Required completion records

The ordinary-Worker matrix uses the repository's retained
[full execution conditions](../../platform/worker_decisions/CLOCK_COMPOSITION.md#full-execution):
an exclusive native host window, outer test concurrency of one, and unchanged
internal concurrency and deadlines. In particular, the task identity test
retains eight concurrent workers and its original 500 ms deadline. All test
binaries run without name filters or ignored-case exclusions.

The native Linux execution host must expose readable
`/proc/self/task/<tid>/children` for its live tasks, with the actual owned child
PID visible. Admission checks the real proc identity and child-list interface,
subreaper adoption, repeatable NOWAIT observations and consuming waits in the
same runtime. The [owned-child host diagnosis](cloud-descendant-host-v1/findings-v2.json)
records why PIDFD availability and a readable task directory alone were
insufficient for the failed cloud interval.

| Record | Status at this source checkpoint |
| --- | --- |
| Default, feature-only, selected collector, and simultaneous five-profile complete Worker suites | Native x230 executed all four preserved pre-ARM/Node ELFs successfully; final-source reconstruction passed and all 16 corresponding ELF identities match. The complete default cloud failure remains retained |
| Strict Clippy and formatting on those exact source bytes | Final-source four-profile strict Clippy, four no-run links and formatting passed |
| Cargo missing-feature, invalid-profile, real cross-target, and private-copy source-mutation refusals | Actual final-source Cargo refusal controls passed; the combined compilation, Clippy, formatting and guard controller exited zero in 178.2018 seconds |
| Exact current workspace/fuzz Cargo graph and retained historical authorities | The eight genuine old/current workspace/fuzz default/all metadata captures passed and generated the fixed V58 authority; exact committed-source verification and the complete independent control suite remain pending |
| Exact emitted HIA text and bridge symbol in the linked Rust Worker | Actual four selected ELF checks and two feature-only absence checks passed, with identities matching the runtime evidence; the final-source reconstruction preserves the corresponding executable bytes |
| Fourteen retained x64 carriers and their actual shared Ack/Log qualification | Corrected-source production passed and installed; complete durable evidence verified |
| Affected existing AArch64 publications | Complete native production, original semantic comparison, guarded seven-carrier publication and exact 23-file shared-checkout synchronization passed |
| Six integrated Node publications after the final Worker bindings | Final 5,470-input source interval, six genuine original builders, all six retained validators, 18-file guarded installation and independent readback passed |
| Exact committed-source Markdown check and verified remote commit | Pending |

The reproducible guard driver is [collector_negative_guards.py](collector_negative_guards.py).
It mutates only a new private source copy and requires the intended diagnostic
from actual Cargo. The [ELF verifier](collector_verify_elf.py) checks the entire
emitted text sequence, entry value and size, read-execute segment mapping,
absence of object imports/relocations, and an actual defined Rust Worker bridge
symbol. It does not infer execution from static linkage.

## Preserved unsuccessful observations

The early desktop build attempts stopped on absent sparse-checkout source
files, before tests ran. Exact files were subsequently restored from the
baseline Git objects. A collector producer initially rejected localized
`readelf` output; the builder now fixes `LC_ALL=C` for its binutils commands.
A 120-second input-census wrapper expired while physical source reads were
still in progress; the separately observed complete census finished in
130.67 seconds. These observations remain failures or incomplete attempts and
are not counted as successful builds or tests.

The native ARM environment probe initially failed on a missing Docker
credential-helper path, and its next attempt expired. A later isolated public
image probe actually executed on the existing native Linux AArch64 guest and
observed a 4 KiB page size and ELF machine number 183. This establishes the
execution environment only.

The first ARM reference build reached its original 180-second dependency-fetch
limit after downloading nineteen locked packages. Dependency-cache preparation
then completed separately; a fresh reference build passed with the unchanged
limits. The first consumer and distance attempts were rejected by the original
strict ELF inspector because Ubuntu GCC's default stack protector introduced
`__stack_chk_guard` and an additional loader dependency. The new qualification
harnesses now explicitly select the original libc-only caller ABI with
`-fno-stack-protector`. Their complete successors passed; the HIA objects,
original inspectors, and business/ABI/resource assertions were unchanged.

The ARM append-policy emitter initially produced the original text and
relocations with different object layout and helper-symbol binding. Actual GNU
normalization and localization of fifteen original private helpers restored the
complete pinned object bytes. The first mismatch and the successful full
five-constructor successor are separate retained attempts.

The first final ARM publication correctly refused the Task archive's complete
byte identity. The unchanged producer emitted a 57,348-byte archive with
SHA256 `5819322ddeb92e19cd9947e15c7201995106df948c2d72690f8430aa06266cff`,
where the predecessor is 56,964 bytes with SHA256
`c5ca4d8cc4faa6af9b736447d3c8e98ae472de24a2012711c7366fd98f5ddbe7`.
Actual Ubuntu GNU 2.42 and a separate Bookworm GNU 2.40 production both emitted
the successor bytes. The Bookworm attempt did not execute the four consumers;
its package-installation attempt reached its original 300-second limit. The
qualified four-consumer record remains the actual Ubuntu Task execution.

The new [Task layout proof](../../platform/worker_collector_aarch64_v1/task_layout.py)
admits only that exact archive pair. It verifies the complete allocated bytes,
section metadata, symbols, relocations and zero-filled file extents; the
recorded difference is 384 additional zero-padding bytes and the corresponding
section layout. It rechecks the original four consumer executions and retains
the unchanged historical producer and inspectors. The final publisher records
`original_archive_bytes_preserved=false` for Task and an explicit Task-only
layout transition. It does not claim that the predecessor Task archive was
reproduced.

The first pocket4 full-runtime window was refused before Cargo started because
unrelated builds and I/O contention were present. Its successful compilation
and strict Clippy records remain separate from complete runtime qualification.

The subsequent [complete default cloud attempt](collector-cloud-default-failed-r1.json)
executed every original test in all three binaries, without filters or ignored
case exclusions. The [full result](collector-cloud-default-complete-result-r1.json)
and [unit](collector-cloud-default-unit-r1.log),
[flush](collector-cloud-default-flush-r1.log), and
[private stdio](collector-cloud-default-private-r1.log) streams preserve all
430 cases: 387 passed and 43 failed. The failed cases reported the original
descendant cleanup deadline. The original eight-worker journal concurrency
case passed. The [isolated host proof](cloud-descendant-host-v1/README.md)
records all 91 reads of stable live tasks' `children` files returning ENOENT,
while all 57 repeated NOWAIT observations and the consuming waits behaved as
expected. The actual
[kernel configuration](cloud-descendant-host-v1/kernel-config-witness-v2.json)
has `CONFIG_PROC_CHILDREN` disabled. The original scan therefore repeatedly
sets `changed_tasks=true` and cannot establish complete descendant closure
before its existing deadline. The complete execution remains failed. No code,
test deadline or internal concurrency was relaxed. This execution
used the final 44-file x64 publication before the ARM and Node publications,
and does not qualify the final four-profile composition or durable storage.

The initial integrated Node input capture also refused a missing retained
workflow source after the first baseline hydration. Subsequent hydration uses
only absent files from the exact baseline Git objects; the refusal is retained,
and source admission alone does not establish six-archive production. A later
[serial Git fetch](node-input-admission-v1/serial-fetch-failed-r2.json)
reached its original 120-second per-object limit after twelve files. A verified
[batch hydration](node-input-admission-v1/hydration-native-r3.json) then installed
the remaining 317 absent files and preserved all 1,673 protected Worker inputs.
The next [complete admission](node-input-admission-v1/complete-admission-failed-r4.json)
refused an outdated configuration source and an empty database-metadata archive
hex file before changing any file modes. Their observed preimages were retained,
and both were [restored to the frozen current primary bytes](node-input-admission-v1/two-current-input-repair-r2.json). The configuration
retains this increment's approved opaque source pins rather than the older
baseline contents. The subsequent
[canonical admission](node-input-admission-v1/canonical-admission-native-r5.json)
passed for all 5,440 sources and 18 baseline outputs. It changed 2,367 modes to
their canonical Git values while preserving every file's content and all 1,673
protected Worker inputs. These [retained records](node-input-admission-v1/catalogue.json)
precede the V58 source extension. The final 5,470-input interval and actual
six-archive production passed in the separately retained records above. The
[additive dependency review](node-input-admission-v1/v58-readme-dependency-review-r1.json)
identifies six new CI source paths and 24 existing README files that the V58
metadata admission now reads. Every README matches its original e4ac Git blob
and canonical mode; the recorded `null` to `README.md` metadata discovery
difference does not claim those files were newly introduced. The original
six Node builders, validators and parent roster identity remain unchanged.

The [five original Node publisher controls](collector-node-publisher-focused-r1.json)
passed on the current primary sources. Their result records helper behavior
separately from the six actual archive emissions.

The first desktop artifact transfer encountered an SSH multiplexing refusal
and an unknown detached-launch outcome. Its original operation was not
replayed, and its retirement attempts did not establish a successful fence.
A separate read-only transfer recovered the completed desktop publication;
the [original observations](node-six-publication-v1/transport-tool-observations.json)
and [complete desktop catalogue](node-six-publication-v1/desktop-complete-catalogue.json.xz)
retain that history. In parallel, the six original builders genuinely ran
again on the root host against the same fixed sources and compiler. The
complete root output set was selected for installation; metadata from the
two executions was not mixed.

The first external installation reader used the wrong archive member prefix
and [refused before any backup or installation](node-six-publication-v1/preinstall-prefix-refusal.json).
The corrected reader verified the retained ARM capsule identity and all 23
actual prefixed members before reaching the unchanged guarded installer.
An independent review also initially rejected receipt-list traversal order:
reparsing a sorted-key manifest changes that order. The
[retained review refusal](node-six-publication-v1/reviewer-receipt-order-refusal.json)
records that every exact receipt and unique field path already matched; the
corrected read-only comparison checks exact record multiplicity and field
uniqueness without changing any producer, original validator or artifact.

## Whole-project status

At this checkpoint the migration inventory contains 558 native source units,
326 foundations and 1,191 HIA source files. None of the 26 original Rust
packages is retired. All nine whole-project gates remain open: system I/O,
persistent node, cryptography, node integration, service budget, cross-target,
model loop, consensus research, and retirement. This increment contributes
actual Worker control flow; it does not declare the entire chain native or
authorize removal of the old implementation.
