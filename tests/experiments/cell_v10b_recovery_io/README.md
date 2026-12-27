# What the target repair budget leaves out

Replacing one lost slot in the eight-group Cell fixture writes **21,159 B**. The [deadline calculation](../cell_v10b_recovery_windows/README.md) charges **21,439 B** including eight assumed work records. This local decoder also reads **84,636 B** from helpers and **21,159 B** from the reopened output. Two missing slots can share those helper reads. This cuts reads in half relative to decoding each slot independently.

These measurements use public synthetic CRS1 files from V10b candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The new worker is an independent Python file and erasure-code experiment. Native provider costs are drawn separately from already archived receipts. There is no network, remote process, release decision or new native execution.

## Which data survived

The [public replica](../cell_v10b_passive_replica/) contains 13 bindings in each of six streams. The [native retained set](../cell_v10b_retained_shards/) used eight bindings in order 9, 10, 11, 12, 3, 2, 0, 4. The first seven belong to the child. The eighth covers the sole parent-only raw chunk. Together they have 82,040 raw bytes. Eight distinct raw chunks suffice for the specific historic read paths. Preserving every original physical binding instead requires all thirteen.

[verify.py](verify.py) matches each of the 48 retained piece identifiers and widths against the original native publication records. It checks that the final native phase had 22 complete lineage reads with four or more available slots. The archived native four-slot allowance was 84,636 B input, 208,994 B reconstruction and 164,080 B cache. Those last two are logical allowances. The archived provider arena reserved 319,488 B. Its total file lengths were 579,456 B including databases and descriptors.

For each new test the controller creates **only surviving files** in a new temporary directory. The worker receives the widths, expected checksums and schedule. It reads four distinct live inputs per selected group through unbuffered file calls. It recovers the four systematic portions, checks their unpadded data, recomputes both parity portions and checks all six original serialized pieces. It writes only due extents, syncs each updated file, closes it and opens it again to verify the output. The controller compares every final file byte for byte with the originals. This validates the physical piece representation. Parent and child application reads remain evidence from the older native experiment.

## Local allocation and source reads

All 6 singleton and 15 two-slot omissions were tried in each file layout. Each missing pair represents a two-position domain. There are no simultaneous losses of three or more positions. The decoder chooses the first four surviving labels.

| Layout | Files when complete | Logical B | Observed file blocks in B | Source read B per grouped repair | Output B for one / two slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eight retained bindings, separate files | 48 | 126,954 | 319,488 | 84,636 | 21,159 / 42,318 |
| Same bindings, one stream per slot | 6 | 126,954 | 147,456 | 84,636 | 21,159 / 42,318 |
| All thirteen bindings, one stream per slot | 6 | 203,244 | 221,184 | 135,496 | 33,874 / 67,748 |

File allocation uses Linux `st_blocks × 512` on the regular temporary files. This run rounded a 4,177-byte extent to 8,192 B and each smaller extent to 4,096 B. Each 21,159-byte stream occupied 24,576 B. The six-stream example saved 172,032 B of visible file blocks relative to separate files. It also grouped syncs, changing the write layout. This supplies no evidence that a native arena can change its own per-piece rules. The counts exclude directories, inodes, journal, backend duplication and control files. Logical input is the sum of lengths returned by successful `pread` calls. The data were recently written, page cache was left intact and device read traffic was not observed.

## Two consecutive repair rounds

The previous two-round bound for a 2+1+1+1+1 partition is 34,075 charged bytes per round. We tested each possible first pair, using separate files. The second round was quiet or lost one of the four singleton labels. The latter is one deterministic choice per pair, at zero-based index (sum of missing labels) modulo four in the sorted list of survivors. The earlier file remains outside the eligible set. Its replacement is written under a separate name. All groups can be decoded before any new writes.

In round one the worker repairs the first slot in full. For the second slot, the residual 12,636 B fits exactly three large pieces at 4,212 B each. Exhausting all subsets confirms that these three maximize immediate output. Round one writes 33,690 B, charging 34,075 B. The remaining five outputs total 8,628 B, charging 8,803 B. With a new singleton due, round two writes 29,787 B and charges 30,242 B. Every reported charge adds a **modeled 35 B per output piece**. The worker issues no such physical write.

| Round two | How deferred output is supplied | First helper read B | Second helper read B | Total written B | Total readback B | Output kept between rounds B |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Quiet | Decode again | 84,636 | 34,512 | 42,318 | 42,318 | 0 |
| Quiet | Keep generated output | 84,636 | 0 | 42,318 | 42,318 | 8,628 |
| New singleton | Decode separately | 84,636 | 119,148 | 63,477 | 63,477 | 0 |
| New singleton | Share the new decode | 84,636 | 84,636 | 63,477 | 63,477 | 0 |
| New singleton | Keep generated output | 84,636 | 84,636 | 63,477 | 63,477 | 8,628 |

For a quiet second round the merge policy reduces to decoding again. For a new loss, the first repaired slot and the three remaining singletons supply four inputs for every group. Reusing that decode also produces all deferred outputs without the extra 4 × 8,628 B read. In the keep policy only finished output is retained in memory and used for the eventual write. It is never chosen as a helper. These results are specific to the four-file decoder and the selected policies. Other caching choices can change the read counts. A round boundary here is an in-process decision point. Its RAM has no persistence guarantee. With a second loss, temporary files including the retired singleton occupied 372,736 B, compared with 319,488 B active.

## CPU and memory

Each of the 168 scenarios ran in an isolated worker, first forward then in reverse order. A third pass measured memory separately. Rows below report medians across all two-slot omissions. Each row has 30 timed workers and 15 separate traced workers. The verifier prints the singleton rows as well.

| Two-slot scenario | Decode and verify CPU ms | Worker CPU ms | Worker wall ms | Traced Python peak B |
| --- | ---: | ---: | ---: | ---: |
| One round, independent outputs | 5.766 | 7.002 | 7.018 | 132,674 |
| One round, shared decode | 4.027 | 4.838 | 5.049 | 132,130 |
| Quiet second round, decode again | 5.176 | 6.558 | 6.562 | 132,130 |
| Quiet second round, keep output | 4.176 | 5.077 | 5.216 | 132,130 |
| New singleton, separate decodes | 7.725 | 8.970 | 9.114 | 138,165 |
| New singleton, merge | 6.850 | 8.351 | 8.476 | 138,118 |
| New singleton, keep output | 7.495 | 9.084 | 9.121 | 147,146 |

One-round shared decoding reduced helper reads from 169,272 to 84,636 B and used less CPU in 26 of 30 pairs. Median paired CPU savings across all 30 were 2.124 ms. Under a new singleton the merge saved 34,512 helper bytes in every comparison, but used less CPU only 14 of 30 times. Median paired CPU saving was −0.050 ms. Subtracting two marginal medians here gives a misleading sign. The workload is small and this shared local environment has variable scheduling.

Worker time uses process CPU and monotonic clocks. It includes decoding, validation, open, reads, writes, file sync, close, reopen and receipt assembly inside the repair routine. The decode interval covers input checks, coefficient setup, recovery, re-encoding and six output checks. Worker timing excludes startup, controller staging, outer checks, allocation scans, process teardown and JSON serialization. Tracing uses a separate pass with Python's allocation tracker from just before the repair routine. That peak excludes the interpreter baseline and native buffers. A peak can occur before the saved outputs accumulate. Linux process high-water RSS across all workers ranged from 13,184 to 13,804 KiB and can include inherited memory. It is not an incremental buffer measurement. Neither CPU nor memory values estimate native runtime costs.

## Reproduce

Use Linux with Python 3.11 or later and the two sibling public data directories named above. From this directory run the following. The frozen run used Python 3.12.16. New results use a fresh output path.

```sh
python3 -B verify.py
nice -n 10 python3 -B experiment.py --out new-run
python3 -B verify.py --records new-run
```

Use `--experiments PATH` on both scripts to specify a different directory containing those siblings. The experiment also accepts `--temp PATH` for a writable local scratch directory. It runs one small case at a time. Wall time, CPU, high-water RSS and physical allocations can vary. The frozen checker additionally verifies the recorded file hashes and allocation values.

Each [record](records/) row contains mode, omitted labels, later singleton or null, phases, initial allocated B, final active allocated B, CPU ns, wall ns, traced peak B or zero, Linux max RSS KiB and final allocated B including any retired files. Each phase lists helper read B, helper read calls, group decodes, written B, reopened read B, written pieces, modeled charge B, held payload B, synced file count, helper bit mask and decode CPU ns. `again` selects independent one-round outputs. `rescan`, `merge` and `hold` select the two-round paths.
