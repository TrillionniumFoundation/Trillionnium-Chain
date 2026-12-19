# Typed ingress update after a durable acknowledgement

This candidate implements the complete original `flush_submission` mutation
loop between `load_ingress_snapshot` and `save_ingress_snapshot`. Genuine HIA
machine code checks the typed private input, visits all 22 record fields,
updates every matching task in original order, runs the retained request-state
machine, and publishes a complete updated typed wire or the first state error.

The original snapshot reader, JSON serializer, compare-and-swap transaction,
Ack/Event/Progress owners and production dispatch are separate components.
This pure operation has no clock, file, lock, digest or Rust business callback.
The original Rust implementation and all original tests remain present.

## Ordinary Worker consumer

The normal Worker can select this operation at build time:

`TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE=selfhost cargo build --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-worker-agent --features worker-task-state-candidate`

The selected `flush_submission` branch keeps the original snapshot read and
digest-bound save. Its Rust boundary only marshals the complete 22-field typed
representation, including all five nested provenance options. HIA chooses every
matching record, validates each state transition and produces the replacement
wire. The boundary measures first, allocates the reported output and publishes
only after the second native call agrees with the first. It verifies the complete
u64 foreign return, result metadata, exact wire extent and untouched suffixes.

No-match results do not request a save. State failures retain the original
message-only `anyhow` error and do not publish the temporary snapshot; the
durable Ack still precedes this operation. Every unrecognized Ack status keeps
the original failed-submission target. A native refusal is terminal for the
selected call and never retries the Rust mutation loop.

The independently selected profile uses the existing
`worker-task-state-candidate` feature on an x86-64 GNU/Linux host and target.
An absent profile leaves the original consumer selected, including when Cargo
enables all features. Runtime environment variables cannot change the compiled
selection. The optional Ack, Log and TaskLock profiles can be composed with it.

`static_build.py` reproduces the import-free Selfhost object, renames its sole
public symbol and packs a deterministic static archive. Cargo verifies its
complete source manifest and archive before linking. The ordinary consumer gate
checks the entire entry and helper instruction section in each selected Worker:

```sh
python3 -B -m hia.tests.check_worker_ingress_flush_update_consumer \
  --output /absolute/new/path/ingress-consumer \
  --target-dir /absolute/isolated/path/ingress-target
```

Snapshot I/O, digest/CAS ownership, JSON serialization, command execution and
other Worker policies still have their existing owners. This selection neither
retires the Worker package nor closes its complete native-owner or service-budget
obligations.

## Private input

The stock selfhost entry is `f0(readbuf, mutbuf, mutbuf) -> u32`. Its foreign
borrowed ABI returns the operation status in the low 32 bits of a u64; high
bits must be zero. Each span is a live, disjoint, caller-owned allocation.
The input is immutable. The workspace requires at least 256 bytes; bytes after
that prefix and every unused output byte remain unchanged.

The request starts with this 96-byte little-endian header:

| Byte | Value |
| --- | --- |
| 0 | Eight bytes `WJIGFU01` |
| 8 | Header bytes, exactly 96 |
| 16 | Full u64 task identifier |
| 24 | Target state: 3, 4 or 6 |
| 32 | Bit 0: commit Some; bit 1: reveal Some; no other bits |
| 40 | Commit UTF-8 byte length |
| 48 | Reveal UTF-8 byte length |
| 56 | Reason UTF-8 byte length |
| 64 | Complete typed-wire byte length |
| 72, 80, 88 | Zero |

The header is followed by commit, reveal and reason bytes, then the existing
complete `WJINGE01` typed wire. Absent commit/reveal values have length zero;
Some empty remains distinct. All strings are valid UTF-8, every Option tag is
exactly zero or one, and every u64/u128/i32 retains its complete width. Nested
LLM provenance retains all five optional strings. The record count is at most
100000. No new 64 MiB limit is imposed on the typed private representation.
The subsequent unchanged JSON encoder enforces the original JSON byte limit.

The five replacements are `status`, `verifier_status`, `resolution_code`,
`commit_tx_hash` and `reveal_tx_hash`. Target 3 selects `REVEAL_SUBMITTED` and
`accepted`; target 4 selects `REJECTED` and `rejected`; target 6 selects
`FAILED_SUBMISSION` and `failed`. Every other field is copied byte-for-byte in
the typed representation. The original Unicode trim, ASCII-only normalization,
all seven states and all transition rules are imported without changing their
complete helper bodies or the existing global component manifest.

## Results and publication

| Return | Meaning | Output |
| --- | --- | --- |
| 0 | At least one matching record, all transitions valid | Complete updated `WJINGE01` |
| 1 | No matching record | Unchanged; no JSON encode/save is requested |
| 2 | First matching record with an unknown state | Original `RQSR0001` unknown-state record |
| 3 | First illegal matching transition | Original `RQSR0001` transition-error record |
| 100 | Malformed private representation or unsupported address span | Unchanged |
| 102 | Output shorter than measured requirement | Unchanged |
| 103 | Workspace shorter than 256 bytes | Both output and workspace unchanged |

For 0–3 and 102, the workspace begins with eight u64 words: `WJIGFR01`, result
kind (0–3), record count, total matching-record count, required output bytes,
first-error index (U64_MAX when absent), source state (255 when absent/unknown),
and target state. **Matching-record count describes the complete private wire;
it is not the number of records Rust modified before returning its error.**

The operation validates and measures before writing output. A second pass
publishes success only after capacity admission. State errors retain the first
original record index, display, detail and code. An unrelated record's status
is never interpreted as a request state. The complete typed representation is
still admitted, so malformed private bytes after a state error return 100;
such bytes cannot arise from the original already typed producer.

The Rust loop clones several strings before a possible state error; this pure
native measure pass does not allocate those strings. Normal-return equality
does not establish allocation failure, panic, unwind or timing equivalence.

## Qualification

Run the fresh gate with the pinned HIA compiler and Rust 1.95 toolchain:

```sh
python3 -B -m unittest -v hia.tests.test_worker_ingress_flush_update
```

`TRNM_INGRESS_FLUSH_UPDATE_EVIDENCE` selects a fresh retained output directory.
The gate extracts the original mutation loop, original declarations, original
encoder and all four request-status module files byte-for-byte. It builds the
original locked dependency projection, runs all seven original status tests,
and requires strict Clippy. The real original process supplies every expected
operation result. Successful HIA updates are fed to the genuine HIA encoder;
the complete JSON output is compared byte-for-byte with the original.

Regular cases cover all 7 × 3 transitions, the original status corpus, complete
field and integer preservation, all 32 provenance combinations, Some empty,
duplicates, first-error order, unrelated invalid statuses, and long strings.
Every case gets exact/short/zero output checks. Separate private controls cover
every truncation of a full record, tags, UTF-8, headers and lengths. Workspace
sizes 0–255, 256 and 257 are checked for every result kind.

The separate large gate uses actual 100000-record inputs, typed wire exceeding
64 MiB with no match and with large replaced values, and original JSON lengths
64 MiB minus one, exactly 64 MiB and plus one. Each original/native process
retains a 60-second deadline. Large native children declare a 1 GiB address
limit and do not change the ordinary test runner's limits. Complete raw command
streams are stored losslessly as XZ files and read back before accepting them.

Source intervals include the unchanged TaskLock 109, Ack 138 and Log 167 input
closures. Authoring byte changes, altered provenance, symlinks and hardlinks
are rejected. Failed observations remain separate from later successful runs.
This component does not retire a Rust package, qualify a complete Worker or
Node, activate production, or close the repository's global migration gates.
