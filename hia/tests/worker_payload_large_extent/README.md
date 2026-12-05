# Worker static payload digest at the assigned-capture scale

This is a boundary-only test for the checked Rust interface and the exact
published Linux x86-64 Selfhost archive. It does not start a worker, an
adapter, or a network service, and it does not submit a result. The frozen
source and original Cargo lock are copied to a fresh disposable directory.

The existing adapter limit is 8,388,608 bytes of **combined stdout and
stderr**, not an argument or decoded payload limit. The verifier's default
4,000-character limit is separate. A deterministic local fixture with an
18-byte JSON envelope and 15 bytes of stderr would decode 8,388,575 bytes of
ASCII. This test uses that decoded size, its neighbors, and 8,388,608 bytes
as an isolated arithmetic control. It does not establish that assigned
admits or hashes any of those inputs. The assigned route remains Rust.

Use the pinned Rust 1.95.0 GNU toolchain and a Cargo cache containing the
original locked workspace dependencies. The checkout must contain commit
`4922b9cc847bf82704a73d5dac3ebf57e7940023`. Run:

```sh
bash hia/tests/worker_payload_large_extent/check.sh "$CHAIN_CHECKOUT" "$FRESH_OUTPUT"
```

The default interface must have no selected native provider. The explicit
Selfhost build must match all four independently precomputed SHA-256
values without modifying its borrowed input. A pass here is not evidence
about adapter collection, descendant cleanup, verification, or the
4-second service gate.
