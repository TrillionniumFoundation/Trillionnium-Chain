# Exact original integer-training dependency lock repair

Fresh offline lock generation rejected the original pinned serde1.0.229 after
its registry withdrawal. The failure is retained with exit101. The new helper
projects the SHA-256-authenticated original Cargo.lock transitive registry
closure and adds only the inert differential fixture root. Versions, checksums,
original Rust operation bodies, locked/offline builds and the150-second build
deadline remain unchanged. Current dependency security approval is separate.

The complete backward, batch-update and fused-training modules passed all8
tests in18.005seconds (producer18.159349seconds) on ai395. All3516 watched source
files were identical before and after; sources.json.xz contains that exact map.
Four tests exercise actual complete-original/native training and four exercise
invalid or substituted lock graphs. patch-manifest.json binds each changed file.
The pinned native compiler is87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54.

These are current local qualification results, not hosted CI, supply-chain
approval or whole-chain retirement. All9 project gates remain open and all26
original packages remain retained. No original dependency was upgraded and
no current supply-chain rejection was waived.
