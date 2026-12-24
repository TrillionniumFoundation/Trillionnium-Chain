# Generation SQLite owner v5: initialization and first append on one connection

This additive profile joins the existing native initialization branch to the
frozen v3 held transaction owner. One opaque call creates an original-format
journal at an absent or physically empty path, retains the actual SQLite
connection, admits the first raw Event through the original replay rules,
performs the write and full readbacks, closes the connection, and publishes the
actual generated journal identity and durable head.

The entry is a raw Event owner for a fresh journal. The original public
`prepare` funding observation and owner-claim callbacks, public operation
`make` closures, `Update::Replay`, recovery authorization, recursive parent
creation, full Node integration, Rust retirement and production activation
remain separate work. The parent directory must already exist. Existing
nonempty journals continue to use the existing profiles.

## Actual connection ownership

The native path has six stages:

1. The new HIA coordinator validates the `GPO5` envelope and retains its exact
   input in private storage. It constructs the existing initializer's
   configuration-and-path request.
2. The unchanged initializer checks the real path, opens with
   `READWRITE | CREATE | NOFOLLOW`, configures the five-second busy timeout,
   `trusted_schema=OFF` and `synchronous=FULL`, creates the original STRICT
   schema and a real `randomblob(32)` identity, commits initialization, and
   checks the original schema, empty metadata and WAL policy.
3. The new HIA initializer adapter recognizes the successful final FINALIZE
   and pending CLOSE. It retains that actual provider-owned database handle
   and generated identity in private state instead of issuing CLOSE. The
   retained initializer entry is an exact source-bound alias; no existing
   initializer source is edited.
4. The coordinator constructs the original `GPO3` envelope internally from
   the retained configuration, original Event/path bytes and the actual
   generated journal identity. The new snapshot adapter validates the private
   initialization state and adopts that same connection before issuing
   `BEGIN IMMEDIATE`. It then delegates to the unchanged held-snapshot
   function.
5. The frozen v3 owner and append object perform complete state replay, Event
   admission, append/CAS, exact precommit readback, write COMMIT, and complete
   postcommit prefix/suffix replay. The final snapshot closes the connection.
6. After provider cleanup confirms that no live handles remain, the carrier
   publishes the generated identity and head as one output.

Initialization commits before the first Event transaction. A nonzero return
after that point can leave a durable empty or appended journal. This ABI does
not promise all-or-nothing deletion of a newly initialized file. A caller must
retain its intended path and use the original recovery/ownership policy before
retrying; this component does not authorize such a retry.

The C17 carrier owns allocation, exact byte transport, bounded continuation
dispatch, actual return-code transport, cleanup and final copying. All event,
SQL, identity, configuration, handle-adoption and acceptance decisions remain
in native HIA. There is no externally supplied journal identity, handle, state,
provider response, acceptance bit or callback. The same provider instance owns
both initialization and append. The carrier cannot dispatch an OPEN during the
held snapshot/append stage.

## Public ABI

The single exported function is:

```c
uint64_t trnm_generation_sqlite_owner_v5(
    const unsigned char *input, uint64_t input_length,
    unsigned char *output, uint64_t output_capacity);
```

The input uses the new `GPO5` namespace:

| Offset | Bytes | Meaning |
| ---: | ---: | --- |
| 0 | 4 | ASCII `GPO5` |
| 4 | 100 | Original Borsh `ConfigurationV2` bytes |
| 104 | 4 | Event byte length, little endian |
| 108 | 4 | Path byte length, little endian |
| 112 | Event length | Exact original Event payload |
| 112 + Event length | Path length | NUL-free pathname bytes |

Event length is 1 through 16,384 bytes; path length is 1 through 512 bytes.
The configuration retains the original record bound of 1 through 4,096.
The total input is exactly 112 + Event length + path length, at most 17,008
bytes. These are the existing native component bounds, not a claim of full
original capacity equivalence.

Success returns zero and writes exactly 72 bytes:

| Offset | Bytes | Meaning |
| ---: | ---: | --- |
| 0 | 32 | Actual generated journal identity |
| 32 | 8 | Committed sequence, little endian |
| 40 | 32 | Committed event root |

The input and output suffix are preserved. Every nonzero result leaves the
entire caller output unchanged. Status 100 is admission refusal before successful
initialization, 102 denotes an insufficient output buffer, 104 denotes allocation
failure, 107 denotes a mechanical refusal before the initializer's COMMIT
boundary, and 106 retains the durable-initialization/write uncertainty boundary.
A successful result requires the unchanged owner final state and a successful
provider reset reporting no remaining handles.

Private state uses separate 64 KiB outer and original-owner states, the original
1 MiB snapshot/replay storage, 8 KiB initializer state/scratch and original
1,328-byte leaf scratch. The initializer's retained phase 25 is private to this
profile. The old initializer and all v2/v3/v4 sources remain unchanged.

## Source and machine binding

`binding.py` checks the complete unchanged initializer SHA and the exact
initializer entry body, allowing only the alias name `gvi_initialize`.
It retains the existing v4 and v3 source bindings and checks the four new
component include declarations against `component-fragment.json`.

`build.py` compiles five native images: the new stage coordinator, new
initializer adapter, original v3 owner, new held-initialization snapshot adapter
and original v3 append object. Every transitive source independently passes Core
admission. Only `f0` is rebound to each private linked symbol; the code-section
bytes must be unchanged after symbol localization. The final shared object
exports only the public v5 entry.

The provider and ABI witness are the original pinned native HIA objects around
the exact third-party SQLite amalgamation. Final machine bodies and their direct
SQLite call targets are independently checked. Source bytes, compiler/tool
identities and provider objects are captured and checked after the link. The
normal and observed artifacts have separate build receipts. The observed
artifact reuses the original observer unchanged; the plain artifact has no
observer input.

## Normal component acceptance

Run the normal check with the pinned compiler and Rust environment already
configured:

```bash
python3 -B -m hia.platform.generation_sqlite_owner_v5.qualify \
  --output /absolute/fresh/output
```

The default checks both Direct and Selfhost. `--backend direct` or
`--backend selfhost` selects one backend and is explicitly recorded in the
result.

The default builds a fresh provider. An explicit `--provider /absolute/build`
can consume an already built provider after the unchanged complete source and
machine checker passes again. Its build-receipt hash and retained origin are
recorded, and it is checked again after all executions. There is no automatic
fallback from a failed provider build.

A corresponding unittest invokes both:

```bash
python3 -B -m unittest \
  hia.tests.test_settlement_generation_sqlite_owner_v5 -v
```

For each backend, the check builds a plain and an observed artifact, initializes
an absent database and a physically empty file respectively, and appends
authentic first Prepare Event bytes produced by the unchanged original Rust
writer. It compares the exact physical configuration, generated identity,
sequence, Event bytes and root; verifies input/output guards; and cold-reopens
each native journal with the unchanged original Rust API.

The observed provider transcript must contain exactly one successful OPEN
during initialization and exactly one successful CLOSE after final replay, with
the held snapshot, append, precommit, COMMIT and final replay stages present.
Every provider reply is actual; no reply, state or result substitution is used.

The check then copies each fully closed native journal into a private original
Rust oracle directory. The unchanged original public `prepare` recognizes and
replays the same first Event, and the original public `begin` and `bind_job`
continue it to three Events using the identical retained journal identity. This
compares native durable state with actual original operations rather than only
a format reimplementation.

`normal.json` records the exact backends, image hashes, actual traces, source
before/after hashes and comparison results. Failed runs retain their receipt,
traceback and available process output. Execution evidence must identify the
exact source and artifact tested; this document alone does not qualify a build.

This check is deliberately scoped to normal initialization and the first
accepted Event. It does not rerun the frozen complete qualification corpus,
validate the entire invalid-value/failure domain, establish allocator/panic or
service-budget equivalence, expand old native capacity bounds, or qualify
other targets. The historical full-source qualification, whole-chain migration
and all production/retirement gates remain independently required.
