# Canonical packed Bench construction, version 1

This explicitly selected producer changes the construction transport. The
resulting static ELF contains the original runtime adapter, the same nine HIA
machine components, the original diagnostic catalog and the same private profile
anchor. Decoding runs inside the native HIA constructor during the build. The
resulting executable contains no decoder, host loader or new runtime algorithm.

The predecessor remains `hia/platform/bench/main_build.py` with
`hia/platform/bench/main_emitter.hepta`. Its raw input limit of 950272 bytes and
its historical behavior remain intact. The packed producer uses a distinct
emitter and report schema. This is a source-bound candidate, not a declaration
that all Bench modes or the whole chain have migrated.

## Exact frame

The first eight bytes are ASCII `BMZE0001`. The following eight bytes are the
unsigned decoded payload length, little endian. A nonzero body byte represents
itself. A zero body byte is followed by an unsigned byte in 1..255 giving that
many decoded zero bytes. A zero count is invalid. Consecutive zero records are
valid only when the preceding record has count 255. This gives every decoded
payload exactly one representation: maximal zero runs are split at 255 bytes.
Trailing records, truncated escapes and a count differing from the declared
decoded length are invalid.

The complete frame is at most 950272 bytes. Its decoded payload is in
1..1043920. The output is the 4656-byte original ELF/header/adapter prefix
followed by the decoded payload; it is at most 1048576 bytes. All lengths are
validated before adding the prefix or writing output. These limits belong to
this versioned constructor; they do not change the predecessor's guard.

## Native borrowed ABI

The entry is the pinned Selfhost `f0(readbuf, mutbuf, mutbuf) -> u32` profile,
represented at the C boundary as three pointer/length pairs. Input, output and
scratch are disjoint caller-owned buffers that stay alive and stable throughout
the synchronous call. The input is immutable. Scratch is unused and unchanged.
The constructor first validates the complete canonical frame without writing
output, then emits the original header/adapter and decoded payload. A refused
call returns `0xfffffffe` and leaves output unchanged. A successful call returns
the exact output byte count and preserves the output tail.

The producer gives the output buffer exactly 1 MiB. Construction code verifies
the native return, the complete logical payload, the fixed adapter digest and
the original static ELF inspector. It never substitutes a host decoder for the
native constructor. Python only encodes the construction frame and transports
its bytes, as it already transports the raw predecessor payload.

## Source and behavior obligations

The predecessor Python source, predecessor HIA emitter and current packed HIA
emitter have independent fixed identities. Admission verifies that all eleven
original `bmp_emit` functions and `tr_put` have unchanged complete Core bodies,
signatures and effects. Only `f0` changes, and three explicitly named framing
helpers are added. Producer sources, compiler custody inputs and original
component dependencies are captured and rechecked across the build.

Qualification must execute the native constructor, not a host model. It covers
small inputs with byte-identical predecessor output; actual predecessor refusal
above its original bound; exact reconstruction of all nine current component
images; maximum decoded length; malformed and noncanonical frames; output
capacity boundaries and unchanged canaries. The original four corrected Bench
methods must then run through this explicitly selected producer. Host/target
Cargo artifact ownership remains independently enforced, including host build
libraries and all required procedural macros. Development constructor results
alone are not the final four-method qualification.

## Qualification and retained evidence

`hia/tests/test_bench_packed_construction.py` executes six methods. Thirty actual
native calls cover the original and new constructors, including unaligned
borrowed buffers, complete refusal output, and both extent canaries. Six real
filesystem controls reject source aliases, nonregular files, mode changes and
oversized inputs. The unbound current static ELF and its actual help streams are
retained with the native build receipts.

`hia/tools/bench_packed_evidence_v2.py` is an explicit successor of the unchanged
v1 evidence reader. It runs these constructor methods, the four original
corrected Bench methods and 44 controls over the actual Cargo artifacts. The
v2 completion receipt requires both complete method rosters. Its source roster
retains every v1 input and adds the new producer, decoder, contract, tests,
reader, compiler custody inputs and the full HIA component source closure.
Clean exact-commit collection verifies each physical source against its Git
blob before and after execution. The retained bounded ZIP includes the existing
corrected Bench raw streams, both new control reports, the actual unbound ELF
and its help streams. Readback verifies their identities and the original
stream semantics. The existing corrected-Bench workflow explicitly selects
this v2 route; old v1 records are not relabeled.

The corrected Rust oracle uses the genuine pre-native Executor source tree at
commit `56eb81595334cead1980e5efc7a1370cd2175728`, tree
`1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6`. The exact original Executor, Bench
main and Cargo lock identities are independently fixed. Git replacement objects
are disabled when reading or archiving this baseline. The existing original
Executor SHA guard and exactly four reader high-water updates remain unchanged;
they apply only to the isolated original oracle. Current physical Rust inputs
are separately recorded and checked for changes across the build, so introducing
the ordinary native Executor cannot silently change which Rust semantics serve
as the reference. This does not relabel the historical oracle as current Rust
execution. The actual native Bench still compiles from the current HIA sources.
