# Physical historical generation readback owner v9

This additive Linux x86-64 profile connects the frozen read-only, no-follow
SQLite snapshot to the actual v8 historical readback core. It observes one
coherent captured history. It does not implement readback_current, recovery
authorization, persistent Node integration or retirement of the Rust owner.

## Runtime boundary

The new request is GRP9, expected journal identity (32 bytes), original Borsh
configuration (100), requested record ID (32), path length (little-endian u32),
and 1..512 NUL-free path bytes. The caller supplies no raw history, decoded Event,
accepted-state flag or proposed result.

The HIA coordinator captures the request and constructs the original leaf's
identity-plus-path input. The unchanged fenced leaf performs actual filesystem
inspections, READONLY/NOFOLLOW open, trusted-schema policy, exact schema and
identity admission, a DEFERRED transaction, complete ordered row reads, native
Borsh and hash checks, read COMMIT, FINALIZE and CLOSE. Its exact 1 MiB state,
1,328-byte workspace and original 196,640-invocation transport limit remain.
Provider request widths remain 8..1544 and replies 24..16408; only the frozen
read-only opcodes 2, 3, 5, 7, 8, 9 and 15 are admitted.

The coordinator accepts only the actual successful closed-state result at
phase 23 / operation 3. It constructs GRQ8 in an owned HIA allocation from the
captured trusted pins and exact physical snapshot bytes. The old snapshot
retains the numeric values of already-closed db/statement tokens at offsets
32/40; these are not live handles and are not replaced with fabricated zeroes.

The unchanged named gr8_readback validates the complete history before selecting
a record and computing all nine original fields: statement, dispatch intent,
job, verified result, failure, cancellation, settlement, historical payment and
resource charge. Unknown status 108 follows a valid full history. The original
public Rust method first snapshots, then reports Invalid("GENERATION_UNKNOWN");
there is no synthetic empty-value oracle.

The GRB8 candidate stays private. The carrier invokes actual provider reset and
free before copying the exact 112 + body-length bytes to the caller. A nonzero
full-width reset result replaces primary success or unknown 108 with 107.
Every nonzero return preserves the complete external output. The carrier erases
all 1,134,404 private allocation bytes before free. HIA also erases its added
request and candidate allocations before dropping them. This does not extend
erasure claims to internal allocations of the frozen v8 core.

Only the new entry in api.h is public. The private GRP9/GRB8 wire is not the
existing Rust GenerationReadbackV2 ABI. Pre-open no-follow inspection retains
the original path-policy limits; it does not prove path-to-descriptor identity
or confer live recovery authority. SQLite may use ordinary WAL bookkeeping
files; a historical read does not authorize changing the Event journal.

## System ABI implementation and machine evidence

carrier_linux_x64.S is independently reviewable, hand-authored SysV ISA. The
authoring script derives two bounded HIA ELF emitters from that source, using
the unchanged structured SSA authoring helper. Direct and the pinned actual
Selfhost compiler compile and execute those emitters. Only each actually
HIA-emitted object is linked. An independent assembler object must be exactly
equal to the emitted ELF bytes.

The builder reads back the complete linked carrier text and every direct
private/libc relocation. It preserves all 64-bit arguments and return checks,
the original provider and handles, final cleanup order and full private wipe.
The coordinator and unchanged readonly snapshot are separate real native HIA
units; symbol renaming must preserve their complete instruction bytes. Their
plain/observed text must agree within each backend.

This moves system-ABI transport away from runtime C compilation. It does not
claim that the lifecycle instruction semantics are high-level HIA SSA, that
upstream HIA has a general FFI, or that this Linux x86-64 target covers other
architectures. SQLite, libc and the frozen provider remain dependencies.

The observed profile compiles the unchanged test-only v3 observer and reuses the
sealed v7 complete-text observer reader. Its exact reviewed GCC15 stack-canary
profile remains enforced. The original provider checker and exact SQLite target
readback remain unchanged. Neither helper supplies an admission result.

## Normal qualification

Run from the repository with the pinned actual compiler, original Rust and
provider dependencies available:

    python3 -B -m hia.platform.generation_sqlite_readback_owner_v9.qualify --output /absolute/fresh/output

The gate freshly builds the original public Rust reference and original
provider, then executes Direct/plain, Direct/observed, Selfhost/plain and
Selfhost/observed. It reuses the 18 frozen v8 ordinary histories and compares all
nine original fields, Unicode job content, opaque settlement content, resource
priority including zero/overrun measurements and each historical payment's own
anchor. It also executes the original public replay or reobservation, confirming
that the history did not change.

Each profile additionally queries an absent ID in the same valid complete
seven-Event history. Native 108 must preserve every output byte and the original
public API must actually return GENERATION_UNKNOWN. Its observed physical
response stream must equal the successful query against that same history,
including the actual final CLOSE. All 19 observed streams must agree between
backends. Native fixture descriptors must be absent after every return. The
full source interval, four builds, fresh provider receipt, raw commands and
38 actual provider traces are retained.

The normal command does not claim full capacity, allocation/panic equivalence,
all failure/interruption/power-loss behavior, service budgets, live authority,
public make/Replay closure, production activation or Rust retirement. A PASS is
reported only by the retained raw normal.json after that command actually runs.
