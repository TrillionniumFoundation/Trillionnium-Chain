# Current receipt: Selfhost u32 r5

**Use [selfhost-u32-r5/README.md](selfhost-u32-r5/README.md) and its final v16 reports for the current candidate.** The earlier production packed-u64 interpretation below was incorrect and has been withdrawn. Actual Selfhost uses u32; the current 10-call mock is separate from real HIA execution. All 29 original decision wrappers remain correct and unchanged.

The r3 section below is retained history. Its exact pre-correction README is preserved at `selfhost-u32-r5/historical-r3-README.md`; its original reports and logs remain untouched.

---

# Worker audit path format: native caller qualification

This receipt closes the selected `detect_audit_export_format` caller integration for the existing HIA `audit_path_format` classifier. The final complete Worker qualification is **PASS**. It does not retire the Worker package, activate production selection, or claim a wholly native Worker or chain.

## Actual observations

| Observation | Executed result |
| --- | --- |
| Complete default Worker suites | 407 Worker tests + 5 flush tests + 5 stdio tests |
| Complete selected Worker suites | 459 Worker tests + 5 flush tests + 5 stdio tests |
| Complete Rust total | 886 passing tests; no filtering, ignored tests, or removals |
| Actual qualification commands | 147 successful commands; no deadline expiry |
| Ordinary and unit native images | 29 ordinary entries; all 30 archive entries in the unit artifact |
| Prior native publication | Every original 29 archive member is byte-identical; both clock objects and the clock archive are unchanged |
| Other complete gates | Both strict Clippy lanes, full-workspace rustfmt, 52 paired clock observations, 8 audit CLI invocations per profile |
| Original profile selector checks | 1 valid selection, 1 unselected success, 8 exact configuration refusals |
| Source control batch | 91 preserved original controls + 8 new controls + 1 mock-boundary wrapper = 100 passing tests |

`qualification/result.json` and `profiles/result.json` are byte-exact originals. Source, decisions, and clock inputs matched before and after the final interval. The profile check used the same frozen publication; its source inputs and actual Cargo build-script identity were revalidated after the final Worker run in `handoff.json`.

### Real native calls and mock refusals

The independent native differential executed both passing methods in `controls/native-dual-backend-1098-calls.log`. Their frozen loops cover **2 × (12 positive + 22 negative + 512 seeded + 3 wide) = 1,098 calls** across the genuine Selfhost and direct native backends. The count follows the executed, copied test source; the unittest log is not a per-call trace. Each call compares the complete path, output and scratch bytes with the retained actual Rust path-extension decision. `counts.json` binds the source identity and count breakdown.

The packed-ABI boundary fixture deliberately supplies a **mock native symbol**. Its Rust test asserts exactly **30 calls**: 2 valid results, 4 invalid low-32-bit values, 20 nonzero high-32-bit status combinations, and 4 output/scratch mutations. The Python wrapper requires a nonempty Rust test roster. The real boundary source is compiled into this fixture, but HIA is not executed by it. The selected full Worker suite and the native differential provide the separate HIA execution evidence. The earlier independent mock run and its exact compiler/run streams are retained under `controls/independent-mock-abi/`.

## Executed commands and pinned inputs

Commands ran from `/home/qq/chain-hia-c9ac-20261223`. Full command arguments, exit codes, deadlines, tool and stream identities appear in the original result files. The environment selected:

```text
HIA_TOOLCHAIN_ROOT=/home/qq/chain-hia-toolchain-f33-cf8c-20261219
HIA_NATIVE_COMPILER=/home/qq/trnm-hia-continuation-81b89/checkpoints/journal-write-4fa0d28a-v1/build/native-compiler.elf
HIA_NATIVE_COMPILER_SHA256=87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54
TRNM_HIA_RUSTC=/home/qq/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc
RUSTC=/home/qq/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc
CARGO_HOME=/home/qq/.cargo
```

The final emission and qualification commands were:

```sh
python3 -B -m hia.platform.worker_decisions.static_build --output /home/qq/chain-hia-c9ac-worker-decisions-native-r2
python3 -B -m hia.platform.worker_clock.static_build --output /home/qq/chain-hia-c9ac-worker-clock-native-r2
python3 -B -m hia.platform.worker_decisions.qualify --output /home/qq/chain-hia-c9ac-worker-decisions-qualification-r3 --target-dir /home/qq/chain-hia-c9ac-worker-default-target --selected-target /home/qq/chain-hia-c9ac-worker-selected-target --native /home/qq/chain-hia-c9ac-worker-decisions-native-r2 --clock-native /home/qq/chain-hia-c9ac-worker-clock-native-r2
python3 -B -m hia.platform.worker_decisions.check_profiles --output /home/qq/chain-hia-c9ac-worker-decisions-profiles-r1 --cargo-events /home/qq/chain-hia-c9ac-worker-decisions-qualification-r2/commands/077-selfhost-ordinary-worker-build/stdout.raw --target-dir /home/qq/chain-hia-c9ac-worker-selected-target
python3 -B -m unittest hia.tests.test_worker_audit_path_format -v
```

These output paths already exist. Reproduction requires new evidence directories; historical outputs must not be overwritten. Cargo targets were reused after the recorded first attempt, and their preexisting state is explicitly reported by the qualifier. Builds remained locked and offline; the original test deadlines and selectors were retained.

## Retained unsuccessful attempts

**r1 was cancelled**, not qualified. An independent pinned rustfmt check found the new module declaration in the wrong sort position. Its actual output, exit metadata, cancellation metadata and partial command/source records remain in `failures/r1/`. The declaration insertion position and its new exact inverse identity were corrected; the original parent body and the original 29 objects stayed unchanged.

**r2 is retained as FAIL.** All six suites, strict Clippy lanes, native image inspections and source checks passed, but full-workspace rustfmt could not resolve a tracked fuzz support file omitted by sparse checkout. The exact error, failed command and result remain in `failures/r2/`. Current-HEAD tracked fuzz inputs were materialized without changing their contents. Full-workspace rustfmt and the entire Worker qualifier were then rerun successfully as r3. No r2 failure was relabeled.

## Evidence storage and scope

`manifest.json` records every copied file's exact original location and digest. It also records omitted native/Cargo directories and the exact identities of the qualified executables. No ELF binary, archive or Cargo target is copied here. Selected complete-suite, strict-gate and mock command streams are copied; remaining command streams stay at the original location with their recorded identities.

The emitted decisions archive has 30 objects and 174 bound source files. Its new classifier object is 5,176 bytes; its complete native text is 4,564 bytes. The clock publication binds 94 source files. `native/` retains the exact member-preservation receipts and final native source manifests. This evidence directory is outside the frozen source maps; adding it changes no qualified package source or native publication.
