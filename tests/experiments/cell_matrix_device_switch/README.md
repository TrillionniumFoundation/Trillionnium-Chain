# Version changes from CPU memory to a T4 projection

Two separate CUDA runs on a Colab Tesla T4 through HeptaRuntime, PyTorch 2.14.1+cu130. All inputs are generated, using the exact six public releases in [samples.py](../cell_matrix_weight_profiles/samples.py). Each case holds an immutable parent and a reusable output array. Remove the 88-byte file headers, combine the three matrices as 384 × 1024, replace the selected groups and apply a 16 × 1024 one-hot projection. The code checks every weight byte, parent and probe result before and after each timed series. No private weights or user prompts enter these tests.

## How to read the measurements

* [handoff.py](handoff.py) prepares pinned payloads and index arrays before timing. Each of 23 rotations includes an entire copy, groups of 1,024 elements and groups of 32. The sparse paths also read and copy a full parent on the device. All include the projection and device synchronization.
* [staging.py](staging.py) times 21 rotations of four paths. The baseline pins and transfers the full target. The second uses a known, pinned index and performs host selection and pinning on demand. The third scans both arrays on the CPU to generate the index, then stages the changes. The fourth assumes the whole target already resides in accelerator memory. All four include projection and synchronization. The 64-bit index transfer counts against sparse copies.
* Across the two jobs there are 1,836 timed calls. These are repeated, interleaved calls on the same small set of arrays. Medians are reported separately for each pair and each run. They include Python launch costs and allocator reuse. They exclude training, manifest validation, networking, release preparation and cold worker startup. The jobs reported CUDA execution and satisfied device-level equality checks. This is application evidence from one provider, without independent hardware attestation.
* The 16 columns alone give equal F16 outputs on G3 and G5. Independent full-array comparison remains mandatory. The host reader recomputes 6,144 selected scalars per target and all changed groups from source bytes. It cannot recreate a past GPU execution or its time.

| Profiles | Full, prepared (µs) | 32, prepared (µs) | Full with pin (µs) | 32, given index (µs) | 32, scan (µs) | Target resident (µs) |
|---|---:|---:|---:|---:|---:|---:|
| F32 | 185.5–189.9 | 117.1–130.4 | 351.2–368.1 | 219.6–302.1 | 1748.5–2130.6 | 80.9–83.2 |
| F16 | 102.7–106.8 | 98.3–106.9 | 199.1–203.2 | 177.8–239.1 | 1882.9–1973.8 | 53.2–57.8 |

A smaller payload did not guarantee shorter elapsed time. F16 transitions G2→G3 and G5→G6 lost to the full copy in both 32-element comparisons. Scanning on demand lost all 252 paired comparisons. Known-index F32 won all 126. Ranges give per-transition median extrema, not confidence bounds. The two jobs have different baselines and no shared wall clock.

Under a hypothetical deployment where a worker scans once and can reuse the same offset plan across k independent copies, let F, K, S be the staging medians of full, known-index and scan. The model prefers the plan if kF > S + (k−1)K. For F > K the first strict win is max(1, floor((S−F)/(F−K))+2). The observed F32 range is 12–28 copies and F16 is 73–130 where a finite threshold exists. These counts describe the model. They exclude distribution of the plan. A single resident projection needs no additional switch. Send pre-identified changes only where their production and checking costs are accounted for.

## Recheck

Run `python3 -B test_verify.py` and `python3 -B verify.py` here with the sibling generator present. The latter prints [summary.json](summary.json). For fresh CUDA observations run each job in its own empty working directory using the script's absolute path. Both write a JSON file in that working directory. Retain the original observations separately. Raw nanoseconds vary with the device and load.
