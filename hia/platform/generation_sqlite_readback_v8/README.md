# Historical generation readback core v8

This additive HIA core implements the complete bounded historical readback value. It validates every original journal row, replays the full history without a proposed event, and publishes all nine original public fields. Frozen Rust and HIA replay components remain unchanged.

It is a value core. SQLite open/schema admission, acquisition of a physical read-only snapshot, close/free before outer publication, and the live recovery fence remain separate work. The normal gate's Python SQLite reader transports disposable fixtures only.

## Native path

The entry captures the whole request into one private HIA allocation. Expected identity/configuration must match snapshot metadata. Every row passes exact extent, original sequence/hash, complete Borsh decoding, and original semantic replay, including the all-record task/operation census. The new loop stops at exact history end and verifies the final head. It calls neither the old proposed-event tail nor an append.

A second scan of the same capture retains six optional payload spans. Each slot is assigned once and must agree with the final native map flags. Original State::apply requires the affected Option to be absent; duplicate raw optional events are refused by the full fold. Public Update::Replay calls do not append events and do not imply last-write-wins selection.

No host Boolean verdict, decoded Event, selector, state map, resource charge, or expected readback value is supplied to HIA.

The stable composable entry is gr8_readback(r:readbuf,o:mutbuf,w:mutbuf) -> u32. The byte-export f0 is a thin call to that same checked native entry. An outer HIA owner may include gr8_readback and the explicitly declared helper roster, supply its own private output candidate, then publish only after its physical cleanup succeeds.

## Private request and publication

All integers use little endian. This new private wire is not an existing Rust ABI.

| Request offset | Bytes | Field |
| ---: | ---: | --- |
| 0 | 4 | GRQ8 |
| 4 | 32 | Expected retained journal identity |
| 36 | 100 | Original Borsh ConfigurationV2 |
| 136 | 32 | Requested record ID |
| 168 | 4 | Raw snapshot length |
| 172 | variable | Full raw snapshot |

The snapshot contains journal (32), configuration (100), event count (8), head (32), then rows of sequence (8), stored root (32), payload length (8), and original Borsh Event. This raw count/SHA-256 head is distinct from the public recovery checkpoint sequence/SHA-512 root. Snapshot extent is 172..1,044,480 bytes, request maximum 1,044,652; max_records is 1..4096, count at most max_records times 12, and Event size 1..16384.

The future owner must supply its actual retained configuration and identity. This core does not establish their authority.

The 112-byte output header is GRB8, body length (u32), journal (32), raw event count (u64), raw head (32), and requested ID (32). The body contains original Borsh fields in order: statement, dispatch_intent, job Option, verified Option, failure Option, cancellation Option, settlement Option, historical_payment Option, resource_charge.

GenerationReadbackV2 itself does not derive Borsh. The reference calls actual public store.readback(id) and serializes each of its nine public fields separately with the original field implementation.

| Option | Raw Event offset | Complete payload bytes |
| --- | ---: | ---: |
| Job | 33 | 101..612 |
| Verified | 249 | 338 |
| Failure | 33 | 34 or 66 |
| Cancellation | 33 | 32 |
| Settlement | 249 | 37..4132 |
| Historical payment | 33 | 321 |

Strings and opaque bytes retain their original representation. Settlement includes operation and vector length; payment includes its own 176-byte anchor, even after another record advances the global anchor. Some of a zero cancellation hash stays Some.

Resource priority is original verified consumed, then failure.consumed when Some, then original statement cap. Measured zero stays zero, unknown keeps the reservation, overruns are not clipped, and cancellation does not clear cost. Body minimum is 608 bytes, conservative maximum 6109, paid maximum 6011. Publication maximum is 6221, work minimum 1328. Output/work suffixes remain untouched.

| Code | Private meaning |
| ---: | --- |
| 0 | Complete native publication |
| 100 | Request/pin/configuration framing refused |
| 101 | Original row/hash/history admission refused |
| 102 | Output or original replay capacity unavailable |
| 103 | Original hash contract failure |
| 104 | Private allocation unavailable |
| 107 | Span/projection inconsistency |
| 108 | Query absent after a valid complete history |

Only the completed private packet is copied to caller output after all admission, projection, and capacity checks. Private statuses are not a claim of full public Rust error-order equivalence.

## Integration and actual normal gate

Merge the two exact component-fragment.json entries into the central manifest before execution. The gate refuses unregistered/changed entries. frozen-inputs.json binds original replay/hash/fixture/reference bytes; row_binding.hepta is an exact rename of the original row function.

After the original project preflight and with real pinned Hepta/E3, official pinned Rust/Cargo and locked dependencies:

    python3 -B -m unittest hia.tests.test_settlement_generation_sqlite_readback_v8 -v

HIA_GENERATION_READBACK_V8_EVIDENCE selects an absolute fresh directory. For CI use a child of the existing uploaded hia-observations directory. This module name belongs naturally to the existing general-settlement shard.

The gate builds the immutable original journal writer and new public readback adapter against the actual Settlement crate and locked SQLite. It executes eighteen normal histories on Selfhost and Direct before obtaining original readback bodies, then compares all nine fields byte-for-byte. Cases cover two real durable journals, paid-history prefixes, Unicode jobs, opaque settlement bytes, unknown/zero/overrun costs, cancellations, and multi-record payment-anchor preservation.

The original replay mode calls bind_job/fail/cancel/record_payment where applicable and requires unchanged readback/checkpoint. One paid fixture calls the real reobserve_payment method with a distinct later anchor and requires unchanged historical payment/journal. Its fixture callback provides only a typed payment observation, not funding authorization or proof verification.

Command stdout/stderr, source intervals, native build receipts/images, exact inputs/outputs and all original bodies are retained. NORMAL_CORE_PASS requires actual execution and comparison on both backends; source inspection or compilation alone is insufficient.

Full-capacity/public-error/lifetime qualification, production activation, live authorization, and retirement of the Rust SQLite owner remain open. A physical read-only snapshot/retirement/publication wrapper is the next independent layer.
