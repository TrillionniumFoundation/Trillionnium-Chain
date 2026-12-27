# What this comparison preserves

The public source is [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). Both arms use the same [isolated observer setup](../v10b_live_leases/setup_lease.py) and the same [external caller](../v10b_live_leases/generate_lease.py). Mode 1 counts progress and forwards the original history verifier. The alternate handle-leasing branch is inactive. No table, SQL statement, cache budget, callback location, transfer, target, clock, eligibility rule or confirmation rule changes across the pair.

## Build and storage boundaries

* The initial [compiler-only design](PLAN.md) stopped at the original SQLite layout fence. The [rejection receipt](rejected.json) preserves the two lines emitted by the build script and the partial stream digest. The wrapper diagnostics do not qualify. No Node measurement used them.
* The separate [Cargo design](CARGO.md) uses fresh single-job test builds and independent target directories. Cargo's package option is the sole configuration change. The build script in trnm-sqlite-io-boundary rejects external tool overrides and explicitly retains ordinary Cargo OPT_LEVEL and DEBUG. See [the build fence](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-sqlite-io-boundary/build.rs). Both new builds must publish the native layout witness and matching pinned source ID.
* [The witness verifier](engine_witness.py) retains the live Cargo cfg and environment verdict, checks all native companion archives and matches the C object inside the SQLite archive to the same object inside the Cargo rlib. A short separate program linked with the actual static archive enumerates SQLite's runtime version, source ID, threading and compile options. The changed C object, the Rust bindings and the Cargo build script belong to one treatment. A crate-level elapsed time cannot isolate the C compiler's contribution. SQLite's reported options do not enumerate every compiler transformation.
* [The owner test](owner.rs) starts a fresh process per build, uses the exact libraries from the corresponding Cargo stream, obtains the original NativeIoOwner, visits all seven private roots and opens each fixed native.sqlite path through its own lease. It selects WAL and FULL synchronization, commits one insert, rolls back a change, closes, reopens and checks the expected value, row count, integrity and handle state. This is a separate functional test of the optional owner boundary. The timed Node pair uses its own existing development storage API. The owner test does not convert those runs into production qualification.
* Temporary storage includes both targets and the ledgers on Linux tmpfs. Storage sampling covers the private parent directory while either timed launcher is active. The observed values are periodic samples, insufficient for a hard kernel-level limit. Durable assertions exercise close and reopen of live tmpfs data. No power-loss or physical disk qualification is implied.

## Receipt and time accounting

Every process builds the same initial history and checks the archived expected answers. The independent joining reader maintains authenticated state. Admission, activation and current state root validation, complete receipt bytes and reopen checks remain enabled. All branches compare the 52 non-time meter fields and arithmetic pool snapshots within their original bounds, including the two separate commits and the three history walks per live height. Replayed heights and generations must match. Agreement on height alone cannot pass these checks.

Each group of sixteen heights has ten 256-transfer blocks and six empty blocks. For a transfer batch originating at live step \(i\), every query must be pending at \(i+5\) and satisfy the original depth and work criteria at \(i+6\). Count a receipt once, at the receiver's completed verification and acknowledgement time \(F_{i+6}\). The denominator includes every transfer offered, including late ones. For a deadline \(D\) and planned inclusion time \(d_i\), the timely count is

\[
  256\sum_{i\bmod 16<10} [F_{i+6}-d_i\le D].
\]

Indices start at zero within the live section. The actual release view substitutes the producer's ready time for \(d_i\). The time interval for both rates starts at the first planned live release and ends at the last acknowledgement. Startup and final readback are recorded separately. In particular, the sixth successor consumes 0.96 s of a six-second budget at 160 ms spacing before queueing and service. A step deadline measured from the qualifying block's due time answers a different question. The observations are local development transfer confirmations and have no finality or execution authority.

[The separate cancellation probe](probe_engine.py) replays the small fixture outside the timing sample. At tips 22 and 23 it captures the actual confirmation progress callback sequence of the 256-query batch from height 17. It cancels at each observed callback in turn and retries against the same tip. Each retry must agree byte for byte with the original response. The next tip is queried afresh under the original checks. The successful live sample alone does not establish cancellation equivalence for arbitrary inputs or for unrelated writer paths.

## Timing sensitivity

[The interval script](release_box.py) tests a narrow conditional question separately from the measured outcome. Keep a given arm's observed per-step service times \(w_i\) fixed. Let \(P\) be completion of the initial prefix and \(r_i\) the release time. Define

\[
 F_{-1}=P,\qquad F_i=\max(F_{i-1},r_i)+w_i .
\]

The per-step service includes dispatch, both owner actions, state and receipt checks, handovers and acknowledgements. Its definition reconstructs every observed finish exactly. Expanding the recursion gives the maximum of \(P+\sum_{k=0}^{j}w_k\) and all \(r_i+\sum_{k=i}^{j}w_k\) for \(0\le i\le j\). Each term is monotone in the release vector and prefix completion. Therefore componentwise minima and maxima of the two observed vectors produce the earliest and latest possible finishes in the corresponding box. Both endpoint vectors preserve production order. With planned deadlines fixed, all timely-count extrema are attained at the corresponding common endpoint for a fixed service vector. Subtracting the two separate count ranges gives conservative net bounds. An individual origin guaranteed timely at the candidate's latest finish and late at the control's earliest finish is a guaranteed gain in this conditional model.

A finite check independently compares the recursion and explicit suffix formula at every corner of 648 small boxes with service choices, 2,048 traces in total. These are deterministic bounds for the measured service vectors. They do not hold when changed queueing, shared CPU contention, scheduling or timing changes those service vectors. No statistical interval or service guarantee follows. [The separate holdout plan](HOLDOUT.md) uses both short measurements and the long control as inputs to conditional hypotheses about the long treatment. It cannot be used as an independent predictor of absolute capacity.
