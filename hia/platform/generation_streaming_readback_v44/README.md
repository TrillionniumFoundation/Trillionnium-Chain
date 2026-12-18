# Streaming public readback V44

V44 implements the public `NativeGenerationStoreV2::readback` result and its
single complete read snapshot in 68 HIA functions. Its output contains the
original Borsh serialization of all nine public `GenerationReadbackV2` fields:
statement, dispatch intent, job, verified result, failure, cancellation,
settlement, historical payment and resource charge.

The coordinator requests `BEGIN DEFERRED`, rechecks the actual schema and
journal identity, streams every event into the admitted native fold, checks
the effective recovery fence and requests the actual read `COMMIT`. It then
looks up the requested record and constructs the public output from the native
record bank. This preserves the original priority of replay, recovery and
COMMIT failures over an unknown-record error. It invokes no owner callback and
publishes no durable committed-checkpoint update.

The 5,800-byte record representation preserves the exact optional payloads and
the fields needed to reconstruct every public value. Job namespace, operation
and request identity come from the statement only after the original equality
checks have succeeded during replay. Verified header, artifacts, journal,
work, image and verifier identities follow the same rule. The retained receipt,
owned execution identity, measurements, failure data, cancellation reason,
complete settlement wire and complete historical payment remain byte exact.
Resource charge follows the original order: verified consumption, a present
failure measurement, then the original reservation. A measured zero remains
distinct from an absent measurement; a recorded failure overrun is retained.

## Private native interface

The only public object symbol is `trnm_g44_readback_step`. It has the existing
synchronous borrowed-buffer ABI: request bytes, a 1 MiB coordinator buffer and
a 1 MiB fold state. Record banks and physical SQLite statements belong to the
mechanical carrier. The coordinator requests the existing fold and private
bank-read actions; the archive embeds no SQLite implementation.

| Request offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 8 | `GQ44` and little-endian version 1 |
| 8 | 32 | Original journal identity |
| 40 | 100 | Original configuration |
| 140 | 8 | Little-endian operation 9 |
| 148 | 32 | Requested record identity |
| 180 | 80 | Optional effective recovery checkpoint |

Success places the envelope at coordinator offset 4096 and its complete length
at offset 24. The 112-byte header contains `GB44`, the body length, journal,
sequence, root and requested record. The body is 608–6109 bytes and concatenates
the nine original public Borsh fields in declaration order. The wire reader
checks the returned envelope and splits existing bytes; it calculates no
business result. Errors retain the typed GE32 transport and the read-only
`NOT_ATTEMPTED` durable-commit phase.

## Executed producer qualification

The first complete qualification executes 60 declared cases and 17,340 native
calls on each of Direct and pinned Selfhost. The complete observations agree.
Raw-object normalization, static archive membership, actual executed shared
image text and relocation readback, and inert-byte refusal controls pass.
The captured interval contains 74 source inputs and 24 observer/readback inputs.

The cases cover every public history prefix, current and stale recovery fences,
unknown records after a successful read COMMIT, all four failure kinds,
absent/zero/overrun measurements, cancellation preserving earlier values,
512-byte ASCII and UTF-8 job identities, a 4096-byte binary settlement wire,
verified resource boundaries, six 181-record bank cases and invalid appended
events observed after a valid opener. Twelve additional admission and transport
tests exercise omitted obligations, substituted methods, profile changes,
miscounted backends, incomplete or aliased source rosters and malformed returned
envelopes. These structural tests supply no execution qualification.

The separate original caller invokes `readback` on the unchanged a78f Rust
implementation and serializes its actual nine public fields. Its runner keeps
Rust 1.95, opt0/debug2/assertions/overflow checks, exact dependency sources,
actual compiler dep-info, the executed ELF and strict Clippy. That independent
run and the original/native comparison are tracked as separate acceptance
steps; the producer result alone does not complete them.

The real M12/Node readback carrier, complete current consumer compositions,
physical error-injection regressions, performance, cross-target acceptance and
old-package retirement remain separate obligations. No default activation or
whole-chain completion follows from this producer qualification.

## Reproduction

Use the clean Hepta checkout in `hia/toolchain.lock.json` as `HIA_TOOLCHAIN_ROOT`.
The selfhost compiler must be supplied explicitly with its actual SHA-256.
Choose fresh output directories outside the source tree.

```sh
python3 hia/platform/generation_streaming_readback_v44/authoring/generate.py --check
python3 -m unittest hia.tests.test_generation_streaming_readback_v44 -v
python3 -m hia.platform.generation_streaming_readback_v44.qualify \
  --output /path/to/fresh-native-output \
  --compiler /path/to/qualified-native-compiler \
  --compiler-sha256 ACTUAL_COMPILER_SHA256
python3 hia/platform/generation_streaming_readback_v44/run_original.py \
  --original-root /path/to/unchanged-a78f-checkout \
  --output /path/to/fresh-original-output \
  --input /path/to/exact-fixtures.jsonl \
  --cargo /path/to/pinned-rust/bin/cargo \
  --cargo-home /path/to/admitted-cargo-home
python3 -m hia.platform.generation_streaming_readback_v44.compare_original \
  --native-qualification /path/to/fresh-native-output \
  --original-observation /path/to/fresh-original-output \
  --output /path/to/fresh-comparison.json
```
