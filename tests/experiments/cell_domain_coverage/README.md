# When can a receiver obtain every Cell needed for a deadline?

The existing two-version fixture supplies the roles, member bytes, manifests and framing dimensions. Everything about placement, failures, sharing between concurrent requests, access windows and deadlines below is a **finite mathematical model**. No new peer, CPV4, database, network or inference measurement is made. The existing native one-file transfers and independent checks are described in [the multi-source experiment](../cell_multisource_delivery/README.md).

## Reproduce

Use Python 3.11 or newer with the standard library, the sibling fixture directories and the unmodified repository. From the repository root run

```sh
bash scripts/project-preflight.sh
cd tests/experiments/cell_domain_coverage
python3 -B verify.py
python3 -B model.py
```

The first Python command regenerates the retained [results.json](results.json) in memory and checks it. The second prints the complete report. Neither command writes to the repository. Inputs come from `../cell_multisource_delivery/materials.py`, `../cell_dht_pinned_retrieval/fixture.py` and the previous experiment's independent frame oracle. Development used the public checkout at `05f1309141709d21b7f7f6d776e73620fa46bd50`.

The checker uses a separate role-subset search for all 7,776 aligned layouts. It compares time-expanded matching to 26,880 tiny scheduling cases with exhaustive reachable job sets. It validates 200 full-size schedules at and just below the claimed deadline, 40 whole-member assignments against a load-state dynamic program, and 124,416 minimum-total whole-file placements with the base pair fixed by symmetry. Early development checks hit an import-name collision and an invalid Counter-to-dictionary ordering comparison. The checker uses a named module import and two Counters for the final comparison.

## What must be available

Each generation has five distinct signed-content references in the existing fixture. The model's base file depends on two other matrices and the rules file. The environment closure supplies the matching runtime. All five are required. Generation 3 also commits to its generation 2 parent. The owner is assumed to provide all expected pins, manifest metadata, the required parent and valid current authorization for every selected version before use.

| File in manifest order | Bytes per version | Pieces per version | Byte-identical pieces | New pieces for generation 3 |
|---|---:|---:|---:|---:|
| base.safetensors | 524,376 | 33 | 33 | 0 |
| left.safetensors | 524,376 | 33 | 17 | 16 |
| right.safetensors | 524,376 | 33 | 17 | 16 |
| rules.json | 44 | 1 | 1 | 0 |
| runtime.bin | 30 | 1 | 0 | 1 |

The changed interval in each affected matrix is pieces 8 through 23. Unchanged payloads do not imply equal manifest identities. The two versions produce ten distinct member manifests. The model identifies reuse by comparing the actual synthetic bytes. It checks there is no accidental payload duplication between roles. Each member still has its own identity and version context.

| Demand | Interpretation at one receiver | Pieces | Payload bytes |
|---|---|---:|---:|
| cold | Empty cache, generation 3 only | 101 | 1,573,202 |
| update | Complete generation 2 cached, only missing generation 3 bytes | 33 | 524,318 |
| separate | Both complete transfers, no reuse, both share an ingress limit | 202 | 3,146,404 |
| joint | Both versions, one coalesced fetch per distinct payload piece | 134 | 2,097,520 |

The joint case presumes one authorized receiver can reuse a verified byte-identical piece across pending tasks while respecting both manifests. It does not grant two separate clients a free multicast. The protocol would still have to validate each version independently, reserve space for both and keep old readers pinned. A receiver with no authorized path to the current manifest or environment cannot pass the complete-load gate even if every payload is locally present.

## Exact deadline criterion

Domains A, B, C and D are correlated failure groups. All peers within a domain share one upload opportunity per slot. A domain failure removes every peer in that group together. Each job needs one piece from one eligible domain. A 16 KiB piece, an 88-byte tail and a tiny configuration each cost one opportunity. The receiver can accept three pieces per slot by default. All selected jobs are pending initially. Each piece can be fetched independently. An assignment may change after observing the failed domains. No failure probabilities or independent node lifetimes are assumed.

A slot is a service unit in this model. It has no conversion to seconds without calibration. Let the external deadline be D slots and reserve L nonoverlapping slots for metadata, setup, authorization, verification and loading. The available transfer horizon is T = D − L. D must be at least L. This is exact for the stipulated fixed serial reserve. If L is merely an upper bound, scheduling within T gives a sufficient transfer budget and missing that budget alone cannot rule out faster local work. Authorization validity, snapshot admissibility, storage and memory capacity are prerequisites outside the slot calculation.

For job j let E(j) be its eligible domain set. Let O(t) be the online, reachable domains in slot t and k(t) the ingress limit. For every subset S of domains define

- N(S) as the number of jobs with E(j) contained in S.
- C(S) as the sum over slots t of min(k(t), |O(t) intersect S|).

**All pieces can be fetched if and only if N(S) ≤ C(S) for every S.** The minimum number left unfinished equals max over S of N(S) − C(S), including the empty set.

Necessity follows by counting opportunities for jobs confined to S. To prove sufficiency, connect a source to each eligibility group with capacity equal to its demand. Connect that group to each eligible online domain-slot seat. Route each seat through its time slot with capacity one. Connect the time slot to the sink with capacity k(t). Unit group-to-seat edges suffice because every seat serves at most one job. For any chosen groups kept on the source side of a cut, let S be the union of their eligibility sets. The least cut cost inside slot t is min(k(t), |O(t) intersect S|). One can cut the slot's exit or pay one for each reachable seat. The other cost is demand outside the chosen groups. Including every group confined to S does not increase the slot cost. Conversely a subset S can be restricted to the union of its confined groups without increasing C(S). The minimum cut therefore equals total demand minus the stated maximum shortfall. Integral augmenting paths give a schedule. This proof assumes eligibility for a job varies only through common domain visibility, with all members within a reachable domain accessible.

For T identical slots, constant ingress K and any up to f persistent domain losses, the robust condition simplifies to

```
N(S) ≤ T × min(K, max(0, |S| − f))   for every S.
```

Necessity follows by removing as many domains as possible from S. For sufficiency fix any loss set F of size at most f. For jobs restricted to a surviving subset U after the loss, their original domains lie in U union F. Applying the robust condition there bounds their demand by T × min(K, |U|), which satisfies the first criterion. Thus the exact minimum T is the largest ceiling of demand divided by the indicated positive rate. Positive demand at zero rate means no finite guarantee. At unlimited time and positive ingress, at least f+1 distinct failure domains per required piece are necessary and sufficient for static coverage. This conclusion does not extend to deadlines or unavailable authority.

### Two explicit counterexamples

**Simultaneous load.** Place the base and left matrix on AB and all remaining members on CD. After losing A every role can individually finish in 34 slots, every piece has a surviving copy and the three live domains have 102 seats for 101 pieces. Yet base and left together need 66 seats from B alone. A complete cold release requires 66 slots. Counting replicas, testing every role independently and testing total bandwidth all miss this condition.

**Intermittent access.** Place the roles on AB, AC, AD, BC and CD in that order. For 12 slots only ABD are reachable, for the next 12 only ACD, and thereafter only AD. At 40 slots the aggregate capacity is 104. Every role has enough opportunities by itself. However 67 pieces, the base, left and rules, must use ABC. Those domains supply only 64 seats. The maximum matching serves 98 pieces. After 42 slots it serves 100. After 43 it serves all 101. With a stipulated two-slot final read and approval reserve and valid authority, external deadline 44 fails and 45 succeeds. The schedule assumes these windows are known. An online policy with no forecast need not attain the same result.

## Exact search and the effect of placement

Every aligned plan puts both versions of each file on the same pair of distinct domains. There are six possible pairs per role. The enumeration includes all six to the fifth power labeled choices. The following counts are cardinalities of finite sets. They are not reliability estimates.

| Demand | Lower bound from total work alone | Best aligned slots after any one loss | Aligned layouts attaining that minimum |
|---|---:|---:|---:|
| cold | 34 | 34 | 3,168 |
| update | 11 | 16 | 3,456 |
| separate | 68 | 68 | 3,168 |
| joint | 45 | 49 | 1,032 |

Exactly 936 aligned layouts attain all four aligned minima at once. None reaches all four volume-only bounds. Placing the roles on AB, AC, BD, CD, CD attains the four aligned minima. For an update, each affected member has 16 new pieces confined to its pair. For a joint read each has 49 distinct pieces confined to its pair. Losing one endpoint forces all those pieces through the other. Even unrestricted time sharing between jobs cannot remove that bottleneck.

Coverage after larger correlated losses is a separate objective. With two lost domains there are six possible loss pairs. Placing every role on AB preserves all bytes in five of those six cases, but costs 101 slots for a cold release after losing A or B. The aligned optimum above preserves all bytes in only two of six loss cases. The striped design below uses all six pairs and loses at least one required piece after every two-domain loss. None of these two-copy strategies promises survival of arbitrary two-domain loss.

## Two generations at the minimum whole-file payload cost

Each of ten independent file copies has two replicas, costing 6,292,808 payload bytes in total. Reusing identical whole-file payloads across versions brings the cost to 5,243,968 bytes. Reusing all identical pieces in coincident provider stores brings it to 4,195,040 bytes. These numbers exclude manifests, index rows, database overhead, transient copies, authority material and any cost of retaining readers. They are distributed payload totals.

Suppose every version of each file must still be stored in full on exactly two domains. A domain can store identical pieces once internally. Every copy remains addressable under the corresponding manifest. Seek the minimum total storage permitting a joint request in **45 slots after any one domain loss**, with independent per-piece source selection. A construction is

| Role | Generation 2 | Generation 3 |
|---|---|---|
| base | AB | AB |
| left | AC | AD |
| right | BD | BC |
| rules | CD | CD |
| runtime | CD | CD |

No single domain holds either complete version. The four domains contain 1,310,896, 1,310,896, 1,048,856 and 1,048,856 payload bytes respectively. The transfer bounds are 34 for either cold version, 16 for generation 3 updates, 68 for separate reads and 45 for the joint task. The checker builds a complete schedule for each lost domain and verifies that at least one loss cannot meet each one-slot-shorter deadline.

**Proof of minimum total.** The 134 distinct payloads need at least two copies, hence 4,195,040 bytes. If either changed matrix uses the same pair in both versions, one loss can force its 49 distinct pieces through one domain. Each matrix therefore needs a union of at least three domains across its two versions. Its 17 shared pieces, 262,232 bytes, must then be present on at least three domains. Thus at least another 524,464 bytes are necessary. The construction uses exactly **4,719,504 bytes** and meets the bound.

**Proof of minimum peak within that total.** At minimum total the base occupies two domains and each changed matrix occupies exactly three. Counting one matrix role per occupied domain gives eight placements. If any domain has three roles, its three complete matrices require at least 1,573,128 bytes. Otherwise each domain has exactly two roles. For either changed matrix, at least one domain holds both versions of that role. They consume 786,520 distinct payload bytes. Another matrix on the same domain requires at least 524,376 bytes. Hence the peak cannot be below **1,310,896 bytes**, attained above. The checker fixes the base pair by symmetry and enumerates 24 ordered overlapping pair choices per changed matrix, six common rules pairs and six pairs per runtime, or 124,416 cases. Exactly 56 reach the minimum peak and the 45-slot joint target. The runtime bytes differ between generations.

A separate, more permissive design puts each distinct piece on a pair chosen round-robin from AB, AC, AD, BC, BD, CD. Common, old-only and new-only pieces have independent offsets 0, 2 and 5. The same piece always retains its pair. This achieves 34, 11, 68 and 45 slots respectively at 4,195,040 bytes. It needs partial-file serving and piece-level scheduling across providers. The existing native multi-source fixture serves complete member files. This striped schedule is a design option requiring additional engineering and validation.

## Whole-member source constraint and real byte framing

The above 45-slot result cannot be assumed for a one-source-per-member caller. As a separate capacity calculation, assign each nonempty member job to one surviving source for its entire request. Domains now have a total response-byte budget per transfer window. Given any specific loss set, feasibility is equivalent to an assignment for which every domain's load fits that budget. The receiver must also fit total incoming and outgoing bytes. This calculation ignores timing within the window, startup and local verification costs. It is exact for the stated aggregate budget problem.

The prior BEP52 frame oracle yields 525,140 response bytes per cold matrix, 384 for rules and 370 for runtime. A warm request has two responses of 262,687 and one of 370. Full receiver totals are 1,576,174 RX and 2,412 TX cold, 525,744 RX and 978 TX warm. These cover application framing. They exclude lower-layer headers, external pins, grant provisioning and node discovery.

For the rotated plan, fix a complete generation 2 transfer plus the generation 3 delta as eight indivisible member jobs. After one loss, the smallest worst-case uniform domain budget is 787,827 response bytes. In piece units the analogous minimum maximum load is 49. The first three matrices take 33 seats each. With a 48-seat cap the three surviving domains must each take one matrix, leaving at most 15 seats per domain. Neither 16-piece delta then fits. The recorded assignments attain 49. This joint assignment counts aggregate capacity, allowing independent job ordering. A caller requiring generation 2 to finish before beginning any delta has an additional precedence constraint. The separate robust transfer bounds of 34 and 16 refer to the piece-level model. They are not an elapsed-time estimate for sequential native requests.

The placement decision therefore needs current information about reachable providers, shared egress, which versions a receiver can lawfully reuse, source granularity and the time reserved for admission. This experiment does not establish that a discovery network maintains any of the assumed copies, that advertised copies remain online, or that production users have valid authority to load them.
