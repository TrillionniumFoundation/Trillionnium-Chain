# Finite PoN progress across planned producer handovers

**One producer handover can preserve the number of spaced outputs and still leave one fewer deadline resolved when observation ends.** In one replay, a switch just after binding height 137 moves the second selected deadline to 118.399178 ms beyond the original cutoff. Waiting 146.246516 ms for the old generation's model output and view update preserves the original deadline. Both comparisons use the same recorded readiness times.

This supplies a conditional, exact counting lemma for the [V11 dynamic participation obligation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/docs/protocol/pon-nakamoto-v1/details/DYNAMIC_PARTICIPATION_V1.md#L60-L103). **HOLD_NO_GO remains unchanged.** All 13 obligations stay open and all 18 unknown parameters remain unset. The recorded runs switched application readers. Producer succession in this study is a finite model projection. The original producer never actually departed.

## The progress question

The V11 [participation checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/formal/pon-nakamoto-v1/dynamic_participation_v1.py#L314-L390) classifies a complete output from an old generation as entry or carryover debt. The work and cost remain booked. After startup, it calls the first eligible output a pacer and takes the next one only when its time is **strictly more** than L = Γ + Δ after the preceding pacer. The score floor increases at the original deadline, Δ after the selected output. A deadline beyond the evidence window remains censored.

Given a fixed serial producer trace, how many pacers must have matured by a specified cutoff if at most k producer handovers intersect unfinished tasks? The answer below takes k as an input. It never estimates its prevalence, changes the service allowance or replaces a due item with a late one.

### Conditional scope

* Each recorded live output has weight two, appears exactly once and remains available. No task is rebound or repriced. All original charges, reader events and view observations remain. Initial score is one, and the 128 history events use the earlier model's declared ten-second spacing. The first live output is more than L after that history. This clean opening lets the live recurrence start without a pending selection constraint.
* Binding through readiness is serial. For a prepared succession we insert leave, join and qualify at the same model time, in that causal order. The new generation already has the full previous score and later sees the same complete output. The prior generation can finish its original task, and provider obligations continue. These are explicit assumptions. An unprepared entrant might need additional synchronization and could lose qualification.
* A departure strictly after binding in event order and before the corresponding ready event causes exactly one entry in the carryover account. Subsequent binding under the new generation occurs only after the preceding view. One departure can affect at most one output, and multiple departures during one task would still count only one output. Conversely, any chosen set of k distinct tasks can be represented by one such prepared succession per task. Eligibility of all other tasks is held fixed in this model.
* No unknown carry-in, additional cancellations, outage, cost limit or unavailable provider is supplied. If those exist, their ledger and service effects must be added. Several concurrent unfinished tasks invalidate the one-task-per-departure premise. A proved bound on the number of distinct affected completions could still serve as k.
* These conclusions concern cardinality, model score and deadline accounting. A declared score is neither receipt of a particular block by a reader nor a confirmed payment. The [earlier delivery study](../v10b_pacer_delivery/README.md) illustrates the distinction.

## Exact certificate

Let r₀ through rₙ₋₁ be ordered ready times. For a deadline cutoff T first keep only the prefix with rᵢ ≤ T − Δ. Prefix selection is causal, so later events cannot change its greedy selections. For all selected outputs use the complete list instead. The two optimization witnesses can differ.

For any fixed eligible subset, the number selected by the original greedy rule equals its minimum cover by closed time intervals of length L. Each selected event covers all still eligible events through rᵢ + L. Any two selected events are strictly farther apart than L, so an interval cannot contain both. This also proves that removing eligible outputs can never increase the count on any prefix, although it can change the identities.

Let B(p,i) be the largest number of original points in the suffix starting at i that fit in at most p such intervals. Set B(0,i) = B(p,n) = 0 and let j(i) be the first index with rⱼ > rᵢ + L, using n when absent. Then

    B(p,i) = max{B(p,i+1), j(i) − i + B(p−1,j(i))}.

If i is omitted, the first term suffices. Otherwise an interval containing the earliest point can move its left edge to that point, cover all intervening points, and leave a suffix. Both alternatives are attainable. Thus the fewest affected tasks needed for at most p pacers is c(p) = n − B(p,0). The guaranteed count under at most k affected tasks is

    M(k) = min{p ≥ 0 with c(p) ≤ k}.

The recurrence reaches equality. An optimal cover retains B(p,0) points. Assign the complement to the carryover account. If more affected tasks are required, dropping further points cannot increase the count. With a whole-trace allowance k and a due prefix shorter than k, the same formula automatically saturates at zero. All deadlines in the prefix are resolved in the declared causal model. A separate cohort or view deficit still invalidates the corresponding finite contract.

The exact contribution to the model score floor is at least 2 M(k) for these equal-weight live outputs. Affected tasks contribute two each to the separate debt register. The 128 earlier matured outputs contribute 256 and the reference score contributes one. If weights differ, the count theorem still holds with the same spacing and eligibility, but multiplying by two no longer follows. A known lower weight would give a lower score bound. No law for k or future production is inferred.

[The implementation](cover.py) stores an integer table of at most (n+1)² entries. The unmodified checker independently consumes paired causal realizations on both sides of each threshold, as well as the endpoints and single-switch case. [The certificate](certificate.json) records c(0), c(1), … separately for all live outputs and the due prefix. The first value is the relevant population, the last zero, and the last index is the original greedy count. [Three compact examples](examples.json) retain interval groupings, zero-based live positions, actual times and projected outputs.

## Preserving progress by finishing first

For a requested change after binding, let the old generation finish the task and record its view. Only then make the prepared atomic succession, before the next binding. This alternative depends on the current completion signal alone. It requires no foreknowledge of later timestamps. The added model wait is at most ready minus bind, hence at most Γ on an admissible trace. In the fixed timeline the old generation remains qualified at completion. The new one has the same score. Induction preserves every subsequent selection, original deadline, resolved score and cost. An already failed or censored case remains so. [The adapter](certificate.py) checks causal sequence offsets introduced by the extra three events per handover.

The wait bound ends at the model readiness signal. The [actual producer](../v10b_rolling_catchup/stream.rs.in) records bind before making the packet and ready after encoding, just before channel send. Completion of custody transfer is not timed separately. The smallest observed ready-to-next-start gap among the 12 admitted timing traces was just **1,010 ns**. That includes channel work. It supplies no positive lower bound on spare processing time. A production succession would need retained delivery responsibility, verified synchronization of the new owner and measurements of the ready-to-custody interval, queueing and any change to later bindings.

## Observed data and modeled outcomes

[The archived trials](../v10b_pacer_delivery/evidence.py) provide 20 post-pilot streams and 1,344 live heights. Eight traces with 640 heights exceed the original Γ = 1 s on at least one binding interval. Their over-limit heights remain in the certificate and they receive no modeled pass. The other twelve streams contribute 704 live heights. We evaluate each separately at the two existing Δ values, 6 and 8 s. These values are declared study parameters. They do not populate a production register.

We keep the unextended last observation and original reader openings. Of 24 stream and delay pairs, ten have an original bootstrap floor deficit and seven have a right-censored deadline. The other seven are below. The two threshold columns give the **minimum** number of intersected tasks capable of reducing that count by one. All smaller integer budgets preserve the count. The columns concern different objectives.

| Trial | Δ seconds | Live outputs | Due prefix | Selected | Matured | Threshold for selected | Threshold for matured |
|---|---:|---:|---:|---:|---:|---:|---:|
| s1 | 6 | 80 | 61 | 3 | 3 | 22 | 3 |
| s2 | 6 | 16 | 9 | 2 | 2 | 8 | 1 |
| s5 | 6 | 80 | 80 | 2 | 2 | 17 | 17 |
| s6 | 6 | 80 | 80 | 2 | 2 | 26 | 26 |
| s9 | 6 | 16 | 9 | 2 | 2 | 8 | 1 |
| s5 | 8 | 80 | 77 | 2 | 2 | 4 | 1 |
| s6 | 8 | 80 | 80 | 2 | 2 | 13 | 13 |

In s2 at 6 s, the observation stops at 24.538621595 s. With an uninterrupted producer the second pacer is h137 and its deadline is 23.797814878 s. A prepared succession after binding h137 retains its original cost and books two units of carryover. The second pacer then becomes h138, due at 24.657020773 s. Only the first has matured, and the model floor falls from 261 to 259. Waiting through h137 readiness reproduces the original floor. The other examples show a three-task threshold in s1 and an overrun of only 3.684130 ms in s5 at 8 s. These are retrospective finite checks. An overrun means recording ended before that modeled deadline, with later delivery unobserved.

The adapter reruns **432 pairs** of immediate and deferred declarations, including endpoints. These are checker calls over reused timings, never additional native samples. The independent enumeration covers 1,320 ordered timelines and spacing choices, 93,188 handover subsets and 43,560 cutoff and budget checks, including ties and exact boundaries. The first draft compared event sequence numbers without accounting for inserted events. The final check remaps and verifies those numbers explicitly.

## Reproduce

With Python 3.11+ in this directory, use the surrounding public experiment tree and a checkout containing the exact source files.

```sh
python3 -B test_cover.py
python3 -B certificate.py
python3 -B examples.py
```

An optional local Git object check binds the [V11 tree](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/66585be5b018df47fcc005ea9cb9ef544dd3e88d) and the [V10b source of the measurements](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The seven referenced blobs match in both trees. No V11 native timing follows from this equality.

```sh
python3 -B certificate.py --source "$V11" --repo "$REPOSITORY_WITH_BOTH_COMMITS"
python3 -B examples.py --source "$V11"
```

The unchanged [joint register](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/66585be5b018df47fcc005ea9cb9ef544dd3e88d/config/pon/joint-consensus-qualification-v1.json) still needs authenticated bootstrap, current views, retained provider duties, all generations and costs, actual variation bounds and independent service and clock evidence. No new participant is authorized by this exercise.
