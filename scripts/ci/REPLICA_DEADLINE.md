# Deadlines for replicated shares and shared transfer pools

This offline planner extends the direct-role baseline in `grouped_delivery.py`. It never fetches data or grants authority. Run `python3 -ISBO scripts/ci/test_replica_deadline.py` with Python 3.10 or later.

Call `plan(share, sender_fee, senders, pools, membership, stripes)`. Use integer byte lengths and integer nanoseconds. Each sender and pool is a pair of bytes per second and startup delay. Membership gives one zero-based pool index per sender. All senders in a pool share its payload quota. One active sender pays one local fee in bytes. The pool sees payload only. Quotas represent independent budgets for the same window, without serialization between stages.

Each stripe is a pair of a list of replica masks and its additional demand. List position identifies a distinct interchangeable share of a single frozen version. Bit j denotes a sender holding that share. Exclude cached identities from the masks and reduce the demand first. For unique required chunks, give each required identity its own slot and require every slot. For erasure-coded objects use the appropriate threshold only when any subset of that size suffices. A sender may supply several different identities. Multiple copies of a single identity count once. Caller-supplied masks describe the current observation and require fresh verification after a membership change.

The return value is None on insufficient coverage, otherwise the earliest deadline, assignments in original stripe order and a certificate. Each assignment lists role and sender index pairs. The certificate gives a cut at one nanosecond less than the optimal deadline for positive demand. The independent test reconstructs this cut and checks the assignment, without using the planner's flow calculation for either bound.

## Derivation

For a fixed deadline, each resource can deliver at most the whole number of payload blocks that fit after startup and its fee. Cap at total demand. Group m equal stripes with common replica masks and demand q. The source offers m times q units to this group. Its arc to each distinct role has capacity m. A role can send up to m units to each allowed sender. Each sender routes its units through its assigned pool, with both resource quotas enforced.

A schedule induces a flow with these capacities. Conversely, unpack an integral flow by cycling through the m stripe indices in order. For each role, emit all of its assigned units consecutively, split among the chosen senders. At most m units leave that role. Consecutive units therefore never repeat that role in one stripe. Exactly q complete rotations assign q distinct roles to every stripe. Integer path augmentation finds a full flow or a source-side cut with smaller capacity than required. Capacities are monotone, so integer bisection gives the first feasible window.

For fixed block size the flow model is exact under the stated quotas. A graph with 10 stripes of two 1000-byte shares, two dedicated 1 GB/s senders and no fees or delays finishes in 10,000 ns with independent pools but needs 20,000 ns with a single 1 GB/s pool. These are analytic examples. Actual transfers also involve queuing, contention over multiple hops, metadata, retransmission, arrival jitter and verification.

The solver supports up to 64 senders, 64 pools and 64 distinct roles per stripe. It does not optimize fanout, impose distinct failure domains, model variable-size tails or prove future availability. The returned assignments are inputs for an independently validated delivery step. A correct schedule alone establishes neither completed transfer nor model adoption.
