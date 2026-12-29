# Bench image capacity

Observed predecessor: `d48402bf3017f3d683ec403733c221fdede3f6e9`, tree `63c2de16d948f4937df9237871b5641592f34fd8`, 2026-12-28 America/New_York.

The corrected Bench qualification passed its isolated Cargo build, exact host/target dependency resolution, observer compilation and native component construction. Its native process builder then refused the complete payload at the old 950,272-byte filter packing check. The [retained component measurements](predecessor-packing-sizes.json) total 958,703 payload bytes, including the header, diagnostic catalog and 93-byte profile anchor. Adding the fixed 4,656-byte ELF/machine prefix gives 963,359 bytes, which fits the existing 1,048,576-byte output arena.

The builder and native emitter now use the actual arena budget: 1,048,576 minus 4,656 equals 1,043,920 payload bytes. The builder supplies that same fixed image capacity to its existing emitter transport. The emitted adapter remains pinned to its existing byte hash.

## Observed checks

- [20 checks](native-boundary-and-controls.stderr.txt) passed with the pinned compiler `87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54`: two actual native emitter methods plus the 18 resolver/carrier controls. The native methods cover four accepted sizes, including the former boundary plus one and the exact 1 MiB image boundary, and seven refusal cases for empty/oversized payloads or insufficient output space. They check exact copied payloads, adapter identity, untouched output tails and scratch, and unchanged output on refusal.
- The original full4 [stderr](predecessor-full4.stderr.txt), [command receipt](predecessor-full4-command-evidence.json) and [actual oracle identity](predecessor-oracle-identity.json) retain the packing failure. Only the independent access-graph method completed; the required four-method qualification remains open on the next published commit.
- [Environment probes](environment-probes.json) and the earlier [archive timeout](archive-timeout.stderr.txt) preserve the partial-clone setup failures. The successful archive check compared all 2,274 regular Cargo files with their exact HEAD blob IDs. Private Git prefetch metadata was backed up outside the checkout and restored byte-for-byte.
- The runtime [retirement receipt](unknown-launch-retirement.json) fences the unobserved launch against future execution while retaining its historical execution outcome as unknown.

Full corrected-Bench execution, collection and independent archive verification must be attached after they run on the published implementation commit. Whole-chain qualification remains open.

Root integration repeats the two native emitter methods, 18 resolver/carrier checks and 15 migration controls on the actual source: [35/35 PASS](integrated-35-controls.stderr.txt). The new native capacity caller is registered under the existing `bench/linux-no-profile-main` owner; all 1,193 HIA source owners remain accounted for.
