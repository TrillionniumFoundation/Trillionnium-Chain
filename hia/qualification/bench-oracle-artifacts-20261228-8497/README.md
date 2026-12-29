# Exact Cargo artifacts for Bench oracles

Base: `1e7349fc9135144792e72c321a9c887b80a774f7`, 2026-12-28 America/New_York.

The real locked Cargo graph builds `sha2 0.10.9` as both a build dependency and a runtime dependency. Without an explicit target, the two different rlibs occupy the same dependency directory and the previous name-only selector refuses them. The implementation uses the explicit native target and binds direct dependency edges, package versions and sources, manifests, targets and canonical artifacts to actual locked Cargo metadata. Runtime externs come from the target domain; both validated domains remain available for host proc-macro lookup. Multiple artifacts within one domain still fail.

The corrected and original Bench observers share this resolver. The original profile, environment and report observers receive both validated search paths. The production Rust implementations, lockfile and observer source files remain unchanged. The corrected evidence source roster includes the resolver, and its existing workflow runs the new controls.

## Observed validation

- [18 resolver and carrier controls](resolver-18-tests.stderr.txt) passed on the integrated working source. Controls include real host/target duplication, a conflicting second runtime library, changed metadata, source/version mismatches, unowned paths and links.
- [Actual corrected observer](validation-evidence.json): fresh locked Cargo builds reproduced the original ambiguity; the separated artifacts compiled and ran the exact observer with Rust 1.95.0 and `--deny=warnings`. The earlier missing host proc-macro search failure is retained in this record.
- [Actual original observer and three dependent observer constructors](original-validation-evidence.json): unchanged named build-function bodies ran against the recorded locked Cargo snapshot; the original observer exited zero with 5,604 stdout bytes, and profile/environment/report observers compiled with warnings denied.

These records distinguish function-level execution from full test classes. The complete four-method native corrected-Bench qualification is run separately on the published commit; its result must be attached only after execution. Whole-chain qualification remains open.
