# Genuine HIA complete AckRecord serialization

This owner closes the serialization operation used by the active worker's
append_ack in trillionnium/crates/trnm-worker-agent/src/main.rs. The original
constructs the complete derived AckRecord, calls serde_json::to_string(&rec),
then calls append_json_line. The native product accepts the same record through
the existing successful WJACKR01 private DTO packet and emits complete compact
JSON. It preserves all seven fields, the full u128 timestamp, full u64 task ID,
exact String escapes, optional None versus Some(""), and Rust declaration order.

The implementation is hia/src/worker_agent/journal_ack_record_encode.hepta.
authoring/generate_encoder.py deterministically authors that HIA source.
Existing genuine HIA bt_u64, bt_u128, value_utf8 and value_word are explicitly
selected as helpers. No business operation is delegated to Rust, Python, an
imported parser, or a runtime host proxy.

## Ordinary string runs

`ja_string` scans each maximal run of ordinary JSON string bytes in HIA block
parameters, reserves the run once, then uses HIA `buffer.copy_range` during the
emission pass. Complete field UTF-8 admission still precedes measurement. A
valid non-ASCII scalar's UTF-8 bytes therefore pass through unchanged, just as
they did in the prior one-byte loop. Quotes, backslashes, short control escapes
and six-byte control escapes retain their existing paths.

The old ordinary-byte path called `ja_word` and `ja_reserve` for every byte.
Each pass performed five eight-byte scratch reads and two eight-byte scratch
writes per ordinary byte. The new path performs six such reads and two writes
per ordinary run, independently of run length. This is an instruction-structure
comparison; actual timings belong to retained native observations.

Measurement and complete output-capacity admission still precede any output
write. An existing error stays sticky. If a private measurement starts near
`u64::MAX`, a failing run reservation leaves the cursor at `u64::MAX`, matching
the old one-byte loop's consumed prefix. The closing quote still sets the final
scratch amount word to one. All scratch bytes, including untouched suffixes,
are compared with the prior implementation.

`qualification/legacy_string.hepta.txt` retains the exact 4,984-byte old
`ja_string` definition from commit
`5c728b939f59e69740d66ee77dd88b34c034e56b`, with SHA256
`d8dd9485f64fadc900b97b212a2edc1385c3a4b595b8f4d18b2261e2c2efb337`.
It is a test-only historical HIA excerpt. Substituting it for the new function
must reconstruct both complete historical composed sources exactly. Native
private-helper probes only pass real bounded buffers; near-maximum cursors are
used exclusively for measurement or already sticky refusal.

The four methods in `hia.tests.test_worker_journal_string_runs` compare Direct
and Selfhost output plus complete scratch for literal runs, all control escapes,
Unicode, overflow, sticky errors, malformed UTF-8, capacity refusal, Ack and all
three log record types. They supplement the unchanged full Rust comparison and
actual 64 MiB domain cases below. Set `TRNM_JOURNAL_STRING_RUNS_EVIDENCE` to retain
their source intervals, compiled fixtures, exact inputs and complete outputs.

## Active original source binding

The complete defining main.rs is pinned to
479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d.
The unchanged AckRecord declaration is pinned to
8b7e04f980a8b952b64f17918e2a9c90184ceb09cabac4837e53b8da45b67f67.
The complete append_ack callsite is pinned to
e0a8f07f07098ef4bec31d39fa4e2b21fc5c499bfbf63e2be6f7580a084b6a8a.

original.py captures that declaration and callsite. Its observer constructs the
original derived type from the private transport and calls the original
serde_json::to_string operation. The observer is freshly compiled against the
locked original dependency graph with Rust 1.95.0, --offline and --locked.
Complete Serde package archives are checked against Cargo.lock, and every
cached package input is compared with those archives before compilation.
The exact compiler tools, source archives, compiled libraries, commands and
raw outputs are retained.

Clock acquisition and record construction in append_ack remain the caller's
responsibility. This component returns JSON without LF. The subsequent append
transaction, including its 64 MiB policy, remains independently composed.

## Actual native builds

build.py checks authored HIA bytes, selected helper closure, composed source,
Core and the actual native compiler wire. The fixed Selfhost compiler is
sha256 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54,
at Hepta revision f33d8da316de8fdf27b504371f1a5310997ff548.

The exact Selfhost product is 65,816 bytes, sha256
3769252d921508e672da4f8504306ae2184d0faa5be462f11f9d59088265c6bc.
Its 65,234-byte text section has sha256
8e41082b973e2a11625a5f775938d6f6d38e8024a80484caadef310fa7ef5b4a.
There are no imports or relocations; f0 is the sole public entry at offset zero.
The shared-link step preserves those instruction bytes and exports only f0.

The actual fixed compiler is captured in a sealed memfd and invoked on the
retained wire under an empty PATH. Its output must equal the ordinary Selfhost
build byte for byte. The independent reader reconstructs Core from retained
HIA, verifies every source and product, and checks the held compiler and linker
invocations. Direct and Selfhost are distinct actual builds.

## Qualification

Run from the repository root after project-preflight:

    python -m unittest -v hia.tests.test_worker_journal_ack_encode

HIA_WORKER_JOURNAL_ACK_ENCODE_EVIDENCE selects a persistent external evidence
directory. It must not contain an existing qualification child. The test
retains full sources, actual original and native artifacts, compressed complete
input and output records, and all raw commands.

The corpus contains 2,050 records: 935 integer boundary pairs, 280 complete
string/escape placements, 81 optional combinations, 121 physical arena-order
cases, 256 deterministic mixed records, 357 private-record refusals, 14 live
capacity/precedence cases, three wide fields and three full-domain outputs.
Direct covers 2,044 cases within its stock 1 MiB foreign-span wrapper.
Selfhost covers all 2,050, including successful JSON outputs of exactly
64 MiB - 1, 64 MiB and 64 MiB + 1. No truncation, hidden chunking, lowered cap
or synthetic length substitutes for these actual ordinary buffers.

A separate 137-case composition freshly rebuilds the already qualified native
AckRecord decoder, calls it on actual JSON, and passes its actual WJACKR01 result
to this native serializer. Both real native entries are called. All emitted
JSON bytes are compared with actual original serialization responses.
Nine offline receipt controls change evidence copies only; no modified product
is executed. Complete independent readback rechecks input/output byte hashes,
record order, capacities, compiler provenance and all comparisons.

## Scope

See abi.md and worker_journal_ack_encode.h for the exact private contract.
Short-buffer and malformed-record refusal is atomic for output. Only the first
128 scratch bytes may change after admission; output and scratch suffixes are
checked with live-buffer sentinels.

This is a serialization owner, not a whole-worker activation or Rust retirement
claim. Historical held loader gates remain unchanged and open. Qualification
uses ordinary valid memory and caller-owned DTO input. The 64 MiB journal cap
is deliberately deferred to the append owner, preserving original stage order.
