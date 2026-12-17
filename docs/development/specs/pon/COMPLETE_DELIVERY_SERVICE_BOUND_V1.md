# Complete delivery: conditional service, queue and credit bounds v1

Status: conditional research result and exact standard-library reference. This
document supplies a sufficient interface for the existing `complete-delivery`
obligation. It does not qualify the current Node, fill an unknown parameter,
change block validity, provide a new consensus engine, or authorize activation.

Audited Chain source: `e86dcc682bd0367456802a8e200e36633ce2b6a4`. The current-source
joint contract still has 13 open obligations, 18 unknown environment parameters,
and no calibrated native common-prefix, chain-growth, chain-quality or lifetime
failure probability. Its 23-file source-consistency check passes while its
qualification remains `HOLD_NO_GO`.

## 1. The missing direction of an implication

The current public service has substantive bounded accounting and ownership.
`scalar_cpu.rs:16–20` fixes a 2 CPU-second burst, 0.25 CPU-second per second
refill, 100 ms start reservation and two in-flight mutation owners. Its
`refill`, `reserve`, live debit and settlement paths use the same shared account.
Cold start begins with zero credit. `intake.rs:1–23` explicitly describes the
limits as local overload protection and gives no entitlement to service under
arbitrary saturation. `public_v3.rs:2336–2338` likewise retains the possibility
that global saturation denies an honest caller.

These are accounting and admission constraints. They do not provide a positive
lower bound on service delivered to a specified population of honest jobs. Even
an ideal strict upper bound S(t) <= B + r t admits S(t)=0. The actual native
implementation also retains cooperative checkpoints and nonpreemptive debt, so
that idealized upper bound is not asserted here as a native worst-case theorem.
The configured 0.25 CPU-second refill cannot be inserted as a guaranteed service
rate in the theorem below. Host scheduling, other workloads, complete accounting,
admission, interference, disk and state readiness all require their own evidence.

This distinction provides a concrete research interface: retain the existing
resource budget and prove a lower service contract under a separately declared
population and environment. Increasing a limit or renewing a deadline does not
prove that contract.

## 2. Objects, time and required hypotheses

Fix one protocol/context and an observation horizon, possibly infinite. A job is
an immutable identity with its complete data, dependencies and declared outcome.
For a block-delivery application the intended outcome is full original relation
validation, task/parent/time eligibility, M06/state-root validation and durable
publication at the receiving owner. A network ACK, a correct matrix product, a
completed W1 check, a tentative execution result and active-chain selection are
different events.

Use one model-time axis and stages j=1,...,m. Let A_0(t) count the specified
offered jobs released by t, set D_0=A_0, and let D_j(t) count completions after
stage j. The cohort is fixed by actual
immutable IDs and offered events. A retry, another socket, another proof encoding
or a restarted process does not create another job. Rejected, cancelled, lost,
deferred and unknown jobs cannot be silently removed from an offered-cohort
claim. A result restricted to accepted jobs must be labeled accordingly.

**Time-origin convention.** The tandem theorem below uses an empty pre-arrival
origin: A_0(0)=D_j(0)=0 for every j. Any initial input cohort is represented as
an arrival at 0+ and is included in the burst sigma. Endpoint expressions use
consistent right limits after that event. In particular, the arrival envelope
must include intervals beginning at the empty origin, so A_0(t)<=sigma+rho t
for t>0. It is not enough to bound A_0(t)-A_0(s) only after an already nonzero
A_0(0): that would omit the initial queue. A stage-local initial inventory that
cannot be represented by this common input cohort needs additional terms and
is outside the simple empty-tandem formula. Re-expressing an old obligation at
0+ for this accounting purpose does not reset its original release time or
deadline; any already elapsed age must be retained when checking remaining
delivery time.

The theorem assumes:

1. **Population and no loss.** Every job in A_0 passes the specified chain of
   stages exactly once for this logical delivery. Retries and physical work may
   occur, but their resource consumption remains in the service model. Missing
   data, parent/state waits, expiry, owner gates and loss/recovery are covered by
   the declared stage contract or by an explicit failure event.
2. **Identity-sensitive completion.** Each D_j is a FIFO completion process for
   the same job order, or is the completed-prefix count in an explicitly fixed
   order. Merely counting arbitrary completed jobs is insufficient for an
   individual delivery deadline. No global consensus ordering rule is introduced
   by this mathematical local-order assumption.
3. **Composable stages.** The input to stage j is D_(j-1), with no hidden external
   inputs or duplicate output. Alternatively, any such inputs must be incorporated into the stage
   arrival/interference contract before composition.
4. **Arrival envelope.** For all relevant s<=t,
   A_0(t)-A_0(s) <= sigma + rho(t-s), where sigma,rho>=0. This is an upper
   envelope for the full declared population, not a mean observed after dropping
   failures. The usual value at interval length zero is zero; the right limit
   may include an instantaneous burst sigma.
5. **Minimum service.** Stage j offers the service curve
   beta_j(u)=R_j [u-T_j]^+, R_j>0, T_j>=0, meaning

   D_j(t) >= inf_(0<=s<=t) { D_(j-1)(s) + beta_j(t-s) }.

6. **Finite buffers and fixed timeouts.** The required queue/in-flight storage
   and complete delivery time fit the actual original capacities and remaining
   deadlines. A finite buffer dropping jobs is not the assumed lossless server.
7. **Initial state.** Existing unresolved work and resource debt are retained.
   They must be included in the declared original cohort or in bounded
   interference/initial-state terms. An empty-queue proof cannot be restarted
   at each epoch to erase an existing backlog. Stage-local initial queues require
   their own input terms if they cannot be represented by the same A_0.

These hypotheses currently remain to be connected to the original native owners.
They are not inferred from JSON booleans, signatures, thread counts or sampled
mean CPU time.

## 3. From reserved resource service to completed jobs

Suppose that throughout each backlogged interval of stage j, useful service to
the selected cohort is at least

    V_j(s,t) >= g_j [(t-s)-tau_j]^+.

Here g_j is a guaranteed allocation in a named physical resource unit per model
second, not its configured spending cap. Assume every job requires at most C_j>0
of that resource in this stage, and impose the separate prefix-completion debt
bound

    V_j(s,t) <= C_j (D_j(t)-D_j(s)+q_j),   q_j>=0.

This bound means that service not yet represented in completed-prefix output is
at most q_j C_j. It covers partial jobs and any out-of-order completion held behind
an earlier job. One nonpreemptive serial FIFO server has q_j=1. A worker count
alone does not establish q_j: arbitrarily suspended or overtaking work may retain
more partially served/blocked jobs than there are currently active workers.
Retries, failed processing, cleanup and discarded work must either be charged as
interference or included in this debt; they cannot be called useful service.

Combining the two inequalities gives the strict completed-job service curve

    R_j = g_j / C_j,
    T_j = tau_j + q_j / R_j,
    beta_j(u) = R_j [u-T_j]^+.

For u<=tau_j+q_j/R_j the required lower bound is zero. Above that point,
D_j(t)-D_j(s) >= g_j(u-tau_j)/C_j-q_j, which is exactly beta_j(u).
The standard backlogged-period argument converts this strict service curve to
the input/output service-curve hypothesis in Section 2.

This is deliberately conservative. More precise packet or job service models may
improve the latency term, but must preserve identity, ownership and all work.

### Shared resources are counted once

For stages using the same resource r, chosen guarantees must satisfy

    sum_(j uses r) g_j <= G_r,

where G_r is the guaranteed total service available to this cohort after
external interference. It is incorrect to assign G_r independently to W1, M06,
root computation, signatures and SQL if they share that same physical CPU.

In the ideal divisible reservation model, guaranteeing R jobs/second for all
jobs with stage costs at most C_j is possible using these reservations when

    R <= min_r G_r / sum_(j uses r) C_j.

Choose g_j=R C_j to prove sufficiency in that model. This is also necessary for
a fixed-cost workload, or a rectangular uncertainty set admitting simultaneous
maximum costs at all stages. With correlated upper cost bounds it remains a
sufficient robust allocation rule, not necessarily the optimal or necessary
rate. Overhead, locks, packet nonpreemption, deadlock, synchronization and missing
capacity guarantees must be modeled before applying it to software.

For example, hypothetical stages costing 2 and 3 units on one 10-unit/second
resource can both receive 2 jobs/second by allocations 4 and 6. Treating each
stage as possessing the whole resource would incorrectly suggest 10/3
jobs/second. These units are not measurements of the Chain.

### Interference must be a full consumption envelope

If total service on a backlogged resource is at least G[u-L]^+ and the competing
resource consumption in every relevant interval is at most b_x+r_x u, with
G>r_x, then the selected cohort receives the lower bound

    (G-r_x) [u - (G L+b_x)/(G-r_x)]^+.

The formula follows by subtracting interference and taking the positive part.
An arrival-rate bound on competing jobs alone is not this consumption bound:
initial backlog, setup, retries, already running nonpreemptive work and auxiliary
tasks also consume resources. This formula assumes the original lower aggregate
service guarantee and no unaccounted idle/third-party work.

## 4. End-to-end theorem and proof

Let R=min_j R_j, T=sum_j T_j and rho<=R. Under Section 2's hypotheses:

    beta_end(u) = R [u-T]^+,
    maximum per-job delivery delay <= T + sigma/R,
    total outstanding jobs <= sigma + rho T.

**Concatenation.** Monotonicity and associativity of min-plus convolution give
D_m >= A_0 * beta_1 * ... * beta_m. For a partition u=sum u_j,

    sum R_j [u_j-T_j]^+ >= R [u-sum T_j]^+.

For u<=T choose 0<=u_j<=T_j summing to u and obtain zero. For u>T assign T_j to
each non-bottleneck stage and all extra u-T to one stage attaining R. This
achieves equality, establishing the displayed beta_end.

**Delay.** Set d=T+sigma/R. In the service infimum for time t+d, any s>=t already
has A_0(s)>=A_0(t). For s<=t, the arrival envelope gives
A_0(t)-A_0(s)<=sigma+rho(t-s), while
beta_end(t+d-s)=sigma+R(t-s)>=sigma+rho(t-s). Hence every term in that infimum
is at least A_0(t), so D_m(t+d)>=A_0(t). The FIFO/prefix identity condition is
what turns this count inequality into a deadline for every original job.

**Backlog.** The service inequality and the arrival envelope give

    A_0(t)-D_m(t)
      <= sup_(u>=0) { sigma+rho u - R[u-T]^+ }
      = sigma+rho T.

This is a real-valued upper bound on an integer count. Buffer provisioning can
conservatively use its ceiling, plus any separately bounded metadata/scratch
storage. A bounded variable-size resource needs its own byte/cost conversion;
a job count does not itself bound memory.

The arrival envelope at stage j can use burst
sigma_j=sigma+rho sum_(i<j) T_i and the same rho. Therefore a sufficient bound
on that stage's backlog is sigma+rho sum_(i<=j) T_i. Provisioning each stage
using only the original sigma would omit upstream burstiness. These per-stage
requirements and the end-to-end bound serve different purposes.

### Why aggregate completion counts are insufficient

A server can complete newer identities while retaining an older one. Its total
completion count and total backlog may look healthy although that older job has
no finite completion deadline. An aggregate count service curve alone therefore
does not prove per-identity delivery. Use a FIFO/prefix process, a separately
proved bounded overtaking term, or an individual guaranteed-service model.
This is an abstract limitation of count-only evidence, not a claim that a
specific native violation was reproduced.

### Clock conversion

If a stage uses a local monotonic clock ell with the proved lower elapsed-time
rate ell(t)-ell(s)>=v_min(t-s), v_min>0, a local curve with rate R_local and
latency T_local yields model-time rate R_local v_min and latency
T_local/v_min. A measured clock is not automatically such a global drift bound.
Cross-owner event comparisons additionally need explicit origin/skew and
reset/recovery handling. Native wall time, monotonic deadlines, CPU time and
the consensus analysis time cannot be substituted for one another.

## 5. Delivery debt in required-work units

Let each original job i carry its fixed validated required-work credit w_i>=0.
Define L(t) as the sum of credits of jobs released but not yet fully delivered
under the exact identity relation. This is not a new on-chain weight.

If w_i<=w_max, the backlog bound gives

    L(t) <= w_max (sigma + rho T).

If, separately, cumulative original credit has an arrival envelope
sigma_w+rho_w u and every individual job has delay at most d, then outstanding
jobs were released in the last d model-time units. Consequently

    L(t) <= sigma_w + rho_w d.

When both premises hold, take the smaller bound. The first statement needs a
credit-per-job bound; the second needs identity-sensitive delivery and a
credit-arrival envelope. A finite number of queued blocks cannot be converted
into a useful required-work debt by assuming all difficulties equal. The
native arithmetic cap on required work is finite but is not a calibrated
deployment-scale bound.

First valid computation, full eligible delivery and currently active canonical
credit are distinct. This lemma connects only the first two for the declared
cohort. Fork selection, time/target eligibility, stable segments, chain growth
and common prefix still need the native-to-model reduction. The existing
time-uniform credit specification can consume a justified delivery-debt term;
it cannot manufacture these service or cost premises.

If all required service, arrival, initial-state and clock statements hold only
on a full-horizon event E with probability at least 1-eta, retain eta in the
combined risk bound. No independence between stages, CPUs, nodes or outages is
required for an ordinary union bound; no such independence is asserted. The
credit supermartingale premise remains on the original probability space.
Conditioning on E does not automatically preserve that premise. At repeated
starts and restarts, all event budgets and residual inventories remain covered
by the original lifetime composition.

## 6. Mapping to the audited native code

| Mathematical item | Existing source/owner | Remaining justification |
|---|---|---|
| Offered population and immutable request identity | `ingress/public_v3.rs`, `intake.rs`, original paid request and shared-account lifetime | Complete offered roster including Busy/Unknown; no missing requests in denominator |
| Shared resource accounting | `ingress/public_v3/scalar_cpu.rs`; original owner plus scoped worker debit | Whole-host lower service, bounded interference, nonpreemptive tails and disk/lock service |
| Complete W1 relation | `pon_work.rs`; private `WorkCheckedPacket` | Its verifier cost envelope is an upper service-cost requirement, not a mining-cost lower bound |
| Parent and task state | `store.rs:4443–4472`, `4988–5090` | Materialization and branch/state-read latency; invalid/Unavailable distinction |
| Original M06 output | `store.rs:5091–5150` | Complete execution, task-output derivation and all roots; no output from a partial result |
| Durable publication | `store.rs:5155–5401`; original immediate transaction and readbacks | SQL scheduling, writes/fsync, ownership, cleanup and actual completion event |
| Detached continuation | `store/detached_admission.rs` | Resource continuation and epoch/commit fences; no extra lower-service guarantee merely from detachment |
| Selection/confirmation | `store.rs:6241` and `store/growth/confirmation.rs` | Full ancestry, current clock, depth plus credit; these remain separate from admission and delivery |

The existing public resource contract names finite queues, workers, original
absolute work/overall deadlines and native completion priority. Its own scope
also retains no general fairness among all distinct valid native work. This
document does not alter those policies or reinterpret their false flags.

To instantiate the bound, future evidence must freeze the exact population,
named resource owners, physical reservations, interference envelopes, complete
job-cost bounds, queue/outstanding limits, no-loss/ordered-completion behavior,
clock relation, all dependency waits and original deadlines. The same
profile must cover delivery, production and credit analysis. A component
benchmark or a successful finite normal campaign alone supplies none of the
universal service assumptions.

## 7. Fixed finite exact calculation

`scripts/pon_complete_delivery_reference.py` is a 10,069-byte standard-library program,
SHA-256 `a04b65a93b1e3e8400693297271ecbf7403fbf9af1e6828d47a834e3b0e44650`.
The original external audit artifact was named `delivery_pipeline_exact_v1.py`;
publication changes only its path, not any source byte. The portable expected
mathematical fields are fixed in
`config/pon/fixtures/complete-delivery-reference-v1.json`. Elapsed time and Python
build strings are retained as external run evidence, never portable thresholds.
It has no repository imports, network code or native block execution. Its
inputs are fixed abstract queue schedules, rational service rates and bounded
job costs. Ordinary FIFO event completion is computed separately from the
service-curve formulas.

The first local run, CPython 3.12.16 with `-I -B`, completed in 5.762 seconds:

| Finite check | Count |
|---|---:|
| Breakpoint min-plus versus rate-latency formula | 24,400 |
| Pointwise leftover-service formula | 19,520 |
| Ordinary FIFO schedules | 23,400 |
| End-to-end delay comparisons | 70,200 |
| Total and intermediate backlog comparisons | 246,240 |
| Weighted outstanding-debt comparisons | 70,200 |

All comparisons passed. There are 20 ordered three-job release tuples in
{1,2,3,4}; each stage rate is 1/2, 1 or 2, each actual per-job cost is 1/2 or 1,
and the assumed maximum cost is 1. The two-stage cases cover all 64 binary cost
matrices. The three-stage cases cover 22 explicitly selected matrices, not all
512. Input slopes are 0, 1/4 and 1/2; each finite sequence's minimal matching
burst is recomputed. Toy weights are 1,3,7, not Chain difficulty observations.

The ordered canonical case-stream SHA-256 is
`a03403ea6e6ce1a095f63ed68720c1d105e36f740fe84be783fd9d180314bfdf`.
The largest observed delay/bound ratio is 5/6. This is a finite ratio for the
chosen universe, not a global tightness result, acceptance probability or TPS.
The conditional theorem follows from Section 4's proof, not from enumeration.

The fully hypothetical four-stage example yields R=2, T=28/15,
d=101/30 and backlog bound 73/15. These numbers do not use calibrated Chain
resource costs. All result fields for native execution, parameter calibration,
consensus qualification and production remain false.

### Independent Colab recalculation

A fresh HeptaRuntime Colab CPU request
`trnm-delivery-20261216-ecd7-v1` reached `REMOTE_TERMINAL` with
`compute_succeeded=true`. Its collected original JSON is
`COMPLETE_DELIVERY_BOUND_COLAB.json`, SHA-256
`45d4a7fb64c742aa2d00e575698926e59758afa7ffff0748322703ed3f022966`.
It ran the identical source under CPython 3.13.18 and reported
9.096892916000115 seconds. Every stable field matches the local CPython 3.12.16
result, including the source hash, all finite counts, the case-stream hash,
the hypothetical profile and all false qualification flags. The collected
runtime was released after retrieval. These facts are recorded in the external
cross-environment comparison and platform receipt.

This is independent-environment exact-arithmetic replication. The script made
no network requests and executed no native node. Neither the elapsed times nor
the remote environment establish a minimum native service rate, WAN performance
or consensus security. Run-specific JSON and platform receipts remain external
evidence; the repository fixture contains only stable mathematical expectations
and source identity.

## 8. What this result closes

This result supplies an explicit, reviewable reduction from genuine stage
service guarantees to end-to-end delivery delay, count backlog and weighted
credit debt. It also identifies the missing assumptions that a spending budget,
worker count or total-completion counter cannot supply. It extends the prior
single-link window-admission result to a conditional staged-service setting.

It does not close the native complete-delivery obligation, prove an honest
minimum service rate, guarantee admission under unrestricted offered load,
calibrate W1 hardness, provide native throughput, certify WAN data availability,
or change the 13 open joint obligations. Those are concrete next evidence
requirements, not values to be filled with the hypothetical example.

## 9. Discrete FIFO refinement under an explicit job-service contract

The rate-latency result above remains the general interface. A sharper bound is
available when the implementation can establish the following stronger,
per-job completion contract. This is a conditional specialization, not an
inference from an arbitrary aggregate service curve or a CPU spending cap.

### 9.1 Contract and exact max-plus envelope

Consider a nonempty sequence with nondecreasing release times `a_j` and the
same complete job order at every one of `m` FIFO stages. Start from an empty
system. Let `F_0(j)=a_j`, with empty predecessor terms omitted. For each stage
choose a strictly positive service-slot bound `c_i` and a nonnegative
overlappable readiness latency `ell_i`. Require actual completions to satisfy

\[
F_i(j)\leq\max\{F_i(j-1), F_{i-1}(j)+\ell_i\}+c_i.
\]

Any wait, shared lock, non-overlappable overhead, background interference or
processing that occupies the stage's service slot belongs in `c_i`. Only a
readiness delay that can overlap the preceding job's service belongs in
`ell_i`. Both values must bound the actual implementation under its declared
resource and interference assumptions. Successful measurements of a few jobs
do not establish this contract for all future jobs.

Set `S=sum_i(ell_i+c_i)` and `M=max_i c_i`. Then

\[
F_m(j)\leq U_j:=\max_{1\leq k\leq j}
\{a_k+S+(j-k)M\}.
\]

To prove the bound, first replace the inequalities by equalities using the
declared maxima; monotonicity makes this recurrence dominate every admitted
completion. A dependency path from input job `k` to output job `j` makes one
vertical transition through each stage, contributing `ell_i+c_i`, and
distributes `j-k` horizontal transitions among the stages, contributing `c_i`
per transition. The largest possible horizontal contribution is `(j-k)M`.
A valid path can place all horizontal transitions at a stage attaining `M`.
Maximizing over `k` gives the expression above, exactly for the maximal
recurrence and as an upper envelope for the actual one. The same domination
applies to positive variable service costs bounded by their corresponding
`c_i`.

### 9.2 Arrival envelope and packetized delay

Assume every consecutive interval of the same job sequence obeys

\[
j-k+1\leq\sigma+\rho(a_j-a_k),\qquad
\sigma\geq1,\quad\rho\geq0,\quad\rho M\leq1.
\]

This is an inclusive, per-job arrival condition. A bound only on elapsed
totals from an arbitrary time zero is insufficient. Simultaneous releases and
boundary jobs must be counted consistently. For each term in the maximum,

\[
a_k+S+(j-k)M-a_j
\leq S+(\sigma-1)M-(1-\rho M)(a_j-a_k).
\]

The last term is nonpositive, so

\[
F_m(j)-a_j\leq S+(\sigma-1)M.
\]

With integer `sigma` and exactly `sigma` simultaneous jobs using maximal
service costs, the last job attains this bound. For the stronger contract
above, the conservative task-count service curves `R_i=1/c_i` and
`T_i=ell_i+c_i` yield Section 4's generic bound `S+sigma*M`. Retaining the
discrete job dependency improves this particular bound by one bottleneck slot
`M`. This does not permit subtracting `M` from arbitrary service-curve bounds,
nor does it turn a nominal rate `1/M` into a measured or guaranteed node rate.

### 9.3 Mapping back to complete publication

If `a_j` begins at admission rather than honest readiness, separately establish
that each analyzed ready job reaches admission within `eta_v` at each required
honest receiver `v`. Include dependencies, validation, durable state, time
eligibility and the required maximal verified-score chain selection in the
last completion event. For a fixed receiver set `H`, under all of these
contracts simultaneously,

\[
\Delta_{pub}\leq\max_{v\in H}
\{\eta_v+S_v+(\sigma_v-1)M_v\}.
\]

If the analyzed cohort starts at offered work, refused, lost, deferred and
unknown outcomes remain in that original cohort or in an explicitly budgeted
failure event. A recorded failure or refusal is not a completed publication and
cannot satisfy the final completion event used to bound `Delta_pub`.
Do not infer an honest arrival or admission guarantee from the
completed subset. This bound alone does not define membership, prove honest
capacity, or establish common prefix, chain growth or chain quality.

An initially nonempty pipeline needs its actual carry-in work and resource
debt. A conservative burst at a later cut can bound remaining service, but
does not erase a task's previous age or restart its original absolute deadline.
Stage-local inventory that cannot be represented by the same input sequence
requires additional initial-state terms. Reservations shared by different
stages must still satisfy the joint capacity constraint in Section 3.

### 9.4 Finite arithmetic and independent review

The external reference `finite_fifo_envelope_v1.py` is 7,735 B, SHA-256
`743304226d82bff9b3cb4a145696392e2282f00c3f13c3bf990f04a1746a40f3`.
It checks 23,296 positive-cost schedules, 69,984 exact envelope equalities,
69,984 dominated positive-cost comparisons and 419,904 per-job delay bounds.
Its retained result is 20,214 B, SHA-256
`09d25cfcc81d036a8d897009ce2e34ade7ff6aeecbedbf54af2795eab5648eca`.

A separately written path-enumeration reader imports neither that program nor
repository code. Its first actual run exited zero. It enumerates 55 arrival
sequences, 1,320 schedules and 39,780 dependency paths, and checks 15,120
per-job delay bounds. It independently recomputes the original 128 integer
burst examples. The 1,320-row canonical stream has SHA-256
`e49c79c17f15b9368c78e14e7ca404e566a501f1c071baf4b322aad1cbf35a23`.
The independent review is 10,626 B, SHA-256
`6d099a42b2933484f5c1c07d39eacad67572b9a78d3bbe799da3a1033f0704bf`.
It derives the original grid counts but does not claim to have rerun all
original cases or their complete digest. The proof is the dependency-path and
arrival-envelope argument above; the finite checks exercise that argument on
their stated universes.

The reviewed external evidence package is 123,188 B, SHA-256
`dc6e1aa52c9d72eab9882008ecc3b87edd2563557336924cb406cdcb393cc7e1`.
It includes both mathematical implementations and their actual results.
These checks are distinct from Section 7's generic service-curve local/Colab
campaign, and from any native Rust, peer, model or CI execution. All actual
`sigma`, `rho`, `c_i`, `ell_i`, `eta_v` and `Delta_pub` remain uncalibrated here.
The existing 13 open joint consensus obligations, 18 unknown environment
parameters and production gates are unchanged.


## References and fixed sources

- J.-Y. Le Boudec and P. Thiran, *Network Calculus*, Springer LNCS 2050;
  [author-hosted book](https://leboudec.github.io/netcal/latex/netCalBook.pdf),
  Chapters 1.3–1.4 (minimum service, backlog, delay and concatenation).
  The min-plus service results are established background; the exact native
  mapping and scoped conditional interface above are the present analysis.
- [Current joint source contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/config/pon/joint-consensus-current-source-v1.json).
- [Native shared CPU accounting](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs).
- [Native public intake](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/intake.rs).
- [Native public service](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/trillionnium/crates/trnm-pon-node/src/ingress/public_v3.rs).
- [Original admission and storage owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/trillionnium/crates/trnm-pon-node/src/store.rs).
- [Admission and original resource contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/docs/protocol/pon-nakamoto-v1/details/ADMISSION_SECURITY.md).
- [Time-uniform credit interface](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e86dcc682bd0367456802a8e200e36633ce2b6a4/docs/development/specs/pon/TIME_UNIFORM_CREDIT_BOUND_V1.md).
