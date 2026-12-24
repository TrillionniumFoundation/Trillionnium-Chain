# Complete audit lookup label normalization

This component moves the ordinary Worker's lookup-label normalization into HIA. It treats the requested label as opaque text. The original fingerprint construction, stored fingerprint values, and cryptographic library calls remain unchanged.

The source is `src/worker_agent/audit_lookup.hepta`. Its byte-ABI entry is `f0(input: readbuf, output: mutbuf, scratch: mutbuf) -> u32`; static publication names it `trnm_worker_audit_lookup_hia_v1`.

## Actual ordinary owner

The oracle is the original `audit.rs::normalize_provenance_fingerprint_lookup` and its four actual `main.rs` helpers. Extraction checks every byte before compiling the original Rust with the standard library.

| Original function | Bytes | SHA256 |
| --- | ---: | --- |
| normalize_provenance_fingerprint_lookup | 1472 | e6a0e61a6f38c7c12fd8ad48a4cd475c45d1cea2f0601be8d1cefe236334f049 |
| normalized_optional_field | 184 | c59e5a45832adb590e0455eb5ad2e93fbfe32db927fa7fc7b2b2879033c11070 |
| trim_boundary_audit_fillers | 163 | 9aee024c4e24f5f1df7fdb8b55e70aabb6b24fa4228f9e5af037e82e4cdda32c |
| normalized_provenance_label | 436 | e7e038b694df17f7cb74d469549356d816e4fc4b6d790b2f7071a3d8afbc14be |
| is_invisible_filler | 1205 | 1064a78befdcc1194eb7ee6bedb593f46329f120fee1b91e96e8c9d1a4bf799c |

After migration the retained lookup function may have only the private name `normalize_provenance_fingerprint_lookup_original` under `#[cfg(any(not(worker_decisions_hia), test))]`. The test extractor reverses exactly that declaration and requires the complete original identity above. The four shared helpers are checked directly against their actual owner. An altered original is rejected before the oracle compiler is invoked.

## WFL1 input and tagged output

Input is the four ASCII bytes `WFL1` followed by the complete UTF-8 encoding of the input label. There is no count, length field, presence bit, or padding. Every byte after the magic belongs to the label. The empty payload is valid.

The ABI does not add a raw-label size cap. The caller supplies the complete borrowed span; all physical offsets use the pinned native 64-bit span representation. The original 128-byte limit applies only to the resulting normalized label, at the same point as the Rust implementation.

| Returned u32 | Output meaning |
| ---: | --- |
| 1 | One byte 0: semantic `None`. |
| 2 through 129 | Byte 1 followed by the complete nonempty, lowercase, printable ASCII label; returned length includes the tag. |
| 0xffffffff | Invalid magic, short header, or malformed UTF-8 anywhere in the complete payload. |
| 0xfffffffe | The whole input is valid, but the provided output span is too short for its semantic tagged result. |

Zero is not a successful return. Even a `None` result needs one output byte. There is no trailing NUL or newline.

Input and scratch are borrowed as disjoint spans. Neither is modified, including the full unused scratch span. A malformed input or insufficient output capacity leaves the entire output unchanged. A successful call writes exactly the returned prefix and preserves every remaining output byte.

## Ordered semantic rules

1. Validate the complete frame and UTF-8 before making normalization or capacity decisions. Invalid text at the end cannot be hidden by early length rejection or trimming.
2. Perform the original Unicode whitespace trim, then the original boundary trim of whitespace, control characters, and the 21 established invisible filler code points. Empty text yields `None`.
3. Run at most 16 peeling rounds. A round first checks matching single quotes, double quotes, or backticks at the two ends. If that branch does not match, it checks the corresponding backslash-plus-quote pair at both ends. A plain pair requires at least two bytes; an escaped pair requires at least four.
4. After a successful peel, repeat the whitespace and boundary trims. An empty result yields `None`. An unmatched outer pair ends peeling immediately.
5. Preserve the original final label rules: nonempty, at most 128 UTF-8 bytes, entirely printable ASCII, and no interior control or invisible character. All printable punctuation is allowed. Internal ASCII spaces are preserved.
6. Lowercase only ASCII uppercase letters. Check complete tagged-output capacity before writing any byte.

The existing trim helpers already preserve UTF-8 character boundaries. The native code carries start and end offsets into the original buffer, so peeling does not allocate or reconstruct intermediate strings.

## Why both real calls remain

Normalization has a 16-round limit and is not idempotent. The actual query handler normalizes the requested key for its hit indexes and top-level label. The existing generic query helper then normalizes that value again for record lookup. Replacing both calls with one result changes existing behavior.

For example, 17 nested matching quote pairs around `AbC` leave one pair around `abc` after the first call. The second call returns `abc`. Seventeen pairs around empty text return a nonempty quote pair first, then `None` on the second call. With 33 pairs, one remains after two calls. The HIA primitive implements one original call; the Rust consumer retains both original call sites and their order.

The paired test feeds the second native invocation from the actual first native output. It checks both against independent invocations of the original Rust oracle. Cases also cover first and second keys that differ and first-call success followed by second-call `None`.

## Explicit unchanged helper closure

Component includes select original functions explicitly; imports are not implicit re-exports.

| Owner | Imported original functions |
| --- | --- |
| codec/json_primitives.hepta | value_utf8 |
| oracle/values.hepta | or_character, or_char_size, or_space, or_trim_start, or_trim_end |
| worker_agent/audit_report.hepta | wa_read |
| worker_agent/audit_display_labels.hepta | wp_printable |
| worker_agent/audit_provenance.hepta | ap_boundary, ap_trim_start, ap_trim_end, ap_lower |

The WPP1 entry is not called. No existing helper or existing component entry is edited. Each imported component passes its own original Core verification before the new caller is assembled.

## Paired native verification

`hia/tests/test_worker_audit_lookup.py` contains four substantive tests:

- Exact original normalization on both Direct and Selfhost backends: Unicode whitespace and fillers, C0/C1 controls, every ASCII byte, all matching and mismatching quote forms, printable punctuation, byte-length boundaries, mixed wrappers, and deterministic varied strings.
- Full UTF-8 validation priority over normalization and capacity, with malformed headers and early or late malformed text. Every refusal verifies the entire output and scratch remain unchanged.
- The full 16-round behavior and actual consecutive calls, including depths 16, 17, 32, and 33 and a second semantic `None`.
- Raw input much longer than 16 KiB that normalizes to exactly 128 bytes, exact and short capacities, output tails, all original-source identities, and pre-compilation refusal after an original function changes.

The existing Direct/Selfhost Python test infrastructure keeps its established input and mutable-span limits. Those are fixture limits, not this component's production input contract. Wider actual Selfhost ABI coverage belongs in the separately linked Rust boundary harness.

Each ordinary oracle request uses an unambiguous u64-length binary frame and records complete request bytes, stdout, stderr, and actual process status. Each native subprocess likewise retains its exact input protocol and complete observation. A trap, timeout, launch failure, missing observation, or changed source is a failure.


The external qualification of this source completed four tests with 1,900 original semantic vectors and 9,580 actual native calls: 4,790 on each backend. Every test passed. The independently emitted and executed shared libraries matched in full bytes. The reference binary was built from the five byte-exact ordinary Rust functions with pinned Rust 1.95.0; no host substitute implemented the native normalization. Complete first and second-call input/output evidence is retained. Ordinary Worker integration and its real CLI are qualified separately.

The retained preparation failures are explicit: the first Core attempt omitted required original helper declarations from the new caller's include list; the next attempt failed in a diagnostic regular expression before native construction. The final explicit include closure passed Core. The 7,740-byte new kernel itself was unchanged across these preparation attempts.
