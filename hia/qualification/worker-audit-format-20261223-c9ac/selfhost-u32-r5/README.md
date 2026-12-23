# Final Selfhost u32 qualification — r5

The current candidate passes the complete v16 Worker qualification and the original profile selector checks. The production boundary now declares the actual pinned Selfhost return type, **u32**.

## Contract correction

The previous u64 declaration and high-32-bit production-status interpretation were mistaken. `hia/tools/toolchain.py` accepts exactly `f0(readbuf, mutbuf, mutbuf) -> u32` for this Selfhost profile. Packed status belongs to the separate direct-backend wrapper. The independent 32-object inventory confirms u32 Core signatures and identical 78-byte Selfhost entry wrappers that return the Core result slot. It explicitly records that the earlier mock does not prove a production packed ABI.

All 29 preexisting decision declarations and both older library declarations remain correct and unchanged. The new audit boundary was corrected. The old 30-call artificial u64 mock is retained as historical evidence and is not production-ABI evidence. The current explicit mock performs **10 calls**: 2 valid results, 4 invalid u32 values and 4 mutable-buffer changes; it does not execute HIA. Actual selected Worker suites execute the unchanged real Selfhost classifier through the corrected Rust boundary.

## Final observations

- 147 actual qualification commands passed, including both strict Clippy lanes and full-workspace rustfmt.
- All six unfiltered suites passed: default 407 + 5 + 5 and selected 459 + 5 + 5, totaling **886 tests**.
- Source, decisions and clock identities matched before and after qualification.
- Original profile checks passed: one selected success, one unselected success and eight exact refusals.
- The control batch passed **100 tests**: 91 unchanged historical guards, eight new source guards and the one current mock wrapper.
- All 30 native object files and the archive remained byte-identical; clock sources and all clock publication files stayed unchanged. Only decisions source/binding metadata was republished.
- The additional EOF newline was removed from the new outer query-offsets test hook. Its strict inverse still recovers the exact 33,691-byte predecessor with SHA-256 `31e94a34555fe32d9888793ef36611e343e48dbb656f6cf798d0dbe1dd61c1c8`.

The earlier 1,098 real native semantic comparisons remain in the historical receipt. They compare output behavior; they do not establish a Selfhost high-bit status contract. The new complete selected tests provide current production-caller execution evidence.

## Actual commands

The pinned environment is the same as the retained r3 receipt. Final commands ran from `/home/qq/chain-hia-c9ac-20261223`:

```sh
python3 -B -m hia.platform.worker_decisions.static_build --output /home/qq/chain-hia-c9ac-worker-decisions-native-r3
python3 -B -m hia.platform.worker_decisions.qualify --output /home/qq/chain-hia-c9ac-worker-decisions-qualification-r5 --target-dir /home/qq/chain-hia-c9ac-worker-default-target --selected-target /home/qq/chain-hia-c9ac-worker-selected-target --native /home/qq/chain-hia-c9ac-worker-decisions-native-r3 --clock-native /home/qq/chain-hia-c9ac-worker-clock-native-r2
python3 -B -m hia.platform.worker_decisions.check_profiles --output /home/qq/chain-hia-c9ac-worker-decisions-profiles-r3 --cargo-events /home/qq/chain-hia-c9ac-worker-decisions-qualification-r5/commands/077-selfhost-ordinary-worker-build/stdout.raw --target-dir /home/qq/chain-hia-c9ac-worker-selected-target
```

`qualification/` and `profiles/` contain byte-exact final reports and identities. `correction/` records before/after source identities and object preservation. `producer-abi/` retains the independent inventory and exact toolchain source. The failed r4 preparation stopped at a read-only AST assertion before writing source; its real exception and exit record remain under `failed-eof-preparation/`. No earlier failed or superseded report was overwritten.

No ELF, native archive or Cargo target is copied here. Their original locations and exact executable identities are recorded in `manifest.json`. Whole-Worker native completion, production activation and package retirement remain false.
