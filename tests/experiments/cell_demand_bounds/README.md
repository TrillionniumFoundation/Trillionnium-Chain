# Demand bounds for complete TCQ3 requests across version changes

This is a deterministic queue model. It runs no network, training, ledger or model-selection code. It uses one observed wire cost from the [previous two-window experiment](../cell_deferred_delivery/). A cold delivery of that specific file requires 820 manifest bytes, 11 inventory bytes and 16 responses of 16,393 bytes. The cost is 263,119 response bytes. The window budget of 789,357 bytes fits three complete deliveries. The model assumes enough workers, time and bandwidth to fill those slots. A window has no assumed duration in seconds.

## Reproduce

Run from the repository root with Python 3.10 or later. All computation uses the standard library. The calibration test reads the sibling experiment's six data parts and metadata. The model itself runs independently.

```sh
d=tests/experiments/cell_demand_bounds
python3 -B "$d/bounds.py" | cmp - "$d/model.json"
python3 -B "$d/test_bounds.py" -v
```

The [saved scenarios](model.json) include the full 15-row model output. The seven tests check the 36 previous cold reservation cases, independently scan 12,288 small schedules, and exercise the limits, cutovers, conservation, envelopes and bounded output. The small schedules cover four windows, four arrival counts per window, two cutover states per window and three policies. The independent check scans request identities from scratch and compares completion counts, previous-version deliveries, transfers, invalidations, peak backlog and completed wait time.

## Assumptions and order of events

A request joins the tail of a single first-come, first-served queue at the start of a window. Its version is the one active at that instant. All arrivals in that window precede any scheduled version change. All older outstanding demand stays ahead. A logical request can produce at most one accepted delivery. Every version is assumed to have the same full response cost. No partial completion, cache benefit, control overhead or unused allowance carries over. Results describe complete file delivery only.

| Policy | What a scheduled cutover means |
| --- | --- |
| `fixed` | Keep the original pin. The prior release remains available and permitted for this particular caller. Count deliveries of a superseded pin separately. |
| `reissue_before` | Explicitly invalidate all pending attempts and issue replacements in the original order before sending. Replacements target the new version. |
| `reissue_late` | Send up to three old-version responses. Invalidate all outstanding attempts before acceptance, including the selected transfers. Charge those bytes and reissue in original order for a future window. |

Reissue requires separate permission to request the new version. A version change that revokes the old release rules out the fixed policy for that caller. This study grants no automatic upgrade right. The early and late variants bracket two chosen event orders. Intermediate cutovers, overlap, authorized cross-version reuse, retries, changing costs and new resource limits need their own model.

## Exact queue and accounting checks

Let aₜ denote new demand in window t and Qₜ the pending count after it. Start at Q₀ = 0. Define cₜ = 0 on late invalidation windows and cₜ = 3 otherwise. The selected requests can consume bytes even when cₜ = 0. The number delivered is min(Qₜ₋₁ + aₜ, cₜ).

The exact recurrence is Qₜ = max(0, Qₜ₋₁ + aₜ − cₜ). Unrolling it gives

\[
Q_t=\max_{0\le u\le t}\sum_{j=u+1}^t (a_j-c_j).
\]

The empty suffix contributes zero. The implementation compares the explicit queue at every window with this formula. If an arrival is in position r after joining, its completion occurs at the first window where cumulative effective slots from its arrival reach r. No later arrival can pass it. A job whose rank is never reached remains pending and contributes no completed-latency sample.

The following totals hold at every prefix of T windows.

- Original demands equal accepted deliveries plus pending demands.
- Attempts issued equal invalidated attempts plus accepted deliveries plus pending demands.
- Charged response bytes equal 263,119 times the sum of accepted and discarded transfers.
- Charged bytes plus unused allowance equal 789,357 × T. No window exceeds its own allowance.

A queued attempt can be invalidated repeatedly without ever consuming transfer bytes. Invalidated attempts and discarded transfers therefore have different denominators.

## Conditional backlog and delay bounds

For every interval of n windows assume arrivals are bounded by σ + ρn and the count of effective service outages by η + fn. Use η = f = 0 if a policy does not lose service slots. Each nonempty suffix has at least 3(n − η − fn) effective slots. Substitution in the exact expression yields a conservative horizon-wide upper bound

\[
U_T=\left\lfloor\sigma+3\eta+T\max(0,\rho-3(1-f))\right\rfloor.
\]

When ρ ≤ 3(1 − f), this upper bound is independent of T if the same envelopes continue to hold. A large upper envelope alone does not prove overload. The separate lower bound Qₜ ≥ total arrivals through t minus total effective slots through t can establish unavoidable backlog.

For f < 1 and at least one arrival, let M be the largest arrival count in one window. No initial queue rank exceeds U_T + M. Therefore D = ceil((U_T + M + 3η) / (3(1 − f))) inclusive windows suffice whenever that many windows remain under the verified envelopes. The checker tests every eligible start. This conditional bound gives no guarantee for requests arriving too near the finite horizon. The checker uses rational arithmetic. Its scope is at most 256 windows and 4,096 initial requests.

## Illustrative outcomes

The periodic scenarios have 24 windows with cutovers in windows 2, 6, 10, 14, 18 and 22. Late invalidation has f = 1/4 and η = 3/4. Constant rates have σ = 0 and ρ equal to the arrival count. The burst profile repeats 6, 0, 2, 0 with σ = 4 and ρ = 2. Every entry is calculated.

| Arrivals | Policy | Delivered / demand | Old pin delivered | Peak pending | End pending | Invalidated attempts | Discarded transfers |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 per window | Fixed | 48 / 48 | 12 | 0 | 0 | 0 | 0 |
| 2 per window | Before | 48 / 48 | 0 | 0 | 0 | 12 | 0 |
| 2 per window | Late | 48 / 48 | 0 | 2 | 0 | 12 | 12 |
| 3 per window | Fixed | 72 / 72 | 18 | 0 | 0 | 0 | 0 |
| 3 per window | Before | 72 / 72 | 0 | 0 | 0 | 18 | 0 |
| 3 per window | Late | 54 / 72 | 0 | 18 | 18 | 63 | 18 |
| 4 per window | Fixed | 72 / 96 | 59 | 24 | 24 | 0 | 0 |
| 4 per window | Before | 72 / 96 | 0 | 24 | 24 | 90 | 0 |
| 4 per window | Late | 54 / 96 | 0 | 42 | 42 | 135 | 18 |
| Bursts | Fixed | 48 / 48 | 18 | 3 | 0 | 0 | 0 |
| Bursts | Before | 48 / 48 | 0 | 3 | 0 | 18 | 0 |
| Bursts | Late | 48 / 48 | 0 | 3 | 0 | 18 | 18 |

At three arrivals per window, six late cutovers discard 4,736,142 response bytes. The exact end backlog is 18, within the envelope bound of 20. At two arrivals per window the late case reaches two pending, matching the bound, and drains by the horizon. Its maximum completed delay was two inclusive windows and the certified upper bound was three.

A separate edge case changes version in every window with one new demand per window. The late rule delivers zero of 24. It invalidates 300 attempts but discards only 69 transfers. All 24 original requests remain pending. No completed latency exists. The fixed policy delivers all 24 under their old pins, and early authorized replacement delivers all 24 against the new pins under the cost assumptions above.

A practical next check is to record when a cutover becomes known relative to reservation, transmission and acceptance. Estimate the share of bytes reusable after an authorized replacement, measure the oldest pending demand and retain original arrival priority. The deterministic result supplies no empirical arrival rate, WAN latency, availability guarantee or live admission policy.
