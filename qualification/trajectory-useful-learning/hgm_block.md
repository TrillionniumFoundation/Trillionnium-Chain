# Eight-column HIA blocks cut the measured moment time in half

[Preregistered comparison](hgm_block_plan.md) · [Assembly generator](hgm_block.py) · [Worker protocol](hgm_bench.py) · [Build and buffer checks](hgm_block.json) · [All timings](hgm_block_cost.json) · [Original contract](hgm.md)

The input, validation order and output layout match the original HGM1 operation. For each feature row i with l=49−i remaining Gram columns, a width w program does floor(l/w) full passes and l mod w scalar tails. Each full pass loads the left value once and updates w different accumulators. The ten class sums take one more pass over the same packet. The validated class selects exactly one accumulator to increment. The current implementation has no SIMD instructions added by hand. Each Gram and class output receives the same ordered addends as previously, and the same signed bounds apply.

The first two-column compile attempt used an 18-argument histogram branch and exited with status 2. The [stock limit](https://github.com/TrillionniumFoundation/Hepta/blob/f33d8da316de8fdf27b504371f1a5310997ff548/docs/HIA_SELF_HOSTING_CORE.md) is 16. Using scalar selects within the histogram block reduced the largest argument list to 16. All tested widths compiled with the same backend. No compiler settings were changed.

|Variant|Full scans|Library bytes|Median calls, s|Median worker, s|
|---|---:|---:|---:|---:|
|Scalar|1715|21352|2.621|2.795|
|2 columns|674|25448|1.469|1.665|
|4 columns|410|25448|1.419|1.627|
|8 columns|350|25448|1.262|1.422|

Medians use three rotated runs. Each cell times a set of three 16,384-row packets with a repeated extreme, exact cancellation, and a 256-row signed subblock repeated 64 times. Worker timing includes transporting the three frames to one process. It includes the native calls. The three rotations do not fully balance four orders. No statistical significance or throughput across devices is inferred. The 8-column median speedup was 2.08 for the native calls and 1.97 for the worker. The maximum scan-count improvement is larger because a wider scan does more work per record.

Every variant matched all 26 expected statuses and output buffers in its initial run, then all three maximal packets in all three trials. The winning variant was rebuilt in another directory and passed all 26 again. The oracle uses exact integers. Build time includes compiler and toolchain pin checks. The generator is a development tool emitting the textual program. Calls use the pinned native HIA backend. No claim is made about full training, service usefulness or settlement.

After preflight with the [same environment](hgm.md), run from this directory. The timing file and local winner may change.

~~~sh
python3 -B -m unittest test_hgm test_hgm_block
python3 -B hgm_bench.py "$CANDIDATE" "$HEPTA" "$NATIVE_COMPILER" "$OUT/new_times.json" | cmp - hgm_block.json
~~~
