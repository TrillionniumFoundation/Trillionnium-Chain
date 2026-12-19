# Complete-version Cell deadline capacity: conditional bound v1

Status: conditional mathematical result and finite reference, subordinate to the [sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md). Audited source: `87fdbf870398c75ec85f081c39865ad70b335560`. No production source, signed domain, stored schema or release qualification is changed.

## Verdict and scope

The maximum-flow criterion and original minimum-cut formula are correct in a finite, equal-size, whole-shard model with simultaneous guaranteed service. They do not certify measured bandwidth, ongoing retention, model installation or FinalUse.

Failure checking establishes \(\forall F,\ |F|\le f,\ \exists x_F\): a separate offline assignment for every known failure set. It does not establish one online policy against unknown or late failures.

## Assumptions

For one fixed, authenticated complete dependency closure, Cell \(i\) has disjoint shard identities \(S_i\), threshold \(1\le k_i\le |S_i|\), and a coherent pinned MDS codeword. Identity includes version, Cell, coding profile/codeword and row. Replicas do not count as different rows.

All jobs are ready at the common window's start. All whole shards have the same size and each is assigned to one provider; cross-provider byte striping is outside this model. Domain capacity \(c_d\) is a nonnegative integer and a guarantee to deliver **any assigned eligible subset** of at most \(c_d\) valid shards during the window.

These guarantees must be simultaneously realizable. Requester ingress, shared ISP, verification, storage, memory, competing work and decoding must already be accounted for or covered by separately checked budgets. Actual source authority and independent failure-domain identity are external to the graph.

Historical throughput, signed promises and successful past reads do not establish worst-case service guarantees. Probabilistic estimates require a separate probabilistic claim.

## Theorem and proof

Let \(K=\sum_i k_i\). Use edges \(s\to i\) with capacity \(k_i\), \(i\to r\) with capacity 1 for \(r\in S_i\), \(r\to d\) with infinite capacity for eligible holders, and \(d\to t\) with capacity \(c_d\). Infinity may be \(K+1\), since a cut of capacity \(K\) always exists.

A complete-version assignment exists iff maximum flow is \(K\).

An assignment sends one unit along each selected Cell/shard/domain path. Conversely, integral flow of value \(K\) saturates every Cell's source edge. Unit shard edges enforce \(k_i\) distinct rows. Integral conservation assigns each chosen row to one eligible domain, and domain edges enforce service capacities. The strong service assumptions make the assignment schedulable; coherent MDS rows reconstruct the expected Cells. Flow integrality alone is not a physical deadline proof.

For \(A\subseteq I\), \(S_A=\bigcup_{i\in A}S_i\), and \(U\subseteq S_A\):
\[
\operatorname{maxflow}=
\min_{A,U}\left[
\sum_{i\notin A}k_i+|S_A\setminus U|+\sum_{d\in N(U)}c_d
\right].
\]

Proof: choose source-side Cells \(A\). Any source-side shard outside \(S_A\) may move to the sink without increasing cut cost. Source-side shards \(U\) force all adjacent domains \(N(U)\) to the source side to avoid infinite edges. Other domains may move to the sink. The displayed terms count exactly the remaining crossing edges. Conversely every such \((A,U)\) defines that finite cut.

## Equivalent domain-subset expression

For source-side domain subset \(B\), let
\[
q_i(D\setminus B)=|\{r\in S_i:N(r)\cap(D\setminus B)\ne\varnothing\}|.
\]
Then
\[
\operatorname{maxflow}=
\min_{B\subseteq D}
\left[\sum_{d\in B}c_d+\sum_i\min(k_i,q_i(D\setminus B))\right].
\]

With \(B\) fixed, any shard having a provider outside \(B\) must be sink-side. Placing Cell \(i\) source-side costs \(q_i\); placing it sink-side costs \(k_i\). Optimize independently.

Thus feasibility is equivalent to
\[
\forall B\subseteq D:\quad
\sum_{d\in B}c_d\ge
\sum_i\max(0,k_i-q_i(D\setminus B)).
\]
The right side is the amount that must use \(B\), even if all distinct rows obtainable outside it were usable. This includes aggregate capacity and row distinctness, and captures intermediate placement contention.

## Failure quantifiers and counterexample

For fixed failures, zeroing failed capacities correctly removes their service. If failures are known before the window, full flow for every set of size at most \(f\) is exactly offline failure-conditioned feasibility. Because more failed domains cannot improve flow, checking all sets of exactly \(f\) is sufficient when \(f\le |D|\); including smaller sets is also correct.

Counterexample to a stronger online claim: two Cells A/B each need one shard. Three domains hold both, and each nonfailed domain can finish exactly one chosen shard over the entire window. No completion/failure signal is available before the deadline. At most one domain silently fails.

Every known failure leaves at least two providers, so offline maximum flow is two. Every prescheduled assignment of three service opportunities to A/B leaves one Cell with at most one serving domain. Failure of that domain prevents completion; if all serve the same Cell, failure is unnecessary. All eight full static schedules fail some allowed scenario. The timing model prevents adaptation. An online theorem needs detection times, surviving residual capacities, redundancy/retry budgets and a nonanticipating policy.

## Other limits

- With two domains each storing both one-shard Cells and capacities (1,1), after one loss either Cell is individually fetchable but the complete version is not. Individual fault tolerance does not compose.
- Multiple replicas of one row cannot replace a missing different row. The input roster must authenticate identity.
- Per-shard hash agreement does not prove coding consistency. A systematic (3,2) code is \((a,b,a+b)\). Separately committed rows \((0,0,1)\) may all match their hashes while not forming a codeword. Different pairs decode different Cells. Authenticate encoding consistency or check the expected decoded Cell digest; failed decoding is not valid service.
- Unequal sizes require binary whole-shard assignments with byte/time constraints such as \(\sum_r b_r x_{r,d}\le B_d\). The unit network is not that model. Splitting a large row into unconstrained vertices can count incomplete rows as usable.
- Byte striping across providers may work even when no provider can finish a whole row. This graph's iff is scoped to whole-shard jobs.
- Isolated provider tests may hide shared requester ingress or ISP contention.
- Missing base weights, tokenizer, router or configuration are missing dependencies, not free work.

## Independent finite checks

A standalone checker imports no project implementation. It compares independent Edmonds–Karp, all original \((A,U)\) cuts and all domain-subset cuts.

| Family | Cases |
| --- | ---: |
| Two Cells/two rows/two domains, all supports, capacities 0–2, thresholds 1–2 | 9,216 |
| Two Cells/two rows/three domains, all supports, capacities 0–1, thresholds 1–2 | 131,072 |
| Seeded larger instances | 1,000 |
| Total equalities | **141,288** |
| Also checked by direct distinct-row selection/provider assignment | **10,216** |

All matched; exit 0; Python 3.12.16; 7.869594 seconds. The online counterexample's eight static schedules all failed some allowed loss while each known failure retained flow two. These finite controls supplement the proof and are not a universal theorem by enumeration.

Checker SHA-256: 4e639319fd541b36d2f0fee2b27ad5ed3280892a36cfe83958124056ad87338c.
Published output: [independent mathematics](../../../../evidence/cell-deadline-capacity-audit-20261217/independent-math-result.json).

## Parent reference review

Read-only review found no error in flow, assignment extraction, residual cut readback or failure conditioning. Explicit bounds are 32 Cells, 128 rows, 16 domains and at most two failures in the robust helper. Positional rows do not independently authenticate version/codeword identities.

An additional differential run checked the actual parent reference on **2,000** seeded varied cases with 0–2 failed domains, including assignment membership/distinctness, capacities and cuts. **1,444** also used direct assignment enumeration. All matched; duration 0.453513 seconds.

Parent source SHA-256 before/after, unchanged:
e541a76f82ff7cca83f7f38a9a236823417f5ca23f986ed3dd4baee1ff9e790f.
The separate differential record and original reviewer script are retained in the complete audit evidence bundle; this publication does not turn that read-only review into native execution.

Parent preregistration correctly says failures are known before the interval and different offline assignments may be used. Preserve this scope in all user-facing claims. All finite results state network/model execution=false and production qualification=false.

## Defensible conclusion

Under a fixed complete dependency closure, coherent MDS rows, equal whole-shard jobs and simultaneously realizable service guarantees, full maximum flow exactly certifies offline complete-version retrieval feasibility. Failure enumeration certifies the corresponding offline conditioned property. It does not prove those physical guarantees or an online P2P network.

## Existing-owner mapping and reproduction

The current production `cell/placement.rs` checks distinct-row survival under declared failures. The current bounded source and parallel TCP owners enforce resource/deadline limits. None of those upper limits establishes the lower service premise used here. This reference adds a joint complete-version capacity criterion; it does not replace those owners or change their public behavior. The version roster must originate from the pinned complete TCV1/CTS1 closure, including model and environment dependencies.

The fetch window must leave a separate proved budget for decode, verification, persistence and load if those stages are not already included in the declared complete service. A flow arriving at the last task-deadline instant cannot be assumed to leave free time for decoding or FinalUse.

See the [reference README](../../../../formal/cell-deadline-capacity-v1/README.md) for commands. The frozen local campaign performed 64,018 comparisons, returned PASS and retained case-stream SHA-256 `b292843a2c71ab9c789cc2043c66fa9e67fc1f9adc20bb7496eb08cd06d24875`. The [local observation](../../../../evidence/cell-deadline-capacity-audit-20261217/local-reference-result.json) explicitly records no network, model or production qualification.
