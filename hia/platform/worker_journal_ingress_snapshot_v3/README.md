# Same-read ingress UTF-8 failure ownership v3

This candidate closes the raw UTF-8 ownership seam left explicit by
[snapshot v2](../worker_journal_ingress_snapshot_v2/README.md). A failed native
read now retains its actual immutable raw allocation, alongside the original
validator's offset and error length. A sealed Rust loan can construct the
genuine owned `std::str::Utf8Error` and its original `anyhow::Error` conversion
without opening a path, reading a descriptor, or decoding JSON again.

It is a new component and ABI. `frozen_v2.json` binds all 19 v2 source and test
inputs; both build and qualification refuse a changed prior input. This work
does not select a production Worker consumer, replace the native flush adapter,
or close the earlier v2 combined 60-second acceptance deadline.

## Original failure order and ownership

The unchanged active `worker_journal::read_raw` first opens and locks the actual
regular file, checks its named identity, and calls `read_locked`. That operation
checks initial byte capacity, reads bounded bytes, checks actual capacity and
the final LF, validates UTF-8, and finally counts nonblank records. An error
returns before `read_raw`'s second named-file check. Its `?` conversion wraps
the genuine `Utf8Error` without adding textual context.

The new reader preserves that order. The same genuine HIA validator invocation
which detects invalid UTF-8 supplies the diagnostic. On that branch, the native
reader stores the diagnostic in its fresh private header, makes the actual
raw mapping read-only, and drops the actual File owner before publishing the
failure owner. It does not recopy, reopen, or reread the raw history, and it does
not invoke the native validator twice. Protection failure takes the existing
cleanup path and does not publish an owner.

The preceding final-LF requirement means an admitted UTF-8 failure has
`error_len = Some(1..3)`. A truncated sequence with `error_len = None` cannot
reach this branch. The native error still reports status `6 << 32`, phase 1,
and the validator's exact `valid_up_to` and `error_len`.

| Representation | v3 identity and meaning |
| --- | --- |
| Outer error | 320 bytes, fresh `WJISER3\0` magic |
| Private raw allocation | `WJRAW003`; words 13–15 hold the UTF-8 status, valid prefix length, and error length |
| Private reader response | `WJRSP003` |
| Private successful snapshot | Fresh `WJISN03\0` digest marker; existing public `WJTRD01\0` view stays byte-compatible |
| Private JSON diagnostic | Fresh `WJIDEO03` owner; unchanged public `WJIDG002` diagnostic view |
| Copied UTF-8 context | Six `u64`: raw bytes, valid prefix length, error length, actual read calls, initial metadata length, allocation bytes |

## Public C and Rust boundaries

`worker_journal_ingress_snapshot_v3.h` declares twelve native symbols. The new
`read_v3` takes six required, disjoint arguments: path bytes, path length,
snapshot output, error output, JSON diagnostic output, and UTF-8 owner output.
Writable outputs remain unchanged unless their corresponding result is
published. Success publishes only a snapshot; a typed JSON failure publishes
only a JSON diagnostic; the exact UTF-8 status publishes only a UTF-8 owner.
Other failures publish no owner.

`utf8_view_v3` borrows the immutable bytes from the actual read.
`utf8_context_v3` copies inert scalar observations. `utf8_release_v3` releases
the actual mapping; a failed release keeps the owner available for retry.
Native callers must obey exclusive read access to the embedded reader's one
statx cache and preserve all owner and borrowed-view lifetimes.

`rust_boundary.rs` implements the safe boundary with private unique tokens,
sealed `BorrowedUtf8Failure`, lifetime-bound byte slices, and thread-affine
owners. A native read is serialized by the same Rust gate used for all three
outcomes. Its strong exported symbol refuses duplicate wrapper modules and
independently compiled wrapper crates within one linked Rust artifact.
Separately dynamically loaded Rust owners are outside this qualification.
`try_release` needs exclusive access and retains the owner on failure. `Drop`
attempts release once; an OS refusal leaks the mapping and is not reported as
successful cleanup.

`utf8_error.rs` accepts only the sealed actual loan. Public
`std::str::from_utf8` operates on those retained bytes to create the real scalar
error, whose offset and length must agree with the same native invocation.
This adds UTF-8 validation work at the error-construction boundary; it does not
claim the original error-path timing. It accepts neither a caller DTO nor
synthetic raw data. `original_journal_error` converts this concrete error into
the ordinary owned Anyhow value. The owned error remains usable after source
removal, native release, and reuse of the native image.

The existing genuine Serde factory is imported from its frozen v2 source and
bound to v3's sealed JSON loan. No v2 source is edited. Four applicable original
v2 Rust regression methods are checked against their exact source bodies. The
single v2-only method which requires UTF-8 to remain unmapped stays unchanged in
the v2 suite; the v3 suite instead executes three new actual-UTF-8 methods.

## Actual native construction

`compose_reader.py` and `compose_adapter.py` perform checked extensions of
frozen original assembly. The two `authoring` generators emit new HIA platform
constructors. These constructors are identified as platform construction, not
new business kernels. Every build executes both actual constructors, verifies
their bounded controls and unchanged input/scratch, and reproduces their
objects with the held pinned native compiler.

`build.py` freshly builds the unchanged genuine HIA validator, complete ingress
decoder, planner, acknowledgement decoder, digest and capture components. It
then binds the new reader and owner, verifies exact embedded native bodies,
the RX/RW segment separation, non-executable stack, public symbols, complete
link inputs, unchanged producers, and unchanged v2 source. The intermediate
v2 build supplies component provenance; a v3 runtime call selects only the new
v3 reader.

| Native artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| New private reader | 53,248 | `0b10f17830241d787b1df7797d7f34132d02b1dff95dedea8198a7b280054a0a` |
| New owner object | 60,752 | `191fc3778c8e0ab90291a9548080c5fdf47b16b19b7454b626f74f753d68001b` |
| Linked v3 owner | 840,056 | `2759d68403c83b2c5ba863016d850664d8c76d0cb8fb27f3ed0799b5a2608201` |

## Qualification

With the repository's pinned HIA and GNU Rust 1.95 toolchains available:

```sh
python3 -B -m hia.platform.worker_journal_ingress_snapshot_v3.qualify \
  --output /absolute/new/evidence-directory
```

`--original-evidence /absolute/prior/native-qualification` can reuse the actual
locked original Rust dependency build. The gate separately checks its active
source bodies, complete projected lock, package/feature graph, compiler, actual
retained artifacts, and every registry archive/source file. Consumed native,
compiler and library identities are frozen before and after the new runs. It
never promotes an old native qualification receipt to changed source. Without
this argument the original reference is freshly compiled with its existing
locked build limits.

The gate freshly constructs v3 on the exact current source under a 60-second
native-build command limit. Its separate actual Rust consumer command also has
a 60-second limit. All commands retain raw output, status and duration. A
timeout or failed method leaves aggregate status `FAIL`; no caught subtest can
contribute a successful completion record. These are v3 component scopes and
do not alter or close the earlier failed v2 combined gate.

The exact seven-method Rust roster includes 816 ordinary original/native UTF-8
pairs across error lengths 1–3 and 64 KiB read boundaries; three source-unlink,
actual-release and image-reuse histories; an actual complete 64 MiB invalid
UTF-8 history; and original incomplete-record, record-capacity and metadata
byte-capacity precedence. Each pair compares concrete error Display/Debug,
Anyhow Display/Debug and alternates, source and chain, genuine downcast, exact
offset and length, actual raw bytes, descriptor closure, mapping permissions,
and post-release owned errors. The 64 MiB case qualifies actual raw retention,
not the maximum decoded JSON diagnostic string.

The four retained regression methods compare 3,133 genuine original/native
Serde failures, 318 successes, five JSON diagnostic lifetime histories and 64
safe parallel reads. Four C11/C++17 consumers at O0/O2 exercise actual UTF-8
ownership through source unlink and release. Sixteen ordinary compile/link
controls require lifetime, private-token, thread-affinity and duplicate-owner
refusals; none execute an invalid native pointer or duplicate-owner program.
Changed Rust sources and tests receive strict Clippy and formatting checks.
The original copied journal module retains its explicit lint exclusion, and
the fixed 320-byte native error retains its documented enum-size exception.

This does not qualify allocation/protection/release failure equivalence,
panic/unwind or backtrace source positions, per-syscall buffering and timing,
dynamic multiple-wrapper loading, other targets, the ordinary Worker product,
or Rust retirement. Those boundaries remain explicit.
