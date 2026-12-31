# Resident-state growth and targeted eviction

## Change

The RAM residency owner previously removed one closure and then scanned every unique chunk in the pool twice: once to discard unreferenced allocations, and once to recompute retained bytes. An owner switching a small closure therefore paid for unrelated resident chunks.

Each admitted closure now retains the verified `(chunk digest, length)` key for every chunk reference. Eviction first checks the existing hot and selected-version pins, removes the closure, drops its private payload references, and chooses a bounded traversal. Sparse evictions visit only that closure's keys. Dense or heavily repeated references use one full-pool traversal and accumulate released bytes within that traversal. A pool entry is removed only when its private `Arc` is the final reference. Repeated keys can remove an allocation only once; chunks shared with another resident remain live. Byte accounting subtracts each removed allocation once.

The key list is private RAM metadata. No serialized schema, signed message, cache namespace, transport, loader authority, selected-version guard, or external `Arc` interface changes. The existing `max_chunk_references` cap also bounds the new key entries. Full process memory, allocator capacity and kernel costs remain the execution owner's accounting responsibility.

## Invariant and cost argument

For every live pool key, the pool owns one `Arc` and every admitted reference owns one further private `Arc` to the same immutable allocation. A public resident view borrows the owner; safe Rust cannot mutate the pool while such a view is live. Public APIs do not export owned payload `Arc`s.

The invariant holds for the empty pool. Preparation records a key from each independently checked manifest at the same point it records that chunk's immutable `Arc`. Existing and newly shared chunks use the same private map entry. An unsuccessful preparation drops unpublished references and preserves the existing rollback of newly merged keys. Successful publication adds exactly the validated number of references.

After dropping an evicted closure's files, `strong_count == 1` therefore means no other resident owns that allocation. Removing such an entry is valid; retaining any entry with a larger count preserves sharing. The original key list visits every allocation the removed closure could release. Once an entry is removed, later repeated keys cannot remove or refund it again. Other pool entries need no visit in the sparse branch. The dense branch applies the same last-owner rule once to each pool entry, accumulating each released size during removal instead of a second whole-pool summation.

Let `U` be unique live chunks, `V` resident closures, and `R` the removed closure's chunk-reference count, including duplicates. The old path spends `O(R + U + log V)` work dropping references and scanning the full pool. Define `L = floor(log2(max(U, 1))) + 1`. The new path chooses indexed lookup when `R <= floor(U/L)` and one pool traversal otherwise. Including reference destruction, the usual amortized tree-traversal accounting gives `O(log V + R + min(U, R log(U+1)))` index work. More directly, the sparse branch performs at most `R` explicit entry lookups, while the dense branch makes one retention-predicate visit per pool entry; both drop the removed closure's `R` references. The threshold chooses a traversal, not an empirically optimal hardware latency. This also avoids requiring `R` logarithmic lookups when one closure holds most of the pool or contains many repeated references. This is an algorithmic work statement, not a wall-clock, deallocation, operating-system scheduling or worst-case service guarantee. There is no new deadline or cancellation authority in eviction.

The key fields contain 32 digest bytes and a 4-byte length per reference: `36 R` logical bytes, plus vector descriptors, any compiler layout padding and allocation overhead. The maximum configured 1,048,576 references correspond to 36 MiB of logical key fields. These are metadata costs, separate from `unique_payload_bytes`. The benchmark reports preparation latency as well as eviction latency so this tradeoff remains visible.

## Validation and observation

Two new behavior tests compare live usage against an independent oracle built from original fixture bytes. They cover repeated chunks within a file, sharing across files and residents, last-owner removal, refusal of a second eviction, re-admission, mixed eviction order, hot pins, selected-version pins, and exact surviving payloads. The full existing residency suite also exercises rollback, deadlines, cancellation, selected releases, sealed descriptors and task views.

The explicit observation uses the same test source on the original and changed implementations. It creates 4,096 distinct 8-KiB payloads through the normal SQLite cache owner, closes the writer, reopens it read-only and populates a fresh RAM pool at each size 64, 256, 1,024 and 4,096. Each of 31 rounds uses one original absolute cutoff for its preparation and selection calls, and performs, in order:

1. Evict one unselected one-chunk closure.
2. Read and validate its committed cached bytes and admit it to RAM.
3. Select that closure using the prior local selection ticket.
4. Select the fixed anchor using the returned ticket.

Every round checks identical final usage and actual returned bytes. Raw durations preserve each stage and the whole interval, without a performance assertion or discarded slow samples. Initial cache population and full RAM admission are separately recorded. The byte fixtures are not trained model weights and do not execute a model forward pass.

A second shape observation covers eight sparse, dense, shared, unshared and repeated-reference cases, with seven retained rounds each, including a 4,096-reference closure backed by just one unique live chunk. This checks the dense traversal tradeoff instead of inferring universal improvement from the one-chunk case.

The first paired observation used ai395 `/tmp` tmpfs. A second paired observation uses a task-private directory under `/home/qq`, with `df -T` and `stat -f` retained for its ext4 filesystem. Both use real SQLite and file APIs, a cold RAM residency owner and warm operating-system caches. No operating-system cache is dropped. The host also ran other authorized compilation work; CPU and I/O were not reserved exclusively for this observation. Sequential phase comparisons therefore retain timing variation and are not universal speedup estimates. These observations do not establish cold-device latency, WAN discovery, multioperator transport, tensor installation, model quality, current consumer authorization or production activation.

## Revision provenance

An initial per-key implementation and its original timing source were retained as `fixed-01` and `persistent-01`. Review identified that large `R` could incur unnecessary repeated logarithmic lookups. The final comparison adds the bounded sparse/dense choice and the shape cases, with the same revised timing source on both the unchanged baseline and final implementation. The revised observation also shares a single absolute cutoff across each timed preparation/selection round; the earlier harness supplied separate deadlines. All earlier observations remain historical evidence and are not relabeled as the final candidate.

## Recorded final comparison

Base: `0b7b9d045542d104f83cbe05db9a0fbc49696448`. Each state-size latency cell is the median of 31 retained rounds. Full-round change and initial admission change compare separate execution phases; they are observations, not causal confidence intervals or service guarantees. All individual rounds, per-stage tails and source/binary identities are retained in the accompanying evidence.

### tmpfs

| Resident closures | Baseline eviction (µs) | Fixed eviction (µs) | Baseline full round (µs) | Fixed full round (µs) | Full round change | Initial RAM admission change |
|---:|---:|---:|---:|---:|---:|---:|
| 64 | 0.639 | 0.520 | 14.779 | 14.719 | -0.41% | -3.16% |
| 256 | 0.980 | 0.520 | 15.129 | 14.729 | -2.64% | -0.43% |
| 1024 | 2.429 | 0.570 | 16.749 | 14.799 | -11.64% | -0.12% |
| 4096 | 11.130 | 0.570 | 26.869 | 14.519 | -45.96% | -0.33% |

### ext4

| Resident closures | Baseline eviction (µs) | Fixed eviction (µs) | Baseline full round (µs) | Fixed full round (µs) | Full round change | Initial RAM admission change |
|---:|---:|---:|---:|---:|---:|---:|
| 64 | 0.640 | 0.530 | 14.950 | 14.989 | +0.26% | +3.35% |
| 256 | 0.960 | 0.540 | 15.319 | 15.080 | -1.56% | +3.41% |
| 1024 | 2.450 | 0.580 | 16.880 | 15.159 | -10.20% | +5.35% |
| 4096 | 10.569 | 0.580 | 25.849 | 14.809 | -42.71% | +4.62% |

### tmpfs shape controls

| Shape | U | R | Baseline eviction (µs) | Fixed eviction (µs) | Full round change |
|---|---:|---:|---:|---:|---:|
| sparse-shared | 1024 | 1 | 2.880 | 0.830 | -11.20% |
| medium-shared | 1024 | 64 | 8.180 | 3.380 | +7.81% |
| dense-shared | 1024 | 1024 | 50.508 | 28.469 | -0.83% |
| sparse-unshared | 1024 | 1 | 2.670 | 0.750 | -8.64% |
| medium-unshared | 1024 | 64 | 25.609 | 7.860 | -3.00% |
| dense-unshared | 1024 | 1023 | 95.916 | 92.797 | -0.71% |
| repeated-with-background | 1024 | 1024 | 40.199 | 37.688 | +0.04% |
| repeated-one-live-key | 1 | 4096 | 22.490 | 23.409 | +0.04% |

### ext4 shape controls

| Shape | U | R | Baseline eviction (µs) | Fixed eviction (µs) | Full round change |
|---|---:|---:|---:|---:|---:|
| sparse-shared | 1024 | 1 | 2.940 | 0.800 | -10.85% |
| medium-shared | 1024 | 64 | 4.700 | 3.330 | -0.27% |
| dense-shared | 1024 | 1024 | 41.318 | 40.588 | +2.88% |
| sparse-unshared | 1024 | 1 | 2.590 | 0.700 | -8.87% |
| medium-unshared | 1024 | 64 | 6.720 | 6.099 | +3.41% |
| dense-unshared | 1024 | 1023 | 84.667 | 105.336 | +0.39% |
| repeated-with-background | 1024 | 1024 | 41.208 | 39.379 | +0.92% |
| repeated-one-live-key | 1 | 4096 | 22.179 | 24.169 | +0.19% |

The shape cells use seven retained rounds each. `U` is unique live chunks and `R` the evicted closure's references. Dense and repeated cases preserve any regressions in the table; no case is discarded. The actual compiled key layout was observed as 36 bytes in these builds, separate from vector and allocation overhead.

The final implementation passed 68 residency controls; two explicit timing tests were separately executed on each filesystem. Strict data-availability Clippy, changed-file formatting and diff checks passed. The same final observation source SHA-256 was `34af3ee92df930e196359d64f23f086e83b8ddd686aadbadef6e84f10719645e` in all four final executions.
