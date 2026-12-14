# Static binding of the existing ingress snapshot v3

This additive component packages the six actual snapshot-v3 native objects for
an ordinary C, C++ or Rust consumer. It does not select an ordinary Worker path.
The twelve public v3 entry points, the original v3 source, and the frozen v2
inputs are unchanged.

The builder first runs the unchanged v3 construction on its actual inputs. GNU
objcopy renames only the five internal `wjt_*` component symbols to `wis3_*`, and
the two reader sections to `.wis3_read_rx` / `.wis3_read_rw`. It compares every
remaining symbol property, section property, instruction, constant and relocation
byte. The deterministic six-member archive defines seventeen globals and has
exactly one unresolved platform import, `abort`. All five existing genuine HIA
objects and the reader's complete embedded HIA validator remain present.

`owner_sections.ld` retains the complete 49,152-byte RX reader followed by its
4,096-byte RW cache. The final-executable inspector compares all six complete
native text bodies after accounting for every actual PC32/PLT32 relocation. It
also checks all seventeen symbol positions and sizes, the entire reader image,
mapping permissions, exact declared dependencies, and absence of private native
dynamic symbols, runtime search paths and text relocations. Stack, RELRO and
eager-binding requirements remain explicit.

## Actual qualification

Use the existing pinned HIA toolchain and GNU Rust 1.95 family:

```sh
python3 -B -m hia.platform.worker_journal_ingress_snapshot_static_v1.qualify \
  --output /absolute/fresh/static-ingress-evidence
```

An optional `--original-evidence` reuses only the original Rust dependency build
after the unchanged v3 gate verifies its source, lock, feature graph, compiler,
registry and retained artifacts. The native archive is always freshly built.
The original native-build and Rust-consumer 60-second limits remain in place.

The unchanged seven-method v3 Rust suite and all sixteen ownership compile/link
controls run against an ordinary linker input script, without a compiler wrapper
or a private native shared library. Four C11/C++17 clients exercise actual UTF-8
ownership through source unlink and release. Every final executable receives the
complete static-native inspection. Each run retains actual commands, streams,
source intervals and failures in its output directory.

The static component's output identity is established by its own current build;
an earlier archive identity is not assumed. A static component PASS does not
establish ordinary Worker selection, private/ingress composition, CAS writeback,
allocator or cleanup failure equivalence, cross-target support, the earlier v2
combined deadline, full-chain retirement, or production activation.
