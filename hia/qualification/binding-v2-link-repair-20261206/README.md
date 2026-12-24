# BindingV2 formal link repair — 2026-12-06

The fresh original Cargo build exposed an incorrect Rust reference-adapter search
path: Cargo published `trnm_service_settlement` at the top-level `debug` directory,
while the selected Borsh artifact and transitive libraries were in `debug/deps`.
The adapter searched only the first location and failed with E0463.

The test helper now adds each distinct parent directory of the two actual Cargo
artifacts. Compiler pinning, bundled SQLite, locked/offline dependencies, the
160-second Cargo deadline, two build jobs, 60-second adapter deadline and the
original three formal tests are unchanged.

The recovered source passed all three tests with zero errors, failures or skips
in 75.173 seconds. Both Direct and Selfhost paths executed the decode, original
value/ID and capacity/refusal assertions. The runner passively captured actual
Cargo output; this suite wall time is a validation observation, not a production
performance claim.

The report, raw stdout/stderr, actual Cargo events, compiler hashes, six source
fences and runner are retained here. Independent readback checks the three test
rows, successful actual Cargo event, two distinct artifact directories, unchanged
source inputs and all 132 temporarily preserved dependency artifacts. Those
intermediate artifacts are not a complete qualification archive in this directory.

An executor reset deleted the first temporary checkout, its logs and artifacts.
`executor-reset-observation.json` records only the outcomes still visible in tool
responses; it does not recreate their missing bytes. This report uses the fresh
post-recovery run. The separate full Service Unix socket fixture failure remains
open, and whole-chain qualification is not granted by this test-harness fix.

A later executor reset removed the temporary native artifacts and retained Cargo dependency files. The formal test logs, original invocation, source identities and dependency manifest in this directory survive. The observed local test pass is retained; complete artifact replay remains unavailable from this directory.
