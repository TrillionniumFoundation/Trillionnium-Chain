# What a four-owner routing graph retains when a contributor stops serving

This research check examines already trained alternatives. Each of four owners keeps its local predictor. It may reserve up to two incoming links from other owners. In an outage one owner stops contributing to all other owners but can still handle its own requests. A machine going entirely offline requires a different model. There is no live traffic, settlement or consensus change.

## Data and decisions

The input is a JSON array of four rows. Entry m−1 in row i is the nonnegative integer aggregate loss for using the predictor indexed by mask m, for m from 1 to 15. All numbers must be on one scale. The values for masks without the owner's bit are ignored. No predictor is retrained when service disappears. This assumes that all fallback predictors are installed, have permission and are current. Revocation of training consent requires separate handling.

With a fixed reservation and known service status, each owner minimizes its recorded loss over available subsets containing its own bit. Ties prefer fewer connections, then the smaller mask. This is a lookup on selection data. Its value on new requests can differ. Local service is always feasible, so the gain relative to local service is nonnegative on the input data.

Each owner has 1 + 3 + 3 = 7 possible reservations, giving 2,401 graphs. A budget b limits the number of directed reservations on **each** graph. [Enumeration](circuit_failover.py) reports two choices per budget. The first maximizes gain when all serve. The second maximizes minimum gain if one contributor disappears. It breaks ties by ordinary gain, then smaller budget use and lexicographic order.

## When a randomized policy can help

Suppose the unavailable contributor is fixed before the routing draw. Write G for the integer gain matrix, graphs by failed contributor. A distribution p over feasible graphs guarantees at least the minimum entry of pᵀG. A distribution d over outages bounds every policy above by the maximum entry of Gd. Both statements follow by averaging. Equality certifies the optimum even if the search algorithm is untrusted. If availability can depend on the realized graph, randomization gives no such advantage. Take the worst column separately in each sampled row, then bound the average by the largest row minimum.

[The solver](circuit_lottery.py) maximizes the sum of four nonnegative variables x under (G + 1)x ≤ 1, with the one added entrywise to handle zero gains. Normalize x by its sum z. The dual row multipliers have the same sum, giving p after normalization. The guaranteed gain is 1/z − 1. The simplex starts with the feasible slack basis and uses the smallest eligible variable index for entering and tied leaving variables. At most four nonbasic slacks carry positive graph weight. All pivots use rational arithmetic. The independent verifier checks normalization, feasibility and both payoff bounds against **every** feasible graph including ties and duplicate gain vectors.

In [the two-link example](test_circuit_failover.py), the links would save six and three units respectively. With a single reservation, an observed deterministic choice can be disabled for zero gain. Reserving the first link with probability 1/3 and the other with probability 2/3 yields two units against any one predetermined outage. Reserving both guarantees three. A separate example requires two simultaneous donors and has zero worst-case value even with a budget of eight.

~~~sh
python -B -m unittest test_circuit_failover
python -B circuit_failover.py "$INTEGER_LOSS_ARRAY"
~~~

For mixed decisions, call table(rows) followed by solve(games, budget) and price(games, budget, certificate). The verifier needs the original losses or an independently derived game table. These calculations establish neither predictor quality outside the fitted table nor useful work by any particular participant.
