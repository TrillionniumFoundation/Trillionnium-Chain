# Immutable physical history V1: candidate protocol

Status: source and written tests, no functional qualification. The original
design and core-v1 remain frozen; core-v2 contains the narrow ordering repair.

## Fixed source and authority

Logical baseline: Chain 961a67c380841b82f90af3824a0f7a157fae578f, tree
3512ffe81ccd9a72623295750efcae177e7e8cb5. The physical workspace is an honest
bounded execution closure at actual HEAD 7ee5bbbc91eeaa509079194ff3e2f6755b46bf1f
plus fixed published inputs. It is not a clean/full 961a checkout.

Original preflight 1a29f12318a-d253-c257 passed on the prior worktree. New
preparations 1a29f152863-d253-c287 and 1a29f206303-d253-c314 failed on sparse
document absence; both failures remain. The sole plan was fetched from fixed
blob e9d0c6c1012a2ace598ab3276babb3720b3a11ab, with no placeholder or altered
preflight. Missing small documents came from fixed design source snapshots.
Job 1a29f210654-d253-c327 then materialized 50 inputs and ran the original
bash scripts/project-preflight.sh inside the isolated closure: exit 0, 26
packages. Another original preflight passed immediately before core-v2.

The logical V2 state/event/terminal bytes, domains, native 672-byte value,
CP2R/CP2S and native compare-and-advance remain unchanged. Only physical
materialization changes. No source, disclosure, installation, reward or
consensus authority is created. Reconstructing history does not rerun finish
statistics, prove useful learning, or grant a transition.

The caller explicitly supplies SharedHistoryObjectsV1 and
SharedHistoryMaterializerV1(objects) to TrialOwner(..., materializer=...).
The actual objects instance is checked at construction and every materialization.
The default raw writer remains. The actual native owner is the only current
head and selects transitions by the original expected-checkpoint CAS.

## Closed physical grammar and recovery

Existing key.json stays readable and untouched. key.state-delta-v1 stores
one predecessor state root, the original raw event root, logical identity,
generation/request/operation, bounded counters, new exposure roots, at most
one closed entry, and a typed local current change. Open stores a new plan and
initial gate without old exposure; reserve adds candidate/update tails and
pending; challenge adds only groups; finish/abort add one terminal digest and
clear pending; close adds one closed entry and clears current. There is no
cumulative requests dictionary or full predecessor/reference list in each delta.

key.terminal-view-v1 stores one base-state root/generation and fixed projection
current. The verified base must contain a nonempty, nonpending current. Raw
events remain complete. A view is not a state predecessor. Closed fields,
generation decrease, event.before_state, request and latest-event bindings,
cycle/depth bounds and every reconstructed canonical logical identity are checked.

Recovery uses one private logical state plus O(depth) fixed-size frame metadata,
rereads recipe bytes before applying them, and verifies each intermediate state.
A raw base used under recipes is structurally validated. Public get returns
decode(canonical(verified_value)), not aliased reconstruction containers.

## Failure closure and compatibility

Two known physical representations of one logical key always reject, even
when raw and delta are equivalent. This intentionally narrows the initial
design's possible verify-both policy. No priority/fallback or deletion exists.
All application transition writers must use the new materializer before relying
on space/exit guarantees; reader installation alone does not ensure this.
A legacy writer can add raw beside delta and make it unavailable. The constructor
does not prove writer quiescence. Mixed-writer availability, automatic migration,
and recovery of an already-full directory are not claims.

Only absence of the requested leaf permits creation. A present recipe with a
missing dependency is not absent. V1 materialize could put a missing event before
checking its already-present state-delta. V2 checks every existing planned leaf
through full get and exact canonical comparison before any write. The direct
saved-request apply test is essential; reserved_completion already verified first.

## V3 admission: count retained directory entries

The unchanged transport separates canonical/decode MAX_OBJECT_BYTES (32 MiB)
from _check_capacity(additional_bytes). The latter scans every retained regular
entry, reserves two file slots, and checks sum(st_size)+additional_bytes against
the directory cap. It does not set the per-object limit.

V3 changes only the new opt-in backend's common new-write branch to
_check_capacity(2*len(record_bytes)). This applies to raw event/genesis objects,
state deltas, terminal views and explicit raw values written through this backend.
The prior S+R reservation was insufficient for a process exit after link and before
unlink: both names remain and the next entry scan counts S+2R. This is entry-size
accounting, not a claim that hard links consume twice the allocated disk blocks.
The original default ImmutableObjects raw writer is unchanged and does not gain
this stronger admission guarantee. Existing same logical bytes still return before
capacity admission and create no record. Invalid existing closure always refuses.

The original private-directory binding, materialization lock, regular-file checks,
exclusive own temporary, file fsync, no-replace link and directory fsync remain.
Every raw/orphan/future/losing-branch/temporary entry contributes to capacity;
no orphan sweep, deletion, raised cap or hidden reservation file is introduced.
Failure cleanup only removes the current live attempt's own temporary. Actual
process exit can leave it, and future operations charge it. Successful prior
materializations and failed attempt evidence remain.

## V4: preflight the entire admission batch

Per-plan V2 preflight alone is insufficient: a failed finish can have left a future
close view/delta whose base is the finish primary state. If that future base is
later absent while the native current head remains valid, writing primary first
would heal the future closure before its own per-plan check.

V4 adds the optional strategy.preflight((primary, *completion_plans)) after all
original pure plans are computed and before ANY materialization. Each existing
leaf in the entire batch must pass complete get and canonical comparison first.
materialize retains its own per-plan preflight. The native CAS, policy, original
request planning, replay and complete_reserved behavior are unchanged. The default
raw path does not call the strategy. This is an observation-before-write ordering
contract under immutable, conforming writers; it is not an atomic multi-storage
snapshot against an external actor mutating files during the operation.

The new real-owner regression first leaves all finish/close artifacts through an
injected pre-CAS failure, deletes the finish primary delta, then retries the exact
request. It requires FileNotFoundError with identical native value and every
remaining object byte/name. It distinguishes the cross-plan defect from V2's
single-plan missing-event regression. All these tests are written, not yet run.

## Space and work bounds: what is and is not improved

Let L0 be all bytes already charged in the objects directory before this writer.
A_delta and A_view count EVERY attempted materialization, including repeated
attempts of the same plan and exits before link. B_delta_event sums the sizes of
original events associated with those delta attempts, with the same multiplicity.
B_raw sums all attempted raw record sizes, including repeated/orphan attempts.
These are attempt counts, not only distinct logical roots or committed generations.

The closed delta grammar has fixed-size roots, bounded integer encodings, a fixed
set of field names, at most one closed entry, and no historical reference list.
Its variable lists are new plan/pending/group data or newly added exposure roots.
Reserve duplicates event-supplied roots into pending and exposure; challenge adds
its groups and their new roots; open stores one new plan; terminal operations add
fixed roots. A conservative local bound is

    delta_record_bytes <= 8192 + 3 * original_event_bytes
    terminal_view_bytes <= 512.

The 8192 term bounds this fixed grammar/scalar envelope; it is not the 32 MiB
maximum full-state size. This is a representation argument, supplemented by the
small written recipe-size test, not a many-generation measured performance result.
At most two names can retain one attempt's encoded record. Consequently a retained
entry-byte bound for conforming new-strategy attempts is

    L <= L0 + 16384*A_delta + 1024*A_view + 6*B_delta_event + 2*B_raw.

Legacy objects, speculative closures, interrupted temporary names and losing
branches are included. B_raw is not silently assumed small: arbitrary callers
that keep writing full-history raw values can make it quadratic again. The claimed
improvement applies when all transition writers use the delta/view strategy and
raw writes are initial/raw events, not repeated full states. No old history is
removed. The existing logical per-object and total object/file caps still bound
lifetime; this change does not promise unbounded generations or larger authority.

The reader still reconstructs and canonically validates each ancestor. If logical
state S_i has size proportional to i, get at depth N can take O(sum_i |S_i|)=O(N^2)
work. Ordinary apply performs such reads too; a sequence of N appends can therefore
cost O(N^3) with this implementation. This is not only a cold-recovery cost. No
trusted cache or claim of O(1) append CPU/end-to-end speedup is included.

Memory includes one reconstructed logical state, O(depth) metadata, and a constant
number of O(max logical state size) encoding/decoding/copy buffers. It is neither
literally one allocation nor a proven 512 MiB RSS cap. The physical read-byte
budget is an input budget, not a runtime/RSS guarantee. The proposed bounded gate
must preserve measured wall/CPU/output costs and any failure.

## Admission and exit availability

Primary plus every deterministic abort/close dependency is fully materialized
and verified before the original native CAS can admit that head. At a later
objects quota limit, using the already reserved exact cancel/close requests must
add zero files/bytes to that objects directory. The materialization lock must
already exist. Native journal/CAS may still append and fail; zero new object bytes
does not mean no I/O anywhere. Existing corruption, a missing dependency, mixed
writers or an external native-storage failure can still make the owner unavailable.

## Written verification and proposed single gate

Current V4 defines 21 new tests: 10 local physical/planning controls and 11 real
native-owner controls. Their names are frozen in core-v4/MANIFEST.json. AST parsing
is the only new test-source validation so far. No test, native owner, model, Rust
compiler or scientific workload has been executed for V1/V2/V3/V4.

The local controls cover exact logical reconstruction and independent returned
containers; strict fields/generation/cycles; missing ancestors without fallback;
terminal projection; actual old-writer dual representation refusal; every orphan
and temporary charged; private files; actual materializer/store binding; local
recipe size and exact reuse at capacity; and new raw/delta/view two-entry admission.
The native controls cover raw/shared exact events/states/672-byte values; reserved
cancel/close at a full objects cap; nonempty raw migration without rewriting;
original owner cold reopen and stale external pin; pre-CAS failed future closure;
lost ACK with unavailable readback; actual competing CAS; child exit before/after
CAS; child exit after link under the original byte cap; single-plan missing event;
and cross-plan missing primary base. Every native test requires the real binary;
no skip or fabricated owner is accepted. Synthetic scores do not establish learning.

The process-exit tests deliberately terminate one child at selected call boundaries.
They do not simulate machine power loss, every possible fsync failure, or exhaust a
physical disk. The small size controls are not a 2831-generation stress run.

After root review and a fresh resource/source/policy check, the proposed one-shot
command adds this module to the six original published modules:

    /usr/bin/python3 -B -m unittest -v test_useful_learning_gate \\
      test_checkpoint_transport test_checkpoint_owner test_hepta_g4_trial_bridge \\
      test_hepta_g4_trial_native_owner test_checkpoint_completion \\
      test_checkpoint_shared_history

Expected roster: original 69 plus new 21 = 90; actual discovery/output is decisive.
The fixed existing desktop executable is
/tmp/hepta-chain-owner-20261219-5f90a61e/trnm-external-node-checkpoint-v2,
1192208 bytes, SHA256 e8fd925bb8a71ff0c5d37e78f606bff8b55157fc7ffe7feda19e7405f1a9ea14.
A new read-only file_info has matched this artifact; that is not new native execution.
The execution proposal is one CPU, nice 15, 512 MiB job memory, CPU 240 s, wall
360 s and bounded logs, with no automatic test retry and no Cargo. Exact enforcement
and fresh admission must be recorded by the launcher before execution. If those
conditions fail, retain the failure; do not substitute a fake binary or rebuild any
retired target. Preserve stdout/stderr, authoritative job status, source/binary
before/after identities, per-case outcomes and measured resource costs.

## Other current work and delivery boundary

The two current c48d Library files were read via the Library tools (full rendered
report and all 12 CSV rows). Their storage work concerns TCV/BEP52/TCA3 and Node
SQLite/model transfer paths, not this TrialOwner history representation. Their
reported performance is not reused as this candidate's result. The exact read
responses are retained. No Library original was modified.

This package is an isolated candidate and evidence, not an installed production
migration or a merged commit. Root alone publishes. The bounded source closure,
original source pins, every V1/V2/V3/V4 delta, original failures, real project
preflight outputs, independent reviews and zero-functional-execution status remain
available. No source pointer in this document is the sole reproduction artifact:
the final delivery includes the selected source bytes and original test dependencies.
