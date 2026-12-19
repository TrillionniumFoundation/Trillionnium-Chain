# Streaming recovery checkpoint V45

This development producer implements the original public
`NativeGenerationStoreV2::recovery_checkpoint_v3()` decision in HIA. It validates
the complete journal in one borrowed SQLite read transaction, hashes the original
recovery context and checkpoint, and publishes the two public fields only after
the actual read `COMMIT` succeeds.

The original method does not validate `recovery_expected_v3` or update
`recovery_committed_v3`. G45 therefore has no fence input, owner callback, record
lookup, durable write, committed-head observation, or second snapshot. In
particular, a valid external append may change the returned physical checkpoint
while the surrounding `with_recovery_fence_v3` call retains its prior fallback.

## Private boundary

The entry is `trnm_g45_checkpoint_step`, with the existing
`f0(readbuf, mutbuf, mutbuf) -> u32` byte ABI and two 1,048,576-byte buffers.
The request is exactly 148 bytes:

| Offset | Bytes | Value |
| --- | --- | --- |
| 0 | 8 | `GC45` followed by `01 00 00 00` |
| 8 | 32 | Retained journal identity |
| 40 | 100 | Original Borsh configuration |
| 140 | 8 | Little-endian operation 10 |

The successful 72-byte publication at coordinate offset 4096 contains a
little-endian `u64` sequence followed by the original 64-byte root. Coordinate
offset 24 is 72 and terminal phase is 997. The public Rust structure does not
define a Borsh encoding; this is a separately named private transport.

The SHA-512 inputs retain the original signed domains, configuration-length
encoding and big-endian checkpoint sequence. The output packet's little-endian
sequence does not alter those hash inputs or any stored schema. A checked full
replay precedes context hashing; malformed schema, journal, metadata, event root,
event encoding, state or final head retains its original error priority.

Requests use the existing physical SQLite actions 1 through 13 and native fold
action 32. Actions 6, 16 through 20, 33 and 34 are not used by this read operation.
The separately admitted V34 fold owns the complete original record/operation
domain and physical banks. Physical error objects remain invocation-local tokens
in the retained GE32 channel. Read-only errors keep its durable-write commit
phase `NOT_ATTEMPTED`; an error acknowledgement never publishes the prepared
checkpoint bytes.

## Actual qualification and original comparison

The admitted program has 66 functions. Fresh Direct and pinned Selfhost runs
each executed 96 cases and 11,575 actual native calls. Both include independent
raw-object normalization, archive-member and final ELF relocated-text readback.
The captured native interval contains 73 source inputs and 23 observer inputs.

The 96 fixtures include 57 successful cases and 39 refusals. They cover empty
and complete lifecycle histories; failure, cancellation and unknown measurement;
configuration and journal context changes; active current, stale, foreign and
maximum-sequence fences; external appends; 512-byte UTF-8 jobs; 4096-byte wires;
181 records across bank boundaries; exact schema text; restored CHECK-invalid
metadata; sequence, payload, root and final-head corruption; and competing error
priorities. Fixture corruption happens after the genuine original opener has
accepted the valid prefix.

The independent caller invokes the genuine public implementation at
`a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c`. It copies no `State` or `Event`
implementation. Its actual Rust 1.95 compiler, opt-level 0, debug-info 2, debug
assertions and overflow checks are retained, and strict Clippy is required. An
explicitly admitted completed original target may supply dependency caches; the
new caller has its own package and ELF, and prior executed images, dep-info and
receipts are protected and rechecked.

The strict comparator checks all 96 cases against each backend, both public
fields, exact private packets, the complete persistent database image, typed
Invalid errors and outer-fence fallback values. It reopens the original Git
source, compiler tools, dep-info and locked registry, rechecks the actual native
objects, archives and ELF text, and verifies the entire read interval. It does
not execute another native or original program. Metadata controls alone do not
grant execution qualification.

## Reproduce with explicit source and evidence directories

Run the repository preflight before builds. Use the pinned Hepta checkout and
its independently admitted E3 compiler; no backend fallback is selected.

```sh
python3 -B hia/platform/generation_streaming_checkpoint_v45/authoring/generate.py --check
python3 -B -m unittest hia.tests.test_generation_streaming_checkpoint_v45 -v
python3 -B -m hia.platform.generation_streaming_checkpoint_v45.qualify \
  --output "$NATIVE_OUTPUT" --compiler "$PINNED_E3" \
  --compiler-sha256 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54
python3 -B hia/platform/generation_streaming_checkpoint_v45/run_original.py \
  --original-root "$GENUINE_A78_SOURCE" --output "$ORIGINAL_OUTPUT" \
  --input "$EXACT_FIXTURES" --cargo "$PINNED_CARGO" --cargo-home "$ADMITTED_CARGO_HOME"
python3 -B -m hia.platform.generation_streaming_checkpoint_v45.compare_original \
  --native-qualification "$NATIVE_OUTPUT" --original-observation "$ORIGINAL_OUTPUT" \
  --output "$FRESH_COMPARISON"
```

`EXACT_FIXTURES` is the complete ordered JSON-lines output of `fixture_rows()` in
[observe.py](observe.py). Every source named by
[comparison-inputs.json](comparison-inputs.json) is mandatory. The standalone
archive builder emits `libtrnm_generation_checkpoint_v45.a` and
`v45-native-build.json`; archive emission alone is not qualification.

This producer does not migrate `open`, initialization, path or WAL policy, or the
Rust `snapshot` used by `open`. Existing V22 and V44 components are unchanged.
Real M12/Node carrier integration, full current feature compositions, physical
fault and crash coverage, non-x86 targets, performance, default activation and
original Rust retirement remain separately recorded obligations.
