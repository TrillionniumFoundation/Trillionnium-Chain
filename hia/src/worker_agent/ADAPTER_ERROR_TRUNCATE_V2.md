# Current Worker diagnostic truncation, v2

This candidate implements the pure `truncate_for_error` function in the actual
ordinary Worker's `src/main.rs`. Both active diagnostic paths in
`run_llm_adapter_once` call it with a scalar limit of 512 after the existing
stdout/stderr decode and trim. Those preceding operations and the adapter
process remain outside this component.

The retained v1 component and its historical observations remain unchanged.
V2 removes its private 65,536-byte input ceiling and replaces its five-digit
counter sizing with a decimal digit loop. The current Rust formatter has no
such byte ceiling. Unicode scalars, including NUL, combining marks and joiners,
each count once; grapheme clusters are not the counting unit.

## Frame and result

The new private namespace is `WET00002`. Its input is this eight-byte tag, an
unsigned little-endian 64-bit scalar limit, and all typed UTF-8 text bytes.
It does not impose a policy length ceiling. The admitted native target uses
64-bit extents. Text within the limit is copied exactly; truncated text contains
the first limit scalars followed by the original
`…(truncated, N chars total)` with the shortest decimal total.

Output is an unsigned little-endian 64-bit byte length followed by the exact
rendered UTF-8 bytes. Status 100 means malformed framing or invalid UTF-8;
status 102 means insufficient output space. All UTF-8 is validated before
output capacity is considered. Every refusal preserves the complete output and
scratch. Successful output preserves its unused suffix and all scratch bytes.

Capacity is checked by subtracting the fixed header, prefix and suffix from
the actual available extent before computing a total or writing any byte.
This avoids turning a size overflow into a successful short output. There is
no allocation, filesystem access, process execution or I/O in the kernel.
Existing dependencies provide UTF-8 validation, word copying and endian loads
and stores; no hash or cryptographic operation is changed.

## Genuine current original

The new differential copies the complete actual Rust workspace and appends a
test-only observer. It calls the actual current formatter, with its body
unchanged, and compares the native output byte for byte in that complete
Worker. It also executes the existing
`truncate_for_error_marks_truncated_payloads` regression. The source guard
pins the formatter and the full actual `run_llm_adapter_once` declaration,
including both real callsites. It never uses the detached historical
`adapter_retry_policy.rs` or `adapter_retry_ops.rs` as an oracle.

The guard permits a future explicit `truncate_for_error_original` declaration
name while requiring every other formatter byte to match. The original build
clears all Worker native-profile variables and verifies pinned Rust. Source
snapshots and complete command streams, exit codes and failures remain in the
requested external evidence directory.

The corpus contains 1,497 cases per backend, including Unicode scalar
boundaries, embedded NUL, empty input, zero and full-width limits, and decimal
counts from one through seven digits. Selfhost adds six cases above one MiB,
including unchanged outputs above one MiB. Those calls use owned spans in the
complete Worker observer; the shared `NativeModule` mutable-buffer fixture
limit is unchanged. The stock Direct wrapper retains its existing one-MiB
fixture extent. Common cases fit that extent.

```sh
TRNM_HIA_TRUNCATE_EVIDENCE=/tmp/trnm-worker-truncation-v2-evidence \
  python3 -B -m unittest -v hia.tests.test_worker_active_error_truncate
```

Set `TRNM_HIA_TRUNCATE_BACKEND=direct` or `selfhost` to run one backend; the
default runs both. The evidence directory must be new. The test-only shared
library ABI packs its status into `u64`; the raw kernel entry itself returns
`u32`. A future static consumer must use the raw signature.

## Recorded native qualification

The isolated Linux qualification completed all eight tests in 44.381 seconds.
Direct matched 1,497 valid original outputs; Selfhost matched 1,503, including
six additional calls above one MiB. Each backend also passed 628 malformed
frame/UTF-8 cases and the unchanged original truncation regression. The largest
Selfhost input and unchanged output were 1,980,000 bytes. Both complete Worker
copies preserved all 1,842 original workspace source files; every recorded
command exited successfully. Neither backend used a fallback.

The retained shared-library hashes are
`09b4b9b80c7564424f2d97172eedfecdd27b36014eadfffdb81ba97baec55bba`
for Direct and
`aa375faa692784a0190c84545f3f8ac5a1c6ec14e893ca7e037a451b8a810d2d`
for Selfhost. The emitted receipts and artifact hashes were independently
cross-checked. An earlier compilation refusal caused by duplicate SSA names
remains in the first run's logs; the successful run uses the corrected v2
source and a new evidence directory.

This qualification covers the kernel and its genuine current formatter oracle.
The separate ordinary static consumer requires its own selected/default Worker
qualification. Production activation and package retirement are not accepted
by either the kernel test or this document.
