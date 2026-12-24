# Native Linux AArch64 Node initialization I/O and cleanup

This increment qualifies three unchanged HIA programs and their explicit Linux
AArch64 transport: initialization I/O decisions, canonical marker encoding, and
unlink/open/fsync/close cleanup. The source parent is
`453fdc4fd88f02f4cf61ea68dd5570372fa865b7`.

The product comprises six native objects. Direct emission preserves every original
machine-code byte. ELF adaptation renames reviewed exports, localizes retained
helper exports, and promotes the cleanup Core entry for its separate borrowed
Rust-slice ABI. The cleanup wrapper has no historical one-MiB input cap. The I/O
state machine uses its fixed 32-byte state and 48-byte action records while the
syscall transport borrows the complete caller buffer. The original 64-bit return
envelopes, filesystem error order, retries and descriptor ownership are retained.

## Actual qualification

| Observation | Completed result |
| --- | --- |
| Original I/O Rust suite | 17 tests |
| Original cleanup Rust suite | 12 tests |
| Original I/O state vectors | 133 |
| Original cleanup vectors | 805 |
| Additional 17 MiB + 257-byte cleanup vectors | 2 |
| Borrowed ABI refusals / empty / adjacent ranges | 21 / 12 / 2 |
| Native commands | 13, all exit 0 |
| Complete six-object executable text | 50,284 bytes |
| Original CALL26 relocations per full image | 104 |
| Complete object binding images | Shared 6; ordinary Rust 6; I/O tests 3; cleanup tests 3 |

The original suites exercise shared offsets, descriptor retention, partial read
errors, completed writes followed by fsync errors, exact marker bytes, sparse-file
bounded reads, 17 MiB + 257-byte file transport, non-UTF-8 and control pathnames,
late NUL paths, unlink error precedence, and close after sync failure. A standalone
ordinary Rust roundtrip executes the original marker encoder, write/fsync, bounded
read and cleanup through both bridges. Fixtures use private native Linux tmpfs.

All 10,764 materialized parent source files were checked by bytes and mode. The
qualified cohort contains 10,776 files. Each Rust bridge has exactly two target
coordinate edits; each original standalone test has only its module import
redirected to that bridge. HIA programs, assertions, the stock toolchain helper
and toolchain locks are unchanged.

## Sources and evidence

- [Target contract](../../platform/node_init_aarch64_v1/CONTRACT.md)
- [Source-bound producer](../../platform/node_init_aarch64_v1/static_build.py)
- [Complete ELF binding](../../platform/node_init_aarch64_v1/elf_binding.py)
- [Qualification summary](report.json)
- [Actual native report](arm64-qualified-report.json)
- [Source identities](source-map.json)
- [Actual process terminals](runtime-terminals.json)
- [Coordinate projections](projection-manifest.json)
- [Objects, Core, command logs, controls and fixtures](artifacts.tar.xz)

The archive retains direct-emission originals, six archive members, complete
vector results, original test drivers, command streams and executed controllers.
Published text replaces only declared private coordinate prefixes; every
replacement has an exact inverse and both identities. Machine-code objects,
Core bytes and the static archive are unchanged. Rust executable originals
remain retained with the private execution records.

## Build the explicit profile

Invoke `hia/platform/node_init_aarch64_v1/static_build.py emit` with explicit
`--root`, `--toolchain-root` and a fresh `--output` directory. On native Linux
AArch64, invoke its `finish` operation with the checkout root, fresh output,
`--emission` directory and `--emission-sha256` of that emission's actual
result JSON. The producer verifies all 37 source inputs and emits the six-object
archive and three source-bound generated files.

This qualifies the explicit `aarch64-direct-io-cleanup` component profile.
Aggregate Node Cargo selection, the four pure initialization validators and
directory-sync integration are separate steps. The original migration gate
passes with nine global gates open, 26 retained legacy packages and zero
retired packages. Whole Node, whole-chain retirement, a self-hosted ARM64
compiler and GitHub-hosted CI are not claimed.

Two earlier harness failures remain in the original runtime bundle: old host
Python lacked tomllib during preflight, and a subsequent module import lacked
the stock toolchain search path. Both occurred before HIA emission. The final
producer and native component qualification completed naturally with exit 0
and complete, durable output.
