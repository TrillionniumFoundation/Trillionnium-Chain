# Native model reads from the real State owner

This component connects the existing native `execution_state` process to the
unchanged native `integer_model_load` and `integer_evolution_binding` kernels.
The process owns the actual State map and typed Values. Its HIA controller reads
`model:current`, the selected release, metadata and every chunk from that same
owner. It then loads the complete canonical model and recomputes the candidate
model and all four output hashes. No host language implements runtime State,
parent projection, model arithmetic or hashing in this path.

This is a new implementation after a transient execution disk was lost. Earlier
unpublished source and qualification results are not evidence for these bytes.

## Scope and authority

The local frame accepts a real State handle, kind 1, or a live View handle, kind 2.
A View query resolves the actual immutable base plus its current writes. Its
first point read retains the original base `Option<Value>`; its first scan of
each model namespace retains the complete original base prefix snapshot. The
result then includes current View writes over that snapshot. Those observations
remain in the actual View and become the ordinary Patch read set and scans when
the existing `patch.take` operation consumes it. A Value, Patch or stale handle
cannot be used as a State or View.

An ordinary refusal retains exactly the point reads and scans reached before
that refusal. For example, a missing current reference records that absent point
without a model scan; invalid metadata retains both complete namespace scans.
The complete snapshot is retained even when its size already makes the model
invalid. Repeated queries reuse those original observations while seeing the
latest View writes. No query writes a model or produces a tag24 admission Patch.

Network, parameters, family, sender and genesis fields are ordinary explicit
caller values. Matching these values to the supplied witness demonstrates value
consistency. It does not authenticate installed settings, grant release authority,
prove a signed transaction, freeze model evidence, charge a fee or admit a Node
transaction. Installing the configuration and connecting this View/read-set/Patch
path to the complete tag24 admission caller remain separate work.

Queries never mutate the State or the View's writes. Every query allocates its
own private staging block, reads the current rows again, invokes the actual native
kernels, and frees that block and its temporary scan result maps on success or
ordinary refusal. Live object count never changes. State queries restore the
exact allocation count; View queries retain only newly owned point-read nodes
and complete scan snapshots. The controller separately accounts for those exact
retained allocations and rejects any unexplained residue. Thirty-three corpus
controls additionally require an unchanged allocation count on repeated or
non-owning queries. There is no persistent parent-model cache.

Before the first observation changes, the native controller reserves space for
the stage, two point reads and both complete snapshots/results. The conservative
reservation uses the live base/write map counts and key bytes with checked u64
arithmetic, following the existing owner's allocation policy. Model metadata
and chunk limits do not truncate a View's observed prefix. Actual allocation
failure remains a resource failure rather than a successful partial scan.

## Local request and response

The outer transport and response namespace remain the existing owner protocol:
an eight-byte little-endian frame length and `SVPR0001` responses. The fresh
request namespace is `MSP00001`. Its 64-byte header contains eight bytes of magic
and seven little-endian u64 fields: operation, actual handle, zero, zero, key
length zero, payload length, and reserved zero.

The first 160 payload bytes are five consecutive 32-byte fields: network,
parameters, family, sender and genesis artifact. Operation 28 (`model.load`) has
exactly this payload. Operation 29 (`model.verify`) appends a complete ILF3 witness,
242 through 1,808 bytes. The wire frame itself is never accepted as a State,
metadata projection, parent model or previously computed hash.

| Operation | Successful response payload |
| --- | --- |
| 28 | Actual current reference (32), recomputed parent artifact (32), complete ILM3 (7,758) |
| 29 | Recomputed parent, candidate, update and contribution hashes (128), complete derived ILM3 (7,758) |

No model payload is published on refusal. Local frame, stale handle and wrong
handle kind use existing owner codes 64, 65 and 68. Codes 200–213 correspond to
the original parent/load errors in this order: parent absent/type, malformed hash,
release absent/artifact type, release family, namespace collision, model absent,
metadata, chunk, length, version, context, graph, coefficient range, artifact hash.
The unchanged binding error is returned as 1,000 plus its original code: wire
11–14, numeric 31–34, family 40, parent 41 and computed hashes 42. Code 73 denotes
an internal local materialization invariant; it is not a replacement for a
successful model result.

The local composition resolves and validates the complete parent before decoding
the supplied ILF3 witness. This differs from the ordering of the complete tag24
admission entry, which also performs round/height and admission checks. The
reference reproduces this explicitly documented local ordering using actual
original functions. Existing signed domains and stored model schemas are unchanged.

## Native image and source custody

The executable contains five native images after a 4,096-byte fixed adapter:
original owner, original state-root kernel, new controller, original model loader
and original evolution binding. Both the original and new adapters are emitted
by the pinned HIA native compiler's real emitted programs. The builder executes
the original emitter and compares its syscall body byte for byte. Only two call
targets and image sizes differ; the added selectors dispatch using private heap
phase fields and the fresh local request namespace.

The controller's selected map, allocator, reply and Value helpers are copied
verbatim from the original owner's own complete Core-verified composition.
Selection refuses duplicate, missing or altered function bodies. It does not
pretend an old standalone fragment has undeclared dependencies. Local includes
must equal the global explicit includes. Every composition is admitted by Core
and normalized before the real self-hosted native compiler runs.

`build.py` captures the complete owned directory, transitive native inputs,
original owner sources, compiler qualification, toolchain and original Rust
sources before execution, then checks them again. Extra files, symlinks and
bytecode caches are refused. Generated programs, raw child streams, compiler
receipts and source maps are stored outside this directory. The Python files in
`authoring/` regenerate reviewable source; they are not runtime code.

## Complete original comparison

The qualification command builds the entire original `trnm-mvcc-fee` lib-test
with its original locked Cargo graph, per-package optimization, debug information
and assertions. It refuses environment compiler/profile overrides, discovers the
pinned Rust toolchain, binds the actual tool bytes, captures the real serde_json
archive and source graph, and retains an independent copy of Cargo's reported
original test executable. All literal Rust data includes are admitted across the
complete local dependency graph, including the tracked formal test vectors.

Only two `cfg(test)` module declarations are appended in an isolated original
copy. The State adapter begins with the exact existing original-owner reference.
A second tiny observer calls the unchanged private `model_evolution_v5::derive`
and returns its original model encoder's bytes. No production function body or
arithmetic loop is copied, edited or replaced.

The actual original producer calls `store_model`, `build_witness` and that
observer. A separate tiny generic observer exposes the result fields of the
unchanged original `derive` over a real `FactorState`; the View reference passes
its actual original `View` to `factor::parent` and that observer. It does not
construct a substitute merged State for View queries. Twenty fixtures additionally
call original `admit` and load the stored
candidate back. The u64 maximum round fixture still calls the complete original
builder/derive but cannot supply a representable `height = round * 128`; it does
not alter the original round configuration to manufacture an admission.

The fixed corpus contains 21 actual original-produced fixtures, 41 continuous
histories, 2,069 commands and 327 model queries. It compares complete result
bytes, status, sequence, handles and object counts. It covers changed current and
release rows, dual namespace collisions, every missing/invalid chunk, typed
metadata, model decoding and hash refusals, numeric refusals, witness bindings,
heap growth, repeated query cleanup, clone/drop lifetime, and real View/scan/Patch
changes followed by restoration. Thirteen dedicated View histories compare exact
Patch bytes, point-read absence versus null, early and late refusal observations,
write-overlay parent switches, concurrent Views, complete invalid-prefix snapshots
with 106 rows and a 4,178-byte key, both-namespace insertion conflicts, restoration,
and stale/wrong-kind handles. The reference observes actual Rust methods;
it does not claim native allocator layout parity with Rust's allocator.

The previous 28-history/278-query qualification remains historical evidence for
the State-only source. The View continuation requires its own source-bound native
and complete-original qualification; the expanded corpus alone is not a pass.

## Commands

Run the repository preflight before building. Set the pinned HIA variables and
`PYTHONPATH` as required by the existing native platform qualification. Keep
`PYTHONDONTWRITEBYTECODE=1`. The original build accepts a serialized external
Cargo target through `--target-dir`; do not set `CARGO_TARGET_DIR` or Rust compiler
or profile overrides in its environment.

```sh
python3 -B -m unittest hia.platform.model_state_owner.test_integrity
python3 -B -m hia.platform.model_state_owner.qualify \
  --output /absolute/fresh/model-state-evidence \
  --target-dir /absolute/exclusive/cargo-target
```

The output preserves all actual subprocess stdin/stdout/stderr, even on failure.
`report.json` is PASS only after the native build, complete original build,
retained original tests, actual producer/history comparisons, process cleanup and
final source/binary fences pass. A prototype native build alone is not this gate.

For authoring, create an empty external output directory and run the three scripts
with the repository path and that output path, in the order `read_adapter.py`,
`generate_controller.py`, `generate_emitter.py`. Compare their generated HIA with
the checked-in source. All generated files stay outside the owned source closure.
