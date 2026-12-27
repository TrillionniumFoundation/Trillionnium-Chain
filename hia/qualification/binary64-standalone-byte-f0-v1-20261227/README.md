# Standalone Binary64 byte-interface qualification (2026-12-27)

The same exact mathematical source, manifest and upstream pin from the preceding twelve-scalar observation are retained. The upstream x86-64 Direct emitter builds its standalone native byte wrapper. No Chain-wide admission, source, backend default, migration registry, worker, or release setting is changed.

The three original frozen `test_binary64.py` method bodies ran with a test-only adapter over the freshly emitted standalone Direct `f0` library, rather than the original Selfhost-backed setup. All three passed: 11,697 successful arithmetic calls and nine bounded argument/refusal controls, total 11,706. Original output-tail, scratch and unchanged-buffer assertions are retained.

A second exact integer/Fraction corpus adds 318,781 successful byte-interface calls. Every input buffer, output tail and scratch buffer is checked; the result stream matches the independent expected bit pattern digest. Total 330,487 native calls and zero observed failed tests or arithmetic comparisons, all in the standalone test scope.

Reproduce with a clean pinned upstream checkout, a Chain checkout containing the referenced source and previous numerical replay, and a fresh existing output directory:

```sh
python3 -B hia/qualification/binary64-standalone-byte-f0-v1-20261227/replay.py \
  --chain-root /absolute/chain-checkout \
  --upstream-root /absolute/hepta-checkout \
  --output-dir /absolute/new-empty-output-directory
```

The artifact and source identities and result counts are in `observation.json`. The emitted binary is not distributed.

This is bounded standalone Direct evidence, not an invocation of the original full manifest-admission or Selfhost paths. Selfhost, a physical ARM64 platform, original Rust parity, complete signed IEEE-754 behavior, whole-chain qualification and production activation remain unqualified. No production migration gate is closed by this experiment.
