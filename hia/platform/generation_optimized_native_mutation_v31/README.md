# Optimized persistent generation mutation V31

V31 connects the complete V30 optimized Witness stack to the retained HIA
persistent generation mutation. The optimized V28 signing authority now runs
inside the same final image as the real SQLite prepare, physical checkpoint
rereads, authenticated Current and Advance, hot retries and cold reopens.
The retained [V29 API](../generation_native_mutation_v29/api.h) remains the
public interface, including its 32-byte constructor descriptor and all 62
public functions.

## Runtime composition

The final image links 33 native objects and three SQLite provider objects:

| Objects | Responsibility |
| --- | --- |
| Seven retained V20 objects | Generation ownership and physical journal reads |
| Thirteen V30 objects | V28 optimized authentication, V24 cache lifetime, V25 typed transport and V26 Linux I/O |
| Eight retained V21 objects | Prepare under the actual `BEGIN IMMEDIATE` fence |
| Five retained mutation objects | Coordinator, final checkpoint reads and constructor ownership |
| Three retained provider objects | The existing SQLite physical provider |

The builder emits fresh V29 and V30 predecessor artifacts. It copies the
twenty retained mutation objects and all three provider objects from the V29
build, and the thirteen Witness objects from the V30 build. All thirteen
`v27-*` objects are excluded from the final link. In particular, the final
signing entry comes from `v30-optimized-auth-private.o` and the explicitly
bound V28 HIA source. The earlier objects and build receipts are kept intact
as separate provenance domains.

The mutation coordinator, held writer fence, checkpoint comparison and
quarantine transitions retain their actual source and machine instructions.
Preparing still follows Current, held preparation, a physical after-read,
Advance when the journal gains one record, and a final physical read. Failed
actions also cause the retained physical after-read. A replay does not issue
another Advance. The existing wire formats, stored namespaces, signed domains
and original 250 ms operation budget remain unchanged.

The [profile](contract.py) identifies the optimized authentication source,
its 127 functions, 1,408 blocks and 7,596 operations, the fixed compiler limits,
the retained mutation ABI and the exact replacement roster. This composition
reuses existing HIA sources; it does not add a new kernel to the migration
inventory or retire a Rust package.

## Execution and readback

Run the separate qualification with the pinned HIA toolchain, actual selfhost
compiler and a clean original Node checkout at
`44741f8fbd3315f1a2abdc567d715149cbdac898`:

```sh
bash scripts/project-preflight.sh
python3 -B -m unittest \
  hia.tests.test_generation_optimized_native_mutation_v31 \
  hia.tests.test_generation_optimized_native_mutation_v31_exports -v
python3 -B -m hia.platform.generation_optimized_native_mutation_v31.qualify \
  --original-root /absolute/clean-original-447 \
  --output /absolute/fresh-v31-evidence
```

The unchanged original observer is compiled freshly against genuine original
Node libraries. Each backend executes the final V31 image in six ordinary
scenarios, six observed error scenarios and four constructor ownership
scenarios. The original implementation runs only after all candidate
processes. The original twenty-command order, complete journal and public
output comparisons, descriptor lifecycle and source-interval checks are
retained. The observer captures the supplied final image into a sealed memfd;
the readback compares that captured image with the actual V31 image identity.
Its retained V29 wire-schema labels identify the unchanged observation format.

The new [reader](readback.py) validates each predecessor with its original
reader, preserving its schema and emitted-only status. It then independently
checks every final native instruction section and relocation target, all
three SQLite provider targets, all source-object mappings, the exact final
link command and the actual ELF public symbol table. It compares the complete
ordinary, error and ownership records with the frozen semantic readers.
Readback performs no new mutation or transport calls.

The standalone CI workflow requires the actual triggering-commit source
receipt and always retains success and failure observations. Its controls
reject missing optimized authority, a changed budget, old qualification
schemas, substituted predecessor receipts, old signer objects, changed final
source mappings and inconsistent compiler or runtime observations. The focused
unit tests contain bounded source and ELF checks; the full original Node
matrix runs in this dedicated workflow.

## Status and remaining integration

An emitted artifact has status
`OPTIMIZED_NATIVE_MUTATION_EMITTED_NOT_EXECUTED`.
`OPTIMIZED_NATIVE_MUTATION_DOMAIN_PASS` requires the two fresh backends,
complete ordinary/error/ownership matrices, independent original comparison,
unchanged source intervals and complete final-image readback. No predecessor
qualification is inherited. Build and execution failures remain failures.

The module supplies this optimized persistent-mutation composition for
qualification. Default Node startup integration, the general crash/rollback
domain, full fault and race coverage, inherited deadline modes, service latency
qualification, independent authority administration, cross-target operation,
the model loop and whole-chain completion remain separate work. The existing
SQLite provider and genuine Node callbacks retain their current role, and
`node_integration_complete`, `retirement_accepted`, `whole_chain_native` and
`production_activation` remain false.
