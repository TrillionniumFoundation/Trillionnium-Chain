# Two-process native ledger pipeline observation

This experiment compares waiting after every block with a bounded four-block
window. Each run starts two processes on the same Linux host, two SQLite
directories and one fresh TCP loopback connection. The producer signs native
development transactions, produces real W1 packets, admits them, activates
them, and sends a four-byte big-endian size and the encoded block. The receiver
uses the original decoder, admission, activation and confirmation methods.
Its 40-byte reply carries the active block ID and cumulative confirmation count.
Every reply is checked. The receiver exits and both databases are reopened.
The producer then compares height, block identifier and full state.

This temporary framing allows a controlled transport experiment. It bypasses
normal peer discovery, session authentication, normal client activation and
external administration. It is not a deployable peer protocol. A receipt for
height h must cover exactly max(0, h − 6) populated blocks. The native observer
checks all transaction and inclusion identifiers, distinctness, depth, and
absence of reorganization, finality or execution authority.

## Reproduce

Use the same [prerequisites and build recipe](../two_node_replay/README.md)
as the in-memory observer. Work from the project root. The first two commands
check the retained data using Python alone. Use a new directory for a fresh
run. Omit --offline if the locked dependencies must be downloaded.

```sh
d=tests/experiments/two_process_pipeline
python3 -B "$d"/run.py --verify --out "$d"/observations
python3 -B "$d"/test_records.py
CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0 python3 -B "$d"/run.py --offline --out fresh-pipeline
python3 -B "$d"/run.py --verify --out fresh-pipeline
```

The runner requests the original Cargo test-profile libraries and links an
optimized Rust observer. Neither the node crates nor the lockfile change.
The retained run used Rust 1.95.0, shared CPU, tmpfs and Cargo test-profile
libraries. Cargo labels this profile unoptimized in the overall build log.
The [workspace manifest](../../../trillionnium/Cargo.toml) also defines package
overrides, including levels 3 for the node and protocol and 1 for M06. The
retained result binds the observer binary and inputs, but lacks an individual
compiler receipt for each linked library. Use a fresh Cargo target directory
when comparing builds. Report each actual artifact profile separately. The SQLite boundary build reported its normal Cargo loader
directory set as incomplete and unqualified. This observation supplies no
native platform qualification.

## Results

All four treatments occupied each execution position twice over eight rounds.
Each treatment produced ten populated blocks and six empty successors. The 512
recorded block IDs and encoded lengths match their corresponding records from
[the previous in-memory run](../two_node_replay/observations/run-1.csv).
The observer counts confirmations once per ledger, never across repetitions.

| Transfers per populated block | Window 1 median | Window 4 median | Paired rate ratio median | Faster | Logical rate including tail |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 460.39 | 758.68 | 1.492 | 8/8 | 4 |
| 256 | 983.41 | 1451.57 | 1.439 | 7/8 | 16 |

Median rates use confirmed transfers per elapsed wall second. The paired ratio
divides window 4 by window 1 within each round. Ratios ranged from 1.022 to
2.199 and 0.915 to 2.308, respectively. Observations depend on host load.
Each ledger advances 160 logical seconds, including six confirmation blocks.
The timed interval starts after connection and database setup and ends when
the producer reads the last reply. Exit, reopening and final comparison are
outside it. Timestamps refer to producer writes and producer reads, not the
time of receiver completion. The difference is not an RTT measurement.

The producer has one outstanding block at window 1 and at most four at
window 4. With window 4, producing and applying different heights can overlap.
Both parties still validate and commit in height order. One producer, repeated
payloads, compressed logical time and local transport exclude any conclusion
about production TPS, a WAN, demand quality or competing branches. Results
do not supersede the original independent client campaign.
