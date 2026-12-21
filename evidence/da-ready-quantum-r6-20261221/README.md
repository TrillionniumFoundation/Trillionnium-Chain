# R6: bounded peer service quantum, observed batching, mixed throughput

R6 adds an explicit fixed choice of one or up to 64 calls to the existing
nonblocking `ActivePeer::step` per peer service round. A quantum counts calls,
not frames. Service stops on no progress, an original complete chunk, or an
original error. Original validation, buffers, request window, cumulative
Owners, absolute deadlines, FULL commit/checkpoint, and verified readback
remain. The existing default receiver and R5 API retain Q1.

**Multi-member publication occurred, but stable throughput benefit was not
established.** Across 48 parallel observations per arm, Q1 published 240 chunks
in 237 successful transactions; Q64 used 208 transactions for 240 chunks.
Q64 saved 32 transactions against singleton publication, or 29 against the
actual Q1 arm. These are transaction counts, not fsync calls or elapsed-time
savings. Both arms use the same new diagnostic entry and frozen binary.

The preregistered primary condition (32 MiB, two peers, source budget on)
has paired geometric goodput ratio 1.2520284742761385, while the two order
median ratios are 0.7610539667886977 and 0.8432936914690398. All raw rows,
including the slow A1 observation, remain in the analysis. There are only
two independent complete invocations per arm; the three within-condition
observations share their original Owners. No Q tuning or extra native
repetitions followed the result.

See [STORAGE_R6_RESULTS.md](STORAGE_R6_RESULTS.md) for all twelve conditions,
the complete primary-condition rows, contracts, failures, source identities,
and limitations. [ABBA_ALL_OBSERVATIONS.png](ABBA_ALL_OBSERVATIONS.png) shows
all 144 observations; the unchanged window path is explicitly identified.
The plotting script, JSON, and [all-observations.csv](all-observations.csv)
preserve its inputs.

## Frozen evidence and retained failure

The [archive](storage-r6-ready-quantum-evidence-20261221.tar.xz) is 841240
bytes, SHA256
`24dbf7bdca46759d8c918f81622c1a84692eff4574d673e56fdeab9aba54ae32`.
It contains 245 manifest-bound files plus the manifest, and 35 ordinary
directory headers. Native binaries remain at their recorded ai395 paths;
they are not in the archive.

The first observation cohort is retained as an environment-evidence failure:
its native compatibility run passed, but the startup fd probe ended before
fixture creation had reached the destination database. It started zero full
ABBA invocations. The separately preregistered v2 parent probe waits for the
first existing stdout metadata line while retaining the original timeout
origin, bounded prefix reads, fd-sampling bounds, and source-plus-destination
gate. Child code and native budgets were not changed. All five v2 processes
show actual source and destination paths under their explicit ext4 TMPDIRs.

The archive includes 32 scoped Rust test executions (20 distinct names),
original gate stdout/stderr, source inventories, both probe cohorts, the
separate three-observation legacy phase check, all four complete matrices,
independent checkers, and recomputation outputs. All 6724 original Owner and
arithmetic checks and 3299 additional checks passed. Nine local result JSONs
match their frozen remote counterparts byte for byte. Root separately
reviewed the raw matrices, all 245 manifest-bound files, source identities,
gate outputs and actual path evidence. Its initial archive-directory-count
assumption and correction are preserved in ROOT_REVIEW_TOOL_HISTORY.json;
no native data changed.

## Recompute without executing a native workload

Extract the archive into a new `frozen` directory and run the exact
preregistered checker:

```sh
mkdir frozen
tar -xJf storage-r6-ready-quantum-evidence-20261221.tar.xz -C frozen
python3 independent_quantum_recompute_v2.py \
  frozen/evidence/ext4-ready-quantum-abba-v2 \
  frozen/evidence/native-gates-v1/source-before-gates.json \
  recomputed-full-abba \
  frozen/evidence/ext4-ready-quantum-abba-v2/input-original-independent-checker.py
```

The scripts and exact frozen outputs are also in the archive. The root review
scripts retain their execution-time local paths; the argument-based command
above is the portable arithmetic verification entry. Do not mix the legacy
three-observation phase subset or the failed v1 environment cohort into the
144-observation v2 denominator.

## Source and publication relation

Native execution used exact R5 commit
`887803518ebaaad11256c34332beb5f4241e83ee` plus the eight frozen runtime
source files and the original preparation-plan append. The source-only patch
SHA256 is `8c206f6b964a54be21c08e1897ad593c2efff61aea405c207ad4b46a310f07f3`.
Seven prior blobs and the new-file absence are independently bound to that
parent. Publication appends the actual results to the same sole development
plan and adds this new evidence directory. Previously published R5 evidence
is retained byte for byte. Publication does not relabel native execution as
an already executed later repository tree.

This is an opt-in component candidate. It does not establish production
acceptance, stable causal speedup, exclusive fsync attribution, power-loss
durability, WAN/full-model behavior, or whole-chain throughput. The next
attribution gap is batch-aware publication timing at its real call boundary,
with counts per batch rather than pretending to reuse per-chunk nine-stage
completeness. No new native experiment is included in this publication work.
