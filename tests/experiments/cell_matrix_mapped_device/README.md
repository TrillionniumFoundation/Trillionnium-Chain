# Read a version map, recover stripes and project on a T4

**On the measured workload, retaining the previous release was the biggest improvement.** Compared with a fresh application-level read of the target, device patches won 46 of 48 case medians. When both policies reused the previous version, transferring changed pages to a resident parent won 38 of 48 against preparing a new complete host copy. The latter comparison has identical local lane reads on both sides.

[The Colab job](mapped.py) ran via HeptaRuntime, reporting a Tesla T4 with Torch 2.14.1+cu130. Materialize the [public generator](../cell_matrix_weight_profiles/samples.py) in a temporary directory, read both the even and parity lanes, reconstruct the odd lane, decompress the selected XZ extents and use MGS2 directory entries to identify changed pages. No network download or per-switch host scan of two complete matrices is needed in this local measurement. Cached directory entries for the parent are prepared in advance. The target directory is read and expanded on each call.

* The first policy starts with an empty application cache. It reads all referenced extents and stages every matrix to device.
* The second reuses unchanged parent pages from CPU memory, reads changed extents and transfers the full matrices.
* The third starts with parent weights resident on device, reads changed extents and transfers changed pages and 64-bit index positions. It still makes a full device-side copy of the parent to keep it immutable.

All paths include file alignment padding, header removal, materialization, a 16 × 1024 by 1024 × 384 projection and synchronization. They check metadata and full weight bytes, projection coordinates and immutable parent before and after the timing series. Equality checks run outside measured calls. Host buffers and the OS page cache can be warm. The workload excludes publication, independent operator transport, training, authorization, model quality and service launch. The result is a task-level device observation, without separate hardware attestation.

## End-to-end local results

Each entry is the sum of six per-transition medians in milliseconds, using seven interleaved calls for each policy per transition. The transitions are G2→G3, G3→G4, G4→G5, G5→G6, G6→G7 and G2→G7. Each independently starts from the indicated prior, without carrying forward a prior call's output. Bytes cover the six requests once. Lane bytes exclude map bytes, file metadata and transport overhead. An independent page is one compressed extent. A bundle compresses the new pages of one publication together.

| Format | KiB | Extent | Empty | CPU reuse | Device reuse | Reused lane bytes | Device input bytes |
|---|---:|---|---:|---:|---:|---:|---:|
| F32 | 1 | page | 779.13 | 163.20 | 156.24 | 1,718,788 | 1,634,688 |
| F32 | 16 | page | 795.06 | 186.61 | 184.65 | 1,967,124 | 2,098,176 |
| F32 | 1 | bundle | 976.18 | 417.23 | 410.43 | 4,882,196 | 1,634,688 |
| F32 | 16 | bundle | 969.30 | 426.74 | 424.72 | 5,318,856 | 2,098,176 |
| F16 | 1 | page | 651.63 | 122.69 | 121.17 | 876,188 | 842,112 |
| F16 | 16 | page | 376.33 | 107.90 | 106.82 | 1,208,104 | 1,311,360 |
| F16 | 1 | bundle | 479.66 | 220.59 | 216.59 | 2,440,016 | 842,112 |
| F16 | 16 | bundle | 488.12 | 234.92 | 234.45 | 2,871,576 | 1,311,360 |

Across 336 rotations the device path was faster than the empty path 319 times and faster than CPU reuse 220 times. Both losses by case median against the empty path came on G5→G6 with 16 KiB bundles. These observations cover a single host. Within-run repetitions do not give independent site-level confidence intervals.

## What to measure at remote sites

For an additive sensitivity calculation, let B denote additional serialized delivery capacity in bytes per second and r the extra non-overlapped seconds per lane read. Compare the 16 KiB page path with the 1 KiB page path using the same six transitions. Include map and lane bytes, and treat map request counts as equal. Using the device measurements, the difference in seconds is

* F32 gives 0.028402324 + 202404/B − 2912r.
* F16 gives −0.014348297 + 307782/B − 1472r.

At r = 0 the F16 choice changes near 21.45 MB/s. At B = 100 MB/s the F32 choice changes near 10.45 µs per extra lane read. This accounting assumes the same local work and no overlap. Coalescing ranges, multiplexing and parallel transfers change the effective read counts and marginal costs. These thresholds guide a future experiment and do not estimate WAN performance. See also [the local directory comparison](../cell_matrix_site_directory/README.md).

## Recheck

Run `python3 -B validate.py`, `python3 -B test_timing.py` and `python3 -B timing.py` here. See [the CPU readback](REFERENCE.md) for reproduction of all 864 counters and byte comparisons. The [original capture](mapped.json) contains 1,008 timings. [The timing table](timing.json) keeps all pairs and grouped totals. For another CUDA observation use a fresh working directory and invoke the absolute path to mapped.py. Verify that new file separately, preserving the original.
