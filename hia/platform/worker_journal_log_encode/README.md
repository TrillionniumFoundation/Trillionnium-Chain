# Genuine HIA worker event, progress and submission serializers

This owner implements the complete derived serialization operations in three
active worker callsites in trillionnium/crates/trnm-worker-agent/src/main.rs:

| Callsite | Original type | Fields | Subsequent append |
| --- | --- | --- | --- |
| append_event | WorkerEvent | 8 | General worker journal |
| append_progress | ProgressRecord | 5 | General worker journal |
| append_submission | SubmissionRecord | 9 | Private manual submission journal |

It preserves all fields and declaration order, complete u128 timestamps,
u64 task IDs and optional nonces, signed i32 return codes, and exact Serde
String escaping. The product emits compact JSON without a terminal LF.
Clock acquisition, workflow template construction and durable append remain
explicit caller stages, preserving the original to_string-before-append order.

## Original source and callsite identity

The complete defining main.rs is 70,819 bytes with SHA256
479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d.

| Item | Bytes | SHA256 |
| --- | --- | --- |
| WorkerEvent declaration | 319 | 163d9b31ddcbc9924f11ac5da5948deac13c7066b196587cc0c9010807cf5dc4 |
| append_event | 169 | 23561bf4914e7b70d46a9dc214972d8a99159f3ad2595afe3ed59bbef127a768 |
| ProgressRecord declaration | 217 | 5a081f2b713564dc3eece55cce0bf059a68548af91a5e99ee523b0cc0278a620 |
| append_progress | 177 | 12c09c41edb636070d94d366d3698e997eed41e09bab93da592c4b4ecc3f54f7 |
| SubmissionRecord declaration | 383 | 9172b80d63fe8edb9c2b0e856f31aa4f653138e843f736eabf501b34fc614f5a |
| append_submission | 813 | 29ed41ed7d2095f4204432471d2e030ef84615335e7b38a33214935accbb5689 |

original.py extracts and retains each complete unchanged declaration and active
callsite. Its observer constructs those original types from the private DTO
transport and calls the original serde_json::to_string operation. The locked
original graph is freshly built under Rust 1.95.0 with --offline and --locked.
Full Serde package archives are bound to Cargo.lock and every cached input is
checked against them before actual compilation. All exact tools, source
archives, compiled dependencies, commands and raw outputs are retained.

## Genuine HIA implementation

hia/src/worker_agent/journal_log_record_encode.hepta is authored deterministically
by authoring/generate_encoder.py. The seven selected ja_* functions from the
already qualified genuine AckRecord encoder provide byte and escaping helpers;
its f0 and Ack-specific record logic are excluded. Complete helper selections
are explicit in components.json, including bt_u64, bt_u128, value_utf8 and
value_word. The compiler checks each dependency independently before selection.

The shared `ja_string` now copies maximal ordinary byte runs through genuine
HIA `buffer.copy_range`. The source and actual compiled closure pins are rebound
explicitly in `build.py`; the log component's own source and helper-selection
roster remain unchanged. WorkerEvent, ProgressRecord and SubmissionRecord all
use the same optimized function. Complete UTF-8 admission, each escape, the
measurement-before-output rule and every final scratch byte are preserved.
The separate `test_worker_journal_string_runs` native comparison reconstructs
the exact prior composed program by replacing only that function, then compares
all caller buffers on both backends. The complete original Rust and full-domain
qualifications below remain mandatory with their existing limits.

The authored source is 37,989 bytes, SHA256
1009c472273fd8390e4105f9ea3177c857d5969e73eb0f3ad1deca3dba253aa7.
The fixed Selfhost object is 83,632 bytes, SHA256
3ea22b406b305cab620f492ecb02169519e2a68e07041a4a5a68070a9993e093.
Its 83,051-byte text section has SHA256
4df0fe387e98b44b58962f5c0bd8832e891f53bde4ff661760851c788b518980.
It has one f0 entry, no imports and no relocations.

build.py binds source closure, composed HIA, Core and actual native compiler
wire to the fixed compiler
87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54
at Hepta revision f33d8da316de8fdf27b504371f1a5310997ff548.
The exact compiler runs again from a sealed memfd under an empty PATH; its
output must equal the ordinary Selfhost object byte for byte. Shared linking
must preserve instruction bytes and expose only f0. The independent reader
reconstructs Core from retained HIA and checks every retained source, artifact,
tool and command. Direct and Selfhost are separately compiled actual products.

## Ordinary qualification

Run from the repository root after project-preflight:

    python3 -m unittest -v hia.tests.test_worker_journal_log_encode

Set HIA_WORKER_JOURNAL_LOG_ENCODE_EVIDENCE to an external directory to retain
complete evidence. Its qualification child must not already exist.

The 5,906-case corpus includes 2,805 unsigned integer combinations, 100 signed
return-code pairs, 24 optional nonce combinations, 728 string placements across
all 13 string fields, 763 physical arena orders and empty-span positions,
384 deterministic mixed records, 1,044 private-record refusals, 42 live capacity
and precedence cases, 13 wide fields and three full-domain outputs.

Selfhost covers all 5,906 cases. Direct covers 5,890 within its stock 1 MiB
foreign-span limit. The full-domain cases use actual ordinary buffers and
successfully serialize WorkerEvent at 64 MiB - 1, ProgressRecord at 64 MiB, and
SubmissionRecord at 64 MiB + 1. No cap is lowered, no payload is truncated,
and no synthetic length or hidden splitting substitutes for those values.

Every complete native JSON byte string is compared with an actual original
serialization response. Output and scratch suffixes use sentinels; malformed
private DTO and short-scratch refusal preserve both ranges, while short output
preserves the entire output range. Nine offline receipt controls exercise
provenance rejection without executing modified products.

## Scope and ABI

abi.md and worker_journal_log_encode.h define WJLOGR01 input, WJLOGJ01 output,
kind-specific fields, exact preservation and the 128-byte scratch contract.
All business semantics in this owner execute as genuine HIA. Original Rust and
Python code are qualification tools and are not runtime fallbacks.

The later append owner retains its own new-Value admission, locking, filesystem,
history and journal-capacity order. The private submission path remains an
independent composition obligation. Historical held loader flags stay unchanged
and open. This component does not activate the complete worker or retire Rust.
