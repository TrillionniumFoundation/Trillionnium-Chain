# Map-owned prepared ML-DSA release owner v1

This separate Linux x86-64 image integrates the real prepared ML-DSA-65 HIA
primitives into the native release authority's actual verifier maps. A cache is
created from each map's real verifier before that slot becomes owned. Ordinary
acceptance, the same-call bundle callback, both root-rotation quorums, and event
recovery use those caches for the actual signature equations.

The new profile passes the fixed normal signed corpus on both Selfhost and
Direct. Each backend executes two ordinary accepts, five same-call bundle
accepts, one root rotation and an eight-event recovery. Ten public states,
seven return projections and the root transition return match retained
independent observations of the complete original Rust public API. The Rust
reference was executed in the earlier qualification interval; this change does
not claim a fresh original Rust execution or complete original-crate gate.

## Ownership and publication

The inherited map prefix stays intact, with these private additions:

| Region | Offset / extent | Owner |
| --- | --- | --- |
| Atomic reference count, key count, verifier pointers, key IDs, five role slices | Existing offsets 0–3295 | Actual initial/transition authority map |
| Root generation | 3296 / 8 bytes | Map, set before any slot is constructed |
| Prepared map tag | 3304 / 8 bytes | Map, fresh private layout discriminator |
| Cache pointers | 3328 / 80 pointers | One independently owned cache per actual verifier slot |
| Complete map allocation | 3968 bytes | Existing final-release path |

Each cache allocation binds its map pointer, actual verifier pointer, slot and
root generation to 36,992 bytes of immutable derived public-key data. The data
contains the genuine HIA `tr`, `A_hat` and `t1_2d_hat` expansion. No signature
result is cached. Verification builds the exact signature/message packet and
calls the genuine cached HIA equations on every supplied signature.

`validate_root` holds the new verifier in its existing pending cleanup slot
until cache preparation succeeds. It then installs both pointers before
incrementing the map's populated count. The existing failure cleanup retires
the pending verifier and every completed slot. The final atomic map release
destroys each cache before its paired verifier, then clears/frees the enlarged
map. Shared initial material and authorities retain the existing real map
reference count; there is no global pointer registry.

Rotation prepares an independent complete new map before either quorum can
publish it. The old root quorum reads the old map's caches; the new root quorum
reads the new map's caches. Only the inherited successful publication exchanges
the authoritative map and releases the old one. Recovery constructs fresh maps
through these same bootstrap, rotation and ordinary acceptance operations.

The three owner layers use fresh in-memory magic values. Their public function
names are inherited inside this independently linked image; all input handles
must come from this image. Signed domains and typed persisted event formats are
unchanged. Do not exchange live handles with the older owner image.

## Same-call bundle verification

`bundle_selection.hepta` is a real private preflight phase derived from the
frozen callback's ordered count, scope, key ordering, duplicate-signature,
key-identity and signature-length checks. It copies selected key offsets into
private scratch and clears its workspace. Its dependency closure does not
contain the original mathematical verifier or a successful verifier stub.

The native bridge resolves those selected offsets against the actual current
map, checks the paired original public-key bytes, and executes the cached HIA
signature equations for every signature. Only then can the existing same-call
state and consume phases publish the result. No caller callback, precomputed
verification flag, imported cache, successful verification token or second
ordinary-accept operation participates in that continuation.

The private selector and cache helpers are hidden from the final dynamic export
table. The image exports the inherited owner APIs, the bundle operation, and
one new read-only diagnostic function declared in `prepared_owner.h`.

`trnm_pq_prepared_map_snapshot_v1` copies version, generation, key count, each
key ID and its derived public cache to disjoint caller storage. It exposes no
pointer, secret, verification result or authority token, and no API imports its
output. Normal observations compare these exact bytes across accepts, root
rotation, recovery and the two native compiler backends.

## Source and build boundary

`derive.py` binds the source transformation to commit
`d7624f818394c5d365f5d610dbd125396aa3cf7d`. It checks every used frozen source
and include declaration. New unrelated component registrations can coexist in
the global manifest without changing this frozen dependency closure.

The derived files remain reviewable in this directory:

- `initial_owner.S`, `transition_owner.S` and `rotation_owner.S` contain the
  fresh private map/verification integration.
- `initial_emitter.hepta`, `transition_emitter.hepta` and
  `rotation_emitter.hepta` are self-contained HIA emitters for those relocation
  objects. Actual compiled HIA execution must emit bytes identical to an
  independent assembler invocation.
- `bundle_selection.hepta` contains the complete real private preflight closure.
- `lifetime.c` implements private allocation, lifetime and structural routing;
  `bundle_bridge.c` preserves the frozen same-call continuation with the new
  map-bound verifier.

The HIA emitters contain platform ISA. The lifetime and typed marshaling layer
is C17. This is an integrated native candidate, not a pure HIA owner claim.
The two existing prepared-crypto HIA sources are reused and are not counted as
new migration sources. The four new HIA sources contain 93 functions in total.

Both compiler backends build the same 18 actual HIA units. Each build executes
four native HIA emitters, compiles the two C17 files with warnings as errors,
checks the final 111 public exports, and records every command's actual result.
The final host imports are allocation and byte operations only: `malloc`,
`calloc`, `free`, `memcpy`, `memcmp` and `memset` for Selfhost; Direct also admits
the compiler's ordinary `abort` import. All business cryptographic computation
remains in compiled HIA.

## Reproduce the normal observations

Use the clean toolchain revision in `hia/toolchain.lock.json`. Selfhost requires
the actual native compiler with SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
Every output directory below must be new. `retain_normal_inputs.py` reads only
three exact JSON members from two fixed archived normal observations; it never
executes archived code or extracts an archive into the source tree.

```sh
bash scripts/project-preflight.sh --dev
python hia/platform/pq_release_prepared_owner_v1/derive.py --check
python hia/platform/pq_release_prepared_owner_v1/retain_normal_inputs.py \
  --output /tmp/pq-prepared-normal-inputs
python hia/platform/pq_release_prepared_owner_v1/build.py \
  --backend selfhost --compiler "$HIA_NATIVE_COMPILER" \
  --output /tmp/pq-prepared-selfhost
python hia/platform/pq_release_prepared_owner_v1/build.py \
  --backend direct --output /tmp/pq-prepared-direct
python hia/platform/pq_release_prepared_owner_v1/observe_normal.py \
  --library /tmp/pq-prepared-selfhost/pq-prepared-owner-v1.so \
  --corpus /tmp/pq-prepared-normal-inputs/corpus.json \
  --original-observations /tmp/pq-prepared-normal-inputs/original \
  --output /tmp/pq-prepared-selfhost-observations
python hia/platform/pq_release_prepared_owner_v1/observe_normal.py \
  --library /tmp/pq-prepared-direct/pq-prepared-owner-v1.so \
  --corpus /tmp/pq-prepared-normal-inputs/corpus.json \
  --original-observations /tmp/pq-prepared-normal-inputs/original \
  --output /tmp/pq-prepared-direct-observations
```

The input-only corpus is bound to
`f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3`.
The observer reads retained original outputs only after the actual native calls
complete. It verifies both the compiled source/artifact interval and its own
typed harness source interval before accepting a normal comparison. It records
final success only after all public-handle cleanup succeeds; a cleanup exception
records failure and its traceback.

The normal runner also creates two initial authorities sharing genuine initial
material. It drops the material and one authority, reads the remaining
authority's root generation, and drops that final authority. That getter reads
the root clone, so this specific observation does not independently prove
prepared-cache survival or absence of leaks. All public handles created by the
normal runner are retired exactly once on a successful run. Exhaustive
allocation, lifetime and concurrency qualification remains open.

## Remaining acceptance work

Normal-domain success closes the absence of an actual prepared-cache owner
integration. It does not close complete invalid-value-domain ordering,
allocation/unwind equivalence, full accepted-capacity cost and service-budget
qualification, constant-time properties, cross-target execution, durable Node
integration or retirement. No original full qualification flag is promoted by
this profile. The old unprepared native crypto APIs remain available for their
original public callers; only the release authority's owned maps use the new
prepared path.

Every populated map now owns one cache allocation per verifier. At the inherited
80-slot structural limit, the map and cache storage alone total 2,966,528 bytes
on this target; simultaneous old/new maps and retained material add to that
cost. This normal fixture has six keys per root. It does not qualify the
maximum-capacity memory or service budget, and the measured normal run times
are not a comparative performance benchmark.

`qualification/` retains the successful build/normal observation receipts and
the first failed build receipt. That initial build compiled all HIA units and
executed the emitters, then failed because the C include root was missing. The
include path was fixed and both fresh backend builds passed. It was not
relabelled as a successful build.
