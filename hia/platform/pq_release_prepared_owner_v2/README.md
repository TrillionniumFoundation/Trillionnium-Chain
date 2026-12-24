# HIA-emitted prepared ML-DSA release owner v2

This independent Linux x86-64 profile replaces the v1 lifetime and same-call
bundle C17 objects with two reviewed SysV ISA objects emitted by compiled HIA.
The handwritten assembly is present beside the two derived HIA sources. Each
backend actually executes the HIA emitters and compares every emitted byte with
an independent GNU `as` object before linking the owner image. The v1 C files
are frozen behavioral references; this builder never compiles or links them.

The original prepared ML-DSA equations, verifier-map owners, atomic reference
counts, rotation, recovery, private selection, state and consume phases are
reused from the fixed v1 implementation. This is a platform ISA implementation
carried by actual HIA execution. Portable high-level HIA ownership, complete
error-domain equivalence, concurrency/lifetime qualification, production Node
integration and retirement are not claimed.

## Runtime responsibilities

| Authored object | Preserved responsibilities |
| --- | --- |
| `lifetime_linux_x64.S` | Real cache allocation and clearing; map, slot, verifier and generation binding; real cached signature equations; complete supplied-signature callback; read-only cache snapshot |
| `bundle_bridge_linux_x64.S` | Original typed same-call projections; unsigned/identity/binding and signature locator checks; private prepared callback; state/message/consume continuation; original nonfallible publication and cleanup |
| Retained v1 owner objects | Actual map acquisition and atomic retain/release; partial construction cleanup; initial authority ownership; ordinary acceptance; complete old/new rotation preparation and publication; recovery |

The map remains exactly 3,968 bytes. Its inherited prefix occupies offsets
0–3295, the actual root generation is at 3296, the prepared-map tag is at 3304,
and eighty cache-pointer slots begin at 3328. Every populated slot owns its
real verifier and a 37,032-byte cache allocation: a 40-byte private owner
header followed by 36,992 bytes of genuine HIA-derived public-key data.
The binding includes the actual map pointer, verifier pointer, slot and root
generation. No signature result is cached.

Cache preparation finishes before a new slot becomes owned. The inherited
initial/rotation owner paths preserve their pending verifier cleanup until
preparation succeeds, then install both pointers. Final map release clears and
drops each cache before its paired verifier, then clears/frees the map.
Rotation constructs the complete replacement map and both required quorum
results before publication. Recovery follows the same initial, rotation and
ordinary-accept ownership operations.

The new lifetime object's structure return preserves the SysV pair
`RAX = status`, `RDX = cache pointer`. All status and capacity arithmetic
retains the full 64-bit domain. Public entry frames preserve the SysV
callee-saved registers and call-site stack alignment. These details were also
read independently against the frozen C reference before normal execution.

The same-call object retains its original nine-argument ABI and exact
1,322-byte transient header. The continuation is:

1. Validate the outer owner/output boundary and unsigned bundle structure.
2. Resolve the exact identity/binding and copied signature locations.
3. Produce the existing typed metadata and signed message.
4. Execute the real prepared HIA verifier for every supplied signature.
5. Execute the existing HIA state transition, re-encode and compare the same
   metadata/message, then execute the private consume guard.
6. Publish the owner/result only after all fallible preparation, then retire
   private allocations.

No caller verification callback, imported prepared cache or acceptance token
is added. Existing signature domains, persisted typed events and public owner
function names remain unchanged inside this independently linked image.
Live handles must belong to this image.

## Additional read-only observation

`trnm_pq_prepared_material_references_v2` is the only additional public symbol.
It accepts a genuine initial material or initial authority handle, resolves its
actual map, validates the map and every populated cache's ownership binding,
checks the prepared public header's tag, parameter 65, key ID, 36,992-byte extent
and version 1, and returns the map's actual reference count.

The normal observer creates material and two authorities sharing that map.
It observes reference counts 3, 2 and 1 as it retires the material and first
authority, then retires the last authority. Each read validates the actual map
and cache bindings. This improves on the v1 root-generation-only observation.
It does not independently prove complete last-owner leak freedom, concurrent
retirement or signature reuse through those specific shared initial handles.
The observer records those broader qualifications as false.

The existing snapshot diagnostic still returns only public derived bytes and
identifiers, without an acceptance token or an import path. All slots are
validated before it writes caller output.

## Bound source and object identities

The v1 behavioral references and prepared sources are fixed to commit
`19e2d770576b0cd4fe9d9060b4a6493c88f92667`. The earlier mathematical and
owner dependencies remain fixed to
`d7624f818394c5d365f5d610dbd125396aa3cf7d`. The toolchain pin remains
`f33d8da316de8fdf27b504371f1a5310997ff548`.

`derive.py` checks the real frozen files with Git object bytes, invokes only
the frozen ISA-to-HIA emitter authoring routine, and records the authored
assembly, generated HIA, Core identities, exact object symbol rosters and
object bytes in `source-binding.json`. It does not call the v1 source
transformation or compile the old C references.

| New HIA source | HIA functions | Emitted object bytes | Object SHA-256 |
| --- | ---: | ---: | --- |
| `lifetime_emitter.hepta` | 10 | 5,480 | `87507299c709da18380290a4caf44fc2e8523f20e758dab86fba2da89dd5884e` |
| `bundle_bridge_emitter.hepta` | 11 | 6,744 | `acd2ef4c4888ae655f2210b2d96e9f11aeb460a2a542316ed3a827e6069f97ad` |

Only these two sources and their 21 functions are new migration inventory.
Reused prepared crypto, selection and owner HIA sources are not counted again.

Both backends build 20 genuine HIA units, execute six HIA object emitters, and
check the final 112 public exports. The two new bridge objects import only
host allocation/byte operations and the retained real native HIA/owner
functions. The whole Selfhost image's observed host imports are `malloc`,
`calloc`, `free`, `memcpy` and `memcmp`. Direct also retains `memset`
and the pre-existing Direct HIA trap lowering's `abort` import; neither new
bridge object imports `abort`.

## Normal execution evidence

The fixed normal signed corpus is bound to SHA-256
`f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3`.
Each backend actually executes five same-call bundle accepts, two ordinary
accepts, one root rotation and an eight-event recovery. Ten public states,
seven public return projections and the root return match the retained
independent complete original Rust public API observations. Real cache bytes
remain unchanged across accepts, change with rotation, and match after
independent recovery.

The original Rust observations were retained from their earlier execution
interval. They are not a fresh original Rust rerun or a complete original-crate
gate for this new profile. Actual image/source intervals and the normal
observer's typed source interval are checked before success. Success is
recorded only after public-handle cleanup succeeds; any cleanup exception
records failure and its traceback.

Qualification receipts distinguish successful native builds
(`LINKED_NOT_EXECUTED`) from actual normal observations
(`NORMAL_DOMAIN_PASS`). The initial authoring attempt failed because the
standalone root fallback was evaluated eagerly; the expression was corrected
before successful derivation and both builds. The first Selfhost normal
invocation passed the original-observation filename where the observer expects
a directory. It completed the native calls but failed its subsequent reference
file read. That invocation remains a failure; a fresh invocation with the
correct directory passed. The execution environment then restarted before the
old raw receipts were backed up. Their actual statuses are retained in
`qualification/pre-reconnect-session-attempts.json`, explicitly as a summary of
the session's tool results, without reconstructing unavailable raw receipts.
Subsequent qualification receipts identify their own actual execution interval.

## Reproduce

Use the clean pinned toolchain. Selfhost requires the actual native compiler
with SHA-256
`87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`.
Every output directory must be new. The input-retention script reads only
three exact JSON members from the two fixed normal archives and executes no
archived program.

```sh
bash scripts/project-preflight.sh --dev
python hia/platform/pq_release_prepared_owner_v2/derive.py --check
python hia/platform/pq_release_prepared_owner_v1/retain_normal_inputs.py \
  --output /tmp/pq-prepared-v2-inputs
python hia/platform/pq_release_prepared_owner_v2/build.py \
  --backend selfhost --compiler "$HIA_NATIVE_COMPILER" \
  --output /tmp/pq-prepared-v2-selfhost
python hia/platform/pq_release_prepared_owner_v2/build.py \
  --backend direct --output /tmp/pq-prepared-v2-direct
python hia/platform/pq_release_prepared_owner_v2/observe_normal.py \
  --library /tmp/pq-prepared-v2-selfhost/pq-prepared-owner-v2.so \
  --corpus /tmp/pq-prepared-v2-inputs/corpus.json \
  --original-observations /tmp/pq-prepared-v2-inputs/original \
  --output /tmp/pq-prepared-v2-selfhost-normal
python hia/platform/pq_release_prepared_owner_v2/observe_normal.py \
  --library /tmp/pq-prepared-v2-direct/pq-prepared-owner-v2.so \
  --corpus /tmp/pq-prepared-v2-inputs/corpus.json \
  --original-observations /tmp/pq-prepared-v2-inputs/original \
  --output /tmp/pq-prepared-v2-direct-normal
```

For an isolated source directory outside the repository, set
`TRNM_PQ_V2_SOURCE_ROOT` to the real fixed-source checkout. This only selects
the source root; all frozen object, generator, toolchain and image checks still
apply.

## Remaining acceptance boundary

This profile closes the two remaining C17 runtime bridge roles within this
prepared-owner candidate. It retains the same target-specific ABI and genuine
cryptographic/state implementation. Complete invalid-value ordering,
allocation/unwind equivalence, concurrent and last-owner lifetime
qualification, maximum accepted-capacity cost/service budgets, constant-time
properties, cross-target execution, production Node integration and retirement
remain open. No original complete qualification flag is promoted.
