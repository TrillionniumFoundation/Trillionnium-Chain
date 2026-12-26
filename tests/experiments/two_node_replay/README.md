# Local two-node PoN replay

Run from the project root on Linux with Python 3, the repository Rust toolchain
and normal Cargo build prerequisites. The result directory must be new.
The default runs five repetitions in alternating batch order.

```sh
python3 tests/experiments/two_node_replay/run.py --runs 5 --out replay-results
```

Add `--offline` when the locked dependencies are already cached. A preconfigured
`CARGO_TARGET_DIR` can reuse compiler output. Otherwise the target directory is
temporary. The runner requests locked Cargo test-profile libraries with
`--no-run` and links the observer separately. It does not run or certify the
integration test suites. The crate sources and Cargo lockfile stay unchanged.

Each batch size (1, 16, 64 or 256) gets two fresh SQLite owners in one process.
The producer signs transfers using public development fixtures, makes ten
transaction blocks and six empty confirmation blocks, admits and activates
each block. The follower decodes the serialized packet, applies full native
admission, activates it and checks every transaction at six successors.
The run checks confirmation depth, transaction identity, block identity,
absence of execution authority and finality, and equality of full active
state after reopening the follower. A failed check stops the run.

Each CSV records 64 block observations. The summary keeps the measured
wall-clock rate separate from the logical rate at ten seconds per block.
The interval includes signing, proof generation, both ledgers, packet encoding
and decoding, and the six-block tail. Setup and final reopen are outside it.
For 256 transfers per populated block, 2,560 confirmations over 160 logical
seconds yield 16 transactions per logical second with the tail included.
Inputs repeat across runs. Count them within each run only.

This local observation uses maintenance work and memory transfer. It excludes
network latency, competing miners, independent operators, model evaluation
and durable power-loss testing. No public throughput or activation is inferred.
