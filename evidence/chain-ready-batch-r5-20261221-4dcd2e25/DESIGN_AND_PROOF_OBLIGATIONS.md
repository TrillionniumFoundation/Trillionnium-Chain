# R5: bounded ready-set publication candidate

Baseline: `2a51c1393fda8fa42f24fc86c6e37df6121bfb35`.
Independent native checkout: `/home/qq/chain-storage-r5-ready-batch-4dcd2e25/repo`.
Preparation job: `1a297a47f9c-d253-2de8`, exit 0; canonical TLS fetch,
exact HEAD and project preflight passed. Five published R3 diagnostic source
files are byte-identical to the frozen R3 execution inputs. The sole plan's
baseline SHA-256 is `294471a3b1423f7ba699472ef36fedfe8c4e2979cb120410d1fbc86b0b6b64a2`.

## Existing contract

`src/cell/store.rs::put_chunk_with_deadline` verifies one complete chunk before
`write_with_deadline`. The existing `put_chunk_batch_with_deadline`, also called
by `cell/network.rs` and `cell/retention.rs`, verifies all 1..=8 members before
one invocation of the same writer. The 4 MiB member cap bounds a batch by
32 MiB. SQL uses the same insert/upsert and original quota triggers. No network
operation is performed while the transaction is open.

`write_with_deadline` retains the original writer permit until function exit.
Its five-second local allowance intersects, and never extends, the caller's
absolute deadline. After admission it checks paths/sidecars, configures and
reads back the original pager policy, runs the zero-WAL TRUNCATE checkpoint,
sets SQLite's busy allowance to the remaining time, begins IMMEDIATE, invokes
the SQL closure, checks the original deadline before commit, commits FULL and
checks sidecar bounds again. `cache_wal.rs` is unchanged, including SQLite
3.54.1, FULL, disabled cache spilling/autocheckpoint and no checkpoint on close.

The old receiver invokes this boundary per successful missing chunk. For N
distinct newly downloaded chunks it has N chunk transactions. The candidate
uses K transactions for the same N chunks, where K is the number of nonempty
verified ready sets. N/P <= K <= N, rounded up at the lower bound, for maximum
P peers. This is a structural bound, not a prediction of actual batching or
runtime gain. Manifest and fixture transactions are outside these counts.

## Exact candidate scope

The common prefix for these paths is `trillionnium/crates/trnm-data-availability/`:

| File | Change |
|---|---|
| `src/cell/bep52_storage/peer/parallel.rs` | New explicit API/report; const-selected publication path in the original loop |
| `src/cell/bep52_storage/peer.rs` | Re-export only |
| `src/cell/bep52_storage.rs` | Re-export only |
| `src/cell.rs` | Re-export only |
| `src/cell/bep52_storage/peer/tests.rs` | Add positive-test module |
| `src/cell/bep52_storage/peer/tests/ready_batch_positive.rs` | Valid native TCP, byte-equivalent reopen, same owner and staging checks |
| `examples/parallel_throughput_observer.rs` | Route explicit batch selection; report actual batch counts |
| `examples/parallel_throughput_observer/selection.rs` | New flag/schema; reject mixing with per-chunk diagnostics |

The only additional repository edit is an append to the sole development plan.
The store, SQLite policy, wire protocol, source owner, metadata pins, manifest
encoding, request window, final verification and all resource constants remain
unchanged. Existing release/production callers continue to select the old API.

## Invariants and proof obligations

1. **Only validated chunks enter a ready set.** In the original loop, a digest
   tag is set only after `ChunkStaging::complete`, original full storage-binding
   verification and the same session deadline/cancellation check. A later
   member error removes that peer as before. Tags identify surviving completed
   chunks independently of indices shifted by other peer removals. Each peer
   is processed once per round; no tagged chunk is reassigned before flush.
2. **No duplicate or incomplete member.** Original `missing` and `assigned`
   sets ensure one staged owner per distinct digest. Ready references are
   collected only from those tagged surviving chunks. The unchanged store
   validates every member again before acquiring its transaction authority.
3. **Unchanged payload memory bound.** Each active peer owns at most its
   original single chunk buffer. A ready array holds at most eight digest tags;
   a bounded vector holds only references. There is no payload clone, extra
   payload queue or waiting to fill a batch. Existing staged-byte accounting
   continues to cover all such buffers, including those waiting for the end of
   the current round. Frame/metadata/SQLite memory remains excluded from that
   metric; this is not a total RSS bound.
4. **Unchanged reservation and cleanup ownership.** The session is borrowed,
   never cloned, reset, refunded or replaced. Each original wire read/write
   and source operation retains its charge. A pre-batch session check is added
   to the already existing per-completion checks. The same original absolute
   deadline enters the unchanged batch helper. No request deadline changes.
   A new-path storage error returns immediately and drops all local socket and
   staging owners. It does not leave a detached receiver task.
5. **Successful byte/coverage equivalence.** Each batch call receives the same
   expected descriptors and exact buffers as the old per-chunk calls. The
   unchanged validated INSERT/upsert and quota triggers are applied to every
   member. Only a successful store return releases their buffers and advances
   `missing`, `assigned`, supplier and byte/chunk counters. Every distinct
   missing object must still be published, and the unchanged final fresh
   ordered readback validates the whole payload before completed-fetch credit.
6. **Explicit partial/error semantics.** All input validation precedes SQL.
   A SQL or observed deadline failure before commit rolls back the current
   transaction only; previously committed batches remain. COMMIT failure is
   not proof of absence. The post-commit sidecar check can fail after durable
   bytes have become visible. Therefore neither API's generic Err implies
   zero publication. New-path storage errors end the operation rather than
   being treated as the old per-peer publication refusal. Recovery requires
   fresh verified cache reads using the original unrefunded owner. This
   difference is documented in the new API rather than silently changing V1.
7. **Durability policy retained, scope limited.** The unchanged FULL commit and
   checks run for every successful batch. Ext4 functional reopen can establish
   successful reads on that host; it cannot establish physical power-loss
   behavior, hardware write-cache honesty or exclusive fsync cost. Blocking
   filesystem and SQLite calls remain cooperative with deadlines.
8. **Diagnostics cannot claim false granularity.** The new observer schema
   records real successful transaction/member/max-batch counts. The parser
   rejects ready-batch together with the old phase/trace flags before creating
   fixtures or connections. Old per-chunk collection and nine-part bank are
   unchanged and must pass their existing compatibility checks. No batch is
   presented as N separate nine-part transactions.

## Validation and comparison scope

Planned gates are positive TCP/reopen with one and two peers, ordinary
one-row-capacity refusal with valid inputs and retained original batch SQL
rollback semantics, original per-chunk positive compatibility,
the seven collector/clock checks, default/feature selector tests, locked/offline
metadata, workspace formatting and strict Clippy. The final source guard must
record all materialized entries and explicitly retain sparse omissions.

The performance experiment is separately preregistered after binary freeze:
same host, same default-feature binary, new-process explicit ext4 TMPDIR,
original complete 36-observation/42-row matrices and full source Owner
lifetimes, ordered A-B-B-A. A selects the original API; B selects the explicit
ready-batch path only for parallel modes. The unchanged window mode remains a
context control. All original budget arms, 10 ms one-way delay, 5 s requests,
500 s payload deadline and 10 s metered source CPU ceiling remain intact.
There is no automatic rerun, subset substitution, dropped failure, increased
budget or warmup campaign. Small repeated samples describe this host/workload;
they cannot qualify WAN/model/consensus throughput or production.

Status at design freeze: code candidate exists; native compilation, functional
gates and performance results are not yet established.
