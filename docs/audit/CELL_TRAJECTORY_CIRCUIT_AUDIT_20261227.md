# Cell trajectory learning and Chain integration audit — 2026-12-27

This is a source-bound audit and implementation note under the existing
[sole development plan](../development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It is not another development plan or a public-network qualification.

## Audited revisions and actual scope

The observed main revision was
[`660e56ddb933c9a30740599d86ea932d07dc6f5e`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e).
The selected existing integration candidate was
[`66585be5b018df47fcc005ea9cb9ef544dd3e88d`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/66585be5b018df47fcc005ea9cb9ef544dd3e88d),
branch `fix/chain-rust-consolidation-v6-20261226`. The remote inventory contained
434 branch names when read; this is an observation, not an atomic freeze.

The main tree contains 41,872 tracked paths; the candidate contains 42,515,
including 36,409 evidence paths, 2,613 formal paths, 1,628 paths beneath
`trillionnium`, and 894 scripts. These are repository entries, not validated
research claims or separately reviewed algorithms. This audit inspected the
complete tree inventory and the learning, evaluation, accounting and native
Cell/Task interfaces listed below. It did not semantically review every stored
historical experiment or every native module. The main README is an empty blob;
the candidate already supplies the useful entry map, so no duplicate README
repair is introduced here.

The candidate's [generated implementation inventory](../architecture/CURRENT_IMPLEMENTATION.md)
records 26 packages and 39 procedures. Every M00–M17 module has zero registered
ordinary product entrypoints, `product_integrated=false` and
`independent_accepted=false`. The [consensus configuration](../../config/consensus-mainline.json)
keeps `runtime_implemented`, `work_profile_qualified`, `public_testnet_ready`,
`release_ready` and production activation false. These flags describe the
registered acceptance boundary; native components and development CLIs do exist.

## Existing components that can be reused

| Capability | Existing source | Observed boundary |
|---|---|---|
| Complete Cell artifacts and P2P transfer | [Cell storage contract](../development/specs/pon/CELL_MODEL_STORAGE_V1.md) and [handoff contract](../development/specs/pon/CELL_ORDINARY_HOST_HANDOFF_V2.md) | Storage, retrieval and version identity need a model-load/use owner to become a product loop. |
| Learning request, frozen evaluation profile, receipts and next use | [iteration reader](../../scripts/cell_learning_iteration_join.py) and [completion reader](../../scripts/cell_learning_completion_join.py) | Structural replay is implemented; authenticated prospective sampling and model improvement are not inferred. |
| Service payment versus learning bonus | [economics reader](../../scripts/cell_learning_business_economics.py) and [business join](../../scripts/cell_learning_business_join.py) | A valid paid service can yield NoUpdate; historical/current observations are not summed into duplicate payment. |
| Native Task/Cell binding | [native owner join](../../trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/reconciliation/cell_task_computation.rs) | Rechecks native Node/M12 state and full Cell relation; explicitly grants no cost, completion, payment, adoption or chainwork authority. |
| Owned evaluation cost | [funded owned evaluation](../../scripts/dev_funded_owned_evaluation.py) and [Circuit v3 entry](../../scripts/dev_circuit_evaluation.py) | Preserves process identity, original limits and retained CPU scope; complete GPU/training cost remains unverified. |
| Paired task and Circuit semantics | [paired performance replay](../../scripts/dev_paired_performance_readback.py) | Checks each arm, original task, row commitment, effective input, routing/dataflow, answer score, aggregates and node work. |
| Repeated candidate testing with correlated trajectories | [clustered usefulness ledger](../../scripts/dev_clustered_usefulness.py) | Exact rational accounting, one update per closed cluster, prospective intents, consumed risk allocation and SQLite recovery are implemented; user independence and external rollback protection are not supplied by strings or a local database. |

The existing iteration-format documentation still describes HEPLCP02-only
acceptance, while the current reader explicitly handles HEPLCP03 trainer
NoUpdate with a Root-profile requirement. Consumers should use the executable
codec checks and their separately pinned tests for the selected source. This
audit preserves the frozen documentation and records that inconsistency rather
than silently rewriting an old acceptance statement.

## Closed composition gap: count equality is insufficient

`owned_circuit_result` checks that the total number of row commitments across
two arms equals `evaluated_examples`. That equation alone permits three parent
rows and one candidate row when four total rows were expected. It also does not
regrade a self-consistently rehashed but incorrect outcome or aggregate.

The complete `paired_performance` reader already rejects those cases. At the
audited revision its only callsite was its test suite. The new
[composition CLI](../../scripts/dev_circuit_usefulness_readback.py) connects it
to the existing owned v3 reader. Both original readers must succeed over a
quiescent retained job directory. Admission, request, output inventory, evaluator
source and measurement inventories must match before and after the two readers;
a retained change is refused. These comparisons are not an atomic filesystem
snapshot and cannot exclude a concurrent writer changing and restoring bytes
between reads, so `atomic_read_snapshot_verified` remains false. Existing
v1/v3 formats and all frozen current-source files remain unchanged.

The new namespace is `trnm-owned-circuit-usefulness-readback-v1`. Invoke it
after an actual owned v3 evaluation has completed:

```sh
python3 -B scripts/dev_circuit_usefulness_readback.py /absolute/owned-v3-job \
  --private-output /absolute/new-circuit-usefulness-readback.json
```

The destination must be new; it is created with mode 0600. Standard output
contains only schema and status. A missing input, cost-reader refusal, missing
row, wrong task/answer/aggregate or changed retained cut produces no successful
report. A genuine complete output retains its observed score even when the
candidate loses. This is an explicit operator CLI, not an automatically installed
daemon or a payment hook. Production callers must select this composition when
they need both cost and paired completeness; the historical v3 count check
alone remains insufficient for that purpose.

The report deliberately keeps net usefulness, independent users, complete cost,
reward, chainwork, adoption and settlement false. A positive observed score
delta does not establish any of those additional facts.

## What the existing usefulness mathematics establishes

Let each prospectively committed cluster contain all its correlated trajectory
members. Let `L_g` be the equal-member mean conservative lower bound on the
parent-minus-candidate loss gain minus weighted additional complete cost.
The existing interval arithmetic computes

\[
L_g=\operatorname{mean}_{i\in g}
[\ell_{p,i}^{-}-\ell_{c,i}^{+}
-\rho(C_{c,i}^{+}-C_{p,i}^{-})].
\]

When losses lie in [0,1], costs in [0,C] and the required margin is m, define
`Z_g=(L_g-m)/(1+rho*C+m)`. The existing domains put Z in [-1,1]. If the
null satisfies conditional expected true cluster gain at most m and the supplied
intervals actually enclose the measurements, then the conservative bound gives
`E[Z_g | past] <= 0`. For a predictable nonnegative stake at most 1/2,
`M_g=M_(g-1)*(1+lambda_g*Z_g)` is a nonnegative supermartingale. Fixed mixtures
of these accounts retain that property; choosing the largest account afterward
does not. The implementation uses an equal mixture and a stake determined only
by earlier completed clusters.

The candidate allocation `alpha_j=alpha/(j*(j+1))` sums to at most alpha.
Consequently the conditional crossing guarantee composes across adaptively
chosen candidates only when all candidate trials share the intended risk owner,
prospective sampling conditions hold, and omitted attempts are not reset.
Duplicating one user's correlated episode into many rows or copied ledgers does
not increase the independent sample size or grant another alpha budget.

This is a useful exact evaluation component. It does not authenticate the
cluster rule, prove identity independence, force honest cost measurement, or
cause a learning system to grow better as users arrive. These are explicit
external premises needed by the existing sole-plan integration work.

## Validation and remaining integration boundaries

The new [composition regression suite](../../scripts/test_dev_circuit_usefulness_readback.py)
passes nine tests, including the unbalanced-arm counterexample, duplicate task
rows, rehashed wrong aggregates, semantic answer replay, failure propagation,
concurrent control/source changes and the actual CLI output path. These are synthetic file
relations. Only the separately tested owned-process cost reader is replaced;
the original v3 file checks and full paired-row replay execute. They are not
fresh neural training, paid-user, GPU-cost or independent-consumer observations.

The retained 47 paired-performance tests, 12 clustered-ledger tests and 15
mixture-ledger tests also passed in this audit. The latter include actual
process-exit and SQLite/WAL recovery controls, not independent-user efficacy.
The development preflight passed on the selected 26-package candidate.
The staged publication preflight then refused the added source with
`PQ source preflight: committed metadata child requires a clean index`, after
the exact frozen predecessor and source-checkpoint Git objects were fetched.
The refusal follows the existing v11 source-publication contract: this candidate
is the metadata child of its reviewed checkpoint, so another source change
requires a genuinely reviewed successor qualification. No old source pin, clean
index condition or qualification flag was weakened to publish these additions.
The follow-up uses a distinct v12 source checkpoint and metadata child. Its
finite source scope is this audit, the composition CLI and regression suite,
the new v12 checker and tests, the existing publication guard and its tests,
and the regenerated native source inventory. The v11 manifest/review and all
earlier metadata remain immutable. The v12 metadata carries bounded review and
actual test-log receipts; its checks distinguish source identity from native,
model-quality, private-evidence and public-network qualification. A source-only
checkpoint remains ineligible for push, and a committed metadata child must
still have a clean index. The final child must independently pass these gates.
Attempting locked Cargo metadata stopped because `cargo` was absent from this
execution environment. Native tests, exact lockfile graph, strict Clippy and
full-repository qualification have therefore not been newly established here.

The selected candidate's seven returned GitHub checks comprised six successful
language-analysis jobs and a failed CodeQL summary. See
[the checked run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52051015279)
and [failed summary](https://github.com/TrillionniumFoundation/Trillionnium-Chain/runs/160980047685).
Those observations do not replace the required protected-main gates or qualify
this new source.

The remaining product obligations are concrete: a currently authorized
trajectory source and exporter; original dataset/version lineage; a learner that
actually improves independent future tasks; full costs and consumed evaluation
risk; complete Cell publication and cold model load; original authorized next
use; and source-bound native settlement/recovery. Existing service fees and
learning benefits remain separate. No branch deletion, main bypass, deployed
service activation or retrospective qualification is performed by this audit.
