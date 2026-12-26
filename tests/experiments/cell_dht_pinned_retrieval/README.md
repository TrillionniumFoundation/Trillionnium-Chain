# Loopback retrieval of two pinned Cell versions

This experiment composes public M09 APIs from Trillionnium-Chain commit
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. The Rust code runs in a
standalone example against unchanged libraries. Six rounds run entirely on
one host. Every network destination is an explicitly permitted
`127.0.0.1` port. The two Python UDP responders are fixtures. The three
Rust TCP seeds and all Rust consumers use real Cell stores and peer code.

**Finding.** A caller with owner-supplied metadata and an allowed endpoint
pool can use bounded two-hop BEP5 queries to select the appropriate TCP
seed, verify BEP52 metadata and payload against local pins, reuse common
chunks on a version change, and re-read both versions offline. The caller
in this directory provides the orchestration. The measured sequence does
not establish a production DHT service, issuer identity or execution rights.

## Existing native boundaries

Paths below are relative to `trillionnium/crates/trnm-data-availability/`.

- `src/cell/bep52.rs` lines 28–50, 69–109 and 158–184 parse a single
  `btmh` topic and match its full infohash to an independently chosen
  manifest and context. This profile uses 16 KiB pieces.
- `src/cell/bep52_peer/dht.rs` lines 39–110 implement a read-only BEP5
  query using the first 20 infohash bytes. The separate opt-in
  `src/cell/bep52_peer/dht/lookup.rs` lines 1–17 and 116–156 expose
  bounded traversal. It returns candidate addresses. The explicit policy
  must already include each permitted destination, including its port.
  Discovery and transfers share an absolute deadline and an API maximum
  of eight UDP plus TCP attempts in total. The optional lookup extends
  the one-hop helper documented in `CELL_BEP52_PEER_V1.md`. It does
  not maintain a routing table, announce providers or initiate TCP.
- `src/cell/bep52_peer.rs` lines 391–415, 479–565 and 589–638 take a
  caller-supplied endpoint slice, check TCV2 membership, exchange metadata
  and require the full infohash and exact canonical info bytes.
  `src/cell/version_content.rs` lines 242–254 and 278–313 expose owner
  pinning and complete actual-content verification. The separate V2
  release caller at `src/cell/bep52_peer/release.rs` lines 234–250
  also accepts explicit peers.
- The signed rendezvous implementation in `src/cell/discovery/pq/auth.rs`
  has its own discovery and download path. The CPV4 verifier in
  `src/cell/pq/content.rs` lines 145–239 separately checks the owner's
  key, statement, time, withdrawal, signature and actual bytes.
  `examples/cell_signed_sealed_pipeline_v1.rs` lines 168–206 and 378–503
  demonstrate native transfer with separately established owner pins and
  a directly supplied loopback address. The example uses no DHT routing.
  A search of the Rust crates found calls to
  `lookup_cell_bep52_dht_peers` only in lookup tests at this revision.

`native-tests.json` retains eleven exact test results from a separate
serial M09 library run and its overall result (941 passed). Those tests
establish component behavior. They were not counted as retrieval rounds.

## Experiment and results

1. `fixture.py` creates two deterministic synthetic releases from the
   project's TCV1/TCV2 vector formats, with a shared 16,401-byte
   environment and 32,769-byte base files differing after their first
   16,384 bytes. It computes manifests, both complete pins and the magnets
   independently of the Rust peer. Each consumer gets the requested
   release metadata, owner pins, generations, context and magnets out of
   band. No payload is sent to consumers over this control channel.
2. Each of three TCP seed processes prepares only its assigned file in a
   separate SQLite CAS. The client is given an unordered permission set
   containing five ports and the address of UDP bootstrap 1. Only the
   fixture knows which TCP port serves which topic. Bootstrap 1 points to
   UDP 2, which returns the selected compact TCP address. Each missing
   file uses two queries followed by one TCP fetch. Cache hits skip
   discovery. This controlled endpoint pool measures routing and transfer,
   with no claim about finding previously unknown public endpoints.
3. Each requested version gets one fresh, six-attempt V1 session with a
   ten-second absolute deadline. Both UDP lookups and TCP fetches consume
   it. A separate one-scan content budget shares that deadline. Each client
   exits after its complete TCV2 check. The next client opens the same
   receiver CAS. Version order alternates AB and BA over six fresh CASes.
4. All three seeds exit. The runner closes both UDP responders, removes
   the seed directories and runs two fresh client processes without any
   network configuration, one for each version.

All six rounds produced the following per-request counts. Bytes are
application socket bytes observed at the receiver. They include protocol
messages and exclude IP, TCP and UDP headers, control pipes and local I/O.

| Phase | Full scans | New payload B | Cached chunks | UDP / TCP attempts | RX / TX B |
|---|---:|---:|---:|---:|---:|
| First requested version | 1 | 49,170 | 0 of 5 | 4 / 2 | 50,293 / 795 |
| Other version after reopening | 1 | 16,385 | 3 of 5 | 2 / 1 | 16,940 / 389 |
| Each offline reopen | 1 | 0 | 5 of 5 | 0 / 0 | 0 / 0 |

Each version scan rechecks 49,170 bytes across five chunks. Switching
reuses exactly 32,785 bytes by fixture design. Each final CAS contains
three manifests and seven distinct chunks. All 12 live and 12 offline
version checks completed. The full run downloaded 393,330 payload bytes,
received 403,398 socket bytes and sent 7,104. One missing member used
two 108-byte queries and replies of 109 and 90 bytes. The independent
checker reconciles both network directions against the other endpoints.
The seed charges one extra read attempt for a clean EOF in
`bep52_peer.rs` lines 317–326 and 785–790. It consumes no socket bytes.

With a two-hop lookup and one connection per distinct missing member,
three such members would require nine attempts. That exceeds the V1
session ceiling of eight. This is a bound for this caller's serial recipe.
Larger releases need a separately budgeted plan, e.g. reuse a previously
selected endpoint where valid or provide explicit peers to the release API.
This experiment gives no WAN throughput estimate. The recorded time includes
local CAS work and is sensitive to host contention.

## Recheck and reproduce

In this directory use Python 3.10+ and only the standard library to inspect
the recorded results. The optional second command checks the exact earlier
serial log if available.

```sh
python3 -B verify.py
python3 -B verify.py --serial-log /path/to/lib_serial.log
```

The verifier rebuilds the fixture, checks version and magnet identities,
follows each two-hop response to the observed supplying peer, reconstructs
cache inventory and reconciles the socket counters. It checks the native
source identities if placed under `tests/experiments/` in a full checkout.
The checker does not rerun the peer protocol or authenticate a log producer.

For a fresh run, use a full matching checkout, Rust 1.95.0, Cargo with
the locked dependencies already cached, and a Linux host allowing loopback
TCP and UDP. The runner copies the source into a temporary directory and
uses one Cargo build job with `--locked --offline`. It refuses to overwrite
the output file.

```sh
python3 -B run.py --out replay.json
python3 -B verify.py replay.json
```

The recorded run reused the existing baseline release library from
`cell_contention_profiles` and linked only this external probe with
`rustc`. This is the measured build path. The normal Cargo build path is
provided for machines without those exact retained artifacts.

```sh
python3 -B run.py --cached-target /path/to/retained-target --out retained.json
python3 -B verify.py retained.json
```

The retained target must have `tmp/libm09_0.rlib` and its matching
`release/deps` directory. Source and build identifiers are in
`observations.json`. Ephemeral ports and elapsed times vary across runs.

The experiment uses synthetic bytes and caller-trusted pins. It does not
exercise CPV4 signatures, authenticated rendezvous, live revocation, TCA3
retention, crash recovery, tensor loading, Hepta inference or FinalUse.
It measures normal interoperability under this fixed workload.

## Repeatability

A [second six-round series](repeat.json) used the same release libraries.
Run `python3 -B verify.py repeat.json` here. The total payload, TCP and UDP
counts, scanned bytes, and application byte counts matched the first series.
Median first and second fetch times were 20.588 and 17.012 ms in the repeat.
Variation between runs is large on this shared host. Use the byte and
completion results for this workload, without extrapolating elapsed times.
