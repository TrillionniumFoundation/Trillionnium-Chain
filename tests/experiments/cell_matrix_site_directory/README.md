# Select, locate and resume a six-version weight archive

A fresh local reader assembled version 4 after two individually incomplete
site snapshots. In the selected synthetic F32 layout it reopened a 1,592,446 B
checkpoint, fetched 4,384 B of additional lane data and read 962 B of
directory and map files. It then read versions 5, 7 and 4. Every successful
output matched the expected bytes of the requested generation by digest.

This is a file interface over three **preconfigured local site directories**
in one Linux environment. The reader looks up the actual offers per origin.
It has no route to find a fourth location. There is no DHT, independent
operator, network transport, signed authority or native activation. The
archive is a trusted static test input. The checkpoint stays within that
same archive. The tests use synthetic public weights.

## Try it

Use Python 3.10+ on Linux, with the sibling
[cell_matrix_weight_profiles](../cell_matrix_weight_profiles/) directory.
The default checker uses its generator and twelve records, reconstructs
the 255 candidate costs and checks every receipt from publisher byte
assignments independently of the client parser. The full replay also
rebuilds the site files, runs isolated Python clients, compares all
non-clock fields and exports four real selections. Temporary trees are
removed on completion.

```sh
nice -n 15 python3 -B check.py
nice -n 15 python3 -B replay.py
```

To keep a local copy for further reads use a new scratch directory.
Only the selected layout is written. The isolated reader requires
`client.py` and the three staged directories. It receives no matrix
generator, source snapshots, training data or entry from the score table.

```sh
work=$(mktemp -d /dev/shm/cell-sites.XXXXXXXX)
nice -n 15 python3 -B choose_local.py calibration/normal32.json --intervals --stage "$work/sites"
python3 -I -B client.py "$work/sites" get --version 5 --part mixed --out "$work/selection.bin"
python3 -I -B client.py "$work/sites" get --version 7 --part all --out "$work/version7.bin"
```

The output is a raw concatenation in the stated order. The selection
contains exactly 4,170 B and the complete view 1,573,202 B. The job
receipt identifies the version, selection and output digest. In this
example compare it with `outputs` in `records/normal32-TTPPBB.json`.
There are no native runtime or permission claims attached to these bytes.

## A decision before issuing client requests

The publisher has all six public snapshots at deployment. This is a
snapshot archive decision. A future release with new contents needs
a new cost measurement. No measured reader order, cache hit rate,
elapsed time, availability event or recovery result enters the selector.
The exercise uses the earlier repeating F32 reference and the seeded
near-normal F32 and F16 profiles. Each view has three 128 by 1,024
matrices, 88 B per header, a 44 B rules file and a 30 B runtime.

Each distinct page keeps its first origin. XZ preset 1 encodes each
group, alternating bytes into two equal lanes. A third lane holds
their XOR. A compressed MGS2 map describes the exact extents and offsets
needed by the selected version. Each site holds one lane of each origin
and a copy of each map when fully provisioned.

- The four fixed layouts use 16 KiB or 1 KiB pages with one bundle per
  origin (B) or one stream per novel page (P). Their measured lane and
  map lengths agree with the twelve earlier records.
- The 81 other plans keep 1 KiB references throughout. Each origin may
  independently use B, P, or T. T combines only first-seen pages of the
  same matrix and 16 KiB tile into an extent. Edits no longer require a
  full replacement tile. Origins 6 and 7 introduce only their runtime,
  so those two positions use B. Letters are in order 2 through 7.
  The map uses format flag 2. Distinct choices can tie, particularly
  when each changed tile has only one new page.
- Scores use exact compressed lengths, including the map, from every
  candidate. Ties retain the first candidate in enumeration order.
  For each profile compute S as total logical bytes for three lanes,
  three map copies and three site inventories. F sums six independent
  cold full reads. Q sums one independent cold 1 KiB read per version,
  averaged uniformly over complete aligned 1 KiB file regions of the
  three matrices. There are 1,536 such regions per F32 version and
  768 per F16 version. Each cold read pays all three inventories and
  one current map. Each distinct required extent contributes two lane
  lengths. Both F and Q include all six versions.
- Minimize `S + f × F + p × Q`, giving one stored byte and one input
  byte equal weight. Defaults are f and p equal to one. Configure
  `--full` and `--page` as nonnegative counts or fractions. This is
  a byte objective without latency or price assumptions. The reader
  reproduces F directly. Q is calculated from actual extents and a
  declared distribution. The targeted reader examples below use
  fixed locations outside the optimization.

| Profile | Pick | S B | F B | Q B | Objective B | Best fixed B |
|---|---|---:|---:|---:|---:|---:|
| Repeating | 16B | 9,165 | 24,051 | 15,376.33 | 48,592.33 | 48,592.33 |
| F32 | TTPPBB | 2,991,933 | 8,895,069 | 97,553.31 | 11,984,555.31 | 12,291,025.75 |
| F16 | TTBPBB | 1,483,437 | 4,390,521 | 93,947.28 | 5,967,905.28 | 6,268,851.17 |

**Deployment volume can reverse this ranking.** With equal repetition
counts f = p = t, each candidate gives a line of slope F + Q and
intercept S. Intersect its 84 pairwise lower-cost half-lines to get its
full interval. The last switch to 16P is at
`131172480 / 13487831` for F32 and `16097328 / 1653985` for F16.
At nine complete rounds both select TTPPBB. At ten both select 16P.
For F16 the initial TTBPBB advantage over TTPPBB at t = 1 is only
42.91 objective bytes. The counts describe a planning model, with no
inferred user population. The checker tests each envelope boundary and
interior. The captures use Linux tmpfs, Python 3.12.16 and zlib 1.4.
Other compressor versions and allocation units may change exact costs.

## Locating and combining pages

The caller chooses one archive root, generation and subset. Each lookup
reads three 56 B inventories. They advertise geometry and six origin
rows with lane role, map size and file length. The reader takes one
compressed map for the chosen generation. It expands its runs, selects
only requested file coordinates and deduplicates the immutable
`(origin, encoded offset, encoded length, decoded offset)` references.
The reader collects two distinct lane roles per missing extent and
merges adjacent ranges only within the same file. It never fills a
gap with extra data. Roles rotate as (site + origin) modulo three.

For a normal deployment all sites offer their lane. The reader picks
the first two eligible sites, so this case uses data from sites 0 and
1. Recovery below needs all three site directories. No interactive
lookup outside these configured sites occurs.

The table shows actual cold F32 reads at version 5. Matrix refers to
matrix 0 plus rules and runtime. One takes 1 KiB at byte 131,072 of
matrix 0. Mixed takes that page, another 2,048 B later, one page each
from matrices 1 and 2 at byte 131,072, then rules and runtime. All
takes the three complete matrix files, rules and runtime.

| Layout | One input B | Matrix input B | Mixed input B | All input B |
|---|---:|---:|---:|---:|
| 16P | 16,242 | 492,890 | 47,154 | 1,476,634 |
| 1P | 9,774 | 564,394 | 13,214 | 1,675,450 |
| TTPPBB | 2,126 | 510,410 | 34,122 | 1,494,154 |
| Output B | 1,024 | 524,450 | 4,170 | 1,573,202 |

A single policy does not win every query. Grouping adjacent extents
changed the F32 TTPPBB complete version 5 from 234 lane reads to 12.
Across the 28 paired complete version 5 and 7 controls, the same
26,351,272 lane bytes needed 17,228 individual reads or 432 merged
reads. These count `pread` calls. The inventories and maps contributed
49,815 B in each set. Timing order was fixed, so this is a call count
comparison.

## What retained pages buy

Each policy runs complete requests for 2, 3, 4, 5, 6, 7, 5 and 2.
Every call rereads inventories and the selected map. The None policy
discards all decoded pages after each output. One retains just the requested
1 KiB location in matrix 0 from the latest view. Last retains just
the most recent complete view. Union retains every distinct reference
admitted so far. The limits refer to inter-request raw data. Output,
transient decoded extents and process resources are additional.

| Layout | None B | One B | Last B | Union B | Last peak B | Union peak B |
|---|---:|---:|---:|---:|---:|---:|
| F32 16P | 11,813,323 | 11,813,323 | 4,310,331 | 2,220,723 | 1,573,202 | 2,359,784 |
| F32 1B | 14,078,516 | 14,078,516 | 7,785,200 | 1,951,920 | 1,573,202 | 2,114,024 |
| F32 TTPPBB | 11,865,918 | 11,863,750 | 3,976,874 | 1,992,806 | 1,573,202 | 2,114,024 |
| F16 TTBPBB | 5,858,390 | 5,858,390 | 2,099,354 | 988,390 | 786,770 | 1,065,448 |

One reported three hits on each selected near-normal profile. It
saved 2,168 B for F32 and zero for F16. A hit saves lane bytes only
when every reference required from that extent is available. Receipt
identity includes the original extent, so identical subregions embedded
in different coarse pages can occupy two cache entries.

## Recovering from complementary directories

Each source snapshot was staged with only the advertised files. For
origins other than 4, only sites v modulo three and (v+1) modulo three
hold a lane of origin v. For origin 4, snapshot A has only site 1 and
snapshot B has only site 2. All maps remain available. A client in A
requests version 4, saves every completed reference and the available
partial lane ranges, syncs and exits. A separate empty client in B
also defers version 4. A third process reopens A's checkpoint in B,
then reads versions 4, 5, 7 and 4 in order with union retention.

| Selected layout | First site input B | Saved raw B | Saved partial B | State file B | Resume lane B | Resume controls B |
|---|---:|---:|---:|---:|---:|---:|
| Repeating 16B | 4,253 | 1,442,100 | 292 | 1,463,594 | 292 | 241 |
| F32 TTPPBB | 1,480,982 | 1,564,980 | 4,384 | 1,592,446 | 4,384 | 962 |
| F16 TTBPBB | 729,493 | 778,548 | 3,840 | 793,870 | 3,840 | 629 |

For F32 the 1,532 complete references and nine incomplete extents
take 12 B of header, 15 B per decoded entry and 10 B per partial
range in addition to their contents. Reopening reads the complete
state file. Total site input for the two attempts is 1,486,328 B.
A direct complete request costs 1,485,366 B. Their difference is
one repeated inventory and map, with no repeated lane data. Local
state write plus read adds 3,184,892 B. Subsequent F32 requests
cost 132,714 B, 308,401 B and 962 B. The final 4 still needed its
directory and map. These are normal process exits on a shared tmpfs.

## Records

All 14 distinct deployed cases ran 46 requests each. Of 644 requests,
28 deferred and 616 completed, including every planned recovery. Each
profile has one calibration JSON with each candidate's S, F and
`scale × Q`. Each layout has one receipt file. The rows contain
version, selection, inventory bytes, map bytes, lane bytes from sites
0, 1 and 2, lane fragments, physical range calls, selected role mask,
decoded bytes, reference hits, missing references, retained raw and
partial bytes, raw and partial counts, output table key or null,
CPU ns and wall ns. Mask bit `3 × (origin − 2) + role` marks input
in that request. Site entries give logical and allocated file bytes.
Process time arrays give inner CPU and wall ns and controller wall ns
including launch. No network, inode, directory-entry or process
startup bytes enter the transfer totals.
