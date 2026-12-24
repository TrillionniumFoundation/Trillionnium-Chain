# Current HIA rewrite audit

## Complete Worker journal serialization and typed reads, 2026-12-11

Six new genuine HIA kernels complete AckRecord serialization, the three
WorkerEvent/ProgressRecord/SubmissionRecord serializers, SubmissionRecord
decoding, ingress view packing, and accepted-task set/membership operations.
The complete typed-read platform owner composes the admitted raw reader with
the genuine line planner and Ack/ingress decoders; it returns all fields in
immutable owned views. Explicit OS, allocation and ABI sequencing remains the
reviewed platform boundary. Original Rust packages and prior failures remain.

The qualified isolated handoffs add 31 actual test methods. Their source,
original/native comparisons, capacities and public C/C++ observations remain
separate from the next complete integrated-source campaign. The process
controller adds five coverage/receipt controls and schedules complete modules
in two independent processes, retaining every selected test and native call.
Its nested logs and receipts remain inside the existing observation artifact.

Inventory: 552 kernels, 177 foundations, 968 HIA sources. The external 37 CI
groups and the 1200-second general-worker limit are unchanged. No test, source
identity check or existing evidence path is removed. All 26 original packages
remain, zero retirements are accepted, and all nine whole-project gates stay
open. The exact frozen fourth candidate still requires its own full campaign;
isolated component results do not substitute for that integration result.

See the [typed-read public contract](platform/worker_journal_typed_read/README.md),
[Ack serialization](platform/worker_journal_ack_encode/README.md),
[three log serializers](platform/worker_journal_log_encode/README.md),
[Submission decoding](platform/worker_journal_submission_decode/README.md),
[ingress packing](src/worker_agent/journal_ingress_pack.md), and
[accepted-task projection](src/worker_agent/journal_ack_set.md).

## Complete typed journal components, 2026-12-11

The WorkerState, AckRecord and complete MessageIngressRecord parsers now have
genuine HIA implementations, including original option/order/error semantics.
The all-field ingress encoder, raw SHA-256 comparison and exact Rust lines/trim
planner also execute in HIA. The former WorkerState business assembly is reduced
to a declared ABI bridge. The fixed compiler and its limits remain unchanged.

The complete Linux append and concrete ingress snapshot replacement owners use
these actual HIA products with the admitted file, reader, lock and writer owners.
Reviewed x86-64 OS/ABI sequencing remains an explicit boundary. Fresh isolated
original comparisons include complete byte/record limits and ordinary C/C++
clients; the current integrated source still requires its own full campaign.
[Sources, complete evidence and integration status](qualification/worker-journal-typed-records-20261211/README.md)
keep that distinction and preserve previous failed attempts.

Inventory: 546 kernels, 176 foundations, 961 HIA sources. All 26 original
packages remain, no retirement is accepted, and all nine project gates are open.
The existing 37 CI groups and 20-minute general-worker budget are unchanged.

## Worker journal transactions and HIA parsing, 2026-12-11

The read owner now calls the genuine HIA streaming validator for the full
original byte/record domain. Platform I/O remains the reviewed ISA boundary.
The new genuine HIA Value-admission kernel preserves serde_json's string,
number, recursion and error-position behavior without imposing an early
journal capacity cap; it does not construct a Value tree or complete append.

The atomic writer, path-lock and next-task platform owners retain separate
original/native qualifications. New ordinary C11/C++17 next-task clients use
trusted products and live private buffers; historical independent-loader
gates and paused experiments are not promoted by those observations.

All native-owner linker maps, linker scripts, includes and JSON build metadata
are now included in global source capture. New tests remain in general-worker
under the existing 20-minute budget and always-retained evidence paths.
[Current batch and preserved observations](qualification/worker-journal-transactions-20261211/README.md)
distinguish isolated handoffs from the current integrated-source execution.

The inventory is 539 kernels, 174 foundations and 952 HIA sources. All 26
original packages remain, zero retirements are accepted, and all nine project
gates remain open.

## Worker journal continuation, 2026-12-11

The new HIA stream validator covers the original 64 MiB and 100000-record byte
contract with private continuation state, exact Rust Unicode/UTF-8 behavior and
original refusal ordering. The separate native read owner implements complete
read_locked/read_raw through the existing file image and independent immutable
results. Its syscall ISA emission remains an explicit trusted boundary; the
stream validator is not yet the read owner's validator implementation.

All platform/storage C headers are now included in the global CI source map.
The new tests remain assigned to general-worker under the existing deadlines
and retained-evidence path. [Execution and preserved failures](qualification/worker-journal-continuation-20261211/README.md)
distinguish earlier observations from the final integrated source's execution.

Registration is 538 kernels, 171 foundations and 948 HIA sources. All 26 original
packages remain, with zero retirements and all nine project gates open. Journal
writes/durability, full Worker/Node composition, cross-target qualification and
old-stack retirement remain separate obligations.

## 2026-12-10 complete Worker journal file and lock owner

[The full retained evidence](qualification/worker-journal-file-20261210/README.md)
qualifies the complete original open_regular, try_lock, lock_for_io and
check_named_file contracts through real HIA compilation and actual filesystem
operations. The four-method gate passes 63 paired callable scenarios, 35 ordinary
process controls, C11/C++17 consumers, eight emitter controls and 23 evidence
mutation refusals. All 69 captured source inputs remain unchanged. The 12,288-byte
static ELF separates RX and RW pages and has no runtime host journal delegate.

Ordinary startup now preserves Rust standard-descriptor reservation and SIGPIPE
handling. Additional controls cover first/subsequent EINTR, stdin and stdout
EBADF, directory stdin, oversized capacities and LineWriter prefix/suffix output.
The actual closed-stdout regression previously let the journal reuse descriptor
1 and overwrite itself with the protocol response. Its failed observations and
the verified repair are retained, alongside earlier framing and evidence-reader
failures. Source proofs require the complete preflight input roster and linker
arguments; fabricated successful kernel-notification responses refuse.

One 42,740,909-byte archive retains all final raw evidence and compact earlier
failures. Independent readback hashes every regular member and internal hard-link
target. The existing general-worker job retains these outputs without increasing
its 20-minute deadline. Public-header source capture and workflow assignment are
mandatory. Registered inventory is now 537 kernels, 170 foundations and 946 HIA
files. Full journal read/write/durability, Worker/Node composition, allocation and
unwind equivalence, cross-target and hosted acceptance remain open. All nine
whole-project gates remain open; all 26 original packages remain retained.

## 2026-12-09 exact CI body extraction and repaired source closure

[The extraction evidence](qualification/ci-helper-extraction-20261209/README.md)
binds seven identical pool bootstrap bodies and four identical original Rust
installer bodies to two helpers. All eleven previous `run` values equal the
respective helper bytes. Expanding those calls makes the complete parsed YAML
equal to `8ae74a6b`, preserving every job, step, runner, permission, dependency,
deadline and artifact. All 84 compiler admissions and 36 required groups remain.
Workflow size decreases from 489,375 to 480,444 bytes, with the original
490,000-byte maximum unchanged.

The first applied 23-method control run passed but did not check that the new
helpers entered the actual qualification source map. Independent execution of
that map found both absent. The existing byte-identity test was extended to
require exact map membership and reproduced a real failure before the repair.
Both explicit source paths are now captured. The final complete 23-method gate
passes in 73.726 seconds, with all 456 watched files unchanged; independent
review separately confirms the five final changed inputs and complete YAML
equivalence. Earlier passes, the actual omitted-source refusal and the reviewer's
corrected runner-name assumption are all preserved.

No native runtime behavior or original Rust source changes in this step. Previous
owner qualifications remain bound to their recorded source snapshots; the new
orchestration result does not relabel those proofs or establish hosted execution.
The 537-kernel, 169-foundation, 945-HIA inventory, nine open project gates and
26 retained original packages remain unchanged.

## 2026-12-09 complete root rotation/recovery and three-owner harness requalification

The [native rotation owner](platform/pq_release_rotation/README.md) implements
complete original `rotate_root` and `recover_pinned` behavior with actual native
signature verification. Old and successor offline signer-set validation precede
signature math; retired key IDs cannot re-enter, expired old-root behavior stays
unchanged, and rotation invalidates current authorization. Recovery authenticates
the initial pin before borrowed-journal replay and checks the separately supplied
final checkpoint. Retired IDs and the event counter are owned; the replay journal
is caller-owned. No durable journal or allocation/unwind parity is inferred.

[Final runtime evidence](qualification/pq-release-rotation-20261209/README.md)
passes four complete methods in 399.653 seconds, with 300 source inputs unchanged.
Its 8,266 original/native observations contain 56 accepted rotations, 8,145
accepted releases, 54 refusals, nine current checks and 13 recovery attempts.
Real signing reaches 4,096 retired keys and 8,192 journal events. All 67 original
release tests execute, and a separate fresh 343-test/two-doctest original crypto
prerequisite passes strict formatting and Clippy. Twelve ordinary control groups,
48 atomic-state refusals, 32 concurrent authorities, ten emitter controls and
41 source/comparison controls pass. Independent current-source replay executes
all 36 evidence mutants in 55.970377 seconds and leaves the baseline unchanged.

The native DSO is 1,104,552 bytes, SHA-256
`4d2deeda04d7c3e552911cbd368d78fb4bac406750016b9794ad652a5e749549`.
The reader binds four construction layers, nine units, 31 compiler invocations,
38 stages and 109 exports. The full retained payload is 2,705 files and
1,631,408,423 bytes excluding its report; the published selection identifies the
full remote evidence and does not claim to contain every executable or signature.

[The qualification-harness repair](qualification/pq-harness-repair-20261209/README.md)
addresses real defects found by the exact old `9c310a5` combined replay. That run
failed in 897.471 seconds, without timing out: detached read-only qualification
incorrectly invoked development mode, and reused `/proc/self/fd/N` pathnames let
`dlopen` return an earlier image despite a valid hash of the new descriptor.
The source repair retains sealed descriptors/libraries under actual-PID paths,
centralizes affected loaders and strictly validates the existing audit preflight.
The development policy is unchanged. Actual mixed/reverse/concurrent ABI probes,
helper-omission and audit-forgery controls pass; reverting the namespace reproduces
the native return-value failure. Native owner object bytes are unchanged.

Fresh complete parent reruns pass eight initial/transition methods in one Python
process (572.703 seconds) and four TUF methods (98.890 seconds). Their before/after
237/272/53 input maps match publication source; the complete current-source readers
also pass. Original public suites execute afresh, while their separate 343+2
crypto prerequisite is explicitly strict source/provider/target-bound reuse.
The old seven-stage failure and first source-setup failure remain available.

[The 36-group partition](qualification/pq-rotation-ci-partition-20261209/README.md)
adds all four rotation methods and preserves the previous 78-method union and
every other assignment. One hundred local orchestration controls pass in
167.698 seconds. Earlier failing and interrupted observations remain separate;
the historical 298-input orchestration snapshot is not substituted for the final
300-input runtime proof. Workflow size is 489,375 bytes under the unchanged cap,
and original 20-minute job deadlines remain. The three loader/audit regressions
enter the existing general-b group.

The exact registered inventory is 537 kernels, 169 foundations and 945 HIA files.
Accepted-bundle composition, durable authority, allocation/unwind behavior,
constant-time and cross-target qualification, Node integration, full hosted CI,
activation and retirement remain open. All nine project gates remain open and
all 26 original packages remain retained.

## 2026-12-09 callable shared Worker installation

The [shared native owner](platform/worker_subreaper_shared/README.md) extends the
unchanged sequential installation body with the original Rust 1.95 Once states,
actual private futex contention and independent per-call result mappings. One
initializer publishes the actual SET result; a failed SET remains cached. Every
call still performs its own original property/procfs/pidfd/wait checks. Fork
inherits the private completed state, and result release performs actual munmap.
The 40,960-byte static image has SHA-256
`7ef4070718aa007b761d2fab5297c69fa7ff63b84513f5fe43a670f32b890b73`.
Its 36,864 RX bytes and one 4,096-byte RW page have no RWX or dynamic-loader
segment. The unsafe private ABI does not claim allocator or caught-unwind parity.

The [fresh V3 evidence](qualification/worker-subreaper-shared-20261209/README.md)
passed all four methods in 22.335 seconds on ai395, with all 42 source inputs
unchanged. Nine original/native scenarios use 16 concurrent initial callers,
including an actual seccomp-held initializer and an observed sleeping futex
contender, cached failure, property disable/recovery, fork and thread-local
failures. Fourteen ordinary protocol paths, C11/C++17 consumers, independent
result lifetimes and eight emitter controls pass.

V1 failed in the proof reader after native execution because a local variable
shadowed the Rust compiler identity. V2 passed its four methods and 24 controls,
but independent review accepted three resealed forgeries: omitted inspection
tools, omitted linker identities and a correlated zero initializer TID. Those
were real reader defects. V3 binds the complete retained tool roster and positive
representable kernel IDs, adds all three controls, and reruns the full gate.
Independent V3 replay validates the baseline and all 27 mandatory controls,
then rejects all three exact earlier forgeries without changing the baseline.
No previous failed or incomplete observation is relabelled.

The four methods remain in the existing mandatory Worker group and its original
20-minute budget. Positive and negative evidence use its always-retained
observations directory. The precise staged inventory is 537 kernels, 168
foundations and 944 HIA files. Full command-runtime composition, original
allocation/unwind behavior, cross-target qualification and Node/CLI integration
remain open. All nine project gates and all 26 original packages remain open
and retained; no original Rust package is retired.

## 2026-12-09 mandatory PQ and RootV3 CI partition

The [partition evidence](qualification/pq-root-ci-partition-20261209/README.md)
retains all 78 former ML-DSA methods in four disjoint groups: 39 ML-DSA,
19 TUF, eight release and 12 RootV3. The other 31 groups retain their assignments.
The source-selected v23 partition and v24 readback require all 35 matching
same-run artifacts and successful job outcomes. Every job keeps the original
20-minute limit and complete owner evidence. New TUF/release jobs execute their
complete original crypto prerequisite; the private ML-DSA gate body is unchanged.

Ninety-six controls pass in 171.976 seconds, including real omission/forgery
mutants, source and sidecar substitutions, exact helper body preservation and
actual compiler/piped-Cargo failure propagation. All eight modified source files
remain unchanged through the complete run. The historical 1,700-blob archive
guard also passes unchanged after its actual object presence was reverified;
the previous failed run remains in the evidence archive.

The 4,121-byte core and 3,045-byte state helpers equal their previous inline
bodies at all five original call sites. Their bytes are included in source
snapshots. The workflow is 483,254 bytes under the existing 490,000-byte cap.
Actual whole-job budget and hosted CI completion are not established by these
structural controls. Native owner code, original Rust, all nine open project
gates and the 26 retained original packages are unchanged.

## 2026-12-09 fresh original complete-workspace CPU execution

The [retained execution and independent review](qualification/original-workspace-cpu-20261209/README.md)
bind source `739213430675f0df8c2bfb221ecd5d7e2f1fe978`, tree
`7a9de3304711a9beaba354df49d735609c4d3444` and unchanged Rust tree
`738781c06b435f19267409b39bbda6eefcc90ca3`. This is a fresh execution after the
artifact feature-roster correction, separate from the earlier historical
artifact replay. All eight executed bodies match the exact committed
`pon-original-workspace-large-state-cpu.yml` byte for byte.

The original full workspace/all-targets/all-features test-profile build passed
in 826.931 seconds. Four selected CPU/reactor tests, all 60 selected semantic
controls, growth-scale execution/readback, both final ELF guards and the full
44,733-entry source guard passed. The original two Cargo jobs, locked graph,
profile and 10,800-second budget remain unchanged. Total elapsed time including
acquisition and the retained first-checkout repair is 2,669.722 seconds.

The growth reader admits nine cohorts, nine cold reopens, nine cancelled
admissions, 72 measured native blocks and 153 observed stages. It records only
local wall time: stage CPU usage is unmeasured, p99 is absent and throughput
qualification is false. Native executables remain at their authenticated ai395
paths; the published 346,517-byte archive retains complete compact raw evidence
and their identities. It does not substitute identity checks for runtime tests.

No hosted CI, prospective-merge, ARM, full-workspace runtime, production-network
or whole-chain completion result is inferred. All nine project gates remain
open; 26 original packages remain retained and zero are retired.

## 2026-12-09 complete native Worker pipe collection helpers

The [pipe owner](platform/worker_pipe_drain/README.md) owns the complete unchanged
original nonblocking and drain helper behavior on real Linux pipes. Each stream
gets eight attempts of at most 8,192 bytes; EINTR counts as an attempt, EAGAIN
returns earlier progress, and stdout failure prevents any stderr read. Both
streams share the original 8 MiB budget. A read exceeding the remaining budget
is consumed but neither appended nor charged. EOF closes the owned descriptor,
and earlier bytes remain observable after later refusal.

Independent review reproduced an integer-truncation defect in the borrowed
nonblocking entry: adding 2^32 to a live descriptor still changed its low-word
alias's flags. The entry now rejects negative or above-INT32_MAX descriptor
integers before the first syscall. The final gate exercises four such refusals
and confirms the live alias's flags remain unchanged. Valid-descriptor behavior
and the complete original helper bodies remain unchanged.

Final v5 passed all four methods in 10.912 seconds: 26 paired real-pipe cases,
full stdout and split-stream 8 MiB cases, actual eight-read fairness, five
callable controls, ten ordinary protocol controls, C11/C++17 callers and seven
emitter refusal cases. The fixed static image is 8,192 bytes, SHA-256
7de9e319232bee5e08fff2c22f5c394dc2c3886fdf73165b1b73e8ca0f70fc53.
It uses actual syscalls with no libc, dynamic loader or runtime host policy proxy.

The evidence reader now binds exact original compiler/Cargo/library provenance,
all native construction sources, actual sealed compiler invocations, commands,
complete raw streams and each mandatory callable/protocol/C control. All 21
source-owned evidence mutations refuse. Independent replay rejects all sixteen
previously accepted omission/forgery variants while the untouched baseline and
its full retained inventory still pass. The 29 captured source inputs match
exactly. The [review subset](qualification/worker-pipe-drain-20261209/README.md)
retains full reports, prior alias/readback defects and the failed v4 producer
attempt. V4 failed on a local-variable error before test execution; v5 reran
fresh after correction and never relabelled that failure.

All four methods stay in the existing Worker partition, with both positive
proof and mutation trees inside its existing always-retained observations path.
The original 20-minute limit remains. Registration is 537 kernels, 167 foundations
and 943 HIA files. Full run/spawn, process-wide callable installation, process
signaling and wait/deadline composition, allocation-failure parity, cross-target
support, Worker/Node integration and retirement remain open; all 26 original
packages and all nine whole-project gates remain retained/open.

## 2026-12-09 native release acceptance, history and current authorization

The [new release authority](platform/pq_release_transition/README.md) owns the
complete original public `accept` and `check_current` paths. Initial root
ownership and actual prepared PQ verifiers remain unchanged dependencies.
Original event/time/expiry/network/generation/checkpoint/content/version/history
ordering is retained. All signers are checked before the first cryptographic
equation, and signatures beyond the quorum threshold are still verified.
Publication follows successful checkpoint and verified-result allocation;
every returned refusal leaves the complete authority allocation unchanged.

Final qualification v3 passed all four methods in 492.968 seconds. The full
8,309-row comparison includes 8,205 actual accepted transitions, 82 refusals and
18 current checks. Twenty real public keys and 8,229 genuine signatures include
a complete 16-signer acceptance. The history fixture takes actual signed actions
to create 4,096 distinct role/content pairs, refuses the next new pair, renews
another 4,096 times to reach the unchanged 8,192-event limit, and checks the
original event-limit priority. No private state injection creates these bounds.

All 67 original release tests passed in 54.504 seconds. A fresh original public
observer executes every row in 6.925 seconds against the unchanged actual crate.
The earlier independently executed 343-test/two-doctest crypto prerequisite is
reused only after strict current-source and retained-artifact validation; reuse
is not another execution. Native replay and all eleven normal ownership/C/C++/
concurrency/loader groups pass, as do ten actual HIA emitter controls.

Independent review of v1 found that aggregate success could hide missing
original or native build evidence. V1 remains untouched. The corrected reader
requires the original thirteen stages, actual 67-test roster and selected library
inputs, complete crypto prerequisite, exact native three-layer/eight-unit/
27-invocation/29-stage construction, raw symbols and loader dependencies.
Twenty-four real deletion or resealed-evidence mutations are refused, including
missing observers, libraries and compiler streams, empty stage lists, duplicated
invocations and wrongly bound images. The entire execution was repeated in v2
after these proof-reader fixes; native business assembly did not change.

Pre-publication comparison found three zero-byte transport locks in the v2
source snapshot. Their bytes and inactive-lock checks were retained separately;
only those owned process artifacts were removed. No source guard or code changed.
The complete clean-source v3 repeated every method and bound exactly 270
publishable inputs. The [review subset](qualification/pq-release-transition-20261209/README.md)
retains the complete report and prior observations with their distinct identities.

The HIA-emitted owner object is 12,672 bytes and equals independent assembly.
The fixed shared image is 1,089,976 bytes, SHA-256
9a71ab9052492df11fa2d6b8355a6c2e7def1a8e43f8e57a85752900fb0d2e3c,
with exactly 94 exports. System loader/libc allocation-copy-free remain explicit;
there is no runtime host-language policy proxy or OpenSSL verification callback.

Registration is 537 kernels, 166 foundations and 942 HIA files. Existing ML-DSA
partition ownership and always-retained release artifact include all four methods
and their complete evidence. The 32-group design and 20-minute job limits remain
unchanged; this finite local qualification is not complete hosted-job acceptance.
Rotation, recovery, bundle callback composition, durable publication, full
allocation-failure equivalence, constant-time and Node installation remain open.
All nine whole-project gates remain open, with all 26 original packages retained.

## 2026-12-09 complete native Worker descendant reaping

The [descendant owner](platform/worker_descendant_reap/README.md) implements the
complete unchanged original `retry_malformed_proc_numbers`, `reap` and
`reap_one_complete_scan`. Actual getpid/procfs identity checks, WNOWAIT leader
pinning, the unchanged native child-snapshot image, classified pidfd acquisition,
second identity checks and actual waitid execute in the native process. No
caller-supplied task roster, process identity or successful syscall observation
can authorize a reap. Proc parse/std::io ESRCH retries remain distinct from
typed rustix pidfd/wait errors and never extend the original absolute deadline.

The final four-test gate passed on ai395 in 3.598 seconds. Its fresh unchanged
original observer extracts ten complete declarations and compares 24 real
process scenarios with the freshly emitted native owner. Nine ordinary protocol
controls, complete source/image/entry substitution refusals, actual descriptor
counts and munmap/mincore observations pass. Real adopted children are consumed;
the leader and an unrelated child remain waitable. The earlier cloud-host failure
from absent procfs task children files is preserved; an empty fabricated snapshot
does not satisfy the host gate. Successful earlier reaps are real effects even
when a later operation returns an error.

The fixed image is 193,432 bytes, SHA-256
504dc756947c2d8f282864dd4bd9213dba6aa5fdb7d94f2a1d05462582d57045.
The pinned native compiler executes the HIA emitter and the complete image must
equal its independently assembled construction. The original proc reader has
only two explicit checked-byte bridges; the complete child snapshot is unchanged.
There is no runtime Rust/Python policy proxy, libc or dynamic loader.

Registration is 537 kernels, 165 foundations and 941 HIA files. Existing Worker
CI captures the complete reaper directory inside its always-retained observation
artifact; no job limit, group or source guard is relaxed. This is finite cleanup
operation parity, not full Worker command lifecycle, signals, installation,
portable-target or Node acceptance. All nine whole-project gates remain open;
26 original packages are retained and none is retired.

## 2026-12-09 original release root and initial authority ownership

The [initial release owner](platform/pq_release_owner/README.md) ports the original
root message/digest, pinned initial material preparation/matching and two public
bootstrap operations. The ordinary C ABI preserves complete original root/key
validation and error precedence. Actual native PQ key preparation is mandatory.
Matching material shares immutable prepared keys; each authority clones its root,
revalidates initialization time and pin, and computes a fresh checkpoint.

The frozen source completed all four methods in 114.676 seconds. The integrated
tree must execute that complete gate again and bind every actual source input.
It compares 143 cases and six public observation fields, including complete roots
with 80 real keys and nine independent original error-order controls. Fourteen
normal groups include 107 short extents, 45 other transport refusals, ordinary
C11/C++ consumers, eight threads/32 fresh authorities and 32 independent owners
after input release. Ten actual native-emitter and 21 source/evidence refusal
controls remain mandatory; no runtime fault injection is used.

The original release gate builds all targets/features, executes all 67 tests and
zero doctests, checks formatting and runs strict crate and public-caller Clippy.
It retains actual successful Cargo output and selected library bytes. The normal
release library uses the original test profile, sharing the existing 480-second
budget with test no-run compilation. Release opt-level 0 and crypto/protocol
opt-level 3, assertions, overflow checks, features and Cargo.lock are unchanged.
The source-bound original crypto prerequisite still requires 343 tests and two
doctests with complete raw stages; reuse never claims another execution.

The fixed shared image is 1,079,968 bytes, SHA-256
d918d0183c09be539211bb65571111cc015a27579653d4c7c8e226c182225a13,
with exactly 75 exports. The HIA-emitted owner object is 13,808 bytes and equals
the independent assembly reference. The unchanged native PQ and SHA bodies are
dependencies; only the new emitter is newly owned. Libc allocation/copy/free and
the ordinary loader remain explicit dependencies. There is no runtime host
business proxy, OpenSSL verification call or caller-supplied trust result.

Registration is 537 kernels, 164 foundations and 940 HIA files. The existing
ML-DSA job retains all four methods and all success/failure evidence under the
unchanged 32-group, 20-minute CI design. Acceptance/rotation/recovery, eventful
current authority, durable state, allocation-failure equivalence, constant-time,
Node installation and activation remain open. All nine project gates remain open;
26 original packages are retained and none is retired.

## 2026-12-09 same-process TUF signatures and verified Value ownership

The [public TUF owner](platform/pq_tuf_owner/README.md) adds sixteen C interfaces
to the unchanged 55-interface native PQ owner. The HIA-generated ownership code
performs real signing/self-verification and verification over normalized Values.
Borrowed observations preserve input identity. The explicit independently owned
extension verifies a clone and keeps it alive after all original inputs are
released; the original Rust public verifier is separately invoked on a clone.
No public constructor can mint an authenticated observation from caller claims.

An earlier frozen source passed the complete four-test gate in 228.423 seconds.
The updated integrated source must execute that complete gate again.
It compares 206 original public results, including 139 exact real signatures and
294 variants in each borrowed/owned mode. Thirty-one normal groups cover C/C++
consumers, 32 concurrent calls across eight threads and eight independent owners
surviving input release. Ten actual native-emitter and sixteen source/evidence
refusals pass. The original crypto prerequisite still requires 343 tests, two
doctests, strict Clippy, formatting and the actual locked graph; original TUF
library and eight integration tests remain required. Verified dependency reuse
is recorded separately from fresh public-caller compilation and execution.

The combined image is 1,269,792 bytes, SHA-256
228bb8a3c9db4b2108d1c41d94158d492ad8e23bc9e1a84dd49be34b00d0cf64,
with exactly 71 exports. Its native business code uses libc allocation/copy/free
and the ordinary dynamic loader. It does not inherit the separate TUF message
executable's static/no-loader claim. Failed oversized-argument compilation and
the incorrect inherited-stage-count check remain failed development records;
neither compiler limits nor the complete eight-stage/thirteen-invocation PQ
receipt requirement were weakened.

This registers two HIA sources and one foundation: 537 kernels, 163 foundations,
939 HIA files. Integration requalifies the actual source and retains complete
raw evidence in the existing ML-DSA job with unchanged deadlines. Provider-owned
key construction, TUF client/threshold/rotation/freshness, allocation-failure
equivalence, constant-time and whole-process erasure, Node installation and all
nine whole-project gates remain open. No original package is retired.

The updated original tooling was exercised on fresh locked builds: all 343
crypto tests and two doctests, strict original Clippy, all 235 TUF library
tests, eight integration tests and 206 original observations. The public
observer is separately compiled with denied Rust warnings, not described as a
separate Clippy run. Its five rlibs must match successful Cargo build output,
metadata, lock, package, target, features and the original per-crate profiles.
A similarly named library is insufficient. The original crypto gate invokes
the actual pinned cargo-clippy with matching CARGO and clippy-driver, recording
the actual Rust tools before and after execution. The initial missing external
Rust format-input failure is preserved; only its exact HEAD file was
materialized. Reuse checks every relevant source and artifact on the final
integrated tree and never changes a prior report to claim fresh execution.

## 2026-12-09 complete development contribution on one native View

The [contribution owner](platform/model_contribution_owner/README.md) executes
the complete source-defined development tag24 body on a private View, including
model and evidence admission, exact exclusion-prefix observation, public
evaluation freezing, the original disabled-PQ pinning branch and the final
contribution insertion. The original complete branch is copied contiguously
into a test-only observer without rewriting its production statements.

Qualification requires 528 complete native/original histories, 228 contribution
operations, 92 fresh original freeze probes, and 337 compute cases per native
backend. It retains all 396 predecessor histories, 327 queries, 171 admissions,
382 candidate stages, 238 evidence stages, 26 fresh evidence producers and five
positive-gain producers. The new histories exercise all four authors and all
exclusion masks, period/u64 boundaries, opaque prefix values and suffixes, View
overlays, prefix conflicts, refusal ordering, partial writes, final Values and
the actual four-intake quota before the fifth refusal.

Independent complete SHA, Value and literal wrappers check full backing bytes,
aliases, source read order and partial traps. Five integrity tests, exact
regeneration of four HIA sources, ten actual emitter refusals and 26 complete
image-binding refusals remain mandatory. Strict original Clippy executes the
bound cargo-clippy/driver family; original profile and tests remain unchanged.
The 1,047,744-byte complete image contains three code graphs and three immutable
tables. All bytes count toward the original 1 MiB cap; the first-call empty-heap
refusal and subsequent table restoration have an explicit complete history.
Earlier over-capacity development output remains a failed observation.

The first integrated full gate failed after a large state export: the original
adapter passed its enlarged reusable output span to a merged root dispatcher
that requires an exact 32-byte result span. The repaired adapter first verifies
adequate capacity, then narrows only this private call's span. The standalone
root kernel and all three business graphs remain unchanged. The mandatory gate
adds 258 actual adapter/reference invocations over 129 cases: 96 short spans,
21 adequate or enlarged output spans and 12 workspace boundaries. Complete
backing bytes, input/owner heaps and output tails are compared. This repair
requires a fresh complete original comparison; the earlier 225.708-second
failed run and all raw failure evidence remain preserved.

This adds four HIA sources and one foundation: 537 kernels, 162 foundations,
937 HIA files. All four fixture modules are assigned explicitly within the
existing 32 CI groups and retain complete success/failure outputs. A component
PASS does not certify hosted whole-job runtime margin. Enabled PQ pinning,
outer authenticated transaction processing, installed policy authority,
persistent Node installation and all nine project gates remain open. No
original package is retired and no production activation is claimed.

## 2026-12-09 original evidence admission in the continuous native owner

The [same-State evidence owner](platform/model_evidence_admission_owner/README.md)
extends the exact contiguous original tag24 body through
model_evidence_v3::admit, immediately before evaluation_exclusions. It executes
actual model/control reloads, source-quota reads, integer model inference,
complete record construction and quota/evidence writes. Original late-refusal
partial writes and complete View read/prefix observations remain visible.

The complete development differential passed 396 histories, 22,316 commands,
327 queries, 171 model admissions, 382 candidate stages and 238 evidence stages.
Twenty-six fresh original evidence producers include five real positive-gain
updates sharing one source under two authors and the original four-intake quota.
After source freezing, five integrity tests, seven projection structural controls
and eighteen actual native projection observations passed, and all five
recompiled products matched the earlier complete gate. Integration executes the
full wrapper again on its actual source tree.
Its first integrated invocation failed at parser import in a clean environment.
The control now loads the verified pinned toolchain before importing its parser
and binds the structural-test child's import path explicitly; that failed
invocation remains retained and changes no native business or compiler limit.

The final ELF is 1,046,186 bytes, SHA-256
cfdabe3fc6a039d67f126206d65ebd6ef32680daa017a9f8b3f828cd3e888bf9.
The 1 MiB artifact, 128-function and original compiler limits remain unchanged.
The 928 actual SHA calls preserve complete memory and each backend's original
trap/alias contract; private evidence controls execute 232 cases per backend.
Eight real emitter refusals and 22 complete-image binding refusals remain
mandatory. The malformed negative fixture and cancelled source-fence run
remain failed/incomplete observations and are not converted into passes.

This adds five HIA sources and one foundation: 537 kernels, 161 foundations,
933 HIA files. Success returns an intermediate evidence-bearing Value; final
contribution insertion, evaluation freeze, enabled PQ evaluator pinning, outer
transaction atomicity, installed authority, Node integration and all nine
whole-project gates remain open. No original package is retired.

## 2026-12-09 native TUF message construction and real process ownership

The [native TUF message boundary](platform/pq_tuf/README.md) now runs the
complete retained presigning semantics in an ordinary static ELF. Nine new
Core functions use 29 byte-identical Value/UTF-8/SHA-512 helpers. The exact
compiled image is 187,998 bytes, with SHA-256
ea4b0d53b273a6e0c3a6173a6f53b25a2c582afb777236e90f1e1aba18ee8d0c.

Actual development runs compare 206 complete-original observations, including
the original one-mebibyte canonical bound, depth 64 and 65,536-Value boundaries
and error priority. An earlier 205-case corpus named two nested count cases
incorrectly; its observations are retained and the corrected corpus adds the
actual over-limit case. No production function or limit changed.

The same native image passes nine emitter refusal controls, 32 ordinary
protocol/OS controls and eight live process observations of actual mapping
release and descriptor ownership. EINTR fault-injection coverage is not claimed.
The formal qualification preserves original crypto's complete 343 tests and
two doctests through execution or strict independent exact-source readback.
It freshly compiles the full original TUF observer and executes its complete
library roster plus all eight TUF integration tests. Prepared reuse never
claims those prerequisite tests were executed again.

This increment adds one foundation and two HIA sources: 537 kernels,
160 foundations, 928 HIA files. TUF signature dispatch, authenticated Value
ownership, complete Worker cleanup, persistent Node integration and all nine
whole-project gates remain open. No original package is retired.

## 2026-12-08 actual task-directory and child-file snapshot owner

The [native snapshot](platform/worker_child_snapshot/README.md) executes the
complete original `child_ids` operation over actual procfs resources. It opens
and checks the directory, consumes real `getdents64` entries, reads each held
children descriptor, and runs the exact native name/child-list kernels before
merging into a dynamically grown sorted set. Original deadline checks, missing
task signals, error priority and fatal destructor behavior are preserved.

The frozen source passes four tests in 6.776 seconds, covering **37 observation
groups and 16 normal-protocol controls**. The normal ELF is exercised directly.
A second qualification caller invokes the same image and unique scan body in
the same actual process as complete original Rust, comparing six children
across four tasks and 19 observations. Two real task-disappearance windows use
actual kernel results without changing registers, memory or syscall results.
Two simultaneously held result mappings are released through actual native
`munmap`, with independent maps and `mincore` observations.

Six fatal histories preserve original exit or signal; two preserve four prior
complete frames and publish no failed-call frame. Nine emitter refusals,
image/address/source negative controls and final source fences also pass. The
reviewed image is 127,896 bytes. Full live malformed-dirent, allocator failure,
concurrent borrowed-call and million-byte live-family qualification is not
claimed. Per-file full-bound parsing retains its separate original evidence.
CI preserves complete raw observations. This checkpoint records 537 kernels,
159 foundations and 926 HIA sources, with zero original packages retired.
Adopted ownership, leader/pidfd binding, actual descendant reaping, complete
cleanup retry, Worker/Node integration and all nine whole-project gates remain
open. Snapshot output does not authorize any signal or reap operation.

## 2026-12-08 native candidate prefix and model admission in one owner

The [candidate owner](platform/model_candidate_owner/README.md) extends the
actual State/View execution path from complete witness decoding through the
original tag24 current-model lookup, complete contribution-prefix scan,
history/active validation, duplicate check and model admission. The same heap
holds all reads, first prefix snapshots, existing View writes and successful
model/update mutations. Success returns the original intermediate contribution
Value; empirical evidence, evaluation freeze, pinning and final insertion have
not yet run. Caller configuration remains ordinary diagnostic input.

The fresh complete original crate gate passes **280 histories, 10,530 commands,
327 queries, 171 admissions, 382 candidate stages and 21 original producers**.
The full wrapper plus seven integrity tests take 589.639 seconds, within the
original 1,200-second supervision budget. Full State/Patch/results match and
all final source and binary fences pass. Five emitter structure/cap controls
and twelve actual kernel controls per backend pass separately.

The executable is 1,048,335 bytes, leaving 241 bytes under the unchanged cap.
Four images share one owner heap. Exactly eighteen byte-identical loader/binding
helpers are emitted once; there is no machine-code relocation or raised
compiler limit. The rejected 153-function monolith and superseded over-cap
builds remain failed development observations. CI keeps complete raw original
and native results with source/run binding. This checkpoint records 537
kernels, 158 foundations and 924 HIA sources. The complete outer tag24 route,
installed authority, transactional completion, Node integration and all nine
whole-project gates remain open; all original packages remain retained.

## 2026-12-08 complete original single-file child-list values

The [native child-list decoder](src/worker_agent/PROC_CHILDREN.md) executes the
unchanged original `child_ids` token operation over the full bounded file.
The complete original UTF-8 conversion precedes every numeric conversion;
Rust whitespace, full `u32` values, plus/leading-zero acceptance, first numeric
error and ascending set deduplication are preserved. Both native backends
compare **187 original results**, including actual live, unreaped and reaped
child-list bytes, for **374 matches** and **21 atomicity controls** in 67.693
seconds. All final source and artifact checks pass.

The first local complete run correctly failed because the container exposes no
task `children` file. A separate developmental allocator also rejected Python's
unrelated 4,300-digit conversion limit on a valid million-byte zero token; the
allocator now removes accepted leading zeros after original success. Both
failures remain preserved. The actual native parser and Rust semantics were
not weakened. A real Linux host then executes the full unchanged gate.

The algorithm supports the original full read extent within each unchanged
1 MiB mutable span. A 10,000-bit set holds small IDs, and a bounded large-token
array uses heapsort before deduplication. No aggregate task or process limit
is added. This checkpoint has 537 kernels, 157 foundations and 921 HIA sources.
The new value decoder does not own directory acquisition, task disappearance,
cross-file sets, deadlines or descendant cleanup. All original packages and
all whole-project gates remain open.

## 2026-12-08 persistent native Worker installation

The [subreaper installation owner](platform/worker_subreaper_install/README.md)
executes the complete original install boundary in a continuous private process.
Its initial result cache survives repeated calls and actual property recovery.
Every successful call performs actual self identity, task-directory and self
pidfd availability checks. The normal 29,038-byte image accepts no caller PID,
path, FD or claimed identity. Fixed qualification operations use another entry;
the normal and qualification images differ only at ELF byte 24.

The complete retained original declarations, exact locked dependencies and
pinned Rust compiler match **44 histories and 232 returned records**; **15
normal-entry protocol controls** pass. Nine histories terminate fatally with
the original exit or signal, including three with four preserved successful
prefix records. Actual failures exposed and corrected three differences:
directory close failure must terminate, failed directory construction observes
the cleanup errno, and File/pidfd F_GETFD EBADF must abort before a response.
All three earlier failing observations remain distinct from the passing run.

The standalone proc reader stays frozen. The new derived image declares and
checks both its three-byte publication-to-return bridge and five-byte checked
close bridge; it does not claim that its entire embedded reader is unchanged.
The general Worker CI path retains complete binaries, raw streams, source
receipts and failure observations. Source inventory is 536 kernels, 157
foundations and 920 HIA files. Directory snapshots, multi-task child ownership,
descendant reaping, complete command supervision and Worker/Node integration
remain open. No original package is retired and no whole-project gate is closed.

## 2026-12-08 complete development evaluation freeze value

The [evaluation freeze component](platform/model_evaluation_freeze/README.md)
executes the actual v5/quorum-v2 public freeze operation over its explicitly
bounded typed caller values. It preserves candidate-period precedence, roster
sorting/deduplication, author removal, exclusions and quorum, and constructs the
complete original frozen Value and both commitments. It has no State/View
handle and grants no installed configuration or evaluator authority.

Final source `99c21b9708728475e67e30ae911974fad1f57991` passes the actual general
CI unittest wrapper and two integrity controls in **48.943 seconds**. The
complete unchanged original crate produces all **210** reference cases; each
native backend matches every status and full Value byte, for **420 original
comparisons**, plus **21 local controls per backend**. All 4,378 original source
files were checked against that exact Git commit, and the final source fences
pass. The first preparation failure omitted two real include data files; it is
retained separately from the corrected and final executions.

The source tree at this checkpoint has 536 kernels, 156 foundations and 919 HIA
sources. The existing 1 MiB model-owner image remains unchanged. This pure
freeze function still requires actual same-owner composition with installed
configuration, exclusion reads, contribution insertion and the complete tag24
route. All nine whole-project gates and all original packages remain retained.

## 2026-12-08 actual model admission and native procfs acquisition

The [model owner](platform/model_state_owner/README.md) now executes complete
`model_evolution_v5::admit` against its actual private State or View. The fresh
[qualification](qualification/model-admission-20261208/README.md) binds source
`b40451ef55b12a2f82a66433c9718bfac667c320`: **91 histories, 3,979 commands,
327 model queries and 171 admission attempts** match the complete unchanged
original M06 library. All 21 original producers and 20 public admissions run;
the final source and binary fences pass. The 1,041,908-byte static native image
remains below the unchanged 1 MiB cap by 6,668 bytes. Original metadata collision,
duplicate-candidate loading, namespace ordering, submitted Value and View Patch
observations are retained. The original development round length remains 128.

The [native Worker reader](platform/worker_proc_identity/README.md) closes the
separate ordinary PID-to-procfs-read operation: its static HIA-produced ELF opens
the path privately, bounds actual descriptor bytes, closes once and parses the
bytes it actually read. **36 real observations and 28 actual original I/O
comparisons** pass, including live/zombie/absent identities, actual file bounds,
kernel-enforced errors and descriptor inspection while publication is blocked.
The 24,942-byte runtime uses no Python, Rust, C or dynamic loader. Its separate
inherited-descriptor qualification image differs only at the ELF entry byte;
that entry is not a normal runtime option. The denied ptrace probe and the lack
of an observed single-EINTR retry remain explicit limits.

This reader increment accounts for 536 kernels, 155 foundations and 918 HIA
sources. Installed configuration, the outer tag24 handler, Worker adoption,
pidfd ownership and complete command supervision remain open. Neither component
closes a whole-project gate or retires an original package.

## 2026-12-08 exact Worker process identity parsing

The [Worker identity kernel](src/worker_agent/PROC_IDENTITY.md) ports the complete
retained `descendant_owner::parse_identity` operation, including whole-input
UTF-8 validation, Rust Unicode whitespace, original separator/error precedence,
complete unsigned widths and atomic output publication. It does not narrow the
original accepted grammar to an invented procfs grammar.

The [exact-source qualification](qualification/worker-proc-identity-20261208/README.md)
binds commit `0d089ed255d5881794044603634062ee7994cafd` to **366 actual original
comparisons per native backend**, three real child-process rows and 15
atomic/extent controls. Both parser methods pass, as do all 60 source inventory
and partition controls after hydrating the original inputs missing from the
isolated sparse checkout. Both earlier source-binding failures are retained.
The archive contains the actual original executable and streams, both native
images, observations and source copies; every member was read back and hashed.

This checkpoint accounts for 536 kernels, 154 foundations and 917 HIA sources.
All 26 original packages remain, zero are retired and all nine whole-project
gates remain open. Native procfs acquisition and complete process supervision
are separate owner operations; this parser record does not certify either.

## 2026-12-08 actual Model View observations and current-release predicate

The continuous native model owner now accepts real View handles, preserves
the first original point reads and complete prefix snapshots, and layers current
View writes over those snapshots. Refused queries retain the observations made
before refusal. Exact original Patch bytes and subsequent conflict checks are
part of the differential, including changes after a failed model query.

The complete unchanged M06 library and append-only test observers supply 21
fresh producers, including 20 public admissions. Qualification passes 41
histories, 2,069 commands and 327 queries in 83.935170586 seconds. The 13 View
histories include 33 allocation-stability controls, a complete 106-row refused
prefix, a 4,178-byte key, write overlays, stale handles and independent drop.
All source and binary fences pass; no cleanup or primary error remains.
The 897,311-byte native ELF has SHA-256
`1fddb81fae92b0f4b84c15d80a34f08a0b8db1234eb40285ed582eea443ee187`.
The authoring controller, selected helper roster and emitter independently
regenerate to the exact tested bytes. Eight source-integrity controls pass.

The separate PQ current-use predicate ports the complete original
`PqReleaseAuthorityV1::check_current` method. Four test methods execute both
native emitters against the hash-bound unchanged method and original typed
records. This first predicate differential is not a complete-crate, signature
or accepted-state-history qualification. The full input and both mutable
buffers remain unchanged on every ordinary outcome.

The initial combined 64-test run passed the native and inventory controls but
failed the historical Release partition total: 35 methods versus 31. The fix
preserves all 31 original methods and separately requires the exact four new
methods; the failed observation is retained, and the exact failing check now
passes. No runtime, source refusal or CI budget was relaxed.

There are 535 kernels, 154 foundations and 916 HIA sources. These counts describe
ownership, not completion. Native model admission and storage of its derived
candidate, installed configuration, durable Node use, service acceptance and
all nine whole-project gates remain open. No original package is retired.

## 2026-12-08 rebuilt native Release and Model State owners

[Exact artifacts and scope](qualification/native-owner-recovery-20261208/README.md)
start from a7d586f and preserve original Rust subtree
07aa0e024e9133f8ea152e0d868e5995ba3a8660. No package is retired.

Release combines full initial-root admission, genuine held File ownership and the
original V0 callback. The 1,028,846-byte static ELF has SHA-256
d5ae5ce02f19bc28b7851245dad83fcfd7d0e6f2f463b11ec01e8f75e08f67f1.
Rebuilding with the merged component manifest yields identical bytes. Six formal
methods cover unused roles, compound ordering, independent claim context,
genuine signatures, private state and actual descriptor behavior. Eight calls in
the existing callback consume the sealed native owner. The separate reader binds
exact source closures, embedded code/call targets and complete process bytes to
genuine original signed fixtures. It is not an execution attestation.

The continuous Model State owner executes original admission/store/load/binding
routes across 28 histories. The unchanged complete M06 library plus two appended
test observers, 21 producers (20 public admissions), 1,352 commands and 278 complete
queries are retained. Formal 002 requires original opt1/debug2, assertions and
overflow checks, with negative controls for manifests and actual Cargo events.

The unchanged workspace passes 814 retained tests with 12 existing ignored tests,
locked graph, fmt and strict workspace/all-target/all-feature Clippy. The first
run's SQLite loader warning is retained; supplying the required standard Rust
sysroot library path removes it in the second real run. No profile override was
used. Fresh merged-checkout Model, Release six methods and full callback
original/native reruns also pass under their original limits.

Lost earlier unpublished code and local-only logs are not fabricated as retained
evidence. Current source and failures are durable. The cleaned temporary Release
build emitter .so has only its real receipt; it is not reported as an available
file. Continuous release events, live provenance, installed configuration,
persistent Node integration, service budgets, model product loop and retirement
still require actual acceptance. Separate next candidates are not included as
completed work in this batch.

## 2026-12-07 private content/history consumers and complete v2 derivation

This batch extends concurrent integration
`647ddd3c51ae6ef13bfb0c0771a1faab6cc63922`. The original Rust subtree remains
`07aa0e024e9133f8ea152e0d868e5995ba3a8660`; no retained package is removed.

The v2 factor caller privately constructs canonical JSON and invokes the same
complete native verifier used by the raw integer-linear entry. It retains the
actual checked output, normalizes all 771 coordinates, derives the complete
candidate and recomputes the four original identities. The original full M06
public `build_witness` and `admit` execute independently and expose the actual
candidate chunks for a complete 9,426-byte comparison. Both native emitters
pass 187 comparisons each; a separately authored corpus adds 538 native
comparisons with zero mismatches. Explicit context is still caller supplied.

The static full-content/PQ executable constructs the CCH1 observation from
actual bytes and checks the complete profile/generation/purpose/payload join
before successful publication. It privately constructs the original verifier
and key set and owns cumulative read and signature budgets. Both ML-DSA-65 and
ML-DSA-87 execute the actual native mathematics. The final corpus compares
80 original batches and 816 attempts with 289 native processes. Independent
review adds 69 batches and 479 attempts, including a complete 2 MiB transport,
without a mismatch. This complete byte consumer does not yet own a generic
file reader or authenticate the externally supplied profile and pins.

The finite Relay history entry starts both private replay maps empty and
executes the complete original method with an explicit strict classical
signature callback. It retains full key bytes, full u128 clock samples, actual
payload SHA-256 and actual Ed25519 verification. All state changes occur after
the final freshness check. The final corpus runs 430 native calls and 295
original requests. Its separate capacity fixture actually constructs 1,799,996
native complete records across the tests, compared with 999,998 original map
records. A permanent regression inspects first, middle, last and absent keys
at full capacity, including Unicode and NUL bytes. Synthetic capacity setup is
test-only and is absent from the release history image. The entry has neither
durable recovery nor authority to choose a production clock or key.

The combined final run passes 32 native methods in 113.793 seconds and 61
source-integrity/partition/inventory methods in 62.208 seconds. The
[development qualification](qualification/native-content-history-20261207/report.json)
contains raw observations, original-build and native receipts, independent
review scripts and source identities. It also retains the original fixture
configuration refusal and the capacity test's corrected manual expectation:
a rejected sequence 1 does not commit, so a following sequence 2 returns
`SeqGap` before capacity. The native and original implementations agreed in
that failed expectation test.

All 759 retained tests in the five selected original libraries pass, with
the same 12 existing ignored tests. Workspace formatting and strict Clippy
across every target and feature pass. The initial parallel Clippy process was
terminated by signal 9; its exact failure is retained. The same source and
check scope pass with one Cargo build worker. The existing build-script warning
still marks SQLite I/O unqualified because `RUSTC` is not absolute in this
environment; a successful Clippy run does not qualify that boundary.

The qualified snapshot contains 533 kernels, 151 foundations and 908 HIA
sources. These are ownership counts, not completion percentages. All 26 original
packages remain, zero retirements are accepted, and all nine whole-project
gates remain OPEN. Prior integration CI is still pending/queued at the latest
observation; no hosted success is inferred from local qualification.

## 2026-12-07 private comparison and original model/Relay bindings

This increment is based on concurrent integration
`550f7b0efc0ceddae6df44154cfd7ffd425d176b`, which already contains the
previous value ports at `809f2e1cffd50941286b676e0ce055963821e07e`.
All concurrent manifest entries, source changes and tests are preserved.
The original Rust tree remains `07aa0e024e9133f8ea152e0d868e5995ba3a8660`.

The private static integer-linear consumer creates both checked results by
running the actual native verifier in anonymous private process memory. Only
dual success permits comparison of complete context and all 771 coordinates.
The source-bound HIA emitter retains the exact verifier and comparator images;
the builder captures and rechecks its direct Python inputs and compiler binding.
The independent comparison invokes the actual original private checked objects'
`same_declared_update`, including different factorizations of equal coordinates.

The model binding recomputes parent and candidate content IDs, normalized update
and sender contribution from actual ILF3/ILM3 bytes and explicit context. The
complete unchanged original M06 `build_witness` supplies expected identities;
the native candidate bytes are checked through the original content identity,
independent Python framing and both native emitters. This does not authenticate
which consistent caller-supplied parent/context tuple the Node should accept.

Relay field preflight calls the unchanged original private field method for its
independent reference. It preserves all four constructor behaviors, complete
Unicode trim semantics, byte bounds and first-error order. It neither hashes the
payload nor verifies a signature, time, sequence or nonce history. These omitted
authority operations cannot be replaced by a successful field-check status.

The qualified value-port snapshot contains 529 kernels, 148 foundations and 898 HIA
sources; all 26 original packages remain, zero retirements are accepted and all
nine whole-project gates remain OPEN. Counts do not measure completion. Exact
test logs and remaining boundaries accompany this increment's
[development qualification](qualification/native-owner-bindings-20261207/report.json).
The final combined native run passes 42 tests; the integrated partition,
source-integrity and migration run passes 59 tests. Independent additional
corpora execute 2,464 native comparisons without a mismatch. All 414 retained
library tests pass with the same 10 existing ignored tests; workspace formatting
and strict all-target/all-feature Clippy pass. Clippy's build-script warning
still labels the SQLite boundary unqualified in this environment.
The first value-port push's native migration workflow was
cancelled after the concurrent integration; no CI success is inferred from it.

## 2026-12-07 complete original value-method continuation

The continuation from `4540befa36f45428256c844a6a3b4ab110abaa53`
adds complete raw-adapter integer-linear verification, ordered ILM3 candidate
reconstruction, and the original Relay signing-message/hash/type value methods.
The three module guides specify their exact inputs, outputs, original rejection
order and caller-trust limits. No original Rust runtime source is replaced or
removed by this increment.

Development qualification uses the pinned Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`
and the reproduced native compiler SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
Both native backends compare with actual unchanged original Cargo libraries.
The integer verifier checks all 771 output coordinates and the complete report;
the model path compares the native candidate with the original public builder's
content identity; Relay tests invoke the actual original public methods.
Independent review additionally compared 361 corrupted/truncated verifier inputs
through both native backends with the actual original verifier without mismatch.

The complete source collector now includes the entire original verification
crate and all three new ABI guides. Relay methods belong to the existing
crypto-types CI partition, whose original library build is mandatory. Inventory
counts are 520 kernels, 146 foundations and 884 HIA sources, with zero accepted
package retirements. The original nine system-level gates remain OPEN.

Initial local setup attempts failed because sparse checkout omitted retained
compiler/fixture inputs and the initial interrupted archive fetch exhausted the
workspace disk. The exact missing tracked inputs were fetched and only this
session's cancelled clone/temporary pack was removed. Those setup refusals are
not native passes. Earlier failures and all original budgets remain unchanged.


## Decision and scope

The complete HIA-native replacement is **IN PROGRESS**. Run
`python3 -B hia/tools/check_migration.py` for the checked-out source counts. At the
audited head `2035751dd175ff05d7c693aa027cc26201373b51`, the inventory had 92
kernel components, 30 native foundations and 325 HIA source files. All 26 original
Rust packages remained: 23 partially ported and three not ported.
No package has an accepted retirement witness. All nine whole-project gates
remain OPEN; `whole_chain_native`, `old_stack_can_be_removed` and
`production_activation` remain false. Component counts are not a completion percentage.

The original main baseline remains
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`. The complete original package graph,
Cargo lock, Rust implementations and tests remain. Every HIA source has one
registered owner; all kernel/foundation Node-integration flags remain false.
At that same historical snapshot, 91 kernels were implemented finite units;
`mempool/lane_quota` remained a candidate awaiting its separate qualification.
Later candidate rows below do not change those snapshot counts.

Use the [sole development plan](../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md),
[migration inventory](../config/hia-migration-v1.json),
[original ownership inventory](../config/portability-inventory-v1.json) and
[implementation guide](README.md) together. This is the current audit, not a
second plan. Complete previous findings and failures remain in the
[immutable predecessor audit](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/76381079bfc121a3a178dab8dab71e5290289169/hia/AUDIT.md)
and the actual retained qualification records.

## Current implementation and observed failures

### 2026-12-04 UTC: complete private rowset derivation and mandatory full evidence reading

The [development record](qualification/derive-ci-owner-development.json) binds
the 18-file source composition after `9cac0dc51852392138742da26aab355449965968`.
The inventory is 438 kernels, 117 native foundations and 766 HIA sources, with
all 26 original packages retained, zero retirements and nine whole-project gates
OPEN. The original Rust subtree remains `7926d440edfcf865d022da0875d63c4c472d0899`.

The new kind-7 owner compares two complete immutable native rowsets, reserves
the whole measured result before publishing, deep-copies the minimal operations
and computes their original digests and Merkle root. It keeps Some(empty)
distinct from deletion and refuses operation 1,000,001 before issuing an ID.
It is a complete data producer; fixture original root callbacks do not grant
source finality, application-root authority or authenticated derive custody.

The wrapper now requires the unmodified independent million-command reader
after qualification. Its complete output and refusal observations are retained;
the new reader is a real eighth owned source. The original seven source files,
240-second native child and three-second cleanup budgets remain unchanged.
All 28 CI groups and the 20-minute limit remain. Eight verbatim shell bodies
are shared with exact working-directory/error semantics; the workflow is
443,839 bytes under its original 490,000-byte admission bound. Historical and
current source graphs, actual observations, source checks and data-only archive
readbacks remain separate in the development record.

The actual 58ef required-baseline reports failed x64/arm64 and protocol-contract
jobs; its twelve preceding protocol suites passed before from-zero service
acceptance failed. Neither successful preparation nor host `failure:null`
closes that business gate. Interrupted History/RootState execution remains
unfinished with its source checkpoint preserved. No whole-chain, retirement,
activation or production authority is granted by this candidate.

### 2026-12-04: complete private delta projection and actual RootV3 verification

The [development record](qualification/delta-root-owner-development.json) binds
29 combined source and integration files, unchanged original Rust subtree
`7926d440edfcf865d022da0875d63c4c472d0899`, independent reviews, actual failures
and complete compressed observation manifests. The inventory is now 438 kernels,
116 native foundations and 765 HIA sources. All 26 original packages remain,
with zero retirements and all nine whole-project gates OPEN.

The delta owner retains complete checked headers and operations, immutable
custody and complete target rows, with the original full BE64 count, hash domains,
duplicate-last Merkle and ordered merge. Its fresh combined wrapper executes
11 controls, 101 original cases and 1,008,747 native commands in 176.103 seconds;
the qualifier itself takes 176.089460257 seconds. The actual million-entry child
finishes in 128.032723403 seconds under the unchanged 240-second budget and owns
one million complete target rows. The independent reader checks every one of
the million operation inputs and append responses. Real relocation, maximum
fields, private lifetime and natural kernel ENOMEM refusal remain mandatory.
The original application-root callback deliberately refuses at its second
boundary: this establishes data projection, not authenticated apply or finality.

RootV3 now owns six canonical keys, all mixed four-signature quorums, complete
successor possessions and persistent private budgets. Its sealed native ELF
contains the real ML-DSA-87 and complete SLH-DSA-SHA2-256s images, with no caller
success/time input. Fresh qualification passes 14 controls in 32.856896005 seconds;
the actual wrapper plus independent reader completes in 33.735138434 seconds.
There are 114 original/native semantic observations, 16,551 budget comparisons,
29 guarded calls and nine actual syscall groups. All 215 qualified inputs and
the complete 29-file integration graph remain unchanged. The new archive retains
the actual original executable and all observations, excluding only Cargo target;
exact source/compiler/provider dependencies still prevent a fully offline claim.

Independent review exposed a real extra-clock error after local budget failure.
The corrected owner preserves original short-circuit order and charged counters;
four fault-armed traces and 155 responses were independently reparsed. A live
clock fault still exits 73. Two actual self-consistent-hash corruptions are now
rejected by semantic reader checks. All failed candidates and their original
observations remain separate. Earlier compiler, count-framing, provider/source
guard, ptrace and checkout failures were not converted into passing records.

Both wrappers join the existing 28 component groups and preserve the 20-minute
job limits. Complete owner observations use separate always-run artifacts;
standalone include manifests and assembly inputs join the source inventory.
The 66 inventory/partition/bootstrap controls pass with 3,459 stable source inputs.
Large delta originals retain distinct run identities and exact digests; only
three byte-identical streams are reusable across runs. The compact archives do
not falsely claim to contain the separately listed large remote originals.

The predecessor's [actual HIA run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/47275668825)
completed all 91 jobs successfully. Its hosted independent reader covers all
1,406 methods in 28 disjoint groups. Root checked the original ZIP identities,
CRC, source fences, roster and four-file Worker sidecar, without rerunning the
native workloads or all 28 component ZIPs. General B has 309 passing methods and
138 builds. This closes the observed fixture-provenance and Worker archive-layout
defects at 8bd, not later-source or original service qualification. The retained
eeab four-second failures and the separate exact-58ef dispatch remain distinct.

Trusted RootState bootstrap/apply, production finality and application roots,
Node persistence, the original four-second service gate, cross-target behavior,
model/research economics and retirement remain open. Authority, activation and
whole-chain replacement flags remain false.


### 2026-12-04: checked private Packet word conversion and current original bindings

The [development record](qualification/runtime-word-development.json) binds the
two reviewed Rust files, seven current-source adapters, independent review,
raw retained controls and each compressed evidence member. The original Rust
subtree is `7926d440edfcf865d022da0875d63c4c472d0899`; the seven adapter changes only
rebind that current identity. Historical sources, owner digests and the locked
Cargo graph retain their checks. Counts remain 438 kernels, 114 foundations,
761 HIA sources, 26 retained packages, zero retirements and nine OPEN gates.

The private immutable canonical text converts eight checked ASCII bytes to four
owned bytes, then invokes the original complete Packet codec. Safe slices and
explicit endian operations preserve every tail and alignment. Eight default
controls pass, including all adjacent u16 pairs in four positions and the full
body bounds. Both ignored performance experiments were explicitly executed.
Four complete Packet fixtures are compared before the 256 timed trials; the
timed iterations do not compare outcomes. Strict Clippy, workspace formatting,
26-package graph and 28 boundary controls pass. The seven exact current-source
original/native methods pass in 405.829 seconds with no skips on their
separately recorded local snapshot. These finite checks do not transfer a
service or hosted qualification.

The original eeab x64/arm64 four-second pressure failures remain failures.
Same-interval original Work/Host CPU observations place most measured Work CPU
inside fresh Host checks. The v3 reader corrects the honest CPU field and keeps
v2 and the original archives. Neither cross-host microbenchmarks nor attacker
outer-minus-call CPU residuals establish a complete cgroup budget or a service
result. Activation, whole-chain replacement and old-stack removal remain false.

### 2026-12-04: full RootState values, durable handoff and exact CI artifact repair

The integration candidate has **438 kernels, 114 foundations and 761 HIA source
files**. All 26 original packages and tests remain, none is retired, all nine
whole-project gates remain OPEN and activation stays false. The
[development record](qualification/state-handoff-development.json) binds each
execution graph and selected archive member independently.

The [RootState codec](src/release_bundle/ROOT_STATE_CODEC_V3.md) encodes every
original retained value and hashes the complete maximum 2,189,443-byte state
before producing a bounded window. The original has no public decoder; this
is an untrusted value projection, not authenticated state restoration. Selfhost
executes all 82 original cases and 12 private controls. Direct keeps its original
transport limit and executes 75 original cases and 10 controls. All 179 native
calls remain explicit. The combined two-method native differential passes in
112.760 seconds with 92 stable inputs and no skips.

The [four handoff transitions](platform/state_import_sqlite/HANDOFF_TRANSITIONS.md)
perform the original complete readback CAS and real SQLite commit, fsync and
cold readback. The final private frame carries an actual payload span checked
by HIA before copying or path observation. Fresh local and ROG runs each pass
all 420 cases: 23 accepts, 381 refusals and 16 actual SIGKILL cuts, including
real COMMIT and fsync errors and concurrent writers. The local run takes
51.736536997 seconds with descriptor count 4 before and after; ROG takes
38.709570734 seconds with 5 before and after. Earlier EMFILE and framing failures
are retained. Finality, external installation and signed cutover/readiness
authority remain outside this value/transaction owner.

Hosted 23c92 has 90 successful jobs and one failed independent component reader.
All 28 original ZIP archives and 3,375 exact historical source inputs were checked.
Four Worker CLI sidecars were the only unexpected artifact members. Unchanged
reader code reproduced the original failure; a byte-preserving relocation of
only those four files passed all 1,400 cases' exact disjoint coverage. That is a
layout diagnostic, not native reexecution or a reclassification of the failed CI.
The producer now retains CLI observations in a separate always-uploaded artifact;
the strict six-file reader and all refusal checks remain unchanged.

The new eeab hosted General B failure exposed a generated word-IO fixture using
a noncanonical copy path for its production dependency. The fixture now keeps
the real src/crypto path and invokes the actual qualification provenance capture
for all four builds. No crypto implementation changed. A freshly built original
Rust reference and all 17 crypto methods pass in 52.584 seconds with
32 stable inputs. Final inventory/partition/bootstrap checks pass all 66 methods
in 56.539 seconds with 11 stable inputs. Prior failures remain retained.

The current original W1 four-second gate still fails on both x64 and arm64 in
run 47269721129. Current-head hosted acceptance, actual RootV3 authority, delta
custody/merge, Node integration and all remaining full-project gates continue.

### 2026-12-03: complete Settlement gate, SLH arithmetic and private row custody

The current integration candidate has **437 kernels, 113 native foundations and
759 HIA sources**. All 26 original packages and tests remain; none is retired,
all nine whole-project gates remain OPEN and activation stays false. These are
source ownership counts. The older snapshot counts above remain historical.

The new [development record](qualification/native-crypto-rowsets-development.json)
binds the exact reviewed inputs and separate execution environments. The
[Settlement report](../docs/development/HIA_SETTLEMENT_FIELD_NATIVE_REVALIDATION.md)
retains earlier timeouts and source recovery separately from the new complete
ROG qualifier: 227.597350271 seconds, including an 80.548717610-second native
stage under its unchanged 240-second limit, all 320 fixtures, 2,636 operations
and 16,066 native calls. Original tests, doctests, strict Clippy, formatting,
162 allocator controls and 68 integrity controls passed. The independent
full-evidence reader passed separately. The exact five-file candidate remains
a development overlay on 23c92; later hosted commit qualification is separate.
M05 rebuilding, 379 integrity controls and actual runtime groups also passed.
The merged native crypto source was freshly compared with a newly built original
Rust adapter: 17 tests, 45.840 seconds, zero skips and 32 unchanged inputs.

The [SLH module](src/crypto/SLH_DSA_SHA2_256S.md) performs the complete original
Pure empty-context SHA2-256s verification arithmetic, including every FORS,
WOTS+ and hypertree stage. The final two-method run uses the exact prepared
static OpenSSL 3.5.9 reference: 56.945 seconds, 300 native calls,
131 original observations, 30 provider-refusal controls and 211 unchanged
inputs. All 63 repository bindings match this integration candidate. This raw
key primitive does not provide roster/quorum authority or RootState application.

The [rowset owner](platform/state_import_rows/README.md) privately retains
complete source/target rows and immutable clones, computes full commitments
and Merkle roots, and erases the group on its last orderly release. The final
ROG run passed 11 controls, 134,286 native commands and 96 original cases in
29.520415273 seconds with all 40 source inputs unchanged. Original maximum
field sizes, 65,569-row streaming, real relocation, read-only inputs, lifetime
and an injected mremap ENOMEM are exercised. Independent review exposed and
closed a late-controller child-cleanup defect without extending the shared
three-second budget. Its separate real-child/synthetic-clock regression keeps
TIMEOUT and pending-reap observations explicit. Local ptrace-denied and original
harness failures remain retained. These handles do not establish finality,
verified checkpoint authority or the application state root.

The new tests are mandatory in the existing 28 disjoint CI groups; the original
20-minute job limit and provider preparation remain. Rowset success and failure
artifacts are retained independently of the strict component artifact roster.
All 66 inventory/partition/bootstrap controls pass on the final source in
54.567 seconds. Selected development archives have complete member
hashes but are explicitly not substitutes for full qualification archives.
The new commit's hosted checks, full Node integration, original W1 four-second
pressure gate, cross-target and research/model/retirement obligations remain.

### 2026-12-03: original root values, envelope codec and all six handoff phases

This candidate contains 436 registered native kernels, 112 native foundations
and 757 HIA source files. All 26 original packages remain, none is retired and
all nine whole-project gates remain OPEN. These counts describe source ownership,
not a completion percentage.

The existing RootStatement V3 owner now handles all five original actions,
including Normal's complete nested ReleaseIntent and Revoke's 1–6 ordered,
nonzero key identities. The new RootEnvelope V3 owner reuses that exact parser,
encodes and decodes all approval/possession vectors, preserves original error
ordering and computes the operation identity before publishing complete output.
The policy/intent/statement suites passed in 449.113 seconds; the envelope suite
passed 117 original observations, including 52 full canonical successes, against
both Direct and Selfhost in 164.240 seconds. Mathematical signature verification,
root authority and durable application remain separate integration requirements.

The held StateImport handoff reader now covers Cutover and RollbackReadiness in
addition to the first four phases, and validates records fenced from all six.
It binds the original agreement domain, full unsigned weights, ordered readiness
receipts and the complete install/readback chain. The final 16-input-bound run
passed in 130.516 seconds, including actual WAL movement and mutations whose
canonical digest was recomputed. Independent read-only review found no actionable
defect in the frozen Statement and handoff implementations.

The new native `fence_v0` owner performs the original five-bind revision/digest
CAS under `BEGIN IMMEDIATE`, actual changes-count check, COMMIT, WAL checkpoint,
file and parent-directory fsync, cold exact readback and final close before
publishing. Its 23 real scenarios passed in 124.995 seconds with all 29 selected
inputs unchanged. They include concurrent writers, held readers, actual SQLite
COMMIT I/O failure, real fsync EBADF and four SIGKILL cuts. Post-COMMIT failure
can leave a committed successor; the reader resolves that result and re-fencing
advances the revision again. Independent review found no actionable defect.
These process cuts do not claim physical power-loss durability or production
path custody. The other handoff transitions remain active implementation work.

The [development observations](qualification/terminal-handoff-root-codecs-development.json)
retain exact source identities and distinguish the persisted handoff log from
the root-suite tool-transcript observations, whose raw logs were not saved.
The component manifest adds only the envelope and fence's explicit includes;
all existing include entries and the other 15 handoff-read inputs remain identical.
All 29 inputs of the final fence run exactly match this integration candidate.
These finite results do not replace this candidate's fresh hosted qualification.

[CI partition commit f42149e](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f42149e040aa40da3edb470251f9658deb8a9801)
preserves all methods and the original 20-minute limits across 28 mandatory
same-source groups. Its merged partition controls passed all 43 methods.
[Dependency repair ba62a93](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/ba62a930cd40143008f9163767bff7db8e581ad1)
updates both current locks to curve25519-dalek 5.1.0 for RUSTSEC-2026-0620 while
retaining historical observations. Both frozen all-feature graphs pass all four
cargo-deny checks; 231 crypto tests, 292 current-source/refusal controls, four
committed SQLite/snapshot reference controls, strict crypto Clippy and workspace
formatting passed. The initial dirty-HEAD source refusal and the first virtual-
workspace fmt invocation without `--all` remain failed attempts; subsequent
committed-source checks and the correct complete formatting command passed.

Settlement's original 240-second native deadline and W1's separate four-second
confirmation requirement remain open. The former timed out in both original
runs; the latter still recorded baseline confirmation 1 and pressure confirmation
0. No component pass, security update or partition change reclassifies them.


### Published `2035751d`: NodePool passed; push Settlement and W1 remain open

The [PR HIA run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/45169657081)
passed all 68 jobs. The [push HIA run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/45169625877)
passed 67 of 68. Both passed all five native NodePool/replay lanes after the
seven affected images were rebound to the shared SHA source; independent
transport readback accepted all seven recorded groups on both events. This is a
scoped pass, not live Node integration or package retirement.

The [push Settlement job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/45169625877/job/137675438589)
hit the unchanged 240-second native deadline at 240.097 seconds and reaped the
child. Its [retained failure archive](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/45169625877/artifacts/14816368325)
contains 233 completed fixture rows out of 320; `receipt-chain-128` was the last
completed row. The next active fixture was not identified by this evidence.
The independent native reader did not run on this push. The same-head PR
Settlement job passed; its archive exceeded the download limit for independent
readback. That PR result does not supersede the push timeout.

The exact [W1 service run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/45169656827)
recorded confirmation in all four no-pressure suites and none of the four
pressure suites across the retained head and merge observations. Honest Submit
and issued History network reads succeeded; local work import did not meet the
original four-second confirmation gate. No production or retirement claim follows.

### Development regression before the `d5cba2bf` publication

All 30 selected merged State, Bench-report and shared-SHA methods passed in
376.938 seconds. The unchanged formal recording hooks observed 20 actual native
builds and 8,560 returned calls, with no missing starts/completions, skips or
provenance errors. The complete qualification source map was unchanged across
execution. The SHA-specific subprocess observers separately retain their full
backing-byte and trap comparisons; they are not falsely added to the shared
NativeModule call counter. The exact combined report SHA-256 is
`74ea821099f798d98a4dbc753f2787735cbb45a7302b67901732c677001713a8`.
All 33 partition, strict reader and workflow-bootstrap controls passed in
25.390 seconds. These finite development observations do not substitute for
the new committed-source hosted gates or complete state ownership.

An earlier local selection attempt was refused before any execution: the
schedule module contains two tests, while its third partial-word control lives
in the separate word-access module. The expected 30-method roster assertion
rejected the incomplete selection. The corrected explicit roster includes that
actual word-access method. The initial log is preserved as a pre-execution
selection refusal, with zero native calls, rather than a native test failure.

### Published 7638107: six component bundles and actual remaining failures

The [PR HIA run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/44746117952)
completed successfully. In the [push run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/44746090818),
all six component partitions and their combined reader passed. All seven official
ZIPs were downloaded and every member verified. An actual local rerun of the
strict combined reader accepted all 711 methods with disjoint complete coverage,
actual successful-job metadata, exact head/tree and unchanged source bindings.
The official reader ZIP is 38,048 bytes, SHA-256
`720eb566c4428255bdf2d4f6487397acec80e5b4197615af260b81478416f160`.
Its source-set digest is
`82d62e9a812569e0f5628630e2faf67b5b97433ab0f260c1126d0a5ef1ee4d79`.
This readback checks retained evidence; it does not reexecute runtime or
revalidate the original Rust build-event chain.

The push Settlement job reached the actual 240-second deadline at 240.108
seconds after 233 of 320 fixtures. Cleanup completed without errors; source
fences passed. The contemporaneous PR Settlement job passed. The larger 99bcfc1
and PR successful archives exceeded the download tool's size limit and were not
locally reread; their job success is not an independently verified native timing.
The downloaded push failure remains an actual failure, not a runner-acquisition
issue or a successful retry.

Both W1 head and prospective-merge service runs also actually failed. Their
original Cargo preparation succeeded and the same original ELF was executed.
Under the unchanged 0.25 CPU / 2 GiB / zero swap / 256 PID / four-second /
sixteen-worker contract, baseline confirmed one transaction and pressure
confirmed zero; the fresh test actually panicked. Both official 57-member
artifacts were downloaded and independently inspected. Invariants remaining
true do not satisfy the confirmation target. No service success, production
activation, package retirement or whole-project completion is claimed.

### Shared SHA-256 schedule and exact Settlement budget

The existing compressor now retains its sixteen-word rolling schedule in eight
packed native u64 values while writing the same complete backing schedule in the
same order. Short/alias-sensitive guarded cases retain the exact original
fallback body. Three formal methods passed 904 actual observations, comparing
complete backing bytes and traps, including partial stores and alias controls.
All 75 distinct dynamic compiler inputs covering 123 entries were admitted under
the unchanged limits. The largest composition is 8,188 of 8,192 operations.

The complete native Settlement phase passed in 206.720 seconds under the
original 240-second limit: 320 fixtures, 2,636 operations, 169 fee calls and zero
live owners. Independent readback checked 23,140 records, 16,066 native calls and
1,754 height observations. All 162 allocator controls, including 136 real
allocation failures and 256 owners across eight threads, passed with no leak or
invalid free; the independent allocator reader checked 2,058 calls and 1,922
frees. The exact new ELF is
`7e431f63e744c946a67edcc21540e78d7c783572c4b1f7cd19a90928e236f824`.
These focused results do not replace the final combined source's fresh original
Cargo/tests/strict Clippy/fmt and hosted whole-engine gates.

### Research state kernels and complete Bench report

Five state kernels now cover raw canonical values/hashes, sorted private indexes,
original snapshot graph admission, all seven command transitions, four resolution
decisions, normalized exports, references and seven getters. The raw value codec
does not invent admission checks. Restore retains the original distinction from
apply-time temporal/evidence validation. The transition continuation requires the
native signed-command verifier's actual result, preserves the old snapshot and
stages a candidate for the future opaque owner to publish atomically.

The latest separate formal observations passed five value methods (3,309 calls),
six graph methods (1,095 calls), six transition methods (811 calls) and three query
methods (773 calls). They include 465/463/151/422 respective original/native
comparisons and 2,844/167/49/252 respective ABI controls. Graph's first recorder
has stale schema/scope labels despite its correct six-method actual roster; the
raw record is retained and that defect is explicitly documented. The new merged
graph run uses the correct graph schema and complete six-method roster. The first
transition run failed on two test-fixture errors, both preserved and corrected
without changing production semantics. The current 30-method merged regression
binds the extended original adapter and changed shared SHA implementation.

Bench adds two finite kernels for integer/calendar text and complete ordered
stdout/persistence bytes. Seven methods passed 2,572 calls, 1,896 original integer
comparisons, 365 calendar comparisons, 167 metric comparisons, 42 original-main
runs, 21 native profile/report chains and seven actual persistence comparisons.
The original CLI/environment/clock/file/process boundaries are still being
implemented. State ownership, generic Serde, handoff and full Node integration
likewise remain open. No original package can be removed at this stage.


### Previous 7638107 combined development regression

The merged payload, signed-command, Authority, Bench-profile and relocated ACK
graph passed all 32 selected methods in 358.681 seconds. The unchanged formal
recording hooks observed nine actual native builds, 31,490 returned calls and
three expected native overflow traps. Every method started and finished, none
were skipped, all build provenance checks passed, and the complete qualification
source map was identical before and after execution. The separate 33 CI controls
also passed on this merged graph in 26.592 seconds. These are actual focused
development regressions; the new six-job hosted run and full-project gates
remain separate requirements.

### Published 99bcfc1: complete HIA workflow and Task qualification

All 67 jobs in the predecessor's
[HIA push workflow](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/44738516036)
completed successfully. This includes the complete Task Store and Settlement
gates, source/archive admission, all five original component partitions and
their independent combined reader, plus the dependent Work and typed-store gates.
The general execution took 759 seconds; the complete general job took 992 seconds.

The [combined component reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/44738516036/job/136305805301)
accepted all 682 predecessor methods with complete disjoint coverage. Its exact
36,227-byte official artifact 14631936025 was downloaded and independently read
in full; SHA-256 is
`80f39df9eff6de59e2219db0ef259a8a09f797c43136fb4e375ce6ca4f8aaa7b`.
The reader verifies retained evidence and source/head/run identities; it does
not reexecute native runtime or revalidate the Rust build event chain. These
successful results do not qualify the new uncommitted graph or retire a package.

The exact 99bcfc1 local complete Task gate also passed in 289.648 seconds.
The unchanged 180-second allocator phase completed in 55.803 seconds: all
112 controls, 96 actual allocation failures, zero remaining live allocations
or bytes, and zero invalid frees. It retained all 41 original tests, strict
Clippy/fmt, 1,390 records, 445 public cases, 413 method calls, 1,877 getter calls,
1,182 provider pairs, 143 allocation pairs, 46 provider-reader refusals and
37 independent whole-gate tamper refusals. The actual source fence was unchanged.

The earlier 2679895 Task build rejection was real: three dynamic compositions
exceeded the original 8,192-operation limit. Reusing the metadata writer's cursor
preserved all 648 writes and reduced the two policy units to 7,927 and 7,949
operations. All 75 distinct inputs from 123 dynamic entries and 5,220 actual
memory/trap comparisons passed. The prior failure remains a failure.

### Research payloads, signed commands and authority values

The [Research implementation](src/research_protocol/README.md) now contains all
seven typed payloads, complete SignedResearchCommandV1 canonical and signing
bytes, strict decoding, validation/error precedence, native Ed25519 signing and
verification, exact fingerprint/payload hashes and Authority identity/set values.
The existing payload's seven methods passed 6,968 original/native pairs and
20 ABI controls. The signed composition uses 118 functions, 7,858 operations and
935 blocks under the unchanged compiler limits.

Eight signed-command methods passed 5,045 original/native pairs, 87 ABI controls
and 154 independent hash observations in 203.408 seconds; the unchanged formal
recorder observed one actual build and 5,132 returned native calls. The corpus
includes malformed CBOR, signature/role/field precedence, dalek noncanonical-Y
behavior, output guards and 39 seed-lifetime controls. Every admitted signing
exit clears the complete declared private scratch prefix after output copying.
An independent review found and corrected an earlier early-error seed-retention
gap; the corrected source and native artifact have their own recorded identities.

The [authority value layer](src/research_protocol/AUTHORITY.md) implements the
original constructors, exact tuple ordering/validation, both canonical encoders
and both authorization methods. It preserves binary-search behavior for public
raw unvalidated sets. Five methods passed 590 actual original/native pairs and
180 ABI controls in 43.759 seconds, with one build and 770 returned calls. The
composition has 50 functions, 2,882 operations and 356 blocks. Generic Serde,
the full state owner/snapshot graph, handoff and Node integration remain open.

The first combined 14-method payload/signing run failed after 223.280 seconds:
the test selected an arbitrary JSON key and attempted to replace a Boolean with
an array, causing the original adapter to reject the test fixture before native
execution. The fixture now selects each variant's explicit primary field. That
failed run remains distinct from the subsequent complete successful eight-method
signed run. No production behavior was changed to accept the invalid fixture.

### Bench logarithms and complete derived profiles

Three additional HIA kernels provide binary64 logarithms, all 51 original
derived profile fields and complete four-decimal field values. They build on
the existing native workload, seven-strategy scheduler, repeat/digest owner,
12 environment-value parsers and decimal/fixed-format components.

Seven profile methods passed in 42.368 seconds with four recorded native builds,
14,745 recorded calls and three separately captured real overflow traps.
The logarithm corpus contains 6,560 positive finite MPFR comparisons and
17 actual Rust special-value comparisons. Of the finite cases, 6,559 retain
400-bit directed interval enclosures; 6,553 finish at 128-bit refinement and
six at 256 bits, with the exact `ln(1)` case separate. The numerical argument,
rounding assumptions and independently sourced hard-case bound are documented
in [LOGARITHM.md](src/bench/LOGARITHM.md); testing does not prove compiler correctness.

All 317 complete profiles compare 16,167 raw fields and their final formatted
text. Of these, 84 profiles use 42 actual scheduler runs; 20 retain the documented
reader-high-water correction differences and the independent conflict checks.
Current observations found no raw Rust logarithm/entropy bit difference in this
corpus, without claiming universal Rust libm correct rounding. An earlier
negative test put a maximum value in grouped-count rather than transaction-count;
the actual original succeeded, the assertion failed, and the test input was
corrected. The failed run is retained. Full CLI, OS environment/clock acquisition,
ordered report and persistence ownership remain open. See the
[Bench contract](src/bench/README.md) and [profile contract](src/bench/PROFILE.md).

### Recovery ACK value codec

The [ACK implementation](platform/peer_payload_recovery/README.md) covers the
original fixed 188-byte encode/decode/checksum/error-order contract and wiring
to existing native peer values. Its sole pure kernel lives at
`hia/src/peer_lease/recovery_ack.hepta`; the migration guard continues to reject
kernel declarations outside `hia/src`. The relocation preserves all source bytes.
Five methods passed in 17.787 seconds: two builds, 3,858 actual returned calls,
3,175 Rust comparisons, 1,313 independent hashes and 673 ABI controls.
An independent reread verified all 3,848 ACK and ten value observations and their
actual compiler, original Cargo, buffer and source evidence. The earlier observer
optimization-profile mismatch remains retained. Full ACK journal/recovery, wide
Body qualification and complete Peer/Node ownership remain open.

### Six-partition CI and retained failures

The complete `hia.tests.test_research_*` family now has its own partition, with
the same original 20-minute job limit and compiler/runtime bounds. The combined
reader requires six successful jobs, six strict bundles, fresh actual discovery
and exact nonoverlapping start/finish coverage. All old methods remain.
Thirty-three controls passed, including real six-ZIP transport and refusals for
a missing, overlapping, repeated or failed Research group, ten SHA-reader controls
and four bootstrap controls over all 50 blocks (200 actual child checks).
Bench profile and ACK observations have separate always-uploaded artifacts;
the general strict bundle retains its original 60-file contract.

The earlier Bench locked/offline build failure is preserved. The explicit locked
dependency fetch and retained Cargo diagnostics repaired it on published 99bcfc1.
The two cancelled macOS process-cleanup jobs had no acquired runner and no steps;
their recorded annotation reports hosted runner capacity failure. They are
NOT_RUN observations, not successful tests. Targeted retries retain the same job,
source and limits and require their own readback.

Published 2679895 Settlement passed its full hosted gate and archive reread.
Its 689,199,037-byte artifact still exceeds the retrieval tool's 536,870,912-byte
limit, so local full-member verification of that particular artifact is not
claimed. The separate local attempt failed the unchanged Unix socket test with
EPERM after 135 of 136 tests and never started native execution. Earlier Task
allocator, Settlement wall-time, Body maximum-extent and original four-second
service failures remain recorded with their actual sources. No later finite
component PASS changes those historical outcomes or closes the nine gates.

## Original package coverage

“Partial” means named method/kernel or finite owner coverage, including native
foundations described in the guide. It does not permit removal of the package.
The exact component-to-source mapping is machine checked in the migration inventory.

| Package | Owner | Current coverage | Retained responsibility |
| --- | --- | --- | --- |
| [trnm-types](../trillionnium/crates/trnm-types) | M00 | Partial: `types/request-status`, `types/transfer`, `types/transcript` | Shared task/identity/transcript/transaction data; delete consumption-consensus governance controls. |
| [trnm-executor](../trillionnium/crates/trnm-executor) | M06 | Partial: `executor/schedule`, `math/binary64` | Deterministic conflict scheduling independent of consensus. |
| [trnm-bench](../trillionnium/crates/trnm-bench) | M17 | Partial: `bench/workload`, `bench/digests`, `bench/repeat`, `bench/decimal`, `bench/environment`, `bench/format-fixed`, `bench/logarithm`, `bench/profile`, `bench/format-value` | Native workload, scheduling, configuration and exact text/numeric primitives; complete CLI/clock/report/persistence remains open. |
| [trnm-mempool](../trillionnium/crates/trnm-mempool) | M05 | Partial: `mempool/lane_quota`, `mempool/lane_owner` | Typed signed admission, nonce reservations and durable local-pool/Node handoff independent of BFT. |
| [trnm-worker-agent](../trillionnium/crates/trnm-worker-agent) | M10 | Partial: native audit/report and adapter value methods, bounded pipe collection and [original process identity](src/worker_agent/PROC_IDENTITY.md) | Complete child-process and descendant ownership, task workflow, durable adapter integration and package retirement remain open. |
| [trnm-oracle](../trillionnium/crates/trnm-oracle) | M11 | Partial: `oracle/values`, `oracle/serde-json` | Application evidence aggregation, not ledger quorum or voting. |
| [trnm-research-protocol](../trillionnium/crates/trnm-research-protocol) | M10 | Partial: `research-protocol/canonical`, `research-protocol/hash`, `research-protocol/external-key`, `research-protocol/payload`, `research-protocol/command`, `research-protocol/authority` | Contribution/evaluation/lineage contracts independent of ledger consensus. |
| [trnm-protocol](../trillionnium/crates/trnm-protocol) | M00 | Partial: `protocol/id`, `protocol/hash`, `protocol/pnh1` (grammar), `protocol/pnh1-encode` (non-live fixed wire encoder), `protocol/pgh2`, `protocol/ilf2`, `protocol/ilf3`, `crypto/pon_hash`, `protocol/pnx1`, `protocol/state-root`, `protocol/state-root-compact` | Canonical transaction/fee contracts and explicitly selected bounded ILF2/tag23 and ILF3/tag24 witness codecs; complete ILM2/ILM3 decoding and actual parent loading belong to M06; no admission authority. |
| [trnm-peer-lease](../trillionnium/crates/trnm-peer-lease) | M04 | Partial: `peer-lease/values`, `peer-payload-recovery/ack-codec` | Cross-process scope/generation fencing, append-only replay and bounded Unix transport. |
| [trnm-data-availability](../trillionnium/crates/trnm-data-availability) | M09 | Partial: `data-availability/rs46`, `data-availability/cache-capacity`, [TCM1 manifest, indexed metadata and scoped equality](src/data_availability/CELL_MANIFEST.md), [TCR1 declared release metadata](src/data_availability/CELL_RELEASE_MANIFEST.md), [TCD1 declared dependency closure](src/data_availability/CELL_DEPENDENCY_CLOSURE.md), [TCD1/TCM1 declared metadata equality](src/data_availability/CELL_CLOSURE_MANIFEST_RELATION.md), [TMR1 declared model release metadata](src/data_availability/CELL_MODEL_RELEASE_ROOT.md), [TMT1 declared tensor metadata](src/data_availability/CELL_TENSOR_CONTRACT.md), [TMA1 declared tensor plan binding](src/data_availability/CELL_TENSOR_MODEL_MANIFEST.md) | Signed storage responsibility and retention plus a separate TCM1/TCQ1/TCS1 configured-peer cell byte cache with pinned identity, bounded TCP repair and complete no-replace materialization; no block consensus or model-use authority. |
| [trnm-task-kernel](../trillionnium/crates/trnm-task-kernel) | M10 | Partial: `platform/task-kernel-main-store` | Task/lease/capability/escrow local kernel; monotonic local sequence is not chain finality. |
| [trnm-mvcc-fee](../trillionnium/crates/trnm-mvcc-fee) | M06 | Partial: `state/json_string`, `state/json_value`, `codec/json_primitives`, `codec/json-number`, `codec/json-value-wire`, `codec/json-value-encode`, [ILM2/ILM3 value codec](src/state/INTEGER_MODEL_CODEC.md), [model materialization and bounded one-call snapshot load](src/state/INTEGER_MODEL_MATERIAL.md) | Deterministic ordered execution, fee deltas, checked derived commitments, explicit revision12 mandatory-capacity continuity, revision13 native model evidence, revision14 composition and revision16 bounded base/router/expert/mask updates with optional owner-pinned pre-genesis task windows; State publication remains with the Node owner. |
| [trnm-service-settlement](../trillionnium/crates/trnm-service-settlement) | M12 | Partial: `platform/service-settlement-engine` | Bilateral usage/escrow conservation; no consumption-derived voting power. |
| [trnm-control-plane](../trillionnium/crates/trnm-control-plane) | M16 | Partial: `control-plane/core`, `control-plane/registry`, `control-plane/local-guard` | Observer/planner/guard only; does not grant consensus authority. |
| [trnm-state-import](../trillionnium/crates/trnm-state-import) | M13 | Partial: export/delta commitments and validation, private row-stream and SQLite snapshot owners, checked write and handoff transitions | Full public API, durable Node handoff, original fault/transaction acceptance and package retirement remain open. |
| [trnm-release-bundle](../trillionnium/crates/trnm-release-bundle) | M15 | Partial: RAC1/CCH1 framing, raw-artifact SHA-256, SHA-512 transcript bootstrap, [held-descriptor check-only policy](src/release_bundle/FILE_DESCRIPTOR.md), [ExactSourceV0](src/release_bundle/EXACT_SOURCE.md), [pure release bundle binding](src/release_bundle/BUNDLE_BINDING.md), [bounded V0 SBOM validation, required-key coverage and digest](src/release_bundle/SBOM_ADMISSION.md), [bounded V0 artifact set](src/release_bundle/ARTIFACT_SET_DIGEST.md), [bounded V0 builder provenance](src/release_bundle/BUILDER_PROVENANCE.md), [one native bounded unsigned V0 candidate](src/release_bundle/UNSIGNED_CANDIDATE.md), [V1 signing bytes, stable role identity, V0 bridge locator and individual public signature observations](src/release_bundle/PQ_SIGNING.md), [bounded real V1 shadow quorum](src/release_bundle/PQ_QUORUM.md), [pure post-callback state and frontier checks](src/release_bundle/PQ_BUNDLE_STATE.md), [bounded shadow checkpoint proposal](src/release_bundle/PQ_BUNDLE_CHECKPOINT.md), and [native callback-phase quorum and staged bundle differential](src/release_bundle/PQ_BUNDLE_CALLBACK.md) | Production source observation, authoritative required-roster derivation, large-roster handling, actual builder and artifact attestation, custody, signed bundle and release authority remain with the original owner. |
| [trnm-checkpoint-store](../trillionnium/crates/trnm-checkpoint-store) | M03 | Partial: native `platform/checkpoint-store` authority, CLI, Unix client/daemon and separate ledger | Full original methods and finite recovery qualified; Node.db integration, cross-target acceptance and dependency retirement remain open. |
| [trnm-checkpoint-types](../trillionnium/crates/trnm-checkpoint-types) | M03 | Partial: `checkpoint/value_v2` | Extract canonical checkpoint/CAS record; remove safety-vote and validator types. |
| [trnm-crypto-primitives](../trillionnium/crates/trnm-crypto-primitives) | M01 | Partial: `work/encoding`, `work/field`, `work/matrix`, `work/verify`, `crypto/sha256`, `crypto/sha256_arena`, `crypto/sha512_arena`, `crypto/ed25519_group`, `crypto/ed25519_verify`, `crypto/sha256_stream`, `crypto/ed25519-sign`, `crypto/sha512-stream`, `crypto/keccak-stream`, `crypto/ml-dsa-poly` | Strict identity and exact experimental W1 verification, optimized production kernel plus scalar reference and structural producer comparisons; no work-hardness qualification. |
| [trnm-verification-profiles](../trillionnium/crates/trnm-verification-profiles) | M11 | Partial: `verification/closed_round`, [profile registry](src/verification/PROFILE_REGISTRY.md), [statement preflight](src/verification/STATEMENT_PREFLIGHT.md), [challenge record](src/verification/CHALLENGE_RECORD.md), [challenge book](src/verification/CHALLENGE_BOOK.md), [integer-linear context](src/verification/INTEGER_LINEAR_CONTEXT.md), [normal report](src/verification/INTEGER_LINEAR_NORMAL.md), [complete integer BA and fingerprint verification](src/verification/INTEGER_LINEAR_VERIFY.md), and the private native checked comparator | Complete authoritative caller integration and package retirement remain open. Finite native verification does not establish model-parent authority or general functional equivalence. |
| [trnm-transport](../trillionnium/crates/trnm-transport) | M04 | Partial: `transport/replay` | Extract generation-bound authenticated frame admission; delete pacemaker and node scaffold. |
| [trnm-audit-events](../trillionnium/crates/trnm-audit-events) | M17 | Partial: `audit/event` | Consumer integration and dependency retirement remain open; the value has no consensus or durable authority. |
| [trnm-governance-guard](../trillionnium/crates/trnm-governance-guard) | M01 | Partial: `governance/guard` | Local proposal/timelock, role separation and optimistic version checks; no network governance authority. |
| [trnm-escrow-vault](../trillionnium/crates/trnm-escrow-vault) | M12 | Partial: `escrow/vault` | Pure in-memory escrow conservation reference; no second production ledger or durability claim. |
| [trnm-pon-node](../trillionnium/crates/trnm-pon-node) | M15 | Partial: `transport/authenticated_request`, `codec/json-number`, `codec/json-value-wire`, `codec/json-value-encode`, `transport/authenticated-response`, `transport/signed-response`, `node/settings-development`, `consensus/work`, `mempool/raw-bindings-owner` | Native development composition with a single branch/replay/outbox SQLite owner, explicit maintenance choice, bounded public entrypoints, typed local error identity, checked history projections, explicit revision16 model/task-window CLI context binding, and optional fresh PQ transport-only ownership; account/task/install authorization is not PQ-migrated and no publicly qualified deployment is claimed. |
| [trnm-sqlite-io-boundary](../trillionnium/crates/trnm-sqlite-io-boundary) | M15 | Partial: lifecycle/replay and typed evidence kernels, real VFS receipt folding, physical WAL observations, owned last-close and stat-bound replay | Complete SQLite/VFS owner integration and package retirement remain open. These bounded observations add no consensus or deployment authority. |

## Whole-project acceptance gates

| Gate | Remaining required result | State |
| --- | --- | --- |
| `system-io` | HIA v8 general filesystem/network/process syscall and host capability boundary | **OPEN** |
| `persistent-node` | single durable Node owner, SQLite semantics, crash cuts, rollback floor and reorg | **OPEN** |
| `cryptography` | complete PQ signatures, authenticated TLS/identity and signature-domain parity | **OPEN** |
| `node-integration` | full transaction/application flow, mempool, cancellation, private authority types and end-to-end use | **OPEN** |
| `service-budget` | original 0.25 CPU / 2 GiB / zero-swap / 256 PID / 4-second / 16-request acceptance | **OPEN** |
| `cross-target` | original architecture/OS support and exact artifact qualification | **OPEN** |
| `model-loop` | actual train, independent evaluation, Adopt/NoUpdate, subsequent task and cold recovery | **OPEN** |
| `consensus-research` | original work-cost, public consensus, STARK/QROM and economic qualification | **OPEN** |
| `retirement` | equivalent complete replacement of all 26 retained Rust packages and their indispensable tools | **OPEN** |

The current held-disk Node/M05 owner constructs private State, consumes typed
requests through actual PNX1/SHA/Ed25519 admission and now implements private
Some/CheckedApply snapshots. Complete live successor authentication, expected
root acceptance, durable Node.db COMMIT, crash/reorg/rollback-floor/replay/outbox/ACK
ownership and the same request's deadline, Paid account and Host permit remain.
An isolated buffer codec, successful root computation or private fixture result
cannot stand in for these capabilities.

The original Node directly owns `rusqlite::Connection` in `Node.db`.
`TransactionScope` records SQLite operation boundaries; the optional
`OwnedConnection` wrapper is not the Node owner. The existing fresh-format native
store and Genesis owner do not implement all of the original SQLite semantics.
PQ signatures, TLS/identity, every Config/profile, original architecture/OS
support, the real independent model loop and consensus research qualifications
also remain mandatory.

## Observed service failure

The initial branch's exact-source
[required baseline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/44338859069)
failed `CONFIRMATION_TARGET` on both x64 and arm64 despite successful individual
native test processes. Both no-attack phases confirmed 1/1 request (about 1.387 s
on x64 and 1.887 s on arm64). Under the original 16-worker pressure and four-second
limit, both confirmed **0/1**. Both retained 7/7 submit acknowledgements; timely
replay was 6/7 on x64 and 5/6 on arm64. No final Host error was reported.
These are actual business failures, not missing-test syntax errors. Submission
acknowledgement does not establish inclusion or confirmation.

The original limits remain 0.25 CPU, 2 GiB memory, zero swap, 256 PIDs, four
seconds and 16 competing requests/workers, with the separate original lifetime
obligations. No timeout, roster, target or refusal classification has been
relaxed. Earlier `PUBLIC_REQUEST_DEADLINE`, history/lifetime and research HOLD
observations retain their own exact sources in the historical audit and current
qualification records.

The later exact `180c642` baseline retained the same failure. Four complete
GitHub artifact ZIPs and all their members were rehashed locally and in the
retained operator copy; the [continuation record](qualification/continuation-development.json)
binds their original identities. All four reported only `CONFIRMATION_TARGET`;
all named original tests and format checks passed. Every pressure phase still
acknowledged 7/7 submissions but confirmed 0/1 within the original window.

| Exact 180 lane | No-attack confirmation latency | Pressure independent replay | Pressure confirmation |
| --- | --- | --- | --- |
| arm64 cost | 1.811797494 s | 6/6 attempts; only six of seven history pages fetched | 0/1 |
| x64 cost | 3.214078118 s | 1/2; one failed or late | 0/1 |
| head protocol | 3.305055181 s | 1/2; one failed or late | 0/1 |
| prospective-merge protocol | 3.197675740 s | 1/2; one failed or late | 0/1 |

The latter three pressure records contain `PUBLIC_REQUEST_DEADLINE`. The
prospective merge is `7372dcef55cf984d071c46307b205355dee68c29` with the same
`8dfb0cad23a556efbbef04061ba8563d2dfe1787` tested tree. These failures remain
separate from the earlier branch observations above.

## Toolchain and evidence boundary

The pinned HIA source is `f33d8da316de8fdf27b504371f1a5310997ff548`.
The self-hosted native compiler SHA-256 is
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
The actual bootstrap reproduced that compiler. The retained
[cold binding](qualification/compiler-binding.json) has its own complete
execution and cleanup budgets; this continuation did not rerun the whole cold
gate. The original Rust references use the repository's pinned Rust 1.95.0.
The unchanged `trnm-types` all-targets run passed all 283 tests in 20 test
binaries, with no ignored or filtered tests.

Core v8 has a closed arithmetic/buffer/resource opcode set and internal calls.
The Linux adapters are emitted native code that performs real syscalls around
HIA policies; they are not a general portable HIA filesystem/network/process
API. GNU ld links machine objects. No failure switches silently to a host-language
implementation, and a compiler fixed point is not Node or cryptographic qualification.

## Repository consolidation and retirement

The exact initial branch tree contained 41,020 tracked entries. The complete
Git-blob duplicate scan found 2,187 duplicate groups with 11,904 redundant paths,
mostly historical evidence copies. It found no duplicate blob group containing
more than one active file under `hia/src`, `hia/platform`, `hia/storage` or
`trillionnium/crates`. Similar names are not evidence of redundant semantics.

This audit now keeps one current coverage/decision page; the superseded running
commentary is preserved at the immutable history link above. New implementation
files have one canonical owner and explicit shared-function composition. The
owner-cleared root README contract remains intact; `hia/README.md` is the native
entry point. There is no second final implementation directory.

The prior cleanup removed 1,622 current-tree archive copies totaling
1,628,294,407 original bytes through exact historical-object resolvers. Its
original denominator checks, eight archive indexes and failure records remain
in the historical audit and retained files. Other evidence is still consumed
by exact corpus readers and Rust `include_str!` inputs. It must be migrated to
an equally strict historical resolver before removing current-tree bytes.
Failed observations are not disposable intermediate implementations.

Whole-package deletion remains blocked by actual missing behavior and failed
original acceptance. Retirement requires the complete replacement, every
necessary consumer integrated, full original tests and service gates passed,
exact committed-source provenance and no remaining runtime dependency on the
old package. Python build/readback tooling and Rust differential references also
require an explicit final disposition before claiming an entirely HIA-native set.
