# Committed Log Worker qualification: 2fdac8d

This record accepts the scoped Log/Ack/TaskLock consumer observations below for
implementation commit `2fdac8da6ba6264e6e241144d6ef9e585db93a94`.
The source, execution and publication records identify that exact commit.
The evidence-only successor changes qualification records; it leaves the
qualified implementation bytes unchanged. Whole-Worker replacement, retirement,
PQ acceptance and production activation remain unqualified.

## Immutable identities

| Binding | Exact value |
| --- | --- |
| Implementation commit | 2fdac8da6ba6264e6e241144d6ef9e585db93a94 |
| Parent | 8fb3d5061bf340658e500b7bdf239e3948d4255e |
| Complete Git tree | c3578b6e2e1aa7e6ce86a01aae61ba7c7a8bc532 |
| Rust workspace tree | fe587bf877c2ef4cde40d7470fce4eea0964fcda |
| Original execution oracle | 906e6320803fc3218f0f3b87de4d1c714873b2c4 |
| Original Rust oracle tree | 738781c06b435f19267409b39bbda6eefcc90ca3 |
| HIA compiler source | f33d8da316de8fdf27b504371f1a5310997ff548 |
| Independently bootstrapped native compiler SHA256 | 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54 |
| Rust compiler | 1.95.0, x86_64-unknown-linux-gnu |
| Cargo.lock | 42,397 bytes; 6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f |

The raw Rust tools are selected directly from the installed 1.95.0 toolchain.
The new isolated Linux checkout and its fresh runtime target are separate from
the original development checkout and the later Clippy target. Source checks
run before and after the complete observations.

## Complete original Worker gate

The unchanged entry `hia.tests.check_worker_log_append_consumer` completed
57 commands in 173.829 seconds; the outer durable process recorded 174.158
seconds and exit 0. Five configurations were built. These four executed their
complete unit and integration rosters:

| Executed configuration | Worker unit tests | Flush integration | Private stdio integration |
| --- | ---: | ---: | ---: |
| default | 390/390 | 5/5 | 5/5 |
| Ack selfhost | 399/399 | 5/5 | 5/5 |
| Log and Ack selfhost | 399/399 | 5/5 | 5/5 |
| Log, Ack and TaskLock selfhost | 404/404 | 5/5 | 5/5 |

Every executed roster has zero failures, ignored or filtered tests. All 383
original unit tests remain. The default roster adds seven common Log tests;
selected Ack adds nine tests and selected TaskLock adds five. The original
feature-unselected configuration is built and listed (390 unit tests and both
five-test integrations), with execution recorded as null. It is not counted
among the four executed configurations.

All 15 canonical actual-flush branch observations agree across the four
executed configurations. The gate also passes all three decoder tests and ten
profile/source/archive/layout refusal controls. Original test functions,
selectors and inner process deadlines are unchanged.

The fresh component bridge completes all 54 comparison groups and all 12
tests. Its retained comparison categories contain 116 ordinary requests, 42
private-observer refusals, 35 filesystem pairs and 17 capacity/ordering pairs.
The component bridge retains its own narrow claim; the complete Worker gate
separately supplies actual flush execution and all original rosters.

The consumer's 556 source inputs are byte-identical before and after execution.
Each source observation is 98,626 bytes with SHA256
`b96791a0a9615fb644b559eada6ad99dbd9aabfbf1253e7e2fd63f306c8d8483`.

## Complete source and build checks

The exact committed checkout passes the original complete source verifier
before and after validation, all 13 strict frozen-oracle boundary controls,
all 43 original source-integrity controls, repository links, PQ research
consistency, distributed-source inventory and migration consistency.

Both locked dependency graphs are complete: 185 packages/nodes for default
and 190 packages/nodes for all features, with 28 workspace members in each.
The full raw metadata is retained; no no-dependencies shortcut is used.
Formatting and the following full-workspace gate pass:

```text
cargo clippy --workspace --all-targets --all-features --locked -j 2 --target-dir <independent-target> -- -D warnings
```

Strict Clippy completes in 65.923 seconds using the previously verified
dependency cache in a target separate from the fresh runtime target. Cargo.lock
is unchanged, and the complete checkout is clean after validation. The source
report SHA256 is
`ed82d9442a9a5a79994c4c374aad2a447e79d4fb7f496eedc60e5e292fc5946e`.

## Historical failures and the separate successful execution

The [earlier Log observation record](../worker-log-append-consumer-20261212/README.md)
retains its local output-checker failure, interrupted bridge observation and
incomplete full-Worker attempt. Their raw outcomes remain unchanged.

The first remote launch also remains UNKNOWN. The complete controller
observation and retirement response are retained. Retirement establishes a
future-launch fence only; it does not prove that the historical unknown launch
succeeded, failed or never executed. A separate recovery invocation records its
own exclusive admission, original create-only output directory, complete gate
result and successful durable terminal receipt:

| Record | Exact identity |
| --- | --- |
| Successful recovery job | 1a26d634dd4-10ced-10e4f |
| Complete runtime result | 652,413 bytes; 251bc153d13a1c37a817c2b09ef32bdfa6f880935d9aabef761169b06bb4918d |
| Fresh bridge result | 182,865 bytes; 3feca6d305d0789b10326213e6bf8ef966f67ca1a2a4c80ac8af8009013f57c6 |
| Complete command inventory | 78,976 bytes; d8358ad0a9513c214f15f76eb7beedab1d80347231c3dc14c44351f5334dc610 |
| Initial unknown and retirement raw | 13,994 bytes; 98e321abe1bb051f1ef1ca01d3b5949d69c60e66089f83318545c71d94950d76 |
| Recovery admission | 276 bytes; 0e51170197f32a26b19495eba0d525fb981daacd071588c54a4a82fa7fbc5d89 |
| Outer launch result | 437 bytes; 36b67656ff73dfff3a6adcf8e71384e06db96388110b4ac9c9c9191959d4b337 |

The independent compact [runtime readback](runtime-readback.json) contains
the per-profile counts and source/result hashes. Original raw streams remain
inside the runtime archive, including the initial unknown and future-launch
fence. The original denied automatic-submission ptrace observation is not
repeated or converted into this ordinary own-child observation.

The F04 parent archive retains the original Log suite's first setup failure:
its old helper selected a Rust shim from PATH and rejected the tool identity
before executing the six tests. Selecting the already installed raw fixed
Rust/Cargo pair on the same host allows the unchanged original six-test suite
to complete in 104.092 seconds. The 16 C/C++ consumer executions, full source
checks and ordinary F04 publication are retained with both observations.

The 8fb parent archive retains the first validation driver's incorrect module
invocation of the original source test script; that invocation fails at import
before its controls execute. A later invocation uses the unchanged original
script entry and passes all 43 controls. All 13 new real-Git boundary controls,
complete source fences and the actual local original-owner replay pass.
The replay executes both native stocks in 48.482 seconds. The [complete scan](downstream-source-audit.json) of
3,624 tracked Python paths found the two downstream imports and all updated
head-bearing calls. The three workflow oracle fetches run in the chain checkout.

The separate [AEC hosted failure record](../worker-log-append-consumer-20261212/parent-aec-ci-failures.tar.xz)
continues to report NOT_QUALIFIED at its old workspace guard.
The 8fb repair retains the frozen original oracle and default refusal, and
separately binds an exact clean candidate and its complete reviewed Rust delta.
At 2fd the review contains 28 exact changed paths; its original-body restoration
and all 13 controls pass without replacing any historical oracle pin.

## Publication and hosted status

After both the complete runtime and complete source/build checks, ProfHepta
publishes 2fd through the configured Mac ordinary Git fast-forward channel.
The original pre-push hook runs in dry-run and actual push. Remote readback and
the clean local publication checkout both resolve to the exact implementation
commit. No merge, force push or activation occurs.

The publication report SHA256 is
`1123444646462992a46cc8ff65a5802404f13fbed92e0bec226717733e1266e5`.
The retained GitHub observation independently identifies ProfHepta as actor and
triggering actor for the exact 2fd commit.

The original [8fb hosted run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49059687440)
and [2fd hosted run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/49061210067)
are QUEUED in the retained API observations. Their hosted composed/shadow
qualifications remain pending. On the ordinary Linux host those original
scripts retain their hosted-environment NOT_QUALIFIED refusals. No hosted
environment variables are fabricated and no additional workflow is dispatched.

## Reproducible evidence

The [machine-readable index](observations.json) binds every archive to its
qualified implementation, counts, original failures and remaining limitations.
Every archive has an internal per-file byte-count/SHA256 manifest; every selected
member is independently read back after compression.

| Archive | Bytes | SHA256 |
| --- | ---: | --- |
| [runtime-observations.tar.xz](runtime-observations.tar.xz) | 890,760 | a1a8acbfe76295b330a15c27078d9b12369afd4bacc16b1767cc8ae4f270664f |
| [source-and-publication-observations.tar.xz](source-and-publication-observations.tar.xz) | 69,696 | 9e6709cef98c1f6d99e0bb0cf3559d4880cf02eb83a2bd7fb88efaff49d5d9d2 |
| [parent-f04-observations.tar.xz](parent-f04-observations.tar.xz) | 979,752 | 5bfa24b84e5ddde3f0545f9db9982a2ed0ffbc6d4803fe6815f68034dfe9637b |
| [parent-8fb-observations.tar.xz](parent-8fb-observations.tar.xz) | 55,736 | a8afa39f5fb86088736a31459a4880727c727a929be1571d029d7ab725d024e2 |

These are compact selected raw-command/source/report archives. Large executable
images, dependency targets, copied compiler/source trees and complete runtime
filesystem fixtures remain at the original observation locations listed in
the manifests. The archives do not claim to be complete runtime filesystem
copies. The previous e367, AEC and corrected 914 archives remain linked from
the earlier Log record.

## Remaining qualification boundaries

This implementation retains 558 kernels, 186 foundations and 988 HIA sources,
26 original Rust packages, zero retired packages and all nine global retirement
gates OPEN. The complete workspace contains 28 members. PQ consistency still
reports HOLD_NO_GO.

The [remaining historical workspace families](../worker-frozen-oracle-binding-20261212/README.md)
still require separate review and complete differential qualification. Rust
allocation-failure and panic-source-location equivalence, automatic/private
submission transaction ownership, complete Node operation and original-stack
retirement remain unaccepted. The earlier automatic ptrace EPERM observation
remains a failure. Whole-Worker replacement and production activation remain
false.
