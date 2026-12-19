# Composable static ingress-flush update

This package binds the existing pure HIA ingress-update operation into an
ordinary static executable. It preserves the original business kernel, public
symbol `trnm_worker_ingress_flush_update_hia_v1`, private wire formats, and the
complete existing safe Rust boundary. It introduces no new HIA source or
replacement error bridge.

The original fifteen-file native source closure is checked against the frozen
manifest. The builder freshly runs the unchanged Selfhost producer and requires
its manifest, archive encoding and generated binding to reproduce the retained
bytes. The single existing object's `.text` section is then named `.wigfu1_rx`
for exact final placement. Every instruction, symbol, constant and relocation
byte is checked before archiving. This changes section layout, with no symbol
renaming or changed foreign ABI.

The archive has one actual member, one strong public symbol, no imports, no
relocations, no mutable native storage, and no File cache. Its complete member
is extracted and compared with the input; a second deterministic archive must
match. Both original and packaged object identities are retained.

## Composition interface

`build.build(output)` returns `(archive_path, manifest)`. The output contains
`owner.a`, `owner_sections.ld`, `static-owner.json`, `objects/ingress-update-v1.o`
and an exact `recovered/ingress-update-v1.o`. Member identities use the same flat
`bytes` and `sha256` representation as the other composed owners. `sources()`
returns all current native, frozen binding, safe boundary, package and test
inputs. There are no Worker-main hashes in the old native source closure.

`inspect_consumer(binary, directory, expected_needed=("libc.so.6",),
expected_runpaths=())` accepts the native output directory. Rust callers supply
their actual platform dependency roster. It verifies the complete final owned
code extent and unique entry, a read-execute load segment, eager linking, GNU
RELRO, a non-executable stack, exact dependency/search-path rosters, and absence
of the native entry from dynamic symbols. The unchanged original inspector also
checks its entire entry/helper code in that same executable. Inspection writes
no package files, preserving the composed producer's stable artifact interval.

## Qualification

With the pinned compiler and ordinary project preflight:

```sh
python3 -B -m hia.platform.worker_ingress_flush_update_static_v1.qualify \
  --output /absolute/fresh/path/ingress-flush-static
```

The gate builds C11 and C++17 callers at O0 and O2. Each actual final PIE contains
the fresh unchanged original `f0` object as a comparison oracle and the packaged
entry. Full results, all output and workspace bytes, unused suffixes, exact/short
capacities, short workspaces and immutable inputs are compared. Ordinary typed
requests cover all seven states and three targets, no match, first state error,
duplicate matches, all 32 provenance-option combinations, None versus empty,
full-width integers, Unicode, embedded NULs, and long values. No observer or
runtime mutation is used. All four complete final images are inspected.

This packaging gate does not replace the retained original-Rust/large-input
semantic qualification and does not claim to rerun it. Its task is to establish
that the existing complete code survives static composition and ordinary C/C++
calls unchanged. It does not qualify a selected Worker, close allocation/panic
equivalence, retire a package, or activate production. A separate versioned
Worker source binding must select its existing branch alongside the private,
ingress-read and ingress-save owners.
