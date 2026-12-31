# Ordinary Oracle policy selection

`oracle-policy-candidate` requires `TRNM_ORACLE_POLICY_PROFILE=selfhost`. The public validation method forwards three losslessly widened u32 fields and the full u64 staleness to HIA. Statuses map to the five original error payloads in their original order; unexpected statuses fail closed. The default Rust method remains byte-identical.

The independent `oracle-id-candidate` profile retains all eight ID helpers, the original 31 source bindings and the unchanged original ID qualification. Both features may be selected together.

The policy loader accepts only Linux x86-64, canonical single-link sources, the exact ordered manifest and the fixed 2,640-byte archive with SHA-256 `66a84d5ca0a5d0ab0d41d6c4b389543eb60e8645716b57ce952dc1883a02dfbe`. Generated outputs are excluded from their own source roster. Source changes, malformed manifests, tampering, aliases and invalid profiles refuse before linking.

Qualification executes the unchanged ID matrix, complete policy-only and combined crate tests, and strict Clippy in checked and release modes. It checks both native symbols against complete machine code in actual Cargo ELFs, retains each actual test ELF and loader immediately, and exercises the Cargo-selected loader's refusal paths. The actual archive also runs the retained 17-test fixture and two wrong-provider controls.

This result covers policy validation and the retained ID helpers. Whole-Oracle migration, whole-chain readiness, cross-target qualification and production activation remain separate gates.
