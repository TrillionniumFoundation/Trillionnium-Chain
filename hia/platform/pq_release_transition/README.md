# Native release acceptance and current authorization owner

This component adds the complete original public `PqReleaseAuthorityV1::accept`
path and `check_current` to an in-process native authority. It starts from a real
independently pinned root and prepares real native PQ verifier owners. Successful
calls retain role versions, current publication data, content history, the time
floor, accepted-event count and the actual checkpoint in one private allocation.

Root rotation, journal recovery, `accept_bundle`'s same-call callback optimization,
durable commits, installation and Node integration remain separate work. An
accepted observation is not an execution capability or evidence of persistence.

## Original behavior

The authority is
[pq_release.rs](../../../trillionnium/crates/trnm-release-bundle/src/pq_release.rs).
The new path implements `accept_with_quorum(..., None)` in its complete original
order: event limit; clock rollback; root and metadata expiry; network and root
generation; checkpoint and previous content; exact version increment; nonzero
content; rollback approval; current valid manifest for activation; retained
history capacity; complete cheap signer preflight; actual signature verification;
then publication of all accepted state.

All supplied signers are preflighted before any signature equation is evaluated.
Duplicate IDs, unknown IDs, key identity/SPKI mismatch and signature lengths retain
their original ordering. Every supplied signature must verify, including entries
beyond the threshold. The operation uses actual native
`trnm_pq_verify_exact_message`, with no successful-verification Boolean or cached
authorization result from the caller.

The exact limits remain 16 supplied signatures, 4,096 retained `(role, content)`
pairs and 8,192 accepted events. History is never evicted. Renewing current content
still advances the version, time floor, event count and checkpoint. Returning to
different historically published content requires the explicit signed rollback
approval; renewing current content does not qualify as such a rollback.

The original 184-byte metadata message and checkpoint domain are unchanged.
`check_current` checks checkpoint, time floor, root expiry, current content,
generation, publication expiry and the activation's current manifest in the
original order. It never advances the time floor. Historical `current_content`
queries remain historical observations.

No owner state is changed on a returned refusal. The checkpoint and independent
verified result allocation are completed before the publication block, after
which no fallible call remains. The native owner reserves its entire 164,352-byte
state extent at bootstrap. This allocation strategy does not claim equivalence to
Rust allocation failure/abort behavior.

## Actual native construction

The unchanged [initial owner](../pq_release_owner/README.md) owns the root clone
and the already prepared immutable verifier map. The transition constructor calls
its real pinned bootstrap and takes exclusive ownership of that result. It does
not accept an external pointer to a claimed initialized state or prepared map.
The private root/map layout used by the linked objects is bound to the exact
reviewed initial-owner assembly, HIA emitter, and original Rust source in
[source-pins.json](source-pins.json). Those objects remain unchanged.

[owned_emitter.hepta](owned_emitter.hepta), executed through the pinned native HIA
compiler, emits the complete new relocation object. Every build independently
assembles [owner_linux_x64.S](owner_linux_x64.S) and requires byte equality with
the actually emitted object. The final shared image links that object, the
unchanged initial owner, HIA SHA bodies and real native PQ objects. It requires
the system loader and libc allocation/copy/free; no Python/Rust/OpenSSL business
proxy participates at runtime.

The current image is 1,089,976 bytes with 94 exports: 75 retained PQ/initial-owner
exports and 19 new transition exports. Native object/image hashes are fixed in
[contract.py](contract.py). Ordinary C uses
[pq_release_transition.h](pq_release_transition.h); transport and error numbers
are in [abi.json](abi.json).

## Ownership and callers

The metadata constructor copies its canonical typed input. Root, pin, metadata
and signature buffers are borrowed only for the documented call. Each verified
result, message and error text owns independent storage and remains readable
after its originating inputs and authority are dropped. Borrowed query views
expire when their owning object is destroyed.

An authority requires exclusive access for acceptance and destruction. Concurrent
mutation of one authority, use of stale/forged handles and invalid pointer spans
are outside the C contract. Independent authorities may execute concurrently.
The fixture loader holds each sealed descriptor for its process lifetime and
shares only a SHA-256-identical image. This prevents `dlopen` from resolving a
reused `/proc/self/fd/N` pathname to a different previously loaded image; the
ordinary native owner does not depend on this Python qualification loader.

## Complete qualification

The full wrapper must run before this component is accepted:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest hia.tests.test_pq_release_transition -v
```

It requires the pinned HIA environment and explicit `HIA_PQ_RELEASE_RUST_BIN`,
`HIA_PQ_RELEASE_PROVIDER_ENV`, and an optional fresh absolute
`HIA_PQ_RELEASE_TRANSITION_EVIDENCE` directory. The original crypto prerequisite
is fresh by default. Explicit reuse requires all three
`HIA_PQ_RELEASE_TRANSITION_FULL_ORIGINAL`,
`HIA_PQ_RELEASE_TRANSITION_ORIGINAL_REPOSITORY`, and
`HIA_PQ_RELEASE_TRANSITION_ORIGINAL_TARGET`; the full source, retained tests,
actual compiler outputs and dependencies are independently checked. Reused
prerequisites are never described as freshly executed.

The acceptance gate requires:

- The unchanged complete original crypto qualification: 343 tests, two doctests,
  exact retained graph, original formats/Clippy and complete source binding.
- Fresh actual native PQ/initial/transition builds, complete compiler streams,
  independent relocation-object equality, fixed exports and image hashes.
- A fresh public Rust observer against the complete unmodified release crate,
  all 67 original tests, zero doctests, strict Clippy, original test profiles and
  actual Cargo-emitted rlibs. The observer calls public original methods and does
  not reimplement their policy.
- 8,309 ordered original/native observations, including 8,205 actual accepted
  transitions, 82 refused transitions and 18 current checks. Twenty genuine public
  keys produce actual signatures, including a full 16-signer acceptance.
- A naturally constructed 4,096-entry history, refusal of the next distinct
  content, 4,096 further genuine renewals reaching exactly 8,192 accepted events,
  then the original event-limit priority and read-only current query. No private
  state is injected to manufacture these boundaries.
- Eleven ordinary control groups: every short metadata extent, 43 malformed
  typed transports, full allocation snapshots on argument/business failures,
  independent result lifetimes, 32 real owner operations across eight threads,
  compiled C11/C++17 callers and the distinct sealed-loader regression.
- Ten actual emitter controls and negative source/image/history controls,
  including identical wrong outcomes on both observed sides, missing/reordered
  rows, capacity bypass and changed checkpoints.
- Independent retained-execution readback reconstructs the exact 13 original
  release stages, Cargo-selected libraries and four static archives, the complete
  67-test executable and roster, the observer, raw streams and both full original
  source graphs. All ten emitter cases are checked against their actual retained
  input, output and temporary bytes; every native observation report binds the
  exact image. All 27 actual compiler invocations across eight units and three
  fresh native layers retain their exact command/stream rosters, source/Core/wire
  binding, ordinary linker flags and raw symbol/dependency inventories.
  Twenty-four real retained-file deletion/tamper controls reject missing
  originals, false pass counts, filtered tests, empty control rosters and altered
  image identities, while proving the baseline evidence remained unchanged.

All outputs and unsuccessful attempts remain retained. Source/image inspection,
native smoke tests and a development-short fixture do not establish the full
original comparison. Service-budget, whole-CI, cross-target, constant-time,
allocation-failure equivalence and whole-chain retirement claims remain open.
