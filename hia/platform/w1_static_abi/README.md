# Opt-in W1 static ABI fixture

This standalone Linux x86-64 check does not participate in Cargo, the Chain
distribution, Node, the verifier, or any production switch. Without the
fixture-only compilation flag the executable does nothing and contains no W1
entry symbol. With the flag, it links deterministic GNU archives of the two
pinned real HIA ET_REL objects. Each `f0` is renamed to its backend-specific
W1 v1 name. The resulting fixture also defines an unrelated `f0` to test
coexistence, preserves allocatable bytes and relocation entries, and must
fail to link if either backend provider is missing. Rust presents fixed
disjoint borrowed arrays and never returns a fragment on native refusal.

The only Direct HIA undefined symbol is `abort`, eagerly version-resolved to the
host GNU libc (`abort@GLIBC_2.2.5`). The Selfhost object has no imports. HIA
code is statically linked into the fixture; this does not statically link
libc or qualify a production failure policy. The successful subprocess
observations cover 103 canonical arithmetic controls, 3,584 captured
original Rust tile rows and 30 noncanonical-field refusals per backend.
They demonstrate no abort on those cases only. Exact Rust array sizes make
wrong input/output extents unavailable at this typed bridge; the separate
owner ABI test covers wrong extents at raw `f0`. No signed proof is run by
the static-link fixture itself and no Host or four-second gate is claimed.

Use the stock Hepta checkout and pinned bootstrap compiler specified by
`hia/toolchain.lock.json` and the existing W1 archive harness. Set
`HIA_TOOLCHAIN_ROOT` and `HIA_NATIVE_COMPILER`; put Rust 1.95.0 and the GNU
toolchain on PATH. The exact reference commit
`70f9590dcadc0687bc2d6dbc80ea9da5acca5887` must be available in the local Git
object database. The captured file is the byte-exact `original-tiles.raw`
from `hia/tests/check_w1_transcript_tile_archive.py` and is **not included**
in this directory. Its rows are observed from official Actions artifact
15839417689, not author-supplied expectations.
Run from the Chain checkout and choose a fresh output directory outside it:

```sh
PYTHONPATH="$PWD" python3 -B hia/platform/w1_static_abi/check_static_abi.py \
  --archived-original-tiles "$ARCHIVED_ORIGINAL_TILES" --output "$FRESH_OUTPUT"
```

The output includes artifact/tool digests, raw exact results, linker
resolution and the missing-provider diagnostic. Leave all archived evidence
outside the tracked repository.
