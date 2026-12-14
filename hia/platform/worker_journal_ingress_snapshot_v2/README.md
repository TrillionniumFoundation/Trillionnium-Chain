# Ingress snapshot diagnostics from the same decoder invocation

The v1 snapshot owner retains a 256-byte classified decoder header when typed
decoding fails. Its decoder scratch is then released, so an unexpected decoded
string cannot be recovered from that header alone. This separately named v2
owner keeps the original snapshot operation and additionally publishes an
immutable owned diagnostic on that first typed failure.

The original v1 sources, constructors, products, source manifests and callers
remain unchanged. No ordinary Worker profile selects this component yet.

## Native operation

The checked adapter splice starts from the exact existing
[snapshot adapter](../worker_journal_ingress_snapshot/adapter_linux_x64.S).
Its successful path retains complete raw journal admission, genuine HIA typed
decoding of every nonblank row, then genuine HIA SHA-256 of the same retained
raw bytes. It preserves the complete public typed-view layout used by the HIA
ingress packer. The private digest marker and all public entries have fresh v2
names.

At the existing first typed-failure branch, the native owner calls
[capture.hepta](capture.hepta) while that invocation's original decoder output
and scratch mappings are still live. Genuine HIA checks the diagnostic header,
selects the decoded unexpected-string extent, and copies the exact 256-byte
header and that string into a separate allocation. It does not call the
decoder again, read or reopen a path, encode a JSON value, or call a Rust or
Python business function. The scratch and decoder output remain unchanged.

The platform adapter makes that diagnostic allocation read-only and
non-executable, completes the original scratch/output/raw cleanup order, and
publishes only the diagnostic owner. A successful read instead publishes only
the snapshot owner. Reader, private-ABI and allocation refusals publish neither.
The two output slots must be live, disjoint, and valid for the whole call.

Assembly implements the explicit Linux allocation, ownership, cleanup and ABI
boundary. The HIA constructor emits the reviewed platform object; its literal
object construction is separate from the genuine HIA parser, digest and
diagnostic-copy execution.

## Public ownership and bytes

[The C/C++ header](worker_journal_ingress_snapshot_v2.h) declares the v2 read,
snapshot view/metadata/record/digest/release, and diagnostic view/context/release
entries. A successful diagnostic view returns the following little-endian
private representation:

| Byte | Value |
| --- | --- |
| 0 | Eight bytes `WJIDG002` |
| 8 | Complete view bytes, 288 plus decoded string bytes |
| 16 | String present, exactly zero or one |
| 24 | Decoded string byte length, zero when absent |
| 32 | Exact original 256-byte `WJINGD01` decoder header |
| 288 | Decoded unexpected string, when present |

`Some("")` remains present with length zero. A non-string diagnostic has
present zero and length zero. The original numeric bits, token spans, field,
sequence length, nested-record kind, category, line and column remain in the
unchanged decoder header. `diagnostic_context` independently copies the physical
line, raw row offset/length, and complete raw journal length.

Borrowed diagnostic views remain valid until exclusive release succeeds. The
owner retains no caller path bytes or source file descriptor. The source file
can be rewritten or unlinked after return without changing the diagnostic.
Copied scalar/context data remains independent after release. A failed
`munmap` leaves the owner valid for retry under the existing release contract.

The ordinary 320-byte error output retains its field layout with new magic
`WJISER2\0`. Its typed diagnostic is byte-identical to the header in the owned
view. No stored or signed schema changes.

## Qualification

Use the pinned Linux x86-64 HIA compiler and Rust 1.95 toolchains:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest -v hia.tests.test_worker_journal_ingress_snapshot_v2
```

`TRNM_INGRESS_SNAPSHOT_V2_EVIDENCE` selects a fresh retained directory. Without
that variable, a fresh temporary directory is retained after both success and
failure. The complete gate rebuilds original Rust snapshot bodies from their
exact locked graph and freshly builds the reader, planner, ingress decoder,
digest, platform constructor and new genuine HIA capture object. It checks
complete final HIA text bytes and independently reruns the held compiler for
the new capture object.

The original/native pairs cover complete fields and widths, all 32 nested
option masks, first/later-row errors, CRLF and blank-line coordinates, syntax
and typed data errors, and raw UTF-8/record-capacity precedence. Diagnostic
lifetime observations include absent strings, empty strings, escaped controls,
NUL/Unicode, and a decoded string just over one MiB. Each original/native child
retains a 60-second deadline. Four C11/C++17 consumers at O0/O2 call the public
ownership API. Separate live-decoder capture controls check exact/short output,
preserved scratch/output suffixes and short input refusal.

Source-before/source-after, exact objects and original raw process streams are
retained. The qualification record reports only actually completed methods;
incomplete or failed methods cannot produce an aggregate PASS.

## Boundaries still open

This component preserves same-invocation typed diagnostic data. It does not
yet reconstruct a genuine Rust error through a sealed borrowed factory or
select the native snapshot/replace owners in ordinary Worker flush. Original
raw-reader UTF-8 failures still return classified offsets without retaining
their rejected raw allocation; that separate lifetime boundary is not changed.

The focused gate does not qualify a maximum 64 MiB diagnostic payload,
allocation-failure equivalence, panic/unwind or cleanup-failure equivalence,
source/backtrace positions, cross-target execution, whole-Worker/Node behavior,
production activation or Rust package retirement. Existing full-domain v1
gates and historical failures remain separate evidence.
