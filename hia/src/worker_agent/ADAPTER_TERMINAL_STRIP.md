# Actual Worker terminal-control cleanup

`adapter_terminal_strip.hepta` implements the complete text behavior of
`proof_adapter.rs::strip_terminal_control_sequences`. The ordinary selected
Worker calls this native entry from its existing standard-response parser and
auditable-value predicate. The default profile keeps the exact original Rust
declaration, with only its explicit `_original` name.

The input is a borrowed, complete UTF-8 span. There is no application byte limit.
The function validates the entire input before measuring or writing output,
including bytes inside an ignored or unfinished terminal sequence. Invalid UTF-8
returns status `100` with output and scratch unchanged. This refusal is outside
the original `&str` domain; all valid input follows the original scalar rules.

The result consists of an eight-byte little-endian byte count followed by the
sanitized UTF-8 bytes. Output capacity is checked by subtraction before any
write. Insufficient capacity returns `102` without changing output or scratch.
Success returns `0`, writes exactly the header and result, and preserves every
remaining output byte. The output cannot exceed the input byte length.

The native state machine preserves LF, CR and HT, removes the remaining C0 and
C1 control scalars, and preserves all other Unicode scalars. After ESC, CSI ends
at the first ASCII character from `@` through `~`. OSC ends at BEL or ESC followed
by a backslash. DCS, PM and APC end only at ESC followed by a backslash. Other ESC
pairs consume exactly one following Unicode scalar; an incomplete sequence is
discarded through the end of input. These are the actual existing Worker rules.

`terminal_control.rs` uses the raw static-entry ABI: six pointer/`usize`
arguments and a `u32` result. It checks output width, untouched output suffix,
unchanged scratch, and final UTF-8. Input is borrowed directly. A selected-native
failure is returned to the selected caller and is not retried through Rust.
The test-library `f0` wrapper has its separately established packed `u64`
result; the observer and production declarations intentionally match their own
respective emitted ABI.

## Original-source comparison

`worker_terminal_control_original.py` binds the complete prior active proof
adapter to SHA-256
`1155ab4ae4a79f349aaebe2ce1d3afcbabd3b5c3dee2044a698aae1e294e2c17`.
Its inverse accepts only the exact selected-dispatch region and exact new test
module. It restores that complete file, including the existing model-output
dispatch and selected tests. The original cleaner, standard parser, and
auditable-value predicate also retain independent exact declaration hashes.

The two reference caller declarations in the ordinary Rust test module are
copied from the actual prior source. The guard permits only the declaration
renames and their single explicit call to the retained original cleaner. A
reference caller reaching the selected cleaner, or any other changed byte in
these bodies, is rejected.

`test_worker_active_terminal_control.py` builds a complete current Worker copy
with its original cleaner and a temporary observer, links the actual emitted
Direct or Selfhost image, executes seven existing parser regressions, and
compares exact original/native bytes for every valid Unicode scalar, terminal
states, seeded mixed sequences and large inputs. Selfhost additionally covers
complete input and output spans beyond one MiB. The stock Direct test wrapper's
one-MiB fixture extent is recorded separately and is not an application limit.
Malformed UTF-8, ignored invalid suffixes, exact output capacities, untouched
output tails, input bytes and scratch bytes receive independent native checks.

The ordinary Worker suite includes three shared comparisons in both default
and selected profiles: exact cleanup, the actual standard-response parser's
fields/errors, and the actual auditable-value predicate. Native emission,
ordinary suite results and source bindings are evidence from executed commands;
this document does not replace those results.

## Reproduction

From an admitted source checkout with its pinned Rust and HIA toolchain:

```sh
python3 -B -m unittest hia.tests.test_worker_terminal_control_original -v
TRNM_HIA_TERMINAL_BACKEND=both \
TRNM_HIA_TERMINAL_EVIDENCE=/absolute/new/evidence-directory \
python3 -B -m unittest hia.tests.test_worker_active_terminal_control -v
```

Use a new external evidence directory. Complete stdout, stderr, command status,
native receipts and source snapshots are retained there. The existing
`hia.platform.worker_decisions` builder, qualifier and seven profile checks
cover the selected ordinary Worker after this entry is registered.
