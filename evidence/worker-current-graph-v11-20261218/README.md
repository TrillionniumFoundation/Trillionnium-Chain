# Current Worker V11 source controls, 2026-12-18

The [new V11 route](../../hia/platform/worker_ingress_graph_v11/README.md)
retains complete original Worker suites and qualification logic while admitting
only the current V7/V41 graph. This evidence covers the source derivation,
source/input controls, and actual command loading. It does not contain a
complete native Worker reference/candidate qualification.

All ten new controls passed. The three actual `python -m` module entry points
loaded their complete derived code and returned their original help normally.
The eight selected new files still match the recorded final source identities.
The original V41 document/input-domain suite subsequently passed all 65 tests
against the real b77 baseline objects, with 29 members and 162 locked registry
packages. It did not run Cargo or substitute for the native feature matrix.

The earlier local V41 checks failed because the sparse historical checkout
lacked the baseline commit or three historical Cargo blobs. Those failures and
full raw outputs remain in `controls`. Recovery fetched the exact Git objects,
checked their blob and SHA-256 identities, and did not overwrite the current
source tree. The successful original rerun is in
`controls/after-baseline-blobs`; the recovery command and bytes are in
`baseline-object-recovery`.

The original 390/458 Worker binary tests and two five-test integration suites
retain their original 1200/60/60-second limits. No filter or ignored test is
added. Actual current native execution, the current Witness consumer and the
separate original M12/Node feature contexts require their own complete source,
dependency, execution and output evidence. All acceptance flags above remain
false for those unexecuted paths.
