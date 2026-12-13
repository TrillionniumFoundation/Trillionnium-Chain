# Serde source and evidence ownership

This specification separates a reviewed dependency source change, an actual
metadata execution, and acceptance of that evidence at a later current commit.
It grants no cryptographic, native execution, consensus, or production
qualification.

## Source basis and exact dependency change

The candidate is based on commit
`d2bed08553068b44d2e93241d387d54f50fbdca4`, tree
`e98be43c0cfb3c9439486f8298922125ff62dc0e`. Its dependency inputs are byte
identical to the preceding `9f53ce833268a0734a0e22df1f3e412f5a357bb2`
source in the 28 native metadata inputs, 20 selected lifetime inputs,
156 selected QROM inputs, and two independent fuzz manifest/lock inputs.
These sets overlap; their union contains 194 paths. The actual integration base
must also contain the separately reviewed root/composition domain-coverage fix
described below; the fixed d2bed input anchor is retained as provenance.

The only dependency source changes are:

| Path | Reviewed candidate SHA256 |
| --- | --- |
| `trillionnium/Cargo.lock` | `97ff9661eb8b3285221cecd698dcd41faddc32234b230a6c8ed15028df42446c` |
| `tests/fuzz/Cargo.lock` | `0399dbce281567af88d8836efa5d638f175bede7d685b8f793cfba2590bdf034` |
| `tests/fuzz/Cargo.toml` | `f79cc9c81e3e6d449a8288d4b676994b655e82eca842c71b5197e4f52423abe5` |

The locks are outputs of an actual bounded Cargo resolution, not handwritten
lock substitutions. Their package counts remain 188 and 155. Only the version
and registry checksum of `serde`, `serde_core`, and `serde_derive` change from
1.0.229 to 1.0.230, and those of `serde_json` change from 1.0.149 to 1.0.157.
The fuzz manifest makes the corresponding exact direct JSON version change.
The two formal proof workspace locks used by the semantics observer remain
unchanged.

Four complete, unfiltered, locked/offline metadata observations exist for the
external source assembly: native default, native all features, fuzz default,
and fuzz all features. That assembly had no Git commit. Those observations
prepare dependency analysis; they are not a current-commit provider receipt,
a build, a native test, or a security qualification. The earlier two metadata
timeouts and two commands that did not start remain separate observations.
Their first cause was not established by the later successful execution.

## Current and historical owners

The provider checker `check_pq_source_provider_candidate_v4.py` remains at its
reviewed SHA256
`57c13d38906aa3913ea2eb9d37d46af92ea8a56fba3b3df95bf8c929eba47776`.
Its seven preserved historical files and 2,676-path source domain remain
unchanged. All three dependency paths already belong to that domain. The
current configuration must be recomputed only for reviewed changed paths and
actual retained execution records. A new dependency version does not justify
recording every source hash afresh.

This package does not modify the root dependency and composition V4 owners.
Their lock-delta rule permits the same exact four paths, but the actual d2bed
current gate refused after its 20 finite controls: the union requested the
event-only `trillionnium/crates/trnm-pon-node/src/consensus.rs` from the provider
correspondence domain. The historical 52 controls did not start. The explicit
event-21 source map already binds that file; acceptance additionally requires
the separately reviewed strict union of the provider and event source owners.
The subset guard must remain, and this issue does not authorize enlarging the
historical provider domain. Historical 52 and 60 controls retain their original
source owners and assertions.

Lifetime V4 changes exactly one of the selected 20 source rows relative to
lifetime V3: the native lock. All three older lifetime reader/contract/test
sets remain frozen. Its 19 controls map one for one to the preceding 19 and
retain their negative conditions. The current source must still be observed
at the exact supplied Git commit; the external candidate is not assigned a
fictional commit. The unchanged V3 reader must reject the new lock.

QROM provider observation V4 changes the same native lock within the existing
156-input view and exact four-Cargo-path delta relative to its original
baseline. The V3 reader, profile, tests, CI owner, and roster remain frozen.
The new owner records the actual V3 source-map refusal and requires a fresh
current V4 provider inspection. Its CI roster remains 48 unchanged mathematical
controls, 25 mapped source controls, and eight mapped CI controls. The two
historical workflow job blocks are byte identical. Current head and prospective
merge jobs retain the 20-minute budget.

Closure V5 retains 115 current named controls: 65 unchanged controls, 19
versioned lifetime controls, and 31 versioned completion controls. Eight
migration controls remain a separate denominator. Registered, started, and
successful IDs must all match. The workflow additionally retains the actual
V3 refusal with its original exit status, stderr, and false qualification
fields. It keeps the earlier V1/V2 refusals and both historical formal lock
pins. Three baseline callers undergo only enumerated argument substitutions;
their full byte inverse must equal the frozen V4 callers. Historical workflow
views are used for comparison only and are never execution sources.

## Required execution order

1. Create an isolated actual input commit containing the reviewed three
   dependency files and approved source-owner changes. Record its real commit,
   tree, parent, original preflight, source inputs, and index identity. Keep
   this intermediate commit unpublished while its retained provider receipt
   still describes the previous dependency inputs.
2. At that exact clean input commit, run the original provider metadata profile
   with the existing pinned Cargo executable. Its accepted Mac argv is
   `cargo metadata --locked --offline --manifest-path trillionnium/Cargo.toml
   --format-version 1 --filter-platform aarch64-apple-darwin`. Preserve the
   180-second bound, stdout, stderr, command exit, actual job terminal record,
   and the 28 native input identities before and after. A new private cache
   may be assembled from the already verified registry archives and raw index
   entries; credentials, global cache mutation, and fabricated extraction
   markers are outside this procedure.
3. Preserve the actual raw metadata, compressed copy, original command/source/
   job records, and a correspondence adapter whose fields point into those
   original records. Do not copy the old `33e8a725...` execution identity or
   the commit-less assembly identity into a new execution claim. A failed or
   incomplete invocation cannot produce an accepted current receipt.
4. Add the new evidence under a new namespace and update the current provider
   configuration in a later evidence commit. Recompute its complete lock
   graph and the necessary reviewed source-map rows from the actual staged
   Git tree, using the unchanged original canonical functions. The 28 native
   input bytes in the evidence commit must exactly equal those actually used
   by the input commit. This permits an honest earlier execution commit
   without a self-referential commit hash.
5. Execute the original V4 inspector and current source owners on the actual
   final commit, then the normal CI source, dependency, quality, and native
   lanes. Preserve all head/merge distinctions and failed or unstarted
   denominators. The four external metadata graphs do not substitute for any
   of these executions.

The new source owners can be reviewed and exercised in ordinary finite
fixtures before these steps. Such fixtures establish only their tested
source and receipt predicates. They do not close the remaining protocol,
distributed execution, lifetime security, throughput, or production blockers.
