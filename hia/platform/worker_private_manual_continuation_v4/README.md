# Complete private manual continuations, version 4

This unselected version adds complete raw and typed submission operations beside
the frozen automatic continuation. It calls the existing genuine HIA raw policy,
both command-template kernels, record constructor and JSON encoder. The new native
code is explicitly reviewed platform ISA for owned ABI frames, resource lifetime
and the Rust clock boundary; it is not new handwritten business assembly.

The frozen v1/v2 owners, automatic v3 source, ordinary Worker bodies and Cargo
manifests remain unchanged. The three new safe operations use the same private
Rust custodian by source-bound child-module composition. One native context and
one immutable File image/cache serve every entry in the combined native image.

## Actual operation order

| Entry | Before Rust locking | While the real guard is held |
| --- | --- | --- |
| Raw | HIA line admission; actual parent directory creation | Context, File, flock, metadata/privacy, capacity/tail, complete append and sync, named inode check, parent sync |
| Typed | Both real HIA templates; one actual original Rust `now_ms`; complete record and JSON encoding; raw admission and parent creation | The same complete raw operation |
| Automatic v3 | Its unchanged admission and parent creation | Its unchanged replay/hash, one actual Rust clock for new records, record/append; retained success uses no clock |

`Pending` owns the actual native frame. Normal failures return a sealed loan from
that live owner while its optional File, native context and real Rust guard are
still held. The separate manual error factory constructs owned original Anyhow
errors and never releases or reconstructs the owner. Raw input remains borrowed;
typed ABI framing has explicit additional allocation obligations.

The actual `PoisonError<MutexGuard>` remains owned in `PoisonedHeld`, before any
native context/File acquisition. Its separate sealed loan admits construction of
the genuine poisoned-owner Anyhow literal with the real poisoned guard held.
No native status simulates poisoning and no operation clears it.

On normal return or real unwind, native resource release first consumes the
token's resource rights, closes any parent/journal Files and releases its native
context. The actual Rust guard or PoisonError guard then drops. Typed outer
native mappings are destroyed afterward, matching their position outside the
original raw Rust call. Every admitted release/destroy is consuming even when
cleanup reports an error. Early ABI refusal is distinct and leaves outputs
unchanged; a consumed mapping never permits a retry against a reused descriptor.

The safe owner cannot be cloned, forged or sent across threads. Used File,
failure and poisoned-owner loans prevent consuming it. Clock resume consumes
the owner and transports the actual Rust `u128` sample without replaying a clock
or fabricating a panic across FFI. No legacy complete native entry is called
while holding its nonrecursive context.

## Qualification and remaining scope

The qualification calls the byte-exact complete original functions directly in
Rust, with `catch_unwind` inside Rust. Its fixed original clock fixture and own
process errno controls exercise ordinary success, actual filesystem refusals,
full 64 MiB boundary behavior, raw arbitrary line bytes, typed escaping and
full-width clock/task fields. Mixed histories exercise complete raw, typed and
automatic operations with one real custodian, including typed pre-lock panic
recovery and automatic poisoned followups. Every command and history retains
complete raw streams, source fences and filesystem bytes.

A separate allocator observer records actual mutex state without allocating
inside its probe. It compares the genuine poison error allocation for new raw
and typed operations while their authentic PoisonError guards remain held.
The frozen automatic v3 bridge still constructs its poison error after the
failed-lock guard is dropped; that observed timing difference stays explicit.
The full allocator event sequences are not claimed equal.

The gate also executes ownership compiler refusals, ordinary C11/C++17
preparation/refusal/lifetime clients, strict Clippy and formatting. Public C
controls do not replace the actual Rust custodian or qualify an independent C
clock implementation. The source-bound ELF inspection requires all eleven
existing HIA function texts unchanged, the exact import roster, one native
context/cache, RELRO and no writable executable segment.

Whole Worker selection, mixed legacy bypass, frozen automatic poison-factory
timing, arbitrary allocation/unwind and cleanup-failure equivalence, independent
process/crash qualification, cross-target behavior and package retirement remain
open. No ptrace retry, privilege change, modified deadline or original test
removal is part of this package. Published measured results must bind the exact
qualified source; an isolated native build alone is not semantic qualification.
