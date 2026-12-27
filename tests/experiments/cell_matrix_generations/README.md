# Six matrix versions and the cost of keeping earlier data

**Smaller pages reduced the six-version raw working set by 245,760
bytes. They added an older dependency.** With only one of three lanes
of version 4 material at the receiver, the 16 KiB layout could still
assemble versions 2, 3, 5, 6 and 7. The 1 KiB layout could assemble 2,
3 and 6. After a 779-byte supplemental file supplied the second lane
for both layouts, all six versions loaded in each. Two four-device
file replays produced the same sets.

This is an application experiment over public synthetic data. Versions
2 and 3 use the complete payloads of the earlier
[two-of-three matrix experiment](../cell_matrix_two_of_three/README.md).
Versions 4–7, maps, placement and reads here are new Python fixtures.
They carry no native release status or rights. No current Rust service,
public endpoint, production model or private input is required.

## Inputs and update history

At build time, the publisher decodes both earlier layouts from each
possible pair and requires byte equality. It takes the public data
pieces, leaving the earlier declaration format in the previous
experiment. Each view contains three 128 by 1,024 F32 matrices, a
44-byte composition and a 30-byte generation-specific runtime. Each
matrix has an 88-byte header and 524,288 weight bytes. File coordinates
below count from the start of each file and use zero-based 16 KiB
piece indices.

| Version | Weight selection | New raw bytes at 16 KiB | New raw bytes at 1 KiB |
|---|---|---:|---:|
| 2 | Original parent | 1,573,202 | 1,573,202 |
| 3 | Original child changes matrices 1 and 2 at pieces 8–23 | 524,318 | 524,318 |
| 4 | Add 0.5 to 32 F32 values at offset 0 in each matrix 0 piece 8–15. Restore matrix 2 pieces 8–15 from version 2 | 131,102 | 8,222 |
| 5 | Add 0.25 to another 32 values at offset 2,048 in those same matrix 0 pieces. Restore matrix 2 from version 3 | 131,102 | 8,222 |
| 6 | Reuse all version 2 weights | 30 | 30 |
| 7 | Start with version 2, take matrix 0 pieces 8–11 from 5 and matrix 1 pieces 8–15 from 3 | 30 | 30 |

Each of steps 4 and 5 introduces 1,024 bytes of new F32 parameters.
They also switch previously published pieces of another matrix. Exact
raw byte equality lets those switches reuse earlier data. Each step
includes a fresh 30-byte runtime. Even when every weight is reusable,
a complete view needs that runtime.

## Representation and exact dependencies

Pages start at each file boundary. The first appearance of each distinct
page assigns it an origin. An origin's data files contain only previously
unseen bytes. Every version has a complete independently supplied map.
The loader can skip intermediate versions. It needs the current map and
the origin extents it actually references.

| View | Origins at 16 KiB | Origins at 1 KiB |
|---|---|---|
| 2 | 2 | 2 |
| 3 | 2, 3 | 2, 3 |
| 4 | 2, 3, 4 | 2, 3, 4 |
| 5 | 2, 3, 5 | 2, 3, 4, 5 |
| 6 | 2, 6 | 2, 6 |
| 7 | 2, 3, 5, 7 | 2, 3, 4, 5, 7 |

The second edit creates a fresh copy of each entire 16 KiB page, including
the first edit. With smaller units the second edit creates just the
second changed page. Versions 5 and 7 still reference version 4 for
the first changed page of each affected piece.

For any target set T, let R be the union of its referenced raw pages.
Let A be the origins for which two complete lanes are available.
Within this whole-page model the minimum bytes to have cached before
the request are exactly

```text
sum(length(x) for x in R if origin(x) is outside A)
```

Every counted page is required and the reader has no way to obtain a
missing page from one lane. Retaining that exact set suffices since every
other page has two lanes. This is a bound for unchanged decoded pages,
fixed access to all selected maps and no substitute source or alternate
encoding. It excludes temporary decoding space, control storage and
the case of caching individual encoded lanes. With no reachable origins,
all six views require 154 distinct pages totaling 2,359,784 B at 16 KiB
or 2,074 pages totaling 2,114,024 B at 1 KiB. Retaining only versions
5 and 7 takes 2,031,984 or 1,974,640 B respectively.

The verifier checks all 63 nonempty target subsets against 64 sets of
reachable origins at both page sizes. One method takes actual unions.
Another sums disjoint classes by origin and by all views that reference
a page. It also enumerates all 262,144 per-origin lane states at each
size. Each origin has eight availability patterns, four with two or
more lanes and four without. The direct counts match grouping by
reachable origin set with multiplicity 4 to the sixth power. There
are 15 distinct readable-version sets at 16 KiB and 11 at 1 KiB.
These are exhaustive combinatorial counts without a probability model.

### Retaining selected pages before an unavailable origin

An additional local test first fetched 0, 4, 8 or all 9 new pages from
version 4. It then marked that origin unavailable, held those selected
pages and attempted each complete load. The first eight pages are
edited weight bytes and the ninth is the runtime. The fine-grained
result below includes only the first selected pages, in file order.

| Preheld 1 KiB-layout bytes | Readable versions |
|---:|---|
| 0 | 2, 3, 6 |
| 4,096 | 2, 3, 6, 7 |
| 8,192 | 2, 3, 5, 6, 7 |
| 8,222 | 2, 3, 4, 5, 6, 7 |

With the coarse layout only version 4 depends on that origin.
Reaching all six requires the full 131,102 B of its new pages.
The local trials model the missing origin at dispatch. In the
four-device runs the receiver actually had only one of those lanes.

## Twelve measured layouts

The encoding and compression order follows the earlier experiment.
Pack applies XZ preset 1, then stripes alternate bytes and adds XOR
parity. Split applies that placement first and XZ to each lane.
The reader rotates pairs 01, 02 and 12 by origin. There are three
separate file formats in this study.

- Bundle compresses all pages newly introduced together as one extent.
- Indexed stores one independent compressed extent per new page.
- Ranges keeps bundle data unchanged and combines successive map rows
  with the same encoded extent and consecutive decoded offsets.

The MGS1 control file is a 12-byte header followed by 23-byte rows
containing origin, three offsets and lengths, and decoded offset.
Ranges adds a two-byte run count and stores just the first row of a
run. Page sizes come from the fixed file geometry. Each map is
compressed separately with zlib. Its current copy is a required
external control file. The two-of-three property applies only to the
data lanes. The control files have no redundancy in this test.

| Layout | 16 KiB data B | 16 KiB maps B | 1 KiB data B | 1 KiB maps B |
|---|---:|---:|---:|---:|
| Pack bundle | 8,004 | 1,606 | 7,212 | 22,314 |
| Pack indexed | 36,528 | 3,052 | 351,798 | 34,966 |
| Pack ranges | 8,004 | 339 | 7,212 | 543 |
| Split bundle | 9,536 | 1,707 | 8,804 | 22,423 |
| Split indexed | 59,860 | 5,269 | 606,776 | 78,448 |
| Split ranges | 9,536 | 414 | 8,804 | 639 |

The smallest measured six-version placement, pack ranges at 1 KiB,
used 7,755 logical bytes. The 24 separate files took 98,304 B of
reported filesystem blocks on local tmpfs. The compressor benefits
from this particular repeating F32 pattern. Neither the compressed
ratio nor the preferred unit size transfers directly to trained models.

## Full reads and scattered requests

Each test starts with an empty decoded cache and no maps loaded, visits
versions 2 through 7 in order, and repeats in that session. Maps remain
available after the first use. Raw cache capacities were zero, 131,072 B,
one full version and the six-version union. All hits for a request
are determined before the first miss is served. The reader collects
misses by extent, issues two file range reads per required extent,
and admits pages in request order after collection using LRU eviction.
Only retained page bytes count toward capacity. Maps, request output
and transient decompression buffers remain separate.

A full pass delivers 9,439,212 B. Every successful full selection checks
the headers, rules, exact runtime, all three F32 sums and the full
byte stream against an independent numeric oracle. A scatter pass
requests 16 aligned values per version. Eight offsets cover known
updates and eight use a fixed pseudorandom sequence. This yields 384 B
per pass. The checker compares all 96 scalar values. Selected-file
bytes below include control reads. Decoded bytes count complete
extents expanded after range reads, before extracting useful output.

| Pack layout | First scatter B with zero raw cache | First file B per requested B | Decoded B | First / repeat file B with 128 KiB cache |
|---|---:|---:|---:|---:|
| 16 KiB ranges | 22,875 | 59.57 | 11,929,790 | 20,195 / 19,856 |
| 16 KiB indexed | 16,584 | 43.19 | 1,376,256 | 11,840 / 7,684 |
| 1 KiB ranges | 23,075 | 60.09 | 11,577,594 | 5,175 / 0 |
| 1 KiB indexed | 46,098 | 120.05 | 98,304 | 38,014 / 0 |

The fine indexed form expanded the fewest scatter bytes while its map
alone cost 34,966 B. The 26 unique scattered pages occupy 425,984 B
coarse or 26,624 B fine. This explains the repeated file traffic at
128 KiB. For full scans, with a 1,573,202 B raw limit, pack ranges used
13,971 / 13,632 B for coarse and 13,703 / 13,160 B for fine. At their
respective union capacities those first / repeat totals fell to
5,675 / 0 B and 5,351 / 0 B. A repeated complete read still processes
the payload even with zero new file input.

The measured application ledger covers 810 complete reads, 576 scattered
requests, 36 retained-page preparations and 54 deferred selections.
Records include actual file bytes, repeated encoded ranges, calls,
expanded bytes, raw residency, CPU and elapsed nanoseconds. Timings
exclude worker startup and preparation. Cold means an empty application
cache. OS cache state was uncontrolled.

## Four-device replays

Each of three devices held one role from both pack-ranges layouts.
The designated lanes per origin were 01 for 2 and 5, 02 for 3 and 6,
and 12 for 4 and 7. The initial reply from site 2 omitted origin 4.
A separate Linux receiver stored only the requested files and complete
maps. It attempted all versions at each granularity. A subsequent
job supplied the second origin 4 lane to the same store. A fresh
receiver process reopened that state and tried all versions again.
The owner file and source jobs contain no raw model generator.

- Each site received one 6,925-byte line and stored 7,169 B including
  its local index. The receiver was provisioned once with a 1,313-byte
  owner file for both sets of maps.
- The first replies used 6,073, 5,385 and 1,735 B. Together they cost
  13,193 B. The supplement carried two binary extents of 292 and
  234 B, 779 B after base64 and framing. Site 2 reopened its entire
  7,169 B store to produce this response. The 13,972 B of bodies
  per leg count only the application lines.
- Runs s1 and s2 each completed 20 selections and deferred four
  because one required source was missing. Both reached all 12
  selections after supplementation. Their controller intervals
  were 29.905 s and 22.378 s. The sums of the two receiver routines
  were 179.475 and 176.228 ms respectively.

The controller used a single Date.now() clock including launch, job
queues, handoffs, checks and delays. Its sent and output fields are
excluded from byte measurements. Local monotonic measurements inside
each receiver cover file processing. A single operator chose all roles.
No machine was physically taken offline. No WAN throughput estimate,
operator independence, durable retention or production behavior follows.

## Reproduce

Use Linux and Python 3.10 or newer with lzma. The build needs only
the 12 public JSON lines under the sibling
`../cell_matrix_two_of_three/records/export/{pack,split}/`.
From this directory run

```sh
python3 -B check.py
work=$(mktemp -d /dev/shm/matrix-generations.XXXXXXXX)
nice -n 10 python3 -B trial.py "$work/measure"
python3 -B check.py --records "$work/measure"
python3 -B prepare.py "$work/offers"
python3 -B relay.py "$work/relay" --offers "$work/offers"
python3 -B jobs.py --local "$work/relay"
```

The verifier regenerates F32 values from the public coordinate rule
and the stated edits, rebuilds compressed lengths, enumerates missing
origins and checks the entire application ledger. Exact archived sizes
depend on the encoder versions. The role-only check is
`python3 -B jobs.py`. It verifies both retained handoffs and decodes
every pair from the supplied site objects independently.

For separate file jobs, give site I only `device.py` and its own
`records/offers/I.json`. Install once. The first read returns
its requested body line and a second line with the receipt.

```sh
python3 -I -B device.py install store "$I" < "$I.json"
python3 -I -B device.py read store "$I"
```

Give a fresh receiver `receive.py`, `read.py`, `device.py`, `matrix.py`
and owner.json. Pass the three body lines in any order to the first
command. Only after its result, run the second command at site 2.
Pass its single body line to the third command on the receiver.

```sh
python3 -I -B receive.py state owner.json < first.jsonl > initial.json
python3 -I -B device.py read store 2 --four
python3 -I -B receive.py state --add < supplement.json > add.json
```

Retain the seven source receipts in sites.jsonl, both receiver files
and the controller clock in the form under `records/matrix-gen-s1`.
Check a new execution with `python3 -B jobs.py --remote DIR`.
