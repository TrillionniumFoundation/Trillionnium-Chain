# Fresh local BEP52 throughput observer

The original three source files are retained exactly, apart from appending
a separate test registration to the observer. The original fixed 48-row
8/32 MiB benchmark is unchanged. Historical observer receipts were not read,
imported or qualified, and their donor branches remain unmerged.

Run the bounded fresh test with:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --example parallel_throughput_observer
```

It constructs a new, valid synthetic 8 MiB dense tensor and complete release
metadata in temporary stores. Two real localhost TCP source peers and their
bounded delay proxies exercise windowed and two-source parallel modes with
source-budget enforcement on and off. Every selected observation requires
complete payload verification and exact source/proxy/client wire counters.
Persistent source owner connection and work counters are checked at shutdown.

This is a small loopback correctness check, not a 48-row benchmark result,
independent-host/WAN measurement, model quality evidence, deployment
qualification or production activation. The original source explicitly
keeps HOLD_NO_GO and production_activation=false.
