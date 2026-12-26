# HGM1 exact moments for a fixed readout

[Specification](hgm_plan.md) · [HIA source](hgm.hepta) · [Independent Python integer oracle](hgm.py) · [Output digests](hgm.json) · [Wall time in ns](hgm_cost.json)

All 12 valid frames yielded the exact 1,715 signed words. All 13 invalid frames returned the specified nonzero status with unchanged output. The guard regions, input, scratch and extra output capacity were checked in a separate process. A second build and run gave identical non-timing results. The isolated arithmetic component grants no authority to the caller and establishes no evidence that the observations occurred or that a consumer benefited.

## Invariants

The input n lies between 1 and 16,384. The length check uses 8+100n and the validation loop examines each of the 50 words in every row before accepting any output write. The last two words must encode the intercept and a class. All 49 unbiased coordinates then have magnitude at most 4,096. The signed product magnitude is at most 2²⁴, so any partial sum of products is bounded by 2³⁸. Class sums are bounded by 2²⁶. Unsigned subtract, multiply and add modulo 2⁶⁴ give exactly the desired two's complement words. The unused class index on Gram entries may wrap in the unsigned offset calculation. It is never used as an address or a divisor. All actual input offsets remain within the checked frame. As in the original loader the caller supplies separate buffers.

For row i zero-based, byte offsets in a row start at 2i and advance through 96 for the Gram products. Offsets 98 through 116 in the column counter denote class sums 0 through 9. For these sums the actual label address always uses 98. Each output word is stored once. Hence the writes cover exactly 8(49·50/2+49·10) bytes. For a concatenated sample stream the integer sums add by partition. Scaling the first kind by 2⁻²⁴ and the second by 2⁻¹² recovers the Gram and target cross-products in feature units. Combining packets requires compatible representations, a count bound, duplicate handling and the right to use each source. Even exact moments can reveal information about observations.

## Measurement and replay

The literal program uses the byte helpers from [the earlier residual verifier](head_residual_q72_d65.hepta). The pinned native compiler produced a 21,352 byte shared library. Preparation and build took 171 ms. The child process measurement took 2.898 s across 25 jobs including request serialization, transfer, native calls, guards and response parsing. The two maximum-size calls took 1.579 s and 0.891 s. Creating the synthetic panel and independent oracle is extra. HIA is useful for a bounded, reproducible arithmetic contract here. This implementation scans the entire packet once per output, so these checks do not imply high training throughput.

After project preflight in the qualification directory, use the original candidate objects from revision f11f84e83efb62e46dd8e1b23fc58fb041af00ec, a clean Hepta toolchain at f33d8da316de8fdf27b504371f1a5310997ff548 and the corresponding native-compiler from the pinned bootstrap. GNU ld 2.44 was used. Different linker versions can change the binary and the recorded provenance.

~~~sh
python3 -B -m unittest test_hgm
python3 -B hgm.py "$CANDIDATE" "$HEPTA" "$NATIVE_COMPILER" "$OUT/observed.json" | cmp - hgm.json
~~~
