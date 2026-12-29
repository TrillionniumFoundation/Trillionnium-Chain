# Deadlines for full pieces and one short tail

This offline planner assigns every required piece to one of its replicas. It minimizes the integer completion deadline under sender and shared pool quotas. It does not fetch data, verify ownership or estimate observed throughput.

Keep `tail_deadline.py`, `replica_deadline.py` and `grouped_delivery.py` together. Run `python3 -ISBO test_tail_deadline.py` in that directory with Python 3.10 or later. Only the standard library is needed.

## Inputs and result

Call `plan(unit, masks, tail, tail_mask, senders, pools, membership, sender_fee=0, reply_fee=0, pool_reply_fee=0)` with finite sequences and integer quantities.

- Each entry in `masks` is one required full piece of `unit` bytes. Bit j means sender j holds that piece. Repeated masks describe different required pieces.
- The optional final piece has length strictly between zero and `unit` and its own replica mask. Set both tail arguments to zero to omit it. Remove cached pieces before calling.
- Each of 1 to 64 senders and 1 to 64 pools has a positive rate in bytes per second and a nonnegative startup in nanoseconds. Entry j of `membership` gives the zero-based pool of sender j.
- An active sender pays `sender_fee` once and `reply_fee` per piece in addition to payload. Its pool pays payload plus `pool_reply_fee` per piece. All three fees are nonnegative byte counts. Both quotas apply to the same time window. Idle resources cost zero.

Missing coverage returns `None`. Otherwise the result is `(deadline_ns, assignment, proof)`. The assignment contains one sender index per mask in order, followed by the tail sender when present. The lowest tail sender index wins equal deadlines. The proof lists each tail choice, its minimum deadline and a lower bound at one nanosecond earlier. With no tail there is one branch whose tail sender is `None`. Empty demand finishes at zero with an empty assignment and no prior bound.

## Example

```python
from tail_deadline import plan

lane = (10**9, 0)
pieces = (10, [1, 3, 2], 3, 3)
apart = plan(*pieces, [lane, lane], [lane, lane], [0, 1], 1, 2, 0)
joint = plan(*pieces, [lane, lane], [lane], [0, 0], 1, 2, 0)
print(apart[0], joint[0])  # 25 33
```

Three 10-byte pieces force one sender to take at least two full pieces. With separate pools this takes at least 25 ns including the local fees. Putting the tail on the other sender attains that bound. With one shared pool all 33 payload bytes use its quota and the same assignment takes 33 ns. These numbers follow from the synthetic budgets.

## Reduction to equal pieces

Enumerate each sender holding the tail. For a fixed choice, let a resource have rate r, startup d, charge u for each full piece and fixed bytes e. For senders e includes the one-time fee. Add tail payload and the relevant per-piece fee to e only on the chosen sender and its pool. For k positive full pieces, integer deadline T is feasible exactly when

    d + N (e + k u) / r <= T,  where N = 10^9.

A resource handling only the tail must still have time for its fixed bytes. Compute that lower bound directly on the chosen sender and its pool. Other resources with zero pieces incur no cost.

Let W be the least common multiple of the sender and pool full-piece charges. Let S be the maximum of r / gcd(r, N) over the resources. Use S = 1 if all fixed bytes are zero. Call the equal-piece planner with a single required role per full piece, virtual size S W, no fixed fee and transformed resources

    rate = r W / u
    startup = S d + floor(S N e / r).

At virtual time S T, a positive full-piece count k requires transformed startup plus S N k u / r to be at most S T. The transformation rounds down the fixed term by less than one tick. A physically feasible count stays feasible. For an infeasible count, the positive physical excess over integer T is at least gcd(r, N) / r because the unscaled fraction has denominator dividing r / gcd(r, N). Scaling by S makes that excess at least one tick. Rounding down the fixed term cannot make it feasible. When all fixed bytes vanish, no term is rounded. This avoids a common multiple of all the resource rates.

Divide the minimum virtual deadline by S and round up. Take the maximum with the tail-only bound. All integer deadlines at or above that value admit the returned full-piece assignment and the fixed tail. A smaller integer deadline fails at least one bound. Taking the minimum over all tail choices therefore gives the global minimum. There is one equal-piece solve per choice, at most 64. Integer products may exceed native machine word sizes.

## Checking the lower bound

If the tail alone needs the branch deadline, its direct completion time proves the lower bound. Otherwise take the source-side sender subset from the equal-piece flow cut one virtual tick below its optimum. One physical nanosecond below the branch deadline maps to that tick or earlier, so physical full-piece capacities there cannot exceed the cut's capacities.

For any group whose replica mask extends outside this subset, a path from the source to an outside sender crosses the cut. Every edge on that path has capacity equal to the group size. Such paths use distinct group edges. Each pool also contributes at least the smaller of its own capacity and the sum of capacities of subset senders assigned to it. A cut smaller than total demand therefore implies that the pieces held entirely within the subset outnumber the subset's available slots. The proof reports the subset mask and these two counts in physical units. Each count can be checked without rebuilding the flow graph.

The tests enumerate 2,689 complete routes over 727 synthetic inputs, directly charge each resource, compare all branch minima and verify each prior bound. They include missing coverage, zero demand, a tail without full pieces, shared and dedicated pools, 64 senders and pools, fractional costs at integer deadlines and integers wider than 64 bits.

The model requires fixed replica masks and simultaneous budget windows. It omits serial path delays, retries, queueing and verification costs. Recompute the inputs when membership or holdings change. Multiple unequal tails and substitution among coded roles are outside this interface.
