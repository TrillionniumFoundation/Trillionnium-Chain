# Pair transfers by shared chunk bytes

This offline experiment plans two rounds of transfers to independent receiver caches. Its objective is total delivered chunk payload. It has no authority to choose a model, assign custody or start a transfer.

## Model

There are n fixed sources and n receiver lanes, with 1 ≤ n ≤ 8. Each of the 2n distinct member jobs already has one assigned source and each source has exactly two jobs. In each round use every source and lane once. Each lane starts empty, retains chunks from the first round and can store the complete union of its two jobs. Lanes cannot share data. Use the same trusted chunk identity namespace and byte representation throughout. Count each distinct chunk once per lane. All chunks are needed, no external caches are available, and there is no compression or coding.

The [example](example.json) supplies a source index for each row of members. Each row lists ordered pairs of an opaque chunk identifier and its positive byte length. Members and lanes use zero-based list indices. Obtain the planner input from independently checked local descriptors. This small calculator does not authenticate or decode them.

    python3 -B paired_cache.py example.json
    python3 -B -m unittest -v test_paired_cache

The example has 41 isolated payload bytes and a minimum of 24 with paired caches. Each row of waves shows one round in lane order. An entry is a member index. The sender for that lane is the source assigned to the member.

## Why the optimum is exact for this model

Let B(S) sum the lengths of distinct chunks in S. First deduplicate repeated positions within each job. Assigning jobs i and j to the same receiver saves B(Si ∩ Sj) relative to isolated receipt. Every two-round schedule induces a perfect pairing of jobs. Thus every feasible schedule has savings at most the maximum total overlap of any pairing.

Conversely, fix any pairing and assign one pair to each lane. Draw an edge from each job's source to its lane. All vertices have degree two. Each component is an even cycle because the graph is bipartite, with a pair of parallel edges allowed as a two-edge cycle. Alternating the edges around each cycle assigns two rounds in which every source and lane appears once. This realizes any pairing, so the upper bound on savings is attained.

The [solver](paired_cache.py) fixes the first unpaired job and tries every partner, caching the best remaining answer on each subset. This covers all pairings by induction on the number of remaining jobs. Equal costs use lexicographic order. The bounded orientation search finds one feasible schedule. With m = 2n members the pairing step has at most 2^m states, each trying at most m partners, plus tuple and integer costs. The orientation step tries at most 2^n assignments.

A chunk appearing in three or more jobs can still be transferred to multiple receivers. The distinct union size is only a lower bound. The objective excludes manifests, transport framing, discovery, disk traffic, phase barriers, retries, contention, CPU time and completion latency. Minimum bytes alone do not imply a faster transfer. If using a verified batch fetcher, keep the same writable store for a lane between rounds, never share a writer across concurrent tasks, and complete every file and version check independently.

The [tests](test_paired_cache.py) compare 729 six-job inputs against all 288 feasible permutations each, then cover repeats, parallel edges, a strict gap to the union bound and a sixteen-job instance.
