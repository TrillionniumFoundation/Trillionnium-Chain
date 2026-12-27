# Indexed Cell slices with a whole-group control

On the public four-of-six Cell fixture, **mapping the original files did not reduce the bytes selected**. Caching directory entries as needed reduced directory reads from 119,888 B to 21,240 B over 18 matched original-format cases. A new 4,096 B block layout did more for version switching. With a 69,752 B decoded cache it cut first-pass reads from 104,568 B to 82,772 B and repeat reads from 33,416 B to zero, even with whole-group verification on every reference.

The measurements use ordinary local temporary files and an independent Python decoder. The sources are public synthetic [V10b replica files](../cell_v10b_passive_replica/) from candidate `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The old [dynamic reader](../cell_v10b_dynamic_reads/) and [recovery test](../cell_v10b_recovery_io/) stay unchanged. The additional block layout is a new experiment. It has no native publication or release semantics. No networking, device-level traffic measurement or live access decision is involved.

## Data and comparison boundary

The two versions each contain four 16,384 B Base groups and 59, 27 and 34 B of rules, tokenizer and runtime. Four F32 values in the first Base group are updated. This touches 16 bytes and changes four byte positions, 4,506, 4,510, 4,514 and 4,518. All other data match.

The original control uses the previous eight retained CRS1 bindings, including a separate parent and child first group. It retains the six original serialized pieces for each binding unchanged. The other six common groups each use one preselected representation whose recovered data match both versions. Both declarations are supplied in advance. The experiment stages a parent profile and appends the incremental child data under that fixed choice. It does not demonstrate predicting a future binding.

All layouts use the same experimental binary directory. Each release view contains an 8 B header and seven 72 B group records with raw length, reference count and the full original TCV2 chunk tag, followed by 4 B per block reference. A separate 32 B checksum per distinct directory row is always loaded with the two views. Each 236 B row stores an offset, raw and encoded lengths, a raw checksum and six piece checksums. This is a different local metadata convention from the earlier JSON reader. Costs here include these actual lookup files. Provisioning the public originals, parsing the upstream controls at fixture creation and generating layouts are outside the read measurement.

In the **new LAB1 layout**, each original group is divided into 4,096, 1,024 or 256 B units without crossing group boundaries. The last unit can be shorter. Equal raw byte strings share one stored unit. Each unit receives four systematic and two parity pieces, using the fixture's original coding rows and an 81 B experimental header per piece. Each lookup uses slots 0, 2, 4 and 5. Every miss checks all four input pieces, decodes the full unit, regenerates all six original unit checksums and checks the recovered raw bytes. A LAB1 unit cannot stand in for an original CRS1 piece.

Two query paths have different verification scopes.

- **Full** reassembles the entire requested original group and checks the exact requested version's TCV2 group tag on every reference, even for a small slice or a complete cache hit. The original control always uses this path.
- **Admit** is an additional LAB1-only experiment. The reader first reconstructs both full versions and checks every original group in the same process, retaining no decoded data from the scans. It then reads only complete indexed units covering a query. The verified mapping, files and cached bytes must remain immutable for that session. These local slice reads carry no fresh whole-group check or independent native acceptance. Each new reader pays the full scans again.

## Publication bytes and update cost

The table uses actual successful append sizes and file lengths after sync. The data and index columns cover the final two-version layout. Increment includes the single new unit, its row and checksum, and the complete child view. The parent stays present.

| Unit B | Final distinct units | Six-lane data B | Final index B | Parent total B | Increment B | Pair total B | Pair file allocation B |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16,384 original | 8 | 126,954 | 3,224 | 104,308 | 25,870 | 130,178 | 163,840 |
| 4,096 LAB1 | 20 | 114,354 | 6,536 | 113,404 | 7,486 | 120,890 | 143,360 |
| 1,024 LAB1 | 66 | 129,030 | 19,248 | 145,208 | 3,070 | 148,278 | 176,128 |
| 256 LAB1 | 246 | 213,054 | 69,024 | 279,392 | 2,686 | 282,078 | 299,008 |

For one changed unit of length n the increment is 6 × (81 + ceil(n/4)) + 236 + 32 + child view length. Relative to 16 touched bytes, the four logical write multiples are 1,616.875, 467.875, 191.875 and 167.875. Using the four actually differing bytes multiplies those ratios by four. The smallest increment still comes with the largest complete index and total storage. The memory and deduplication benefit of tiny units is fixture-dependent. The first Base group contains a padded header, with one all-space unit repeated three times at 1,024 B and fifteen times at 256 B. Allocation is Linux file `st_blocks × 512` after each stage. Filesystem metadata, writeback traffic and journal cost were not observed.

## Small ranges, mapping and resident indices

A reader opens a directory and the four selected lanes. `pread` reads a 236 B row and four exact extent ranges on a decoded-cache miss. `mapped` uses read-only mappings of the same five files and copies the same slices. `memo` keeps a directory row after its first lookup and uses range reads for payloads. `all` reads every row once at startup and uses the same payload ranges. Mapped byte counts describe slices returned to the application. Physical page fetches and occupancy of mapped files can differ.

Each of the 18 cases per mode below includes setup, one cold trace and one immediate repeat. The aggregate collects three traces, three cache caps and two orders on the original data. Each mode also reads 1,336 B of views and row checksums per case. The CPU and wall values are medians across the 18 mixed cases, with limited repetitions.

| Original reader | Directory read B | Payload read B | Median CPU ms | Median wall ms |
| --- | ---: | ---: | ---: | ---: |
| pread | 119,888 | 7,212,936 | 11.902 | 11.923 |
| mapped | 119,888 | 7,212,936 | 11.863 | 11.874 |
| memo | 21,240 | 7,212,936 | 9.830 | 9.836 |
| all | 33,984 | 7,212,936 | 13.304 | 13.753 |

If a reader makes M misses over D distinct units in a directory of N rows, the three directory byte budgets are exactly 236M for range or mapped access, 236D with memoization and 236N with preload. Memoization retains up to 236D serialized bytes plus object overhead. Preload retains 236N and can use a single read. The observed time differences give no platform-independent speed ranking.

## Workloads and costs

**Edit** reads the changed 16 B span six times in order P, C, C, P, C, P. **Scatter** starts with that span in P and C, then uses 30 deterministic pseudorandom 16 B aligned positions across the four Base groups of both versions, for 512 B delivered. **Switch** reads complete P, C, P, for 196,968 B delivered. The decoded cache uses LRU within a cap of 0, 16,384 or 69,752 B. Index storage, file mappings, current decoded output, temporary buffers and interpreter allocations sit outside that cap. Cache peaks in the records refer only to retained raw payloads.

All reported first-pass reads include both views, row checksums, fetched rows, any required full scans and actual source piece reads. A repeat adds only new file reads in the same reader. The temporary files were recently written and OS caching was left active. Cold refers to a fresh application cache. Zero repeat bytes can still involve substantial verification and memory traffic.

| Full checks, memo directory | Switch first / repeat, cap 69,752 B | Scatter first / repeat, cap 69,752 B | Switch first / repeat, cap 0 B |
| --- | ---: | ---: | ---: |
| 16,384 original | 104,568 / 33,416 | 186,304 / 150,372 | 207,008 / 203,784 |
| 4,096 LAB1 | 82,772 / 0 | 80,968 / 0 | 221,984 / 215,448 |
| 1,024 LAB1 | 105,268 / 0 | 103,464 / 0 | 281,352 / 262,104 |
| 256 LAB1 | 211,060 / 0 | 209,256 / 0 | 517,752 / 448,728 |

The decoded union of the two first groups and all shared content needs 82,040 B for the original control. At 4,096 B it needs exactly 65,656 + 4,096 = 69,752 B. In the full switch the smaller units fit, while the original incurs two large-group misses during the measured repeat. With no decoded residency, the extra pieces and headers dominate.

| Memo, no decoded residency | Setup including admission B | Edit first / repeat B | Scatter first / repeat B |
| --- | ---: | ---: | ---: |
| Original full | 1,336 | 102,056 / 100,248 | 537,172 / 534,656 |
| 4,096 full | 1,816 | 109,076 / 106,080 | 571,588 / 565,760 |
| 4,096 admit | 150,168 | 176,688 / 26,520 | 291,608 / 141,440 |
| 1,024 admit | 193,984 | 202,072 / 8,088 | 237,120 / 43,136 |
| 256 admit | 368,176 | 371,656 / 3,480 | 386,736 / 18,560 |

For zero decoded residency and a fixed repeated trace the directory has no new rows after one pass. Thus the model for k passes is first + (k − 1) × repeat. Only the first two passes were measured. Applying this formula to the seven full or admitted layouts, the smallest Edit total is original for k = 1–2, 1,024 B admitted for k = 3–37 and 256 B admitted from k = 38. Scatter changes from 1,024 B admitted to 256 B admitted at k = 8. For complete Switch without raw residency the original has both the lowest first-pass and lowest repeat cost. These are byte comparisons under the stated verification scopes. The admitted variants require the immutable-session assumption and cannot replace a mandated fresh whole-group check.

## Reproduce and audit

Run on Linux with Python 3.11 or newer. The records use Python 3.12.16. Keep the adjacent dynamic read and recovery I/O scripts and public replica files available. Both commands accept `--experiments PATH` for the public experiment root and the runner accepts `--temp PATH` for scratch files.

```sh
python3 -B verify.py
nice -n 10 python3 -B measure.py --out new-run
python3 -B verify.py --records new-run
```

[verify.py](verify.py) independently reconstructs the original systematic data, derives the group cuts and exact byte deduplication, checks ordered query output and recomputes all three phases using a cache keyed by raw bytes. It checks 504 cases with 1,008 query passes. Each of the four sizes runs in forward and reverse order, in separate workers. Each case reopens the files and clears application and decoder caches. Timings sum initialization and both trace phases and exclude publication, worker startup, final file closing and controller checks.

Each [record](records/) lists the parent and incremental stage as new units, appended six-lane bytes, row bytes, row-checksum bytes, release map bytes, cumulative length and allocation. A case lists path, index mode, trace, raw cap, control bytes and three phase arrays for setup, first query and repeat. Each phase lists row bytes, payload bytes, range or slice calls, raw cache hits, misses, decoded bytes, whole-group check bytes, cumulative resident peak, ending residency, row retention bytes, CPU ns and wall ns. The fixed control read is outside the per-phase byte columns and included once in the first-pass total.
