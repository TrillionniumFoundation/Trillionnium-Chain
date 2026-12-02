# Original four-second control: readiness and physical arbitration

This read-only stage identifies what a useful next native observation would
actually require. It starts at published source
`62d4fdd31df9e19d9801d988c469eb517b12cf57`. No Node compilation, native test,
pressure scenario, parent provisioning, quota change or scheduler implementation
was performed. The original four-second service target remains OPEN.

## Two different native test owners

The newly published PQ failure supplement is loaded through `#[cfg(test)] mod
combined_tests` in
[store/pq_rollback_witness.rs](../../trillionnium/crates/trnm-pon-node/src/store/pq_rollback_witness.rs).
Its independent witness fixture uses the Node library-test executable. The
original four-second control is the separate integration target
[public_v3_from_zero.rs](../../trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs),
which consumes the ordinary Node library. Running that integration target does
not exercise the new PQ test-only observer. It can evaluate the inherited queue
change and service behavior, but cannot qualify the PQ child/file/Process owner.

The exact control is
`from_zero_signed_business_reports_confirmation_in_original_pressure_window_against_same_packet_baseline`.
It constructs sixteen independent false candidates, each with the original
4,096-attempt search bound, then mines seven honest blocks. It executes both the
attack-free baseline and sixteen-worker pressure phase using that same honest
packet sequence. Both original windows are 4,000 ms; pressured workers retain
the 1,024-call cap. Fresh verifier and receiver Nodes are created for each phase.
The independent verifier retains its original cold accounting owner.

The native test asserts protocol/accounting invariants. Its **exit code zero does
not establish the finite business target**. The original
[validate_confirmation_report](../../scripts/ci/run_from_zero_native.py) must
also accept `finite_target_met`, `invariant_target_met`, the identical packet
sequence, all timing/ownership fields and the unchanged false qualification
flags. The report is retained even when the finite target fails. An isolated
execution of this one control must not be labelled completion of the original
five-test runner or whole required CI lane.

## What the bounded host inspection established

[OBSERVATION.json](OBSERVATION.json) contains the actual read-only probes and
their durable job identities. Both new desktop probe jobs ultimately returned
`succeeded`, exit zero. An intermediate status-read connection failure was not
a native test outcome. No pre-existing unknown job was restarted or cancelled.

| Host / observation | Consequence |
| --- | --- |
| Mac: macOS 26.6.2, arm64 | It cannot supply the unchanged Linux cgroup parent and calling-thread CPU contract. Its small Rust component cache is not a Linux Node qualification cache. |
| Desktop: Linux 7.0.0-43-generic, x86_64 | A Linux host is available; the observed kernel string alone is not used here as a newly invented rejection condition. |
| Desktop `CARGO_TARGET_DIR` unset in this operator process | This does not prove other jobs have no explicit target directory. |
| Nine direct candidate source roots and five conventional/explicit target roots examined | No current Node library, Node libtest or `public_v3_from_zero` binary was found in the checked profiles. A second probe also examined immediate native target-triple subdirectories. This is a bounded search, not a claim about the entire machine. |
| `/sys/fs/cgroup/trnmponpublic.slice` absent | The original required physical parent is currently missing; no matching parent limits or ownership receipt can be inferred. |
| `chain-confirmation-target-20261125/.rustc_info.json` retained | It records Rust 1.95.0, x86_64 Linux, LLVM 22.1.2. Compiler metadata does not imply current compiled Node objects still exist. |

The complete compiler-cache metadata is retained in
[DESKTOP_RUSTC_CACHE_INFO.json](DESKTOP_RUSTC_CACHE_INFO.json). The first 4,096 bytes
of an older `node-all-lib.log` are retained in
[DESKTOP_OLD_NODE_LOG_PREFIX.txt](DESKTOP_OLD_NODE_LOG_PREFIX.txt); its source file
was 2,715,304 bytes. This prefix reports five local crates being compiled,
including Node, with a **historical 10m 01s release build**, followed by 1,582
library tests. It records the old executable path, which the present bounded
cache inspection did not find. The recorded prefix hash is a range hash, not the
hash of that complete old log. That old duration is neither a prediction for a
fresh build nor evidence that a current build can finish in seconds.

The [actual Host observer](../../scripts/ci/public_host_ci_observation.py)
requires a root-owned fixed parent and exact limits:

| Limit | Original value |
| --- | --- |
| `cpu.max` | `25000 100000` |
| `cpu.max.burst` | `0` |
| `memory.max` | `2147483648` |
| `memory.swap.max` | `0` |
| `pids.max` | `256` |

It also checks the installed unit bytes, boot identity, actual service membership
and unprivileged process state. The hosted fixture
[lease owner](../../scripts/ci/public_fixture_host_lease.py) binds a real CI job,
source observation and root-sealed original provisioning. Setting CI environment
variables locally would not create those facts. No hosted receipt is synthesized
here. A separate genuinely provisioned local observation would need its own
honest host identity and could not impersonate that hosted CI execution.

The reviewed native entrypoints do not add a literal Linux 7.2 version check.
Requirements for a proposed new syscall must be considered separately; a kernel
version is not used as a substitute for checking the current actual owner.

## Smallest useful future native observation

The present host/cache evidence does not justify launching a supposedly cheap
one-file native rebuild. Before such an observation becomes concrete, the
correct Linux Rust 1.95.0 release graph, features, flags, dependency checksums,
current source and target-cache ownership must be established. No cache lock or
another task's live build may be adopted. The native fixture also needs an
actually owned original physical parent; it cannot borrow an unrelated running
service's parent or a different quota to obtain a green result.

After those conditions are independently met, the smallest runtime observation
is the unchanged exact-named integration control, followed by its original
confirmation-report validator. Use a freshly selected Cargo compiler-artifact
path, retain executable hashes before/after, stdout/stderr, the full report,
source identities and actual parent observations. Do not execute an archived
binary as if it tested changed source. The original build command is:

```sh
cargo test --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test public_v3_from_zero --no-run --message-format=json
```

The original native runner allows 900 seconds for this build and 90 seconds per
exact test process. These are existing **ceilings**, not predictions and not a
request to spend them now. The two four-second windows alone occupy about eight
seconds when both complete; fresh candidate construction, seven-block mining,
startup, original waits, cleanup and report work add to that. A four-second
assertion is not a four-second experiment budget. No warmup delay is invented:
the receiver's two-second quantity is logical **CPU credit**, not two seconds of
required wall-clock warmup.

Current disposition: **do not start a native build or pressure run on the basis
of this inspection**. Compiler metadata, old logs and the prior failed artifact
are insufficient to promise a small incremental build or valid host execution.
The historical artifacts and their failures remain preserved.

## Independent credit is not a physical reservation

The actual scalar owner is
[scalar_cpu.rs](../../trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs).
Its `CpuFlow::snapshot` checks, for each account i, the exact accounting identity

`stored_credit_i = initial_credit_i + credited_refill_i - paid_cpu_i - settlement_discard_i - booked_reservation_i - termination_reserve_i`.

Here paid CPU is live debits plus settlement residuals. Actual credited refill
already excludes discarded refill, so adding discarded refill again would be a
mistake. Booked principal must also equal the in-flight count times the original
100,000,000 ns start reserve. A clone shares this account; it does not create
another balance. The receiver's initial ordinary credit is 2,000,000,000 CPU ns;
the independent remote-History account starts at zero. Each account's original
refill rate is 250,000,000 CPU ns per wall second.

The [Node owner](../../trillionnium/crates/trnm-pon-node/src/store/operator_continuous_owner.rs)
constructs that cold History account only when first needed and checks durable
unclean-epoch state before doing so. Preserving `initial_credit=0` is not enough:
moving construction earlier would let it accrue time credit before the original
first-use point. With no other debt or spend, a genuinely fresh zero account
needs at least 400 ms to earn its first 100 ms CPU reserve. A shared physical
arbiter must preserve that creation time, account identity, debt and one-time
reservation semantics, as well as the zero initial balance.

Two independent accounts each refilling at 0.25 CPU-s/s do not grant their host
0.50 CPU-s/s of actual execution. They constrain authorizations in separate
logical scopes. The one parent still constrains their aggregate physical work,
along with client threads, observer work and other co-resident work. Joining the
verifier to the receiver's already funded account would change the accounting
contract; it is not a physical scheduling fix.

The Linux [CFS bandwidth documentation](https://docs.kernel.org/scheduler/sched-bwc.html)
defines the quota as a maximum and explains parent throttling and CPU-local
runtime carry. The [cgroup v2 CPU interface](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu)
likewise describes a ceiling. Neither makes `q * deadline` a service guarantee
for one particular request. The existing
[capacity evidence](../host-capacity-boundary-20261202-17dd/README.md) therefore
retains the distinction between an ideal period model, measured intervals and
an unproved real lower bound on available service.

## What a physical arbiter would have to establish

A candidate interface would preserve local `ServiceMutationCpuDomain` as the
existing eligibility/debt owner and add a separate physical dispatch owner for
the already checked parent. A physical turn would not return, clone or mint
logical credit, and would not establish model usefulness or task authority.
Parent identity must come from the existing checked native owner, never a
caller-selected parent string. Shared scheduling state cannot cache a previous
Host acceptance verdict across required native boundaries.

The following are necessary implementation conditions, not an implemented or
qualified scheduler:

1. **Conserved eligibility.** Both the original local reserve and physical
   dispatch conditions must hold before native work. Waiting keeps the same
   account, operation, original absolute deadline and cancellation state. A
   cancellation does not create another start reservation or refund work twice.
2. **Bounded, identity-independent admission.** All requests in a defined class
   follow the same queue policy. Fairness cannot depend on an honest-test label,
   an attack label, or a newly claimed peer/account identity. Cloning or opening
   another handle cannot mint extra scheduling weight. Capacity remains finite.
3. **Lock-safe waiting.** No parent turn wait may suspend under a shared Node
   writer, request registry lock or logical budget mutex. The existing History
   owner already refuses waits under its Node mutex and allows a paid exclusive
   continuation to wait under its original fences. An added global arbiter must
   compose with those rules, not insert a sleep inside the writer.
4. **Bounded native turns.** The largest non-preemptible phase and scoped worker
   CPU must be accounted for. Every existing W1 boundary still performs its
   required Host and deadline checks. A turn cannot be declared released while
   children may still execute; unknown accounting cannot become zero cost or a
   fresh grant. Establishing a finite turn bound is separate from using a queue.
5. **Complete physical scope.** The original sixteen client threads, framing,
   read clients and observers also use the physical parent. An arbiter limited
   to the two Node CPU accounts cannot guarantee a service share against work
   that never enters it. Removing those actors from the parent or rewriting the
   pressure clients would change the original experiment.

The concrete existing entrypoints to review are `ServiceMutationCpuDomain::begin`,
`LiveRequestCpu::observe_with_control`, the History
`history_prepare_writer` / `history_checkpoint` boundary, and the public
[enqueue/worker owner](../../trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs).
`history_import::Control::check` checks time both before and after the fresh
resource observation; that final check must remain. Its
[source](../../trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs)
also distinguishes exclusive and shared Node ownership. These are real
composition points, not evidence that one new semaphore solves the target.

## Conditional progress bound and its missing premise

Suppose a future scheduler has k fixed eligible groups, bounded native quanta
`b_j`, bounded dispatch overhead h, and no unregistered parent CPU consumers.
Round-robin dispatch can then bound CPU work ahead of an eligible group's next
turn by at most the current non-preemptible remainder plus the other groups'
quanta and overhead. This is a conditional CPU-order bound.

Turning it into a wall-time bound additionally needs a genuine lower service
curve `beta(delta)` for the physical parent. One must find a delta for which
`beta(delta)` covers that queued CPU plus the selected group's required work,
and also budget blocking I/O and other non-CPU waits. `cpu.max=25000 100000`
supplies an upper limit; it does not supply that lower service curve. Without
that premise, fair logical dispatch still cannot prove the four-second target.

The old 1.100 CPU-s calculation remains a **conditional replacement example**:
it combines a measured pressure subset with baseline replay cost. It is not a
universal lower bound on every implementation or schedule. A local reduction in
Full-queue retries also need not reduce total physical demand by the same amount:
faster replies can let the unchanged pressure clients issue more calls. Native
service improvement requires the original combined observation.

This stage therefore adds no speculative scheduler or runtime policy change.
It closes the readiness ambiguity and states the missing physical scheduling
premises precisely. The source identities and read-only limits are recorded in
[SOURCE_MAP.json](SOURCE_MAP.json); no existing gate, source roster or failure
artifact is changed.
