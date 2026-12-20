# Selected ordinary Worker Ack verdict

The explicit `worker-decisions-candidate` feature with
`TRNM_WORKER_DECISIONS_PROFILE=selfhost` selects the existing
[`ack_flush_verdict.hepta`](../../src/worker_agent/ack_flush_verdict.hepta)
kernel at the ordinary Worker's active `classify_flush_ack` call. The caller is
[`process_submission_record`](../../../trillionnium/crates/trnm-worker-agent/src/flush_submission.rs),
which uses the verdict before Ack, ingress, event and progress publication.
The default profile calls the retained original classifier.

## Exact scope and ordering

The selected classifier first reads the persisted Ack journal, normalizes live
receipt strings, and applies the existing duplicate-receipt rules. All of these
helpers and their order remain unchanged. Only the precedence among six
resulting facts is evaluated by HIA. A journal error returns before the native
call. The original status, reason code and complete diagnostic string are
rendered from the returned verdict without changing their contents.

The six input bytes represent commit success, reveal success, commit receipt
presence, reveal receipt presence, commit terminal status and reveal terminal
status, in that order. Every byte must be `0` or `1`.

| Output tag | Status | Reason code |
| --- | --- | --- |
| 0 | `accepted` | `idempotent_ok` |
| 1 | `failed` | `missing_tx_hash_receipt` |
| 2 | `rejected` | `commit_rejected_skip_reveal` |
| 3 | `rejected` | `deterministic_rejection` |
| 4 | `failed` | `retry_exhausted_or_transient` |

The full five-byte output is `[tag, 0, 0, 0, 0]`. Success returns zero. An invalid
flag, request length other than six, or output capacity below five returns one
without writes. Input bytes, scratch and unused output bytes are unchanged.
The typed Rust boundary checks the result, zero padding, input preservation,
scratch and outer output guard. Any native refusal or malformed result is an
explicit error; it never retries through the Rust classifier.

The fixed six-byte fact frame adds no string length limit. Existing journal
capacity and ownership rules remain properties of the unchanged journal
implementation. Live receipt normalization retains its existing scalar and
allocation behavior.

## Original and active source bindings

The entire pre-integration `flush_submission.rs` remains recoverable at SHA256
`e1b9368369be4db59dc688bcc56f6af6bf4db78550aaf810d2725bfbe51c005c`.
The original classifier, its receipt helpers, active process caller and all
existing tests remain intact. The only changes around the original are its
declared cfg/rename and two exact, separately hashed selected blocks.
[`worker_ack_flush_original.py`](../../tests/worker_ack_flush_original.py)
refuses any other edit, including unreviewed test or trailing bytes. The
complete current consumer and typed boundary are independently bound by the
native publication and qualification source maps.

The earlier receipt-publication fixture predates the existing task-lock, Ack,
Log and ingress selections. Its reader first validates the entire current
retained module, then applies the already explicit inverse splices for those
selections. The resulting whole file must still equal the original published
SHA256 `c5e7051f654e5b838c41302c17fbaf56df69602d6dd6cf1d8b865f6daffd5884`.
A separate qualification observation compares it with the retrieved blob at
the frozen commit. Normal source controls require both complete file pins and
reject altered or extra bytes without requiring historical Git network reads.
The fixture's original decision instrumentation remains intact. The ordinary
classifier oracle continues to require its separate complete `e1b936...` file;
the historical projection is not admitted as a replacement for that oracle.

## Reproducible validation

From the repository root, with the pinned Rust and HIA environment:

```sh
python3 -m unittest hia.tests.test_worker_ack_flush_original
python3 -m unittest hia.tests.test_worker_ack_flush_verdict
python3 -m hia.platform.worker_decisions.static_build --output /absolute/new/native --install
python3 -m hia.platform.worker_decisions.qualify --native /absolute/new/native --output /absolute/new/qualify --target-dir /absolute/new/cargo-target
```

The native test executes both Direct and Selfhost artifacts. Expected valid
verdicts come from compiling the unchanged original Rust value-core bytes;
the fixture excludes I/O and normalization and records that scope explicitly.
It covers all 64 fact combinations with full-width signed result codes, every
nonboolean byte in every input position, exact framing, insufficient output,
and untouched input/work/output tails.

Three selected ordinary Worker tests compare the complete active classifier
with its retained original. They cover all 64 fact combinations, duplicate and
live/persisted receipt handling, original reason text, full-width result codes,
live receipt strings exceeding one mebibyte, and journal failures before any
native call. The existing Worker tests also execute the selected classifier
through their unchanged call sites. Full qualification records exact default
and selected rosters, complete outputs, strict Clippy, formatting, locked Cargo
graph, source stability and all six native text segments in ordinary ELF
artifacts. Evidence determines pass or failure; the source change alone does
not establish whole-Worker HIA migration or production activation.
