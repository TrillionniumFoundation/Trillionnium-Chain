# H5DF source-control continuation: retained baseline and reviewed successor

Status: **local source-control candidate; hosted successor gates remain required**.
Parent: `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`, source tree
`ee246e35de896f8388b55ed13d26228fdbab5430`. This continuation changes the
diagnostic checker, its exact current correspondence, and the sole plan. It
does not change any Rust source or claim new native, security, performance,
training, useful-work, or production qualification.

## Original failure and source identity

Both official repository-truth jobs passed their original repository check:
26 packages, 1,642 Rust files, 8,758 local links, 27 dependency edges, committed
source, and false activation/runtime flags. Their subsequent original nine-test
Legacy tail diagnostic suite failed the whole-store source-control assertion.

| Official job | Actual reported commit | Reported source tree |
| --- | --- | --- |
| 141455275430, head | `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd` | `ee246e35de896f8388b55ed13d26228fdbab5430` |
| 141455275607, prospective merge | `100615850b5d2cb4fc8ac2f33378b96f3369103f` | `ee246e35de896f8388b55ed13d26228fdbab5430` |

The full original log SHA256 values are respectively
`774fd537287a575bed6234d0ac0bfdd00dad73595823619aab42792764f5892d`
and `5b5b7b14de1db651ff176dcb2b7bc7401f5cc0a3d6ecadc05c02b66d49020efe`.
The archive retains both full logs and exact failure excerpts with their original
line positions. The independent local original-suite reproduction also produced
eight passes and one failure at the store assertion. The preceding canonical
plan check is a different entry point and does not replace this failure.

The [original checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd/scripts/ci/test_legacy_activation_tail_diagnostic.py)
permits a baseline update after independent review. Its old observer-erased
store identity predates the separately reviewed production change in
[the Legacy successor-material candidate](../legacy-successor-material-20261129/README.md).
That production change is exactly one hunk, adding standard Legacy eligibility
to the existing bounded cache retain while keeping authenticated-only material
offering in its original backend-specific branch. Comparing the new production
source to an unchanged historical production hash must reject it; observer
erasure cannot legitimately erase that production change.

## Exact historical and current controls

The historical `BASE` assignment remains byte-identical. Its three erased SHA256
values remain:

| Controlled source | Frozen erased SHA256 |
| --- | --- |
| `store/legacy_reorg_observation_tests.rs` | `72f5be79c3c3621152c094daa7c5ebd355dd5775805ffe58919d07521ec22acf` |
| `store.rs` | `5918270368c61b420d26910dc5934714e1423f71c686b2d01f8d2e3ccceb990c` |
| `store/reorg_cancellation.rs` | `17fdbd32d06c4c4613267fc1ca236945cd34329a6796dfdf50f8b0c255fc8eeb` |

A separate `CURRENT_BASE` differs only for `store.rs`, with erased SHA256
`d1ab5e00df2a34f5ad0ad63895190f71b2653ae55590294692ea92fe5c337d5c`.
Every statement and byte inside the existing observer-erasure body is unchanged.
The existing `original` entry compares its result with this reviewed current
baseline. All nine original test bodies and assertions are byte-identical.

An independent control requires the complete approved successor hunk to occur
exactly once, replaces that exact string with its complete predecessor string,
then runs the unchanged observer erasure and requires the historical whole-file
hash. The production hunk is never added to the observer-erasure allowlist.
The independent preservation script additionally compares the resulting entire
file with the actual predecessor Git blob
`7942a89b4395834183741df95a43872fa4db002c`: the bytes are identical.
This is an exact source relationship, not an inference from a test name.

The four new test methods check the one-entry baseline difference, exact
historical projection, missing/duplicated hunk refusal, and production mutations.
Those source mutations include broader Legacy eligibility, retain outside its
guard, offering authenticated-only material to Legacy, moving the ROOT check
after cache effects, and unrelated progress removal outside the approved hunk.
Both current identity and historical projection reject the relevant mutants.
These are Python source-integrity controls; they do not execute the hypothetical
mutants as Rust programs or substitute for native behavior tests.

The actual production store remains the parent's blob
`895a4a41f365496b2b9ff19f78702894208407fc`, SHA256
`0ea5d0a0029c1c687f2a5c40f1f6cdb4cfd8d66c8d68cbc917eaf7beed8ab4c2`.
No Host checkpoint, authority check, transaction fence, resource budget, work
packet, confirmation depth, or four-second deadline changes in this continuation.
The original component qualification limits and failed pressure observation remain.

## Current correspondence closure

There are four changed existing paths:

1. `scripts/ci/test_legacy_activation_tail_diagnostic.py`: separate current and
   historical controls, exact approved projection, and four new test methods.
2. `docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md`: an appended
   observation retaining the official failure, actual head/prospective identities,
   and narrow validation scope; the full original prefix remains unchanged.
3. `config/pon/pq-corpus-current-source-v2.json`: one new checker replacement,
   the existing plan's current identity, and the derived union digest.
4. `scripts/ci/pq_corpus_current_v2.py`: the one explicit replacement path and
   two derived identity literals. Its inspection predicates remain byte-identical
   after reversing those identity edits.

The frozen corpus and its four pinned guard/input identities remain unchanged.
Replacements increase from 57 to 58; the 2,613 frozen pins, 34 additions and
2,647-path union remain unchanged. All other map fields, historical anchors,
HOLD status, false flags and null bounds are unchanged. The new current map
SHA256 is `a7e8372efae8f3c6ea07102da27e5bb945dacaa93632cb45021292b769398d9e`;
the derived current blob-map SHA256 is
`be94ec70ab5bc76b620cb4d7c5c4d9de584344e3fa8892623fc5bcca0ed8794f`.

The source inspection used an independent sparse checkout at the exact parent.
All 2,647 declared inputs were present and byte-checked. A complete parent index
comparison found 267 files matching the original coverage predicate, all within
that declaration. This is the original bounded source-correspondence scope,
not a full physical scan of all 42,217 indexed repository files. Restoration
used existing exact-byte local inputs: 2,623 additional files, 214,067,899 bytes,
with individual Git-blob/SHA256 records. No stub or symlink substituted for an
original input, and no checker was disabled.

## Actual validation and version boundaries

| Source phase | Actual entry | Observed result |
| --- | --- | --- |
| Exact parent, original checker | `python3 -B scripts/ci/test_legacy_activation_tail_diagnostic.py -v` | 8 passed, 1 failed; retained |
| New checker, original current map | `python3 -B scripts/ci/pq_corpus_current_v2.py` | Exit 2, exact checker-identity refusal; expected unbound candidate |
| Reviewed v1 candidate | Original preflight and actual current source inspector | Passed, all qualification fields unchanged |
| Reviewed v1 candidate | Updated diagnostic suite | 13 passed: original 9 plus new 4 |
| Reviewed v1 candidate | Original named current/frozen control runner | 18 + 113 passed, 131 distinct names, zero skips/failures/errors |
| Final v2 documentation correction | Original preflight and actual current source inspector | Passed |
| Final v2 documentation correction | Original current-map test module | 18 passed |
| Final v2 documentation correction | Updated diagnostic suite | 13 passed |
| Final v2 documentation correction | Independent preservation and whitespace checks | Passed |

The v1 original named runner completed at 2026-11-29 19:49:43.891457 UTC;
its 113-case frozen suite took 247.132 seconds. It ran before the requested
wording correction distinguishing the head and prospective merge commits.
That correction changed only plan text and its derived map/reader identities.
The final source inspector and selected original modules completed at
2026-11-29 19:52:53.575607 UTC. The 113 frozen controls were not rerun after
that documentation correction; both source versions and their respective
records are retained rather than calling the earlier run byte-identical to v2.

The required original preflight passed before candidate edits and again on the
final candidate. A sparse clone emitted a missing unrelated Git-object warning
while switching branches; the exact warning is retained with the successful
preflight. Initial restoration also recorded a missing original corpus-test
input before tests were invoked; it was restored from verified original bytes.
The new independent preservation helper initially used `ast.literal_eval` on
named dictionary keys and failed; its original script and transcribed error
observation are retained. Correcting that local receipt helper did not change
the candidate or original tests, and the corrected exact-parent verification
passed. These preparatory failures are not recorded as native failures or passes.

No native compilation, new training, benchmark, pressure run, remote job retry,
branch mutation, or activation was performed for this repair. Hosted checks
must judge the eventual exact committed successor. Original source consistency
does not authenticate history or grant qualification.

## Evidence

The adjacent publication manifest identifies all source and evidence bytes.
`ARCHIVE_MANIFEST.json` records every archive member's size and SHA256;
`ARCHIVE_RECEIPT.json` records the complete archive and ordered byte parts.
The archive includes original official logs, local before/after logs, original
and final checker bytes, both candidate patches and identity manifests,
exact-source restoration records, frozen/current baseline values, the independent
preservation script and receipts, and actual command start/end times.
The 214 MB of existing Git-addressed restored inputs are not repackaged.
