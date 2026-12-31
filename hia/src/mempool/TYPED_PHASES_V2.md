# M05 typed admission native phases v2

This is a candidate ordinary Cargo selection for the decisions in
`TypedAdmissionGate::metadata_from` and `validate_duplicate`. The retained v1
immutable-observation component remains unchanged. The default Cargo feature
set still uses the original Rust methods; the explicit
`hia-mempool-typed-metadata-native` feature requires
`TRNM_MEMPOOL_TYPED_METADATA_PROFILE=selfhost` and its exact source-bound
archive. It does not silently fall back on a missing profile or source mismatch.

The native code does not validate signatures, compute transaction digests,
reserve nonces, own queues, or write a WAL. Those existing authorities and owner
operations continue at their original positions. This selection does not claim
a fully native mempool, node, chain, release, or production activation.

## Callback order

Both paths retain canonical validation, the second digest getter, native digest
comparison/nonzero validation, and the signer getter in that order. Duplicate
lookup and native queued digest/signer comparison precede the body getter.
Native body policy precedes the nonce getter; native nonce validation precedes
the resource getter; native resource validation precedes fee access. Fresh
metadata copies its body before the fee getter, as the original struct
initializer does. Duplicate body and nonce comparison complete before the fee
getter, preserving the original short circuit when either differs. Neither
metadata validation nor duplicate validation adds authority hooks.

All adapter errors return directly at the same original callback. In particular,
a canonical validation error prevents a second digest getter, and a changed
digest prevents signer and body access. The adapter may use interior mutable
state; eagerly collecting an entire envelope is not equivalent and is not used.

The duplicate comparison uses 256-byte chunks in a fixed stack frame. Native
code checks total length, each exact byte chunk, then nonce. This adds no second
body allocation and introduces no overall body size cap. The existing configured
bound remains authoritative. Only the qualified Linux x86-64 target is selected.

## Private phase ABI

The standalone source has exactly the stock borrowed entry
`f0(readbuf, mutbuf, mutbuf) -> u32`. Publication renames this entry to
`trnm_mempool_typed_phase_hia_v2` in a deterministic static archive. No C decision
shim or interpreter is inserted. The System V wrapper takes three pointer/length
pairs and returns the stock packed ABI status in the high 32 bits and the phase
result in the low 32 bits. All input, output, and scratch bytes remain unchanged,
on success and refusal. The Rust bridge verifies the complete guarded buffers
and refuses any ABI failure or unknown result. Buffer owner obligations match
the existing borrowed f0 contract.

Every frame begins with the exact eight bytes `TMPH0002` followed by an unsigned
64-bit little-endian operation. All scalar fields use little endian. The frame
must have exactly the listed length; trailing bytes are not admitted.

| Operation | Payload after the 16-byte header | Frame bytes | Decision |
| --- | --- | --- | --- |
| 1 | Current digest 32, probed digest 32 | 80 | Exact digest equality, then nonzero |
| 2 | Current digest 32, signer 32, queued digest 32, signer 32 | 144 | Exact queued identity |
| 3 | Body length u64, configured maximum u64 | 32 | Nonempty, then configured bound |
| 4 | Nonce u64 | 24 | Nonzero nonce |
| 5 | Body length, configured maximum, max gas, max bytes: four u64 | 48 | Nonzero resource claims, then bounds |
| 6 | Left and right u64 | 32 | Exact length or nonce equality |
| 7 | Chunk length u64, current bytes, queued bytes | 24 + twice chunk length | Exact byte equality, at most 256 bytes each |
| 8 | Current fee u128, gas u64, bytes u64; queued same | 80 | Exact fee and resource equality |

Result 0 is success; 1 is malformed private framing. Original public rejections
are 4 canonical validation failed, 5 canonical digest changed, 6 zero digest,
9 empty body, 10 body too large, 11 invalid nonce, 12 invalid resource limits,
and 13 resource limit exceeded. Frame refusal is an internal contract violation
in the ordinary bridge, never a successful original admission.

## Publication and verification

`trillionnium/crates/trnm-mempool/native/typed_metadata_v2_publish.py` reuses
`hia/tools/toolchain.py` and the existing pinned native compiler. It inspects
the real object symbol roster and relocation inventory, then archives the exact
renamed object and retains build receipts outside the repository. Installed
hex and manifest files are create-only. They bind the HIA source, original and
selected callers, build rules, lockfiles, test observers, and exact compiler.
Publishing a candidate is not an execution receipt.

`hia/tests/test_mempool_typed_phases_v2.py` executes both Direct and Selfhost
machine code against phase vectors, including malformed frames and unchanged
buffer checks. It links the same callback observer to independent default and
ordinary selected Cargo libraries, comparing exact rejections, metadata, mutable
getter traces, hook counts, and preserved duplicate queue state. It includes
chunk edges and bodies larger than the historical 1 MiB test-runner bound.
Cargo tests also retain existing pending-nonce and queue lifecycle coverage.

The existing QoS and durable selected manifests bind the crate's Cargo and
build files. A combined selection requires a separately reviewed source
successor for those manifests after integrating this feature. Their historical
publication files are not rewritten by this component.
