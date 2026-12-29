# Conditional time to a checked transaction receipt

This offline calculation ends when every named recipient has checked one local receipt for the same transaction and inclusion block. Each receipt describes its own observed view. Simultaneous validity, future retention, execution authority and model installation require separate evidence.

The calculation uses integer analysis ticks. The sample has synthetic inputs. No deployment parameter is estimated. The script reads no ledger and issues no consensus decision.

## Native observation boundary

The development policy in `config/pon/devnet-v1.json` requires six successors and a cumulative work increment of at least six times the inclusion block's required work. The increment excludes the inclusion block. Both conditions must hold on the same active ancestry.

The relevant implementations are `Node::confirmations` in `trnm-pon-node/src/store.rs` and the growth backend in `src/store/growth/confirmation.rs`. A successful read must bind the transaction to its block, check the active view and satisfy the backend's consistency and availability requirements. The caller has to validate the returned context and results. A receipt arriving at the client precedes the end of that check.

On each read the time predicate covers **every non-genesis header** of the observed ancestry. For header timestamps in seconds, the least nonnegative caller second satisfying this particular predicate is

    max(0, max(header_seconds) - 120)

Equality is sufficient for the predicate. The helper `clock_floor` assumes the entire ancestry has been supplied. An extension requires checking the new view. The 120-second tolerance gives no cross-host clock error bound or waiting-time guarantee. A deferred clock check can leave a query without a usable receipt.

## Conditions and proof

Choose a service obligation start, a transaction, an inclusion block of required work w and a nonempty set of recipients. Require the following to hold together for the full observation window.

1. The transaction reaches a fully serviceable inclusion block within I ticks, including any queue before selection.
2. From that point, N(t) and W(t) lower-bound the number and total required work of ready successors on the **same retained prefix**. Both curves are nondecreasing. The first covered tick satisfying N(t) ≥ 6 and W(t) ≥ 6w is G.
3. On each recipient v, the prefix and its complete dependencies can be served. Preparation P and time eligibility wait E can start together at the common ready-prefix milestone. The remaining work A covers all dependent validation, durable installation, recovery and selection required for an eligible active view. If the clock blocks an operation, charge that operation after the wait. Shared resources must sustain all quoted bounds concurrently.
4. The view remains usable through a successful query. Within F ticks an eligible poll starts, the response arrives within R more ticks, and the caller finishes review within C further ticks. Include contention, batching, retries, deadlines and any trigger needed for polling in these guarantees. A completed but stale or cancelled read cannot discharge an obligation.
5. All durations have a justified common time basis. The clock predicate continues to hold on every view actually read. The valid active prefix on each recipient still satisfies both progress thresholds at the read.

A sufficient delay bound in these units is

    I + G + max over recipients v of (max(Pv, Ev) + Av + Fv + Rv + Cv).

By the first two conditions, a single prefix satisfies both successor gates by tick I + G. Preparation and time eligibility complete within the larger of their bounds. Add the remaining ordered stages on each recipient, then take the latest completion. If a complete delivery bound already includes some stages, charge those stages only once. Unknown selection, progress, recipient service or clock coverage leaves the upper bound unresolved.

This implication depends on the stated hypotheses. The supplied booleans declare assumptions. They provide no assurance that a deployment satisfies them. Separate recipient reads can finish at different times. No claim about production service or finality follows from these calculations.

## Reproduce

Use Python 3.11 or later with only the standard library.

    python3 -B confirmation_delay.py example.json
    python3 -B -m unittest -v test_confirmation_delay

The sample uses w = 3. At tick 3 the count reaches six but the work is only 16. Both gates hold at tick 4. The two local durations are 11 and 13, so the conditional result is 2 + 4 + 13 = 19 ticks.

Each list index in the example is one elapsed tick after the inclusion milestone, starting at zero. Lower curves cover only that supplied horizon. An unknown curve or duration uses JSON null. A missing crossing or an unmet premise also returns null for the delay. Omitting a required field is a format error. A recipient stage named `review` measures the final caller check separately from `rpc`.

The finite tests cover 1,536 abstract successor sequences, 2,187 ancestry timestamp lists and 512 combinations of two clock waits and poll phases. They check arithmetic and ordering. They do not assert that arbitrary synthetic sequences can be produced by native block construction.
