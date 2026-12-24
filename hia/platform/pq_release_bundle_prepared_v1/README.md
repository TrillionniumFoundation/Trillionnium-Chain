# Private ML-DSA-65 prepared HIA primitives

This additive component implements actual reusable key preparation and cached
signature mathematics in HIA. It retains the original sources and the existing
root capacity. It does not replace the release authority or activate Node.

The two new programs are:

| Program | Responsibility | Core functions |
| --- | --- | ---: |
| `ml_dsa65_prepared_key_v1.hepta` | Prepare the pinned key, `tr`, `A_hat` and `t1_2d_hat` once | 48 |
| `ml_dsa65_cached_verify_v1.hepta` | Verify signatures using that immutable cache | 41 |

Each cache occupies 36,992 bytes and each signature workspace occupies 32,768
bytes. The verifier keeps the original signature decoding, polynomial transforms,
matrix multiplication, hint handling and final digest comparison. Its selected
function closure does not repeat the original key matrix expansion, public-key
hash or `t1` preparation. The private message packet retains its inherited
1 MiB extent contract; this is not an unbounded general verifier interface.

## Executed normal observations

The retained Selfhost and Direct executions each prepared 12 root-scoped slots
once, then compared 28 cached signature calls with 28 unchanged native verifier
calls over two reuse passes. Both executions passed. The observer retained all
cache payloads, exact messages, source and image identities, command output,
input and guard checks, workspace clearing and handle cleanup observations.

A separate comparison matched seven captured messages from the fresh complete
original Rust public API execution and their 12 signature inputs with the native
observations. This binds 48 cached release calls across the two backends. The
original Rust observer did not capture the rotation signing message, so no exact
original rotation-message comparison is claimed. The primitive observer itself
compares the old native verifier; it does not execute the Rust oracle.

See the [complete runtime evidence](../../qualification/ml-dsa65-prepared-v1/runtime-acc7/README.md).
The frozen [source design checkpoint](CACHE_DESIGN.md) describes the earlier
source-only stage. Its pending runtime statements belong to that checkpoint;
the linked build and execution receipts record the subsequent completed stage.
The design bytes remain frozen to preserve their recorded identity.

## Reproduction boundaries

`generate_ml_dsa65_prepared_v1.py --check` requires the exact original locked
`ml-dsa-0.1.1.crate` and the current matching HIA dependencies. `build_cache.py`
requires the pinned toolchain, frozen same-call builder and explicit backend.
Selfhost additionally requires the exact accepted native compiler. The builder
only builds primitives and records `PRIMITIVES_BUILT_NOT_EXECUTED`.

`observe_cache_normal.py` binds both actual candidate build products and the
unchanged old native build, including their recorded inputs, before running the
normal corpus. Its successful result is
`NORMAL_PRIMITIVE_COMPARISON_PASS`. Build receipts and execution receipts are
separate evidence.

## Remaining integration

The private owner must own each cache with the exact verifier/map slot and root
generation, prepare replacement caches before committing rotation, and release
the old caches only after the authority replacement. These lifecycle operations
are a separate integration increment. Ordinary acceptance and rotation's own
signature checks also need prepared-work integration before whole-owner work
equivalence can be accepted.

Internal native operation counters were not instrumented. Observed per-call
times do not qualify a service budget. Complete value-domain parity, allocation
and unwind behavior, full original crate tests, durable authority, Node
integration, cross-target support, package retirement and production activation
remain open.
