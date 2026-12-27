# What qualification evidence carries from V10b to V11?

**The selected 148 paths are identical in mode and Git blob. The official decisions remain on hold.** Seven authority routes, seven qualification categories, 18 unknown environment parameters and 13 open obligations have separate meanings. No additional category is qualified and none of the 13 obligations closes in the V11 register.

This [static comparison](registers.py) uses immutable public trees. It does not run a candidate checker or a native test and does not import candidate Python modules. It records what the named files declare and which input identities remain usable. A fresh checkout's acceptance, compiled behavior, runtime measurements and release decision need their own evidence.

| Version | Commit | Tree |
|---|---|---|
| [V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) | 7f00287d4b0a1a6af9bc55d33b002afc1de5556c | 61d589a3f3803d3a5d2cf4dde7c6987d912e8c51 |
| [V11](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/66585be5b018df47fcc005ea9cb9ef544dd3e88d) | 66585be5b018df47fcc005ea9cb9ef544dd3e88d | d21ed868cdca076817ba0cdb8f004fd1bcda58ed |

## Count each path once

[The file ledger](records/identical.tsv) records a common blob, file mode, SHA-256 digest, all source roles and any matching V11 successor entry. Every row is read in both Git trees. The incremental column adds sets in this order. A path with several roles occurs once.

| Set | Paths | Additional paths | Union so far |
|---|---:|---:|---:|
| Seven authority routes | 44 | 44 | 44 |
| Seven claim guard categories | 57 | 51 | 95 |
| Current lifetime source correspondence | 21 | 11 | 106 |
| Current joint source map | 23 | 18 | 124 |
| Joint historical support map | 17 | 16 | 140 |
| Explicit context list in registers.py | 25 | 8 | 148 |

The four fixed-contract files are a subset of 23. Eight obligation documents are a subset of 17. The [index](records/index.json) reports all pairwise intersections. The original 95 paths and joint 23 share four paths including the development profile and the native store. The 148-path union is a comparison chosen here. Its scope ends at named files. First-party acceptance and transitive dependencies require independent checks.

## What the old record establishes

The [V10b register](../v10b_pq_contracts/README.md) preserved both source reader digests and result digests, the five source roles per route, and the categories' source lists. This comparison rechecks both prior artifact digests. It decodes the two unchanged readers' literal declarations, compares each route ID, source role, context and claimed effect, matches category membership, and reconstructs the old intersection matrix. Both trees contain the same registered files. The current authority source lock and its retained anchor also agree. An anchor identifies a review lineage. Identity here comes from the two specified Git trees.

The prior authority reader recorded source consistency PASS with overall HOLD. The unchanged reader's success branch explicitly leaves coverage, runtime reachability, provenance, native tests and call graph proof false. The claim guard keeps all seven categories UNQUALIFIED. The prior output digests remain attributed to V10b. No V11 execution result is inferred from identical source.

The current [lifetime correspondence](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/pq128-source-correspondence-current-v2.json) lists the same 21 paths as its earlier fixed lock. Nine current digests differ from that historical lock. All 21 current digests match both V10b and V11. The lifetime bound stays null. This comparison uses the published correspondence, lock and status fields only.

The [transition declaration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/post-quantum-transition-v1.json) names ML-DSA-65 and ML-KEM-768 reference profiles. It records offline tests while leaving native account migration, deployed authenticated TLS, wire compatibility under existing limits, independent acceptance and native node integration false. Its M00 through M17 list consists of 18 unclosed transition items. Those are distinct from the 18 joint environment fields. All eight assertions of the cross-branch register remain false, including Hepta FinalUse integration, public WAN acceptance and production activation. The unchanged successor provider declaration specifies current source and lock correspondence only.

## Joint consensus

The [official manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/joint-consensus-qualification-v1.json) is blob 96ce001f29a6f3028b8d50a3517c28c8346d2beb on both commits. Its 11 configured development fields match the literal declarations in the [joint reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/formal/pon-nakamoto-v1/joint_consensus_qualification.py) and the development profile. These include six successors, work multiplier six, 10 s spacing, 16-block retarget interval and 120 s future skew. The native semantics declaration also agrees byte for byte across commits.

All five environment groups still contain null entries. Clocks have three, delivery three, lifetime three, participation four and resources five. Each of 13 obligations has an exact matching contract path, statement and open status. The index gives every identifier and document path. Presence of the eight documents establishes a source reference only. The five property declarations leave failure bounds unset. The business liveness entry keeps its own derivation gate open. The qualification remains HOLD_NO_GO and production activation is false.

There are three different comparisons.

1. The historical joint manifest lists 23 original file digests. Its [current continuation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/current-fixed-probability-joint-source-continuation-20261226.json) records advances to Cargo.lock, pon_work.rs, the node lib.rs and store.rs. All four archived blob IDs resolve locally and have the listed original digests. The replay does not require a complete checkout of the historical native commit.
2. The [support continuation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/current-fixed-probability-joint-support-continuation-v2-20261226.json) keeps the historical bounded_process.py and separately binds scripts/ci/bounded_process_current.py. Both resolve under their own paths and identities.
3. V10b and V11 agree on all 23 current source digests and both support identities. The historical advances are already present on V10b. The continuations explicitly leave current native execution and probability calibration false.

## Where V11 changes the evidence boundary

[The physical diff](records/changed.tsv) has six modified and four added paths. The [V11 successor register](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/pq-current-source-successor-v11.json) references V10b by commit, tree, prior manifest and review identities. Its own reviewed source commit is a8562799d45864ad623a170c8d6890438207179b, distinct from the candidate commit.

The two successor maps contain 642 and 645 entries. Of these, 637 rows persist exactly, five change and three are added. The five updated rows cover both project boundary scripts and three Rust paths. The additional rows cover the root README and two V11 scripts. The README already existed as an empty blob. Thus its new register entry is a physical modification. The new manifest and review ledger themselves account for the other two physical paths. Twenty-nine of our 148 selected names occur in those successor maps. Their entries match across versions. This compares map identities and endpoint blobs, without certifying successor review receipts.

The unchanged PROJECT_BOUNDARY.json and the changed scripts/ci/project_boundary.py have different responsibilities. Likewise an unchanged parent module does not imply a whole compiled unit is unchanged. In request_observation.rs the first 1,653 lines agree up to the tagged test module. The changed span is between that marker and the unchanged final test-only snapshot declaration. The associated snapshot test file and an example inventory also changed. This is a textual boundary check. Retest those owners and the boundary and successor readers under the precise candidate identity before assigning any new execution evidence.

## Reproduction

Use Python 3.11+ and Git from this directory. Keep v10b_pq_contracts as a sibling. REPO names any local Git object database containing both public commits, the listed files and four historical blobs. The scripts block lazy fetching, avoid the working checkout and never change refs.

~~~sh
python3 -B test_reuse.py --repo "$REPO"
python3 -B registers.py --repo "$REPO"
~~~

The [tests](test_reuse.py) independently query selected path identities, the joint declarations, the optional guest manifest's absence and the physical change list. Without --repo five tests run on the retained records and the Git test is skipped. The second command regenerates all three outputs and checks them byte for byte. For a separate copy pass --out with a new directory. The initial local run stopped on an omitted helper import before generating any output. The corrected version passed the six checks and full static replay.
