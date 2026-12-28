# Fixed four-member Cell/CTS1 transport fixture

## Scope and identities

The new ordinary example is isolated on branch
`feature/chain-twohost-snapshot-diagnostics-20261221-518996`, based on the published
R9 source commit `e4f30e9dbdc6ad92d60bafd1371258fe95565d72`. It does not change R8
or R9 scheduling, default policies, existing schemas, owner APIs, or services.
It uses the existing CellStore, BEP52 storage bindings, release session,
materialization, residency, CTS1, dense tensor and Linux sealed-loader interfaces.

This is a finite functional fixture. Its model closure has three files:
`base.safetensors`, `rules.json`, and `tokenizer.json`. Its environment closure has
one non-executable `environment.txt` data file. The tensor contains 16,384 F32
values, with element `i` encoded as the exactly representable integer `i`.
The base file crosses several 16 KiB storage chunks. All four payloads and their
mapping/snapshot/version/controller identities are frozen before the actual
two-host transfer. The model and environment generations are independently fixed
by their owner contexts; they need not have the same numeric generation.

The controller is a trusted test tool that supplies independently retained pins.
It is not production registry authority, CURRENT selection, revocation checking,
or FinalUse. The fixed dense F32 fixture does not implement the Hepta JSON
`cell-head-affine-q24-v1` codec. No model semantics, arbitrary tensor fusion,
training, useful inference, model adoption, distributed availability guarantee,
or full-model performance result follows from this test.

## Operation and failure behavior

`prepare` creates a fresh source directory and ordinary SQLite cache, populates
the four exact payloads, independently constructs the owner expectations, creates
the CTS1 and BEP52 mapping metadata, writes canonical controller bytes, and reads
the entire cached version back. A receiver receives only those controller bytes
and the independently retained controller digest through the control channel.
The source cache and payload files are not copied to the receiver.

`serve` opens the source cache read-only. It binds four ephemeral TCP listeners
on one explicit private IPv4 interface, accepts one socket per canonical member,
requires the independently configured receiver IP, and uses one shared complete
release/source-work owner across all four members. It creates a separate
canonical endpoint record, including run identity and controller identity. That
record is independently pinned and delivered to the receiver. A connection from
another address is an error, not a reason to keep accepting sockets.

`fetch` verifies both pinned control records before creating its destination.
It requires an initially empty SQLite cache. Every member must report zero cached
chunk references, its exact expected source address and payload digest, and its
declared downloaded byte count. The aggregate downloaded bytes and chunks must
equal the complete frozen release. One shared release owner performs a complete
readback, closes the writable cache, reopens it read-only, and performs a second
complete readback without resetting its transport/readback reservation.

The same original absolute deadline then passes through existing complete-file
materialization, resident preparation, CTS1 admission, all-element typed reads,
and both declared sealed-loader bundles. Every materialized and sealed file is
read in full and checked against its declaration. The composition and environment
bytes are compared with their exact fixed references. All 16,384 F32 values are
read through the existing typed API. Local selection must remain absent.

`readback` is a separately identified local operation over an already persisted
read-only cache. It first verifies the complete stored version, then repeats
materialization, residency, CTS1, typed and sealed readback without network
capability or fallback. This separate operation does not refund or reset the
earlier transport owner's counters.

The 360-second command deadline is the original absolute deadline, checked at
the existing protocol and local checkpoints. It is not a hard real-time bound:
ordinary filesystem I/O and operating-system scheduling are not preempted by
those checks. Runtime supervision is an additional finite process boundary.
No inner operation extends the original deadline. Source read/hash/CPU limits,
transport counts/bytes/messages, readback attempts/bytes/chunks, resident memory,
and output read sizes all remain explicitly bounded. The example adds no retry
loop after a transport failure and no cancellation bypass.

Errors propagate to a nonzero process exit. Already committed SQLite rows or
materialized files can remain after a later error and are retained as evidence;
the example does not claim rollback. A source completion, individual member
completion, or endpoint announcement is not a receiver-completion result.

## Targeted native gates and actual-host gate

The first native gate runs only this example's seven tests, its strict Clippy
target, formatting, and build. The tests exercise actual loopback TCP and fresh
separate caches, complete reopen/materialized/sealed/typed readback, controller
and endpoint mismatch before output creation, expired source/receiver deadlines,
missing persisted data without fallback, bounded accept/cancel/wrong-peer
behavior, and invalid command/interface input. The original repository preflight
runs before repository edits/builds/commits/pushes. Broad mixed repository CI and
cryptographic research examples are outside this gate.

Only after those functional gates and root review did the original actual-host
operation use already configured direct interfaces. Read-only route lookups
succeeded in both directions; that observation alone does not establish TCP
reachability. The original endpoints and interface names remain in the
[historical README](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ee45226c49be97dd7b802f1d2f9847ae43c3d402/trillionnium/crates/trnm-data-availability/examples/cell_two_host_snapshot_v1/README.md).
There is
no wildcard bind, firewall change, route change, scanning, persistent server, or
external exposure. Actual listener/receiver receipts must establish the TCP path.

Source identity, exact binary identity on both hosts, controller contents/pin,
payload/mapping pins, endpoint record, process commands, terminal exits, raw
stdout/stderr and all materialized results are retained. The receiver starts
with no cached members and may not receive a pre-populated SQLite database.
The final separate-process local readback must occur after source completion.
Concurrency with unrelated ordinary functional gates is explicitly permitted;
no timings from this run are used as throughput or comparative performance data.

## Observed qualification and retained failure

An initial build failed on a private constructor and two Rust type mismatches.
The public `CellStoreV1::pack_file` repair and Linux cfg wrapper passed six scoped
native tests, strict example Clippy, formatting and build. Non-Linux execution is
explicitly unsupported; no non-Linux native test was run.

One actual cross-host attempt then failed. The receiver retained one manifest
and zero chunks and returned `cell: BEP52 storage pinned chunks unavailable`.
Its specific peer refusal was not serialized and remains unknown. The source
reached its original deadline. Both native exits were 1, without runtime
cancellation or runtime timeout. No offline-success gate ran on that incomplete
cache. Original arguments, endpoints, PIDs, complete logs, partial cache and exits
are retained. Later original-unit queries returned not-found; empty/default
policy fields cannot establish their original policy or namespace.

The independent R9-based revision closes the diagnostic gap. On member failure,
`receiver_member_failed` records the same owner's operation, deadline, all nine
wire counters, peer refusals, initial cache counts and completed work, then returns
the original typed error. Even a failed diagnostic sink cannot replace that error
or reset a reservation. A seventh real-loopback closed-peer test verifies one
connection/refusal, unchanged deadline and original error type, including failure
of the diagnostic sink. Seven native tests, strict example Clippy, formatting and
build passed on the exact revision. The added logging cannot reconstruct the
missing cause of the earlier failed attempt.

The fixture is 65,762 payload bytes in eight chunks. Its 16,384 all-element F32
checks are byte/codec evidence, not model semantics, Hepta JSON loading, CURRENT,
FinalUse or adoption. No cross-host success or throughput qualification is claimed.
The two cancelled R8 cohorts remain incomplete; their samples/defaults are unchanged.

From `trillionnium`, with the locked dependency graph available:

```sh
cargo test --release --locked --offline -p trnm-data-availability --example cell_two_host_snapshot_v1 -- --test-threads=1
cargo clippy --release --locked --offline -p trnm-data-availability --example cell_two_host_snapshot_v1 -- -D warnings
cargo build --release --locked --offline -p trnm-data-availability --example cell_two_host_snapshot_v1
```

The binary's `--help` gives exact `prepare`, `serve`, `fetch` and `readback` forms.
Use new directories and run identities for new authorized invocations, retain
failed outputs, and never treat a source announcement as receiver completion.
Commit-local identities, gate commands/log digests and original failure evidence
are in `evidence/chain-twohost-snapshot-diagnostics-20261221-518996/`.


## Retained source and historical qualification

This method document retains the original bounded research scope from
`ee45226c49be97dd7b802f1d2f9847ae43c3d402`. The maintained ordinary source still contains its
explicit storage API or example owner, with separately reviewed current
source and functional gates. Any quoted original performance, resource or
host observation remains tied to its original source, binary, inputs, and
host; it is not newly executed, inherited as a current qualification,
or promoted to production authority. The original raw observations are
retained only through their historical source identity.
The original actual two-host attempt was negative and remains negative in
this source restoration; local functional controls do not establish
cross-host success or throughput.
