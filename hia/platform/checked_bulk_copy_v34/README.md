# Checked bulk copy V34

`copy.hepta` provides `g34_copy` for a read-only source and `g34_wout` for a
mutable source borrowed for reading. The two buffers must have distinct
owners. Each helper preserves the corresponding original `cp_copy` or
`cp_wout` return value and failure behavior.

For a nonempty valid range, the helper checks both offsets and then checks
each length by subtraction. It performs one HIA `buffer.copy_range` operation.
The checks avoid overflowing `offset + length`. A zero-length request retains
the original wrapping return value without rejecting an otherwise unused
offset. An invalid range enters the original scalar loop, retaining every
byte written before its first out-of-range access traps.

The scalar bodies come directly from the pinned control-plane source.
[authoring/generate.py](authoring/generate.py) checks that source and its SSA
authoring helper before producing this component. Regeneration is exact:

```sh
python -B hia/platform/checked_bulk_copy_v34/authoring/generate.py \
  --reference-root . --check
```

The native development probes compared valid ranges, empty ranges, maximum
integer offsets, partial writes before a trap and very large counts. Both
Direct and Selfhost executed the same 38 cases: two source kinds for each of
19 range cases. All 76 paired observations matched the scalar source,
including the process signal and every destination byte. Overlapping buffers
with the same owner are outside this component's contract; `cp_wcopy` keeps
its original implementation.

The first consumer is the separately named
[streaming bulk fold](../generation_streaming_bulk_fold_v34/README.md).
