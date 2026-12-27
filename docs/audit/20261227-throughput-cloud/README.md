# V12 throughput reader reproduction on Colab

Date: 2026-12-27 (America/New_York). Scope: functional reader controls only.

The frozen public source revision is `7036395693dc3d8512d6fe15b41281c0254c8afe`.
The standalone submitted script is `colab_v12_throughput_readers.py`, SHA256
`2e1d50a88bb251882cb96a76f4d7dd2ddaf9b415db528139824777429fd4cd22`.
It embeds 29 unchanged public Git files (832,234 uncompressed bytes), validates
each byte length and SHA256 before extracting, runs only the four explicit test
scripts, and checks source immutability after the run. It does not clone a moving
branch or install third-party packages.

The request `chain-audit58-v12-readers-20261227-v1` used the existing HeptaRuntime
fixed `hepta-compute` route, an authenticated Colab account with no active runtime,
CPU, and the existing `public-ml-600s-work1g-art32m-v1` contract: 600 seconds wall,
1 GiB work files, 32 MiB artifacts. Each test process had its own 30 second
timeout. No resource profile, quota, account route or existing runtime was changed.

All four original test processes exited zero: 57 + 13 + 4 + 11 = 85 tests.
The remote provider terminal state was `succeeded`; `collect` returned `COLLECTED`,
verified all requested artifacts, and released the runtime/kernel owned by this
request. The provider receipt does not expose a separate top-level numeric Python
exit field; its success state, the four recorded subprocess exits, and operator
execute/collect exits are kept distinct.

Files `cloud_85_result.json`, `cloud_85_source_manifest.json`, `cloud_85_stderr.log`,
and `cloud_85_stdout.log` are the exact requested artifact bytes. `provider_stdout.log`
and `provider_stderr.log` are the exact task log bytes obtained through collection.
`cloud_receipt.json` is a clearly marked privacy-filtered representation of the
execution/collection receipt; it omits account identities, endpoints, runtime/session
identifiers and machine-local paths. Its manifest permits verifying the raw artifacts.
`local_reverification.json` records a second local comparison of downloaded source
hashes against the original Git objects and suite logs against the result file.

A concurrent read-only `inspect` returned `ACCOUNT_OR_REQUEST_BUSY` while execution
held the request/account lock. This intermediate response is retained in the receipt;
the execution was not retried under a new identity.

For local functional reproduction, run the submitted standalone script from a new,
empty directory with Python 3.13.18. It creates the source directory and four artifacts.
Do not run it in a directory containing an earlier `cloud_public_v12_source` tree.
For a new cloud reproduction, use a new explicit request identity and an actually
available account through the fixed public profile; the old request identifies the
completed original execution and must not be overwritten.

These controls cover counter arithmetic, evidence qualification, timing/denominator
handling, component-transfer accounting and discovery accounting. They do not run
the native consensus/network, a WAN campaign, model training, or the original R9
performance cohort. Their count or runtime is not transaction throughput.
