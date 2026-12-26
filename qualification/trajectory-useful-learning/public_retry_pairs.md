# How much failure dependence can the 35-step transfer tolerate?

**If each potential attempt has failure probability at most 0.001, an upper bound of 3/521075 on each distinct pair's joint failure probability suffices for 95% completion. Any larger common pair bound permits less than 95%.** This is an exact guarantee for the hypothetical cost model below. There are no measurements of network availability here.

[Reference budget](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1589f965dfab815675b59a7a781e9bfb6363bceb/qualification/cell-routing-20261226/ROUNDS.md) · [Certificate](public_retry_pairs.py) · [Results](public_retry_pairs.json)

Use 936 early successes and 26 final successes. The remaining 96,089 bytes permit a early retries at 8,374 bytes and b final retries at 33,330 precisely when a + 4b ≤ 11 for nonnegative integers. This assumes idempotent work, reusable replies, serialized attempts within a stage, no new costs, no expiry, and no cross-stage reuse of a success. Potential failure sequences are defined before use, including attempts never needed. Dependence within and between the two sequences is unrestricted apart from the stated probability bounds. All probabilities below are unconditional. A rule on just the attempted messages would need a different argument.

## Why six groups suffice

Completion is possible exactly when for some j in {0,1,2} the first 947−4j early slots have at least 936 successes and the first 26+j late slots have at least 26. These are nested prefixes. For a fixed sequence it is optimal to stop each stage at its last required success.

Failure therefore contains at least one of the following sets of failed attempts.

| Earliest stage | Final stage |
|---|---|
| 12 in the first 947 | none required |
| 8 in the first 943 | 1 in the first 26 |
| 4 in the first 939 | 2 in the first 27 |
| none required | 3 in the first 28 |

For example, if the late stage first reaches 26 successes with one failure, only seven retries remain affordable early. Taking the smallest feasible j gives the table, including the case where no j works. Each listed set also suffices to cause failure. Cut both stages at those boundaries. The six group sizes are (939,4,4,26,1,1). There are 36 minimal count patterns and 19 nonempty classes of unordered slot pairs.

## Matching upper and lower bounds

Let r bound the probability that any two distinct slots both fail. Assign the nonnegative weights in COVER to failed pairs, with zero for unlisted pairs. In a group containing x failures there are x(x−1)/2 within-group pairs, and groups with x,y failures contribute xy between-group pairs. The verifier checks that each minimal pattern has total weight at least one. Additional failures cannot reduce it. Taking expectations bounds failure by Kr where K = 104215/12 is the sum of weights over all potential pairs.

Conversely, give each listed pattern i probability r times PACK[i]. Conditional on i, select the prescribed number of slots uniformly without replacement within each group, independently between groups. Leave all other slots successful. With the residual probability let all slots succeed. The verifier checks that each pair class receives at most its number of pairs times r in expected failed-pair count. By symmetry each pair meets its cap. The largest single-slot failure probability in this construction is (1051/8)r. The total failure probability is exactly Kr. The certificate uses rational arithmetic, with no solver dependency.

Thus completion has sharp lower bound 1−Kr whenever Kr ≤ 1 and (1051/8)r ≤ 0.001. Both hold at r = 3/521075 and in a neighborhood above it. For larger caps outside this range a counterexample from that neighborhood is still admissible. With r = 0.000001 the worst completion probability is 2379157/2400000, about 99.13%. This differs from the stronger assumption of independent retries, as well as from the 91.175% bound using only single-slot marginals. A common outage can invalidate a small pair cap. Observing a low average dropout rate alone does not establish one.

From the project root run

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B -m unittest test_public_retry_pairs
python -B public_retry_pairs.py | cmp - public_retry_pairs.json
~~~

The tests enumerate all group counts clipped at the largest relevant threshold and compare the failure patterns against the direct prefix condition. They also perturb each certificate and check rejection.
