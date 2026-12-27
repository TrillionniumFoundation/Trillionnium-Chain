# Ordered single-model service plan

The public archive and previously evaluated results, including large transfer losses, are known. Reproduce the same five grouped holdouts, main A, B and consumer and cross-revision transfer. Reuse their previously locked 5,400-step single and 120-step pooled controls, with no optimization or sampling. Directional comparisons remain descriptive. The upstream E3 verifier receives no streamed prediction and no altered acceptance condition.

## Fixed workloads

Use the exact archive order inside each file. Keep the five holdouts separate. Perform one physical service campaign over their successive file contexts, then main A, B, consumer and transfer. Every file has a unique logical context. Deliver each accepted offset once. Repeat an ordinary read after every 32nd new row, one read of the previous generation after each transition boundary and two reads on each planned reopen. Apply the same duplicate schedule to every arm. Close and reopen after each 512 new rows and once at the end, including a complete independent ledger replay each time. The two duplicate reads on each reopen cover the campaign's first and most recently accepted rows.

Each new receipt requires the original deterministic model_contract.infer call, a transaction and one committed state and receipt update. The single unchanged predictor is the matched 5,400-step arm. On the alternating schedule use it on offsets 0 through 7 and the pooled model on 8 through 15, then repeat. Generation is floor(offset/8). Never reuse the earlier generation identifier when a model returns. Prior receipts retain their original output and generation.

## Arms in declared order

1. Stationary ordinary inference.
2. Stationary cumulative class scores.
3. Stationary cumulative scores with a persisted cumulative input vector.
4. Alternating ordinary inference.
5. Alternating cumulative class scores with reset at each switch.
6. Alternating cumulative scores with full prior feature reads and new-model projection at a switch.
7. Alternating cumulative scores with a persisted cumulative input vector and one new-model projection at a switch.

Use SQLite WAL and FULL synchronous, one process per measured arm and a clean local database per process. Keep all receipts and the exact signed input bytes. Apply ordinary full verification on every reopen even for the faster migration candidate. Every arm also verifies the previous committed response on an exact duplicate and makes no new state change. Keep two complete cycles, once forward and once in reverse order. Report wall and process CPU, logical reads and writes, peak process resident memory, database file and WAL sizes at the declared close checkpoints. No time threshold or deployment recommendation is inferred. Commit and readback costs are local. There is no physical power-loss or remote delivery test.

## Scope and metrics

Primary engineering comparison is alternating full migration by reread versus migration by cumulative input. Require exact output identity per task and a complete verified raw history. Report selection and measurement costs separately. Keep the stationary with and without vector arms as an overhead comparison, and the raw matched predictor as the main single-model control. No arm may discard a row, failed attempt or replay from its proper denominator.

Check equal-file macro accuracy with the same 150 held files and with each of the three main panels and transfer separately. Count improvements and regressions per file with ties retained. For stationary matched inference compute the accuracy curve with 0, 1, 2, 4, 8, 16, 32, 64, 128 prior rows and unlimited prior rows. Report first answers separately, show file retention by length and charge the same current input in every condition. Every point is descriptive. No hindsight window is eligible to replace the previous policy.

The additive state rule requires a fixed input representation, exact linear class scores, preserved ordering, and trusted atomic application state. Evaluate eligibility using original stateless checks only. No settlement, deployment, external traffic or production migration is involved.
