# Serving ordered groups earlier under explicit budgets

**The immediate option is at the sender.** With the same static node cap
of four records and 597 raw bytes, an authorized sender used its allowance
of up to two separate group requests per height. All eight development
transfers had a positive observation by height 9. With at most one request
sent per height, six were positive at 9 and all eight at 10. The two sender policies
produce the same final four account balances and sequences.

A fixed, fully supplied FIFO pool already serves the longest affordable
complete prefix. There is no faster choice of groups under the same hard
caps, admission times, ordering and eligibility. A second, conditional
option can use previously unused **local** byte allowances when an operator
actually has a transferable budget. It does not apply to a hard per-height
limit. Neither option changes consensus.

## The constraints checked first

This experiment extends [business_liveness](../business_liveness/README.md)
at [revision 1b6eeeb4](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/1b6eeeb410b98bd061d8cd3d07bbb99a150ba180).

| Native code | Consequence |
|---|---|
| [store/mempool.rs](../../../trillionnium/crates/trnm-pon-node/src/store/mempool.rs) lines 617–626, 817–834, 1023–1043, 1143–1256 | The opt-in local pool reconciles against the parent, checks groups and transactions, and orders groups by ordinal. Local group reservation does not bind other producers. Consensus atomic renewal has separate semantics. The growth profile is excluded. |
| Same file, lines 1387–1517 | The node takes a maximal queued prefix, stopping at the first group over either budget. Revalidation checks the exact group prefix and raw bytes. No skipping, splitting, merging, repricing, replacing or changing group membership is used here. |
| [mining.rs](../../../trillionnium/crates/trnm-pon-node/src/mining.rs) lines 201–226, 608–619, 732–739, 944–963 and [main.rs](../../../trillionnium/crates/trnm-pon-node/src/main.rs) lines 1031–1040 | The loop uses one validated configuration. A fixed 597-byte cap and four records fit the existing interface. The loop does not perform rolling allowance accounting. A changing cap requires a separate caller or local scheduling work. |
| [pon_executor.rs](../../../trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs) lines 1695–1701, 1975–2003 and 3527–3545 | Expiry, next sequence, fee, amount, balances and reward maturity are evaluated on the actual inclusion path. |
| [store.rs](../../../trillionnium/crates/trnm-pon-node/src/store.rs) lines 6912–7054 | Positive confirmation requires active membership, sufficient depth and successor work. It grants no finality or execution authority. |

Admit only a complete, already authorized prefix whose members are ready now.
Respect all existing outstanding requests, priority classes, holds, hard
deadlines and independent resource bounds. In a shared queue an earlier
submission can move ahead of another sender. The sender result requires a
reserved opportunity with no such displacement. If a request is refused,
the pool is full, or readiness or parent binding changes, stop the plan
and keep the native result. No retry, fallback packaging or reinterpretation
of rejection is part of the policy. This fixture covers successful admissions
and does not measure rejected requests.

## Matched native observations

Two disposable stores use the ordinary development settings. Each of five
cases runs twice, exchanging the legacy and AuthenticatedV1 producer and
observer. Every case uses the same eight pre-signed 199-byte transfers in
order, the same four bundle IDs of sizes **2, 3, 1, 2**, one unit each,
expiry 1,000, four original senders and the same producer. Every run reaches
height 10, for 100 blocks in total. These repetitions check the storage
implementations. They do not form independent network samples.

| Case | Records offered at heights 1–4 | Records included at 1–4 | Confirmed by heights 7, 8, 9, 10 | Last first positive | Sum of first positive heights | Scheduled query rows per backend |
|---|---|---|---|---:|---:|---:|
| hard | 8, 0, 0, 0 | 2, 0, 4, 2 | 2, 2, 6, 8 | 10 | 70 | 66 |
| flat | 8, 0, 0, 0 | 2, 3, 3, 0 | 2, 5, 8, 8 | 9 | 65 | 71 |
| carry | 8, 0, 0, 0 | 2, 4, 2, 0 | 2, 6, 8, 8 | 9 | 64 | 72 |
| one | 2, 3, 1, 2 | 2, 3, 1, 2 | 2, 5, 6, 8 | 10 | 67 | 69 |
| fill | 2, 3, 3, 0 | 2, 3, 3, 0 | 2, 5, 8, 8 | 9 | 65 | 71 |

**Sender comparison.** Both *one* and *fill* have the same hard producer
limits of four records and 597 bytes. The sender is allowed two group
requests, three records and 597 raw bytes at each height. All groups are
already authorized before height 1. *One* voluntarily dispatches one group
each height. *Fill* takes the largest prefix within all three sender limits.
At height 3 this results in separate requests of one and two records. Both
are checked by the real pool. Neither is merged with the other. All four
submissions are still required. The resulting *fill* block IDs equal the
pre-admitted *flat* control at **all ten heights**. This comparison can
be implemented at a sender with the existing API if its second request
can be admitted before the same selection deadline. It offers no gain
when all groups are already in the eligible pool.

**Local allowances.** The other three cases have all groups admitted
before the first selection. *Hard* has alternating nontransferable byte
caps 796 and 398. This reproduces the ten original *vary* block IDs since
four 199-byte transfers already exhaust the record budget at 796 bytes.
*Flat* uses 597 every height. *Carry* permits at most 796, funds at most
the cumulative allowance released so far (796, 398, 796, 398, ...), and
limits actual use in each consecutive pair of heights to 1,194. Its first
three usable byte caps are 796, 796 and 398. Only 398 bytes were used at
height 1, so the next 398 released can be combined with 398 left over.
The rolling cap then limits height 3 to 398. All three cases respect
the same cumulative, peak and pairwise limits. The 398 restriction at
height 2 in *hard* is an **additional** constraint. Neither *carry* nor
*flat* may replace it if it comes from a hard slot limit. These numbers
model raw transaction bytes only. Another resource such as CPU time,
transport capacity or funds cannot be treated as transferable this way.

**Accounting.** Through height 10 every run has 1,592 transaction bytes
and 496,688 serialized packet bytes for one handoff. Four accounts each end
at 9,999,402 test units and sequence 2. The [transfer fee](../../../config/pon/ledger-v1.json)
is 100 plus [one per encoded byte](../../../config/pon/devnet-v1.json),
or 299 per transfer. The eight charges total 2,392 units. Ten subsidies
of 1,000 plus those fees give 12,392 unmatured reward units for the same
owner. The verifier reconstructs all four account records after each packet,
the amount of each reward and its maturity at inclusion height plus 20.
Moving inclusion changes the height at which the corresponding fee matures.
The aggregate equality does not imply equal payment dates. A transaction
bound to an exact execution or payment height must keep that constraint.
There is no real settlement, price or reward redemption in this test.

The scheduled query count covers one query per tip on each backend for
all included transactions, excluding end-of-run and restart checks. Earlier
inclusion adds two rows for *fill* compared with *one*. The fixture uses
a synthetic development clock ten seconds apart, constant observed work,
six successor blocks and work delta 12. A positive result at a lower height
here is not a wall-clock rate or a sustained throughput guarantee. At
height 10 all schedules confirm eight transfers. The experiment does not
measure time spent pushing two requests or acquiring a mining opportunity.

## Optimality in the stated model

Let $P(k)$ be the two componentwise cumulative costs of the first $k$
complete groups, with $P(0)=0$. All demands are positive integers.
All groups in a served prefix must remain eligible and successful under
the earlier schedule. The model excludes a reorganization, competing
traffic, stale parents and time-dependent changes to fees or validity.
Every admission and inclusion is actually checked by the native node.

For one sender, let $r_t$ be the number of contiguous groups authorized and
ready by opportunity $t$. The previous sent prefix is $s$, the sender
request limit is $L$, and the resource cap is $A$. Take the largest $j$
with $s\le j\le\min(r_t,s+L)$ and $P(j)\le P(s)+A$.
Both upper bounds are nondecreasing in $s$. Starting further ahead can
always keep that progress, and any qualifying later endpoint for a shorter
prefix is also affordable. Induction gives the greatest achievable sent
prefix at **every** opportunity. This argument assumes every request
succeeds within the reserved sender and receiver capacity. Sending earlier
must preserve ordinal priority, every hold and all admission rules.

For the receiver, let $k_t$ be cumulative complete groups included, $a_t$
the cumulative admitted prefix, and $U_t=P(k_t)$ with $U_t=0$ for $t\le0$.
Let $B_t$ be a hard per-height cap, $F_t$ the cumulative released allowance
through $t$, and $D$ an upper bound on consumption in any $w$ consecutive
heights, counting the initial missing heights as zero. Choose the largest
$j$ with $k_{t-1}\le j\le a_t$ and

$$
P(j)\le \min\{U_{t-1}+B_t,\ F_t,\ U_{t-w}+D\}.
$$

The minimum is componentwise. These three tests are precisely peak, no
borrowing and sliding consumption. Subtract $U_{t-1}$ to obtain the next
allowable local batch cap. The native maximal prefix rule realizes this
choice on a fixed valid queue. All three upper bounds are nondecreasing
in earlier cumulative progress. If this rule has reached at least as far
as another feasible schedule through $t-1$, the competing endpoint at
$t$ either has already been reached or fits all its upper bounds as well.
Induction proves simultaneous optimality at every height. The same argument
is monotone in the admitted prefix $a_t$, giving the sender composition.
Pure hard caps follow by making the last two bounds redundant.

This theorem requires an unexpired cumulative allowance and the specified
rolling constraint. Any other hard resource must also be enforced. It
does not authorize credit on failed attempts, budget reuse after a restart
or moving capacity between operators. A live controller would need
accounting for reservations, actual costs, interrupted or stale work,
concurrent access and restart. If the residual cap is below the native
minimum the abstract zero-service step is no license to submit an invalid
configuration or increase its limit. Positive confirmation follows earlier
inclusion here because all included blocks have the same work and every
tip is queried. If work or eligibility changes, both native comparisons
remain necessary and the implication may fail.

## Finite checks and counterexamples

[domains.py](domains.py) tests each output against all feasible monotone
prefix plans for three groups over three heights. It independently sums
charges on each interval. Demands have two dimensions, including examples
where counts and bytes constrain different choices. The finite checks
cover 13,122 receiver cases with 62,670 feasible plans and 1,080 sender
cases with 6,300 feasible plans. The domain counts include distinct
constraint settings applied to the same plan.

A second check enumerates all **108** ordered partitions of eight identical
transfer sizes into groups of at most four. The 10-height examples are
deterministic service calculations, with no extra native runs.

- *Carry* dominates *hard* at all cutoffs under the transferable allowance
  assumptions. It advances some group in 32 partitions and finishes all
  groups earlier in 24.
- Substituting *flat* blindly leaves an individually oversized group in
  27 partitions. In 49 more it delays at least one group. For example,
  sizes (3, 1, 2, 2) let *hard* include four records at height 1 while
  *flat* takes only three. It ties in 8 and improves without a later group
  in 24.
- For the 81 partitions fitting the hard 597-byte sender and receiver
  caps, *fill* completes earlier than *one* in 72, with no later prefix
  in the remaining cases. These counts describe partitions. They provide
  no traffic frequencies or probability estimates.

## Reproduction and evidence

[observer.rs](observer.rs) links the pinned public helpers for opening
the two backends, generating signed test transfers and comparing native
observations. Each block validates a MiningConfig, requests a real pool
batch, checks its exact ordered IDs and bytes, revalidates before and
after proof search, admits and activates it, encodes and decodes the packet
for the other store, then checks both active states and confirmation rows.
Both stores reopen and compare the complete active state and all final
observations. This is an isolated public API driver. The native
continuous wall-clock miner was outside the test. The host clock had not
reached the development genesis time. No clock settings were changed.

[observed.json](observed.json) is the process output. Each case holds the
producer backend flag, ordered bundle and transfer IDs, first positive
heights and per-height rows. Row fields in order are request count, records
offered, raw-byte cap, cumulative groups served, raw bytes used, cumulative
confirmed count, serialized bytes, four balance/sequence pairs, current
reward amount, maturity and block ID. [receipt.json](receipt.json) records
the compiler, helper and binary digests, same seven read-only libraries
as the prior fixture, and the process result. [summary.json](summary.json)
contains the independent accounting and finite comparisons.

From the repository root with Python 3.11 or newer, run

~~~sh
bash scripts/project-preflight.sh
python3 -B tests/experiments/pool_service_shaping/test_shaping.py
python3 -B tests/experiments/pool_service_shaping/verify.py
~~~

The optional Linux native replay accepts the original artifacts via
`--cached-deps` with an exact digest match. A fresh offline build with
cached locked dependencies uses a separate temporary target.

~~~sh
RUSTUP_TOOLCHAIN=1.95.0 python3 -B tests/experiments/pool_service_shaping/replay.py
~~~

The measured run reused the original library artifacts. A fresh build
was not timed. Production queue fairness, clock bounds, sustained service
and P0 qualification remain open.
