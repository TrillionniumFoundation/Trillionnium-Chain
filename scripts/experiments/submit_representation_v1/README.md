# Lossless Submit representation and TLS record costs

The [measurement](submit_observation_v1.rs) is an offline development
experiment under the [project plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It changes no production decoder, negotiated profile, operation budget,
session policy, signature, trust anchor or consensus rule. A compact message
is never sent to a node.

## What ran

Three executions of a release-mode Rust integration test on Linux used
the Rust tree at `e95cc17fcf48fffc87f14e7d1cbb54bc6af63d43`, Rust 1.95.0,
the locked graph and the repository-prepared OpenSSL 3.5.9. The fixture
was added only in an isolated test checkout. Each execution generated six
fresh paired trials with the original local NPQ6 application fixture.
Each trial includes 16 submissions, four application commands and twelve
maintenance blocks. The last command commits an evaluator observation.
This gives no completed training, independent evaluation, gain, adoption
or model-use measurement.

The [first](data/measure1.jsonl), [second](data/measure2.jsonl) and
[third](data/measure3.jsonl) captures contain counters and timings.
The [reader](summarize.py) binds the archived files and experiment source
by SHA-256, validates all 18 trial structures and computes descriptive
statistics. Run `python3 -B summarize.py` to reproduce the report.

* The original receiver took 288 ordinary loopback requests in total.
  Every submitted frame was restored byte for byte and passed through the
  original client checks. The returned node responses succeeded. Every
  receiver was reopened and compared to the producer's tip, state and
  fixture owner observations. Original replay counters and 16 handshakes
  per trial were checked.
* A separate pair of non-dispatching local TLS streams used a private
  protocol identifier and development identities. The streams carried
  the original or compact requests plus a length prefix. Both checked
  the original frames after receipt and acknowledged each with two bytes.
  They used TLS 1.3, X25519MLKEM768, ML-DSA-65 and AES-256-GCM. The
  session experiment compares 1, 4 and 16 requests per handshake. It
  grants no reuse permission to the ordinary endpoint.
* The compact buffer retains the complete signed header and substitutes
  raw bytes for the exact fixed Submit JSON template and its lowercase
  hex. Expansion restores the original body, including its punctuation.
  The marker and raw packet do not grant authentication. Length limits
  apply to both the representation and the original expansion. This is
  a representation comparison with fixed test inputs. An independent
  review would be needed before any production protocol change.

## Results

Median over 18 paired trials, per batch of 16 requests. Bytes include
handshakes, client data and acknowledgments written to the private socket
pair, excluding OS headers. Paired differences are medians of within-trial
compact time minus original time. The final column counts trials where
compact took less time.

| Requests per session | Original bytes | Compact bytes | Saved | Original ms | Compact ms | Paired difference ms | Faster |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2,192,032 | 1,378,685 | 37.10% | 55.888 | 58.655 | +3.586 | 4/18 |
| 4 | 1,810,324 | 996,977 | 44.93% | 18.246 | 17.652 | −0.033 | 9/18 |
| 16 | 1,714,897 | 901,550 | 47.43% | 7.446 | 7.525 | +0.203 | 7/18 |

These elapsed intervals include local session setup, transfer, expansion,
checks, acknowledgments and thread join. The sender has already prepared
the buffers. They exclude node dispatch. There is no consistent latency
improvement across session sizes. The measured byte savings may matter on
limited-bandwidth links. A target-link comparison needs measured goodput
and queueing, including recovery, reauthentication and cold connections.

For the same 288 payloads, median user-space packing time was 153.174 µs
when decoding the hex, 24.532 µs when re-encoding an available packet to
compare it, and 18.765 µs when comparing against a lookup table without
a separate hex buffer. All three encodings were identical. The order
rotated across packets and trials. Expansion took 21.225 µs and the
existing prepared-frame check took 193.660 µs at the median. Ordinary
exchange took 15.573 ms at the median. These stages have different scopes.
Neither summed medians nor the inverse of the packet time is a chain TPS
estimate. All trials share a host and workload family.

## Repeating the measurement

Use a nonroot Linux development checkout with the exact Rust and config
trees, the pinned provider environment from
[prepare_pq_provider.sh](../../ci/prepare_pq_provider.sh), and Rust 1.95.0.
Run `bash scripts/experiments/submit_representation_v1/run.sh` from the
project root. The [runner](run.sh) stages a fresh temporary source archive,
keeps all local outputs in a new temporary directory and prints its path.
A failed build, an empty filter, missing records or a changed command profile
cannot produce a passing summary. Fresh results use separate files. The
archived captures stay unchanged.

During a repeat in a partial clone, the original root-level Git archive
pathspec tried to obtain an unrelated evidence blob even with all 1,518
selected files locally present. With lazy fetch disabled it refused to
create the archive. The runner now exports each named subtree at the
same commit and reads the exact toolchain blob. This change concerns
only staging this isolated experiment. A complete source qualification
still requires the full repository checkout.
