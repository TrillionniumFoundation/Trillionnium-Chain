# AArch64 Direct standalone Binary64 emulation (2026-12-27)

The current Chain target lock already pins the explicit AArch64 Direct provider, upstream Hepta revision `62649f3b05e84ef1309837de52958ca6df8fb923`, tree `189b18b3532ac745743e4deed2d560ec10250f27`. This separate observation uses only the exact unchanged Binary64 numerical component and that pinned provider. It does not change the stock x86-64 pin, target lock, component source or any release gate.

The actual upstream Direct API emits two Linux AArch64 ELF64 relocatable objects: the 12-export scalar profile and the borrowed-byte profile with its additional `f0` export. A freestanding numerical test harness is compiled and statically linked by pinned Rust 1.96.0 and its bundled LLD. The harness does not generate any HIA instructions. The linked AArch64 executables run in QEMU 10.0.13 user mode, obtained from the Debian 13 signed archive; archive and tool digests were checked before use.

* Scalar: all 542,515 cases from the unchanged previously recorded public exact rational and internal helper mathematical corpora.
* Byte wrapper: 318,781 successful exact rational arithmetic rows plus nine bounded input/refusal controls, checking input, output-tail and scratch preservation.
* Total: 861,305 actual emulated calls. Both result streams match the independently computed expected streams byte-for-byte. Both processes returned zero, with empty stderr.

The observation gives hashes for the original inputs, emitted objects, statically linked test executables, expected and actual little-endian result streams, and verified tool identities. No executables, raw streams or local-path-bearing compiler receipts are distributed here.

Reproduce using checked-out Chain and exact upstream revisions, the matching official Rust 1.96.0 host compiler and AArch64 target library, its matching LLD, and the recorded QEMU user-mode binary:

```sh
python3 -B hia/qualification/binary64-standalone-aarch64-direct-v1-20261227/replay.py \
  --chain-root /absolute/chain-checkout \
  --upstream-root /absolute/hepta-checkout \
  --output-dir /absolute/new-empty-output-directory \
  --rustc /absolute/rustc \
  --lld /absolute/rust-lld \
  --qemu /absolute/qemu-aarch64
```

The script verifies exact tool binary digests as well as source, target-lock, reference and driver identities. It emits fresh objects and local test outputs. The driver sources are just the bounded numerical observers.

**Scope:** actual AArch64 machine-code execution in user-mode emulation, not physical native ARM64, not the Chain-wide current admission path, not the original Rust oracle, not Selfhost and not whole-chain or production acceptance. Do not mark any global migration gate closed on this observation alone.
