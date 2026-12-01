# First isolated workflow execution: preparation failures preserved

Exact Cookie merge `0f762e5cca8e7388e9b674fe49a02e305626cd5b` ran in [run 46590565598, job 142447097233](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46590565598/job/142447097233). The unchanged original Host controller stopped before native execution because this new workflow wrote `source-before.json` while the controller requires `source.json`. There is no from-zero manifest or new business-target result in this execution.

Actual PublicV3 execution passed 289 controls with two original explicit experiments ignored. All five original Python entries passed 376 controls; the original inventory, repository/Markdown and CI checks passed. Pinned Rust 1.95 formatting passed. Before/after complete source identities match. Full workspace/all-target/all-feature Clippy failed with E0599 because this workflow omitted the existing pinned OpenSSL 3.5.9 provider preparation; the runner system OpenSSL lacks the required `private_key_from_seed` API.

The followup changes the source receipt filename and invokes the unmodified `prepare_pq_provider.sh`, as the original protocol/Rust lanes do. The Cookie production code, original Host controller, native tests, pressure/refusal assertions, time windows and resource budgets remain byte-identical. It requires a new exact-source execution; these component passes do not qualify the new run.

`INITIAL_0f762e5c.zip` is the entire unmodified 90737-byte provider artifact, SHA-256 `9899b027cfe16ad3dda765f4c983998f1c09677c9a7ccadb8b1cf5b1b0a959c0`. The complete decoded job log and member hashes are retained alongside it. No native improvement, full integration acceptance or production activation is claimed.
