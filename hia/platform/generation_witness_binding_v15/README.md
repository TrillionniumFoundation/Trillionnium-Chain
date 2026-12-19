# Generation witness binding semantic core v15

This additive platform profile moves two bounded decisions into real HIA:

1. The canonical byte construction and SHA-512 identity used by the original
   `WitnessBinding::generation_v3`, including nonzero context, the original
   generation range, strict ML-DSA-65 SPKI framing, the two domain-separated
   SHA-256 key IDs, and identity separation.
2. The equality check between the bound writer key ID and the public key ID
   obtained from the actual signing-key owner, used by `WitnessClient::new`.

The actual `PqNativeVerifier` expansion, the owned signing key, independent
authority pins, transport ownership, and construction of a complete client
remain explicit retained boundaries. A successful result is public canonical
data or a pin comparison; it is not a verifier handle or an authorization token.
The existing original implementations and v11/v13/v14 owners remain unchanged.

## Original semantics

The canonical bytes are exactly:

```text
original 51-byte GENERATION_BINDING_DOMAIN
generation as BE64
context as 64 original bytes
witness SPKI as 1,974 original bytes
writer SPKI as 1,974 original bytes
```

The result is 4,071 bytes. Its generation, context, witness SPKI and writer SPKI
start at offsets 51, 59, 123 and 2,097. The binding ID is the full 64-byte SHA-512
digest. The original domain literal is derived from a captured, hash-checked
Rust source file; the signed binding namespace remains unchanged.

Each key ID is SHA-256 of the original 18-byte `TRNM/PoN/PQKey/v1\0` domain
followed by the strict 1,974-byte SPKI. The core uses the existing real HIA
`pf_key_id`, SHA-256 streaming and SHA-512 streaming functions. It does not
call a host hash function at runtime. Public-key expansion remains separate
from strict DER framing and key-ID derivation.

## Semantic API

The HIA entry is `f0(readbuf, mutbuf, mutbuf) -> u32` using the pinned
compiler's borrowed-buffer ABI. Its C-facing function takes three pointer/`uint64_t`
length pairs and returns a `uint64_t`: high 32 bits are ABI status and low
32 bits are the HIA semantic result. The caller must check both. Output
capacity must be exactly 8,192 bytes;
scratch capacity must be exactly 131,328 bytes. The input extent is at most
1 MiB. All integers in the wrapper wire are little-endian except generation.

Every request starts with `GWB15V1\0` (8 bytes), then an operation as LE64.

| Operation | Field | Offset |
|---|---|---:|
| 0: binding | Generation, BE64 | 16 |
| 0: binding | Context, 64 bytes | 24 |
| 0: binding | Witness SPKI length, LE64 | 88 |
| 0: binding | Writer SPKI length, LE64 | 96 |
| 0: binding | Witness SPKI, followed by writer SPKI | 104 |
| 1: writer pin | Bound writer key ID, 32 bytes | 16 |
| 1: writer pin | Actual signing-owner public key ID, 32 bytes | 48 |

Operation 0 requires exactly `104 + witness_length + writer_length` input
bytes. Operation 1 requires exactly 80 input bytes. The caller obtains the
second ID in operation 1 from its actual signing owner; accepting a wire
value does not establish that custody relationship.

Successful output starts with `GWB15R1\0`, followed by:

| Field | Offset | Size |
|---|---:|---:|
| Operation, LE64 | 8 | 8 |
| Canonical length, LE64 | 16 | 8 |
| Binding SHA-512 | 24 | 64 |
| Witness key ID | 88 | 32 |
| Writer key ID | 120 | 32 |
| Original canonical bytes | 152 | 4,071 |

Operation 1 has mode 1, canonical length zero and an otherwise zero payload.
The remaining output bytes stay zero in both operations. Successful binding
output provides the original IDs needed by the existing `WCN1` wire; it does
not change that wire or the v14 composed owner.

## Failure behavior

| Return code | Meaning |
|---:|---|
| 0 | The selected semantic operation succeeded |
| 100 | Invalid wrapper wire or extent |
| 101 | Original nonzero-context or generation-range requirement failed |
| 102 | Witness SPKI strict DER requirement failed |
| 103 | Writer SPKI strict DER requirement failed |
| 104 | Witness and writer key identities are equal |
| 105 | Writer pin differs from the supplied custody-owner key ID |
| 106 | A required HIA hash primitive returned an unexpected failure |
| 109 | Output or scratch extent differs from the ABI contract |

All semantic failures leave the correctly sized output entirely zero. ABI
capacity failures return before touching output. Context and generation are
checked before SPKI admission, witness admission precedes writer admission,
and both precede identity separation. Writer pin admission is a separate
operation matching its position after binding construction in the original.

## Authoring and native build

`authoring/binding.dsl.py` is a text-authoring input. The generator imports the
actual repository structured-SSA helper and reads the actual hash-pinned
original Rust domain literal. It does not copy or replace the original helper.
`owner.hepta`, its composed HIA source and admitted Core identity are unchanged
from the independently qualified draft.

The registered `component-fragment.json` adds one explicit include entry to the
repository manifest. Build tooling imports the existing `hia.tools.toolchain`;
there is no copied compiler driver or duplicate crypto implementation.

```sh
python3 -B hia/platform/generation_witness_binding_v15/authoring/generate_owner.py --check
python3 -B -m hia.platform.generation_witness_binding_v15.build \
  --backend selfhost --output /absolute/fresh/build-directory
```

The environment selects the genuine pinned `HIA_TOOLCHAIN_ROOT`, the actual
`HIA_NATIVE_COMPILER`, and its exact `HIA_NATIVE_COMPILER_SHA256`. `direct` is the
other explicit backend. Ordinary Python semantics are required; leave
`PYTHONOPTIMIZE` unset. Native emission records `NATIVE_EMITTED_NOT_QUALIFIED`.

## Fresh original differential qualification

```sh
python3 -B -m unittest hia.tests.test_settlement_generation_witness_binding_v15
```

Set `HIA_GENERATION_WITNESS_BINDING_V15_EVIDENCE` to a fresh absolute output path
to retain a chosen evidence directory. The gate freshly builds the actual
original Node library with pinned Rust/Cargo, locked offline dependencies and
bundled SQLite. The unchanged v11 reference helper still compiles its original
source; a second recorded Rust link uses the same fresh actual libraries for
the unchanged v15 oracle. It then removes only its own private Cargo target.

The oracle first emits input fixtures using actual original seed-backed keys,
with no acceptance results. Both newly built native backends complete all
27 cases before the original acceptance oracle runs. Eight admitted bindings
are registered through actual `DurableWitness::register_new`; the oracle reads
the canonical bytes from its real SQLite rows and obtains the binding hash
from `WitnessBinding::id`. Four writer-pin observations use actual
`WitnessClient::new`, owned signing keys and a real `ConnectedWitnessTransport`.
The gate compares the entire 8,192-byte native output, packed return status,
input preservation and output/scratch tail guards for every case.

The corpus covers eight successful binding variations, fifteen original
binding refusals and four matching/mismatching custody-key pin cases. Across
the two backends this is 54 actual native calls: 46 binding calls and eight
writer-pin calls. It includes original validation ordering and generation
boundaries; it does not claim every possible input or service condition.

Every integrated run emits fresh native images. The qualified draft result is
provenance only and is never used to decide success. `frozen-inputs.json` records
the six byte-identical moved inputs, the original dependency pins, the prior
Core/composed-source hashes and the explicit layout changes. Fresh receipts
record the full repository manifest identity and whether each new ELF happens
to equal the prior ELF; acceptance comes from the fresh original differential.

The public CI driver binds preparation and execution to the exact triggering
Git SHA, records the complete source interval, and retains successes and
failures. Its workflow preserves that SHA/tree when selecting the local branch
required by the original development preflight. It uses the unchanged
`scripts/ci/hia_exact_ci_inputs.py` preparation and source-admission contract.

`full_constructor_retired`, `native_constructor_authentication_retired`,
`whole_chain_native`, `production_activation` and `all_input_domains_proven`
remain false after a successful semantic gate.
