# Native PQ release root rotation and event recovery

This component extends the frozen [acceptance owner](../pq_release_transition/README.md)
with the complete `PqReleaseAuthorityV1::rotate_root` and `recover_pinned`
boundaries from the original
[release implementation](../../../trillionnium/crates/trnm-release-bundle/src/pq_release.rs).
It owns a genuine native acceptance authority and its bounded retired-key history.
Successful operations use the existing native post-quantum verifier objects;
the interface accepts typed inputs and signatures, never a verification assertion
or a foreign authority state.

The ordinary interface is [pq_release_rotation.h](pq_release_rotation.h), with
the exact local transport and ownership contract in [abi.json](abi.json).
The combined image exports 109 symbols: 15 new entry points plus the 94 unchanged
acceptance and prerequisite entry points. Its only dynamic dependency is libc.
Independent callers may own independent authorities. Mutating or destroying one
authority requires exclusive access; borrowed views expire on mutation or drop.

## Original operation order

Root rotation preserves the original order of observable business failures:

1. The accepted-event limit and monotonic accepted-time floor.
2. Complete next-root validation, including every role and key.
3. Network, previous-root digest and checked next-generation sequence.
4. Any retired-key intersection, followed by the 4,096-ID retirement capacity.
5. Complete old offline-quorum preflight, then complete new offline-quorum
   preflight, before either quorum's signature equations are evaluated.
6. Every supplied old signature, then every supplied new signature, including
   signatures beyond the required threshold.
7. New digest and checkpoint preparation, independent result allocation and
   atomic publication of the new root, prepared verifiers, retired history,
   accepted time and event count.

The old root may have expired when it authorizes a fresh successor. Moving a key
between roles does not retire it while it remains in the root's global key set.
Versions, current publications and accepted-content history survive rotation;
current authorization still requires the new root generation. A refused rotation
leaves the wrapper, inner authority, root and prepared map unchanged.

Recovery rejects more than 8,192 events before bootstrap. It authenticates the
independent initial root pin, replays every root or release event at the recorded
observation time, and compares the independently supplied final checkpoint.
The event array and all referenced inputs are borrowed only during the call.
The recovered authority owns all retained state, and a failed recovery destroys
the transient authority. Recovery applies historical expiry rules at each event;
`check_current` applies expiry at the caller's current read time.

The root result owns an independent 32-byte checkpoint. Acceptance and current
checks return the frozen acceptance owner's result types, which must be consumed
and destroyed through that owner's API. Error displays own independent strings.

## Native construction

[rotation_linux_x64.inc](rotation_linux_x64.inc) contains the new operation,
ownership and recovery logic. The source-pinned composition in
[compose_reference.py](authoring/compose_reference.py) includes only the frozen
initial owner's required allocation, typed-root, hashing and canonical-message
primitives. Existing owners remain unchanged.

The actual pinned HIA compiler builds [owned_emitter.hepta](owned_emitter.hepta).
That native emitter emits the relocation object; the object must be byte-identical
to the independent assembler reference. The final image links that object with
the freshly built native acceptance, initial-root, hash and PQ objects.
[native_readback.py](qualification/native_readback.py) independently reconstructs
all four build layers: 9 HIA units, 31 compiler invocations, 38 recorded stages,
the exact link command, all 109 exports and the libc dependency. Parsing and
rendering recorded HIA/Core requests during evidence review do not emit machine
code or execute release policy.

## Required complete qualification

The four tests in [test_pq_release_rotation.py](../../tests/test_pq_release_rotation.py)
run [qualify.py](qualify.py) using actual Rust 1.95.0 tools, the actual provider
environment and the pinned native compiler. The runner requires a fresh absolute
evidence directory. It preserves failure receipts and source snapshots.

| Evidence boundary | Mandatory coverage |
| --- | --- |
| Complete original crypto prerequisite | 343 tests and 2 doctests, exact source graph and strict diagnostics |
| Original release package | 67 unfiltered tests, 13 stages, actual retained libraries and a freshly compiled public observer |
| Public differential history | 8,266 exact rows, including 95 attempted root rotations, 8,146 accepts, 13 recoveries and 9 current checks |
| Natural retirement history | 51 actual 80-key retirements and one actual 16-key retirement reach exactly 4,096 IDs |
| Natural event limit and recovery | 52 accepted rotations plus 8,140 accepted releases form an actual 8,192-event journal, replayed in full |
| Owned C interface | 12 ordinary control groups, 32 independent concurrent authorities, C11 execution and C++17 header checks |
| Atomic failure state | Complete before/after bytes of all 48 functional business refusals, including wrapper, inner authority, root and prepared map |
| HIA emitter | Exact ten-case protocol, refusal atomicity, output and guard-byte observations |
| Evidence integrity | 36 actual isolated retained-file mutations, including missing originals, empty rosters, altered link/export evidence, missing refusal bytes, truncated recovery inputs, omitted or changed outer command receipts and downgraded preflight mode |

The fixture includes 4,201 genuine public keys and 8,278 actual signatures. Its
parallel signing workers own independent native key objects; every authority
transition remains a real serial operation. No private authority state is injected
to reach either limit. The fixture budget is 480 seconds; independent native and
original observers each retain the 240-second limit. The complete crypto gate may
be reused only through its existing strict source-bound reader; reuse is recorded
explicitly and does not claim fresh execution.

The required environment uses `HIA_PQ_RELEASE_RUST_BIN`,
`HIA_PQ_RELEASE_PROVIDER_ENV`, `HIA_TOOLCHAIN_ROOT`, `HIA_NATIVE_COMPILER` and
`HIA_NATIVE_COMPILER_SHA256`. The rotation-specific output is
`HIA_PQ_RELEASE_ROTATION_EVIDENCE`. Strict prerequisite reuse additionally requires
`HIA_PQ_RELEASE_ROTATION_FULL_ORIGINAL`,
`HIA_PQ_RELEASE_ROTATION_ORIGINAL_REPOSITORY` and
`HIA_PQ_RELEASE_ROTATION_ORIGINAL_TARGET` together.

[contract.py](contract.py) validates the complete retained proof independently.
Required commands, raw streams, executable rosters, native compiler requests,
original Cargo profiles, source bytes and natural histories are reconstructed;
declared PASS or count fields are insufficient. The immutable source snapshots
must equal the current publishable source. The sole development plan records the
actual retained runs; source presence and native construction alone do not certify
execution.

## Remaining scope

Bundle acceptance and its callback path, durable event storage and independent
freshness authority, Node composition, allocation-failure equivalence and
constant-time qualification remain open. The component does not qualify complete
release-authority migration, whole-chain HIA migration, whole CI, Rust retirement
or production activation. No deployed keys, data or services are changed.
