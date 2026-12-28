# Local BEP52 and TCJ1 functional replay

Run from an approved development checkout on Linux with Python 3.11 or later,
Bubblewrap, unprivileged network namespaces and a populated Cargo cache.
Use a fresh target directory. No external peers or model files are needed.

```sh
bash scripts/project-preflight.sh
export CARGO_TARGET_DIR="$(mktemp -d)"
cargo +1.96.0 build --offline --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-data-availability --example cell_local_swarm
python3 -ISB scripts/cell_transition/replay_local_swarm.py \
  "$CARGO_TARGET_DIR/debug/examples/cell_local_swarm"
```

Use only the [local driver](replay_local_swarm.py) with its
[matching test binary](../../trillionnium/crates/trnm-data-availability/examples/cell_local_swarm.rs).
The driver creates a fresh network namespace. The helper roles bind and
connect only to IPv4 loopback. Run the supplied public fixtures only.
A missing dependency or namespace is an error.

Each version has four synthetic members of 32,769 bytes. Two providers
retain each member. No individual provider has a complete version. The
preparer exits before serving begins. One receiver checks every member
through the native BEP52 API, verifies the complete plan and TCV2, then
hands the verified bytes to TCJ1. The driver checks that a retained reader,
a transfer in progress and a fresh cold reader can still use A across the
switch to B. B needs three new chunks. After all providers exit, TCJ1
appends revision 3 for A using the receiver's read-only cache. The driver
also starts each possible two-provider roster and fetches A and B into
separate empty caches.

A successful JSON summary contains eleven reads, with revisions 1, 2, 3
selecting versions 0, 1, 0.
The receipts measure local socket bytes excluding TCP/IP overhead.
The fixture uses fixed mappings, process-local roles and independently
pinned test commitments. It grants no authority or real execution.
Discovery, operator independence, long-term availability and service
quality remain outside this test.
