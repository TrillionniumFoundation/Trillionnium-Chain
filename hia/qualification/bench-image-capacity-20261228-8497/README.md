# Bench image capacity

Observed predecessor: `d48402bf3017f3d683ec403733c221fdede3f6e9`, tree `63c2de16d948f4937df9237871b5641592f34fd8`, 2026-12-28 America/New_York.

The corrected Bench qualification passed its isolated Cargo build, exact host/target dependency resolution, observer compilation and native component construction. Its native process builder then refused the complete payload at the old 950,272-byte filter packing check. The [retained component measurements](predecessor-packing-sizes.json) total 958,703 payload bytes, including the header, diagnostic catalog and 93-byte profile anchor. Adding the fixed 4,656-byte ELF/machine prefix gives 963,359 bytes, which fits the existing 1,048,576-byte output arena.

The builder and native emitter now use the actual arena budget: 1,048,576 minus 4,656 equals 1,043,920 payload bytes. The builder supplies that same fixed image capacity to its existing emitter transport. The emitted adapter remains pinned to its existing byte hash.

## Observed checks

- [20 checks](native-boundary-and-controls.stderr.txt) passed with the pinned compiler `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`: two actual native emitter methods plus the 18 resolver/carrier controls. The native methods cover four accepted sizes, including the former boundary plus one and the exact 1 MiB image boundary, and seven refusal cases for empty/oversized payloads or insufficient output space. They check exact copied payloads, adapter identity, untouched output tails and scratch, and unchanged output on refusal.
- The original full4 [stderr](predecessor-full4.stderr.txt), [command receipt](predecessor-full4-command-evidence.json) and [actual oracle identity](predecessor-oracle-identity.json) retain the packing failure. Only the independent access-graph method completed in that predecessor attempt. The published c278 result below completes the four-method roster.
- [Environment probes](environment-probes.json) and the earlier [archive timeout](archive-timeout.stderr.txt) preserve the partial-clone setup failures. The successful archive check compared all 2,274 regular Cargo files with their exact HEAD blob IDs. Private Git prefetch metadata was backed up outside the checkout and restored byte-for-byte.
- The runtime [retirement receipt](unknown-launch-retirement.json) fences the unobserved launch against future execution while retaining its historical execution outcome as unknown.

## Published c278 qualification

The official four-method qualification passed on published commit `c27883a1f33f76c5dfde82d4743d051f853a0f67`, tree `42bd9e0f56f2ca832bf68b1794f1e4f9a5a28e50`, in a clean isolated pocket4 checkout. The [actual test log](full4-c27883a1.stderr.txt) records all four methods passing in 68.419 seconds. The [completion receipt](completion-c27883a1.json) binds their exact started/finished roster and source inputs. The [command evidence](commands-c27883a1.json) and [terminal runtime receipt](runtime-c27883a1.json) retain the successful execution, collection and verification.

The [complete carrier](corrected-bench-c27883a1.zip) contains **49 actual native calls and 240 raw members** in the existing `local-focused` scope. Its [manifest](manifest-c27883a1.json), [collection result](collect-c27883a1.json), [remote readback](verify-c27883a1.json) and [independent local readback](verify-c27883a1-local.json) all bind the same commit and tree. The archive is 6,190,766 bytes with SHA256 `e8ed4f331874c69b52b892cf0f2f597b8962d12afa75b5c8a891a8606d890f72`; the [transfer receipt](carrier-transfer-c27883a1.json) records all 95 version-bound, individually checked chunks and the final whole-file check. The [current oracle identity](oracle-identity-c27883a1.json) retains the actual locked Cargo package and host/target artifact binding.

The test log retains Git's diagnostic for an unused `.githooks/pre-commit` blob outside the Cargo subtree in this partial object cache. All 2,274 archived Cargo files were individually compared with their exact HEAD blob IDs before execution. The checkout stayed clean, and the private Git prefetch configuration was restored byte-for-byte after collection and readback. This is a complete local focused Bench result; hosted CI and whole-chain qualification remain separate.

Root integration repeats the two native emitter methods, 18 resolver/carrier checks and 15 migration controls on the actual source: [35/35 PASS](integrated-35-controls.stderr.txt). The new native capacity caller is registered under the existing `bench/linux-no-profile-main` owner; all 1,193 HIA source owners remain accounted for.
