# Binary64 exact-pinned Selfhost rerun (2026-12-27)

The prior mathematical helper replay retained a Selfhost initialization refusal with no saved exception message. This new run does not rewrite that historical result. It uses the unmodified Chain bootstrap and native qualification entry points, the same stock x86-64 Hepta pin, and the exact original Binary64 component and manifest. No production source or configuration is changed.

The current source-only compiler checkout matches all 916 file hashes in the retained historical cold qualification. Both compressed and uncompressed historical receipt digests and the outer receipt match the existing compiler binding. The unmodified development bootstrap rebuilt B0 and the native successor fixed point, independently stabilized the altered-source witness, and emitted a self-reproducing standalone compiler. Its SHA-256 is exactly the previously cold-qualified executable hash. The historical cold qualification is not a fresh full cold rerun; the new development bootstrap is separately recorded.

All 767 root paths named by the existing Chain component manifest were materialized so that the unchanged manifest admission check could execute. No root paths were fabricated or skipped.

Actual original and additional tests using that executable and the unmodified Chain qualification support:

* The original eight-helper replay passed all 223,734 independent mathematical rows on each of Direct and Selfhost.
* The original three Binary64 unit test methods, with their original Selfhost setup and byte-interface assertions, passed 11,706 actual calls (including nine refusal controls).
* The preceding public exact rational corpus was run through the original Chain native invocation support on the Selfhost scalar and byte routes: 318,781 calls per route, both streams equal to the independently computed expected bit patterns, with the original return and buffer invariants checked.

The report binds these actual outcomes, original source/test identities, compiler bootstrap and retained cold provenance hashes, actual artifact hashes and test stream digests. Local-path-bearing raw build receipts and compiler executables are deliberately not published.

## Reproduction

Use a clean checkout of the exact upstream stock compiler revision with its source identity closure, and the real Chain checkout with the original component manifest sources. Run the ordinary existing development bootstrap:

```sh
export HIA_TOOLCHAIN_ROOT=/absolute/pinned/Hepta
python3 -B hia/tools/bootstrap.py --output /absolute/fresh/compiler-bootstrap
```

Select the exact compiler executable and SHA-256 from its successful receipt; verify the SHA against the retained historical qualification binding. Run the unchanged original mathematical helper and original unit tests with the actual pin:

```sh
export HIA_NATIVE_COMPILER=/absolute/verified/native-compiler
export HIA_NATIVE_COMPILER_SHA256=87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54
python3 -B hia/qualification/binary64-internal-mathematical-spec-v1-20261225/replay.py --source-root "$PWD" --report /absolute/new/helper-observation.json
python3 -B -m unittest hia.tests.test_binary64
python3 -B hia/qualification/binary64-verified-selfhost-v1-20261227/replay-public.py \
  --chain-root "$PWD" --upstream-root "$HIA_TOOLCHAIN_ROOT" \
  --compiler "$HIA_NATIVE_COMPILER" --report /absolute/new/public-observation.json
```

These are bounded, source- and compiler-identity-matched x86-64 mathematical tests. This resolves the previously incomplete **Binary64 Selfhost numerical observation** for the measured corpus and current exact component. It does not establish full signed IEEE-754, original Rust reference parity, a fresh full upstream cold qualification, physical ARM64, whole-chain native acceptance or production activation. No global gate or legacy owner retirement changes.
