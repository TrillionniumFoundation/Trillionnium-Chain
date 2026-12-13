# Retained Colab CPU revocation-model execution

Original request `trnm-ccee9c-revocation-dag01` completed through the configured
HeptaRuntime compute router. The provider record identifies Colab, CPU and
provider request `hc-19b1753590878dc16ba1b1191366e1912b6518cf`.

The router reached `COLLECTED`, `compute_succeeded=true`, and confirmed release
of the same owned runtime. Allocation, kernel submission, run submission and
release submission each occurred once. A temporary SSH connection error did
not imply the cloud computation had terminated unsuccessfully; the original
durable execution was queried and its actual result recovered.

The exact capsule SHA-256 is
`ec91b01ffd8f1980d9537e5a902504cd39c897d8de2456a54ae6d52a1285fa95`.
The task ran for 14.669542695 seconds on Python 3.13.18, Linux, with two visible
CPUs. This is a host-CPU result, not a GPU result or a timed-duration campaign.

| Check | Passed / planned |
| --- | ---: |
| Unit methods | 39 / 39 |
| Random DAGs | 128 / 128 |
| Repeated-ancestry oracle comparisons | 1536 / 1536 |
| Independent linear oracle comparisons | 1536 / 1536 |
| Monotonic withdrawal checks | 1536 / 1536 |
| Benchmark configurations | 18 / 18 |
| Measured comparisons, each against both oracles | 54 / 54 |
| Warmups, each against both oracles | 18 / 18 |

There were zero failures, errors or skips. `revocation_report.json` retains
source hashes, all denominators, graph commitments and raw timings.
`revocation_benchmark.csv` and `revocation_tests.txt` are the actual collected
artifacts. The run/collect receipts, output manifest, terminal process records
and complete version-bound transport receipts are preserved alongside them.

Run the [read-only evidence checker](../../../formal/source-revocation-dag-v1/verify_retained_colab_v1.py)
to compare receipt identity, all artifact bytes, the five computation modules,
the frozen capsule and the complete finite plan. The checker prints a result;
it does not alter these files or interact with the original cloud task.

The provider identity comes from the configured runtime channel and its original
receipts. It is not independent hardware or cloud-provider cryptographic
attestation. The accepted scope remains `finite_reference_model_only`; all
production, FinalUse, real-model-loading and quantum-security fields stay false.
