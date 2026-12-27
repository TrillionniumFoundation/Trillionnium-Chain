# From a successful release history to sustained supply

A return to the same visible version can hide a depleted cache. In the fixed four-request example below the first period completes, the fifth request completes and **the sixth request cannot be served**. Increasing one periodic input allowance by a single 4,212-byte piece makes a repeating schedule possible.

This study gives finite certificates for three distinct questions. Can a fixed calendar repeat? Could each possible sequence be served if it were known in advance? Can a single policy keep serving when requests are revealed one at a time? The calculations use the [rolling capacity model](../cell_v10b_rolling_capacity/README.md) with a new finite workload. All results are combinatorial.

## Model and byte accounting

Three sites carry disjoint pairs of piece labels for each of four possible payloads A, B, C and D. Every payload uses the same piece sizes. At each release the next payload differs from the current one. Every site must retain both assigned pieces of each active payload. Thus any pair of sites can supply four distinct pieces of every required payload at a completed boundary. A payload may recur, with exactly its original piece labels. Its new release still requires a fresh control lane. The changing payloads are available for prefetch. Future control lanes become available only on disclosure.

The six common groups occupy 25,610 bytes per site throughout. One piece costs 4,177 bytes to store and 4,212 to acquire. One control lane occupies 11,447 bytes. The initial active payload and its lane are already present. Each stage uses five small integers (p, u, o, v, r).

| Step | Required content | Storage ceiling at the site | Incoming ceiling at the site |
| --- | --- | ---: | ---: |
| Prepare | Current payload | 25,610 + 11,447 + 4,177 p | 4,212 u |
| Overlap | Current and requested payloads | 25,610 + 22,894 + 4,177 o | 11,447 + 4,212 v |
| Retire | Requested payload | 25,610 + 11,447 + 4,177 r | 0 |

The old control lane leaves at retirement. The new lane is a mandatory input at every overlap. No budget carries forward. Pieces are indivisible. Discarding is free at a step change, subject to its required content. Unneeded bytes can be discarded before additions. The release schedule needs no common choice among sites beyond the shared request. With independent ceilings the full guarantee holds exactly when each site satisfies the corresponding guarantee from its own starting state. This follows by running the three witnesses together. Projecting any full schedule onto a single site gives the converse.

These are boundary guarantees under completed placements. They assume the assigned labels and their availability for acquisition persist. They do not model reduced service during a missing site's update, link performance, staging buffers, new payloads outside the four-label vocabulary or an unbounded version directory.

## Exact finite state

A state records the stage index modulo the calendar, the active letter and four cached piece counts in {0,1,2}. The active count must be 2. A change from count vector a to b needs the sum of max(0, bᵢ − aᵢ) input pieces. This is a lower bound for distinct labels and is attainable by retaining the available pieces first. Pieces within one group have identical costs and eligibility. Keeping the first k labels for count k realizes any count trajectory. An initial permutation of labels within a group can place the given initial holdings first.

For a proposed preparation g and retained end vector z with requested payload y, the smallest overlap is z with the old active count raised to 2. Any discarded overlap extras can be omitted. The transition checks the preparation, overlap and retirement ceilings separately. Write D(s,g,y) for the set of possible next states. The [checker](verify.py) independently enumerates the actual eight piece labels and all admissible intermediate holdings. It compares the projected actions and response sets at every state.

### Fixed calendar

Make a directed graph on the complete boundary states for a period, with an edge for each feasible whole period. A fixed request calendar can repeat indefinitely exactly when a directed cycle is reachable from the initial state. A path of N complete periods on N possible boundary states already contains a repeat. The intervening segment can then be used as a cycle. The period of the placement itself may span more than one request period.

Here the request word is B, C, D, A. Start with A complete and one B piece. The stages are (3,0,5,2,3), (3,0,4,1,2), (2,0,4,2,2), (2,0,4,2,3). There are four possible count states at the period boundary, comprising full A and either no extra piece or one of B, C and D.

* At the first overlap one more B piece and a prefetched C piece fit. The second overlap finishes C. D and A then load directly.
* At the end of the period only full A, optionally with one D piece, can remain. The D/A overlap had space for exactly four pieces. Neither B nor C can survive it.
* The second B request consumes both incoming pieces. Its following C request needs two pieces with room to bring in only one.

The reachable boundary set sizes are 1, 2, 0. Raising the first stage's v from 2 to 3 gives 1, 2, 2, 2, 2 over four periods. Every fresh B can then be accompanied by one C piece. The [report](report.json) stores the entire period relation. An independent labeled search finds maximum lengths of five requests and unbounded continuation respectively.

### Unknown future and the order of choices

Let V initially contain every state. A candidate state survives one elimination round when it meets the relevant condition below.

* **Early disclosure.** For each possible next y, some preparation g leaves D(s,g,y) intersecting V. The preparation may depend on y.
* **Late disclosure.** There is one preparation g for which every next y leaves D(s,g,y) intersecting V. Only the final response may depend on y.

Iterating from the whole finite state set gives a decreasing sequence, stable after at most N strict eliminations. By induction the kth set consists of starts serviceable for all k-step request sequences under that timing rule. At stability a surviving state has a valid action and a surviving successor for each request. Reusing those choices proves indefinite supply. The report records removal layers and an explicit closed policy for each listed viable late-disclosure example. The witness rows contain a state, a preparation and a complete map of next letters to successors.

**Hindsight** allows each entire future word to choose its own history. Start with the singleton initial state set. For a requested letter take the union of all successors over all current states and all preparations. The resulting set contains exactly the states reached by at least one plan for that word. Every finite word is feasible if and only if this finite subset graph never reaches the empty set. To see why this also covers each infinite word, form its tree of feasible histories. Each level is nonempty and each choice has finitely many successors. Repeatedly choose a successor with descendants at arbitrarily large depths. The resulting infinite history serves that one word. It need not work for a different continuation of the same prefix.

## Two-stage family with exact thresholds

Alternate a high stage (3,0,o,v,r) with a low stage (p,u,4,w,2). Initially only A is present. Every low stage ends with only its active payload, so each next high stage starts in that same shape. The finite family uses o in {4,5}, v in {2,3}, r in {2,3}, p in {2,3,4,5}, u in {0,1,2,3}, w in {1,2}. Any of the other three payloads may be requested.

For w = 2 every rule can fetch both requested pieces at the low overlap. For w = 1 the following conditions are necessary and sufficient.

| Information available | Exact condition |
| --- | --- |
| Complete sequence known | p ≥ 3 and either u ≥ 1 or all of o = 5, v = 3 and r = 3 |
| Next request known before preparation | p ≥ 3 and u ≥ 1 |
| Next request known after preparation | p ≥ 5 and u + (r − 2) ≥ 3 |

At least one requested piece must already be present at the low overlap. With hindsight it can be prefetched in the low preparation or carried from the high stage. A third distinct payload requires one spare overlap slot, one spare high-stage arrival and one retained slot to carry it. With only one request known, the high stage cannot select a single spare piece that covers all three future choices. Knowing the low request in its preparation is enough to buy exactly the relevant piece. With late disclosure all three alternatives must be represented simultaneously. They need three spare slots and three pieces, one of which can be carried from the previous active payload when r = 3. These constructions repeat after every low reset.

The 256 parameter combinations fall into four disjoint classes. These counts are an exhaustive partition of this chosen grid.

| Strongest guarantee | Profiles |
| --- | ---: |
| Some word is infeasible even with hindsight | 53 |
| Hindsight only | 3 |
| Early disclosure suffices, late disclosure fails | 60 |
| Late disclosure suffices | 140 |

For example, with the high stage (3,0,5,3,3) and the low stage (3,0,4,1,2), every word has a feasible history. Either online rule can already fail at the second request. In another example, high (3,0,4,2,3) and low (3,0,4,1,2) can alternate A and B forever by retaining one A piece for the return. Asking for B then C from the same A start is impossible even with hindsight.

## Moving one piece of input allowance

Keep the high stage (3,0,4,2,3). Compare low stages (5,2,4,1,2) and (5,1,4,2,2). Both allow exactly three incoming pieces during the low stage. The maximum site storage in each calendar is 65,212 bytes. Both remain viable with late disclosure.

| Low-stage distribution | Minimum worst input per two stages per site | Across three identical sites |
| --- | ---: | ---: |
| Two before disclosure, one after | 43,954 B | 131,862 B |
| One before disclosure, two after | 39,742 B | 119,226 B |

The high stage must ingest two pieces. With one arrival after disclosure the low preparation must cover all three alternatives. It can keep one old piece and needs two more, then one arrival completes the selected payload. With two arrivals after disclosure the reader can wait and buy just the requested pair. A third distinct request forces both purchases. The lower bounds use two fresh control lanes and five or four piece arrivals respectively. They hold across identical sites for the same three-distinct-payload sequence. Explicit policies attain the bounds under all possible continuations. The independent checker minimizes worst input by enumerating both decisions and all requests on labeled holdings. Resetting after the low stage makes the two-stage value repeatable.

## Reproduce

Use Python 3.11 or newer in this directory.

```sh
python3 -B sustain.py
python3 -B verify.py
```

The first command reproduces the compact JSON record. The second validates all 256 profiles and 5,120 labeled states. It compares forward subset reachability with backward closure of all suffix acceptance sets, checks the complementary elimination rules, tests the stored closed policies and verifies the repeated calendar with a separate cycle search. No prior run logs are inputs. The derived conditions apply to the specified finite choices and timing. A successful trace alone cannot establish an unlimited guarantee.
