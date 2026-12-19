# Complete private submission entry facade, version 6

This separate, unselected Rust facade drives the already qualified raw/typed v4
and automatic v5 continuations to completion. It supplies a concrete integration
boundary for a later reviewed Worker source transformation. It does not edit or
activate the ordinary Worker, its Cargo manifests, the current source-domain
contract, or any frozen continuation/factory.

## Call contract

| Safe entry | Result value | Clock boundary |
| --- | --- | --- |
| `append_raw(path, line)` | `()` | No clock |
| `append_typed(path, submission, original_clock)` | `()` | One original Rust call after both templates, before parent creation/locking |
| `journal_automatic(path, submission, original_clock)` | Owned salt `String` | No clock for retained prior record; otherwise one original call after replay/hash while File/guard remain held |

The clock is an ordinary `fn() -> u128` pointer to the source-bound original Rust
`now_ms`. This boundary does not accept a captured environment. It neither
replays the clock nor turns a native error status into a synthetic panic. The
original Rust panic unwinds through the actual Pending and its guard.

All three functions return `Result<anyhow::Result<T>, RefusedPrivateEntry>`.
The inner result is the genuine original business result, with the owned Anyhow
error moved intact. It adds no wrapper, context, flattened string, or alternate
downcast target. The outer result is an explicit protocol/factory refusal. A
caller must handle that refusal explicitly; it is not an original submission
error and does not trigger a silent fallback.

Pending, File loans and error-construction loans stay private to the call.
The facade constructs normal or poisoned-owner errors through their genuine
sealed factories while resources/guard are still held. The successful automatic
salt is also made owned before cleanup. Each path then drops its actual Pending
once and returns only an owned result. Native release precedes real guard Drop;
typed outer cleanup retains the already qualified ordering.

The actual shared custodian is supplied by the frozen v5 child composition over
manual v4. The public native protocol and all eleven genuine HIA business texts
remain unchanged. There is no complete legacy native call inside its already
held context, and no new handwritten business assembly.

## Qualification boundary

The gate calls only these public safe entries on the native side. Its separate
Rust observer calls the byte-exact complete original functions directly, with
the original clock and Rust-local panic capture. It requires all 28 automatic
and mixed histories plus the 40 ordinary raw/typed histories: 68 paired histories,
77 complete function pairs and 136 fresh observer processes. Error displays,
complete chain Debug, concrete downcasts, clock counts, actual owner state and
complete filesystem bytes/metadata are compared. Original typed pre-lock panic
recovery, automatic poisoned followups and a mixed shared journal remain required.

Another two fresh allocator-observer processes require the genuine 72-byte
poison error allocation to retain the real poisoned guard for all three facade
calls. The entire allocation sequences are not asserted equal. Three compiler
controls reject a forged refusal, a captured clock environment and accidental
flattening of the two result layers. Strict Clippy and Rust formatting are also
required. The underlying frozen continuation ownership and C ABI gates remain
separate requirements; this facade adds no C ABI and does not replace those gates.
All source intervals, actual command outputs, failures and filesystem bytes are
retained. A native build alone is not a successful semantic qualification.

## Integration obligations

The ordinary Worker still requires a new, explicitly reviewed reversible source
transformation for all three private dispatch sites. Current source-domain v2
admission covers its existing TaskLock/Ack/Log consumers and the fixed main split;
it does not authorize these private dispatch changes. Activation must bind the
same custodian for all three entries, exact original clock, unchanged journal
schema, source/package closure, real linked HIA text and complete retained Worker
tests. The facade package alone cannot certify those obligations.

Frozen v1/v2 and automatic v3 entries remain available and unchanged, so mixed
legacy bypass remains open. The historical v3 failed-lock allocation difference
and prior failed observations stay retained. Arbitrary allocation/unwind and
cleanup-failure equivalence, cross-process/crash qualification, cross-target
behavior, whole-project readiness and package retirement also remain open.
