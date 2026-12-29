# Read-only discovery for a pinned BEP52 Storage V2 binding

This trial adds a typed lookup function in a disposable copy of the native
workspace. The original lookup accepts a `CellBep52BindingV1` with 16 KiB
pieces. The Storage V2 peer transport accepts a `CellBep52StorageBindingV2`
with an independently committed mapping from storage pieces to 16 KiB leaves.
The same file can have the same BEP52 pieces root in both profiles but
different infohashes because the piece length is part of the info dictionary.
Querying the small-piece topic can therefore select the wrong swarm for a
large-piece transfer.

## Reproduce

From a clean checkout with the reviewed native tree, run the following.

```sh
python3 -I -B formal/throughput-v1/storage_discovery_trial/replay.py
python3 -I -B formal/throughput-v1/storage_discovery_trial/replay.py --build
```

The first command runs the repository preflight, checks the native Git tree
and verifies the selected tracked bytes against HEAD. It applies both
zero-context patches in a temporary directory and checks the complete
result against the expected five file digests and all unchanged inputs.
The native tree is `30663bb31803fd1fe41c4e4a07c8b8626c3c54cd`. The driver
does not edit the checkout. The default repository location is inferred from
this directory. `--repo` can specify a different source checkout.
`--scratch` and `--build-parent` select existing parent directories for
the temporary sources and Cargo target. Both are removed after the run.

The second command also requires the project Rust toolchain with rustfmt,
Clippy, the locked dependencies available offline, and IPv4 loopback.
It checks formatting, resolves the 26 workspace members, runs four named
tests and checks the focused library and integration target with Clippy.
Cargo metadata, tests and Clippy use the original lockfile and offline mode.
The driver checks each expected test result so a filter that matches no tests
cannot count as a pass.

## What changes

`lookup_cell_bep52_storage_dht_peers_v2` consumes the actual Storage V2
binding. A private trait shares the original query construction, response
parsing, candidate ordering and endpoint policy with the V1 entry points.
Both V1 public signatures remain unchanged. The new function accepts no raw
topic or peer-supplied mapping. The caller still pins the manifest, context
and mapping and approves network scope. A query discloses the first 20
bytes of the selected infohash to each contacted UDP endpoint.

The lookup returns location hints only. The caller must separately approve a
TCP endpoint and explicitly call `fetch_cell_bep52_storage_v2` with the same
original session. The discovery and content operations share the deadline,
byte limits, message limits and combined UDP/TCP allowance. Successful
transfer still requires the complete native metadata and payload checks.

## What is exercised

- A new loopback integration test packs the same 89,123-byte fixture with
  16 KiB and 64 KiB pieces. It checks equal roots and distinct topic prefixes.
  A local UDP fixture checks the exact read-only query for the larger-piece
  topic. The test checks that lookup opens no TCP connection, approves the
  returned local peer, downloads both original storage pieces via native TCP,
  and reconciles the shared two-attempt budget and response bytes. Fixed node
  and transaction identifiers are confined to this deterministic fixture.
- Existing V1 coverage checks a two-hop lookup with endpoint admission.
  Existing Storage V2 tests check equal roots across storage sizes, and
  4 MiB logical pieces requested in 16 KiB leaves with two original cache rows.

All observations are from controlled local processes. These patches supply
no public DHT service, announcement mechanism, persistent routing table,
provider identity, independent custody, model selection, payment or execution
authority. The original library has no Storage V2 lookup entry point in the
reviewed tree. The trial does not establish public-network availability or
third-party client interoperability.

The original digest of `src/cell.rs` is recorded by
`config/pon/hash-use-contract-v1.json` and
`config/pon/pq128-source-correspondence-current-v2.json`. The trial leaves
those records and all native qualification inputs unchanged in the checkout.
Review their scope separately before considering any native adoption.
