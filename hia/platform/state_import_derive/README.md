# Complete canonical derivation data in private native custody

This component derives the complete minimal operation stream between two already
sealed native target rowsets. Both input handles refer to immutable private
groups. HIA compares their actual unsigned namespace/key tuples, omits equal
values only after comparing every byte, retains insertion or change to an empty
value as `Some(empty)`, and emits deletion as `None`. It computes each complete
original operation digest and the duplicate-last Merkle root in native code.

## Exact boundary

The active original `derive_incremental_delta_v0` first validates both contexts
and both row vectors, calls `TargetRootBuilderV0` for the two application roots,
checks context/root linkage, and only then constructs this canonical operation
stream. The intended verified variant additionally requires real opaque source
checkpoint custody. This component implements the complete **data producer**
after the rowset custody boundary; it does not implement the missing application
root mapping, root owner, or source finality verifier.

The result has a distinct private kind, **7**. Existing pure delta APIs accept
kind 6, and target row APIs accept kind 4. A kind-7 result cannot be passed to
native delta validation or projection, reinterpreted as a verified checkpoint,
or promoted into an authenticated `IncrementalStateDeltaV0`. Its metadata
contains actual row counts, row commitments, and the derived Merkle root. It
does not contain caller supplied context or application-root claims. The
mechanical ELF's inherited second image slot remains byte-bound but is never
dispatched by this owner.

## Operations and lifetime

The process uses the existing strictly framed `SVP00001` command transport and
an independent `SVPDRV01` private arena identity. All new commands reject
payload, key, and unused fields before looking up any owner.

| Operation | Input | Result |
| --- | --- | --- |
| 16 | Two live sealed target owners | Fresh immutable kind-7 derivation data |
| 17 | Live kind-7 owner | Complete fixed 272-byte metadata |
| 18 | Live kind-7 owner and index | Complete operation fields and digest |
| 5 | A sealed supported owner | New monotonically issued shared reference |
| 8 | Live handle | Drop; last reference erases its entire group |
| 26 | No arguments | Erase complete arena and close |

Both inputs remain available after deriving. The output deep-copies every
canonical namespace, key, and present value. It remains readable after both
inputs and the original output handle have been dropped. Clones share only the
sealed output group, and the last drop erases its linked rows. Serial exhaustion,
reference limits, wrong types, consumed handles, and transport refusal do not
publish successful IDs.

Each target row is admitted through the original complete rowset owner: namespace
at most 128 bytes, nonempty key at most 65,536 bytes, value at most 16 MiB,
strict tuple ordering, and all seven reserved authority namespace prefixes.
The input count domain remains 100,000,000; this is the existing protocol bound,
not a claim that the qualification allocates one hundred million rows. The
derived operation bound is exactly 1,000,000.

## Reservation and hash computation

A first merge pass measures actual canonical operations and bytes without
allocating output rows. It refuses operation 1,000,001 before creating a group.
It reserves a conservative `payload + 176` bytes per operation plus 4,224 bytes
for the group and owner, covering the private allocator's aligned headers.
A second pass over the same immutable inputs copies full rows, constructs
canonical length-delimited operation SHA-256 transcripts, and folds the actual
Merkle frontier. It checks that the second count equals the measured count
before sealing and issuing the owner.

Hashing reads actual private row data in bounded chunks. Hash lengths are full
64-bit big-endian values. Value equality does not rely on a cached digest, so a
last-byte difference in a 16 MiB value remains a change. Some empty values and
deleted values have different option-tag transcripts. The empty delta root and
odd-node duplication follow the original domains and algorithm.

Reservation may request a real private `mremap`; no host success flag or fixture
root enters the native implementation. A failed kernel allocation yields
natural `SVPFAIL1` / exit 72 and never returns a derived owner. Qualification
retains the complete syscall trace, command stream, and raw responses for that
failure, with the inherited single total three-second cleanup deadline.

## Actual original differential and qualification

`rust_reference.rs` is appended to the exact complete active M13 source. It
calls the actual public `derive_incremental_delta_v0`, then actual validation,
complete row commitments, canonical operation digests, and full Merkle root.
Its explicitly named fixture root builder hashes every supplied row and records
both real callback invocations. It can refuse either callback. Those fixture
roots are evidence for the original data-producer comparison; they never enter
the native process and do not create production authority.

The qualifier builds all native images with the pinned stock HIA compiler,
binds every transitive source and exact locked Rust graph before and after, and
runs eleven fixed control groups:

1. Complete canonical merge against the original producer, including odd/even
   roots, unsigned binary tuples, deleted, inserted, changed, and equal values.
2. Both input sides' actual row validation, order, and authority-prefix errors.
3. Full field maxima, an unchanged 16 MiB value, a last-byte change, deletion,
   Some(empty), and the actual value maximum plus one.
4. Actual row vectors and complete roots at 255/256/257 and
   65,535/65,536/65,537.
5. Both actual original root-callback refusal positions and native private-kind
   separation from root, delta, projection, and verified-checkpoint authority.
6. Complete cloned output after releasing both source owners, every command
   truncation, unused fields, stale handles, and oversized transport lengths.
7. Guarded native short output, serial exhaustion, sequence exhaustion, and
   complete private arena erasure.
8. Real private `mremap` during the derivation reservation, followed by complete
   output operations after the inputs are released.
9. One million actual target rows and one million derived operations, an actual
   1,000,001-operation refusal, and one million unchanged rows yielding zero
   operations, all compared to complete original vectors and commitments.
10. A real child and explicitly synthetic late scheduling jump for the inherited
    single-deadline cleanup controller, with signal delivery independently
    observed. This is a controller regression, not native execution evidence.
11. Actual kernel `ENOMEM` on the derivation reservation itself, after complete
    valid inputs were admitted; natural failure with no successful output.

The million-row native child retains its original 240-second limit. The
qualifier accepts no reduced-size mode or host callback result. Reports record
the actual runtime, all original observations, native command journals, complete
binary input/output, source set, and failures. A development smoke run or
successful compilation is not a full qualification result.

Build outside the repository:

```sh
python3 -B -m hia.platform.state_import_derive.build --output /absolute/out/build
python3 -B -m hia.platform.state_import_derive.qualify --output /absolute/out/qualification
```

The full authenticated derive API and production source-finality/root owners
remain explicit blockers. This component only closes the complete canonical
data producer and its private native ownership boundary.
