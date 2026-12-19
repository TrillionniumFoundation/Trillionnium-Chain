# Complete typed-read ingress packing

`journal_ingress_pack.hepta` is a genuine HIA bridge from the successful
`worker_journal_typed_read` ingress view to the existing complete ingress JSONL
encoder. HIA validates and measures the private container, then copies every
typed field in its original record order. It performs no filesystem operations,
JSON parsing, host serialization, clock reads, or digest computations.

## Inputs and result

The private `f0(readbuf view, mutbuf wire, mutbuf workspace) -> u32` entry uses
three owned, live, disjoint spans, passed as pointer/length scalar pairs. The
workspace must contain at least 64 bytes. A successful call returns the complete
wire byte length. The output begins with `WJINGE01`, then the little-endian
64-bit record count, then the complete fields from each successful
`WJINGD01` decoder result. Each per-record `WJINGE01` header is removed; every
record body is copied byte for byte. The existing encoder independently
validates the complete wire before measuring or emitting JSONL.

| Return | Meaning | Writable effects |
| --- | --- | --- |
| Byte length | Complete wire published | Output prefix and first 64 workspace bytes |
| `0xfffffffe` | Output too short | Complete measurement in workspace; output unchanged |
| `0xffffffff` | Invalid private container | Both writable spans unchanged |
| `0xfffffffb` | Workspace shorter than 64 bytes | Both writable spans unchanged |

Workspace words are required wire bytes, record count, original raw bytes,
input view bytes, complete-measurement flag `1`, and three zero words. Successful
output and workspace suffixes remain unchanged. Validation completes before
any writable span changes. The copy pass only begins after exact output
capacity admission.

## Exact producer contract

The view has the 160-byte `WJTRD01\0` header and 40-byte indices specified by the
typed-read owner. It must be ingress kind `2`, read-only kind `1`, contain at
most 100000 records, and describe at most 67108864 raw journal bytes. The index
starts at 160, its stride is 40, and payload begins immediately after the index.
Each payload starts at the next eight-byte boundary after the preceding
payload. Alignment bytes are zero; the view ends at the last actual payload
byte, without final padding. An empty collection has exactly 160 bytes.

Indices contain increasing physical line numbers, ordered nonoverlapping raw
spans, and exact encoded offsets and lengths. Each record contains the complete
256-byte successful `WJINGD01` header followed by one `WJINGE01` record. Header
status/category are zero; embedded offset is 256; the embedded length and
record count are exact. Each encoded record is bounded by its raw line length
plus 2048, the actual decoder's output contract. This bounds total wire length
below the reserved 32-bit return values without imposing an invented
serialization capacity.

The packer trusts the genuine decoder's typed-field representation. It checks
the producer envelope rather than repeating all 22 field decoders. The complete
ingress encoder validates every field in the public wire. A container from an
unrelated producer is outside this private composition contract.

## Capacity and operation order

A raw journal within 64 MiB may produce a typed wire larger than 64 MiB because
sequence-form records and omitted optional fields expand into the complete
typed representation. Packing therefore has no 64 MiB output ceiling. The
existing encoder measures the actual JSONL size and applies the original
byte/record limits before any replacement filesystem operation. Raw input,
typed-wire size, and final JSONL size are separate quantities.

## Qualification scope

The test builds fresh Direct and Selfhost native products. The native-only
observer composes the actual HIA line planner, full ingress decoder, packer,
and full ingress encoder. It checks complete fields, full-width integers,
Unicode/control escaping, options and nested provenance, map and sequence
forms, physical blank lines, record order, empty collections, owned capacities,
and exact output/workspace suffixes. Final JSONL is compared with a fresh
locked build of the unchanged original Rust encoder and concrete record types.

The full-size Selfhost fixture has exactly 64 MiB of represented raw journal,
100000 records, and a typed wire larger than 64 MiB. Its repeated small record
payload comes from one actual decoder invocation; its large record comes from
a separate actual invocation. It does not claim 100000 decoder executions.
Packing succeeds, then both the original and HIA JSON encoders refuse the
oversized final JSONL at the original encoding stage.

This component qualification does not claim that the complete typed-read
filesystem owner, application call sites, snapshot digest ordering, all worker
services, or the whole chain have been replaced. The original packages remain
retained, and global retirement and production gates stay open.
