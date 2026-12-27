# Regression coverage of one-hot matrix checks

**Use zero-based columns 42, 106, …, 1002 with stride 64** to keep the
previous 16-by-1,024 input shape while distinguishing every distinct
weight array in these two public panels. To retain all original probes,
append column 1002. Both choices still require full tensor, metadata
and version checks. An individual column can separate the five known
weight arrays yet give little coverage of future changes.

These are deterministic CPU checks of the public synthetic F32 and
F16 arrays. The original [device measurements](../cell_matrix_device_switch/)
already check every weight byte before and after their timed loops,
independently of the one-hot projections. This experiment examines
what the projection outputs alone distinguish. It made no new GPU
measurements.

## Reproduce

Keep the sibling [generator](../cell_matrix_weight_profiles/samples.py)
and the historical device records. Use Python 3.10 or later, standard
library only. No tensor files are saved.

```sh
nice -n 15 python3 -B verify.py
nice -n 15 python3 -B measure.py | cmp - coverage.json
```

`probe_sets.py` contains the coordinate lists. `coverage.json` includes
each profile's generation 2 through 7 reference outputs in that order.
The entries under `legacy` and `reference_outputs` record SHA-256 of
the direct column values in probe order, then row order, in the
original little-endian dtype. These CPU reference digests support
future comparison. The measurements compare the actual selected data
to count distinct outputs. The checker independently unpacks all
matrix rows, compares the original device release identities and
legacy reference values, and counts qualifying probe subsets using
integer dynamic programming. All values are finite. No stored
negative zeros occur in either panel.

## Six historical releases

Strip the 88-byte header from each of three 128 by 1,024 matrices
and stack their rows. A one-hot input at coordinate c selects the
384 values of column c. For each pair of releases define its support
as all columns with at least one different row value.

G2 and G6 have identical weight files and rules. Their 30-byte runtime
records name different generations. No weight-only probe set can
separate all six release labels. The full payloads identify six
releases. The tensors form five classes. Of the 15 label pairs, 13
differ on every column. G3 and G5 differ in exactly 512 values, all
within the first matrix.

| Precision | G3 versus G5 support, inclusive | Original hits | Suitable individual columns |
|---|---|---:|---:|
| F32 | 0–9, 490–521, 1002–1023 | 5 | 64 |
| F16 | 980–1011 | 0 | 32 |

The edits begin at file offsets 0 and 2,048 in 16 KiB pieces 8–15.
Their starting columns are `((16384 × piece + offset − 88) / width) mod 1024`.
F32 starts at 1002 and 490. For F16 the second edit moves down
one row and starts at 980 again. Each 32-value edit wraps at the
right edge when necessary. The two supports intersect at **1002–1011**.
Any one of those ten columns suffices in both precisions. With the
original 16 columns already included, any one addition from 980–1011
suffices.

## Extend the panel before choosing probes

The earlier generator also supplies 16 alternative updates V1 through
V16. These are siblings of the parent with the same version 3 runtime
as G3. Each changes 32 values in the first k subpages of 1 KiB per
selected 16 KiB piece. They are separate examples. Across all 22 labels,
there are 22 distinct full payloads, six metadata classes and 21
distinct weight arrays per precision. Metadata here includes the
headers, rules and runtime.

A probe set distinguishes all distinct tensors if it intersects each
nonempty pair support. Remove any support that contains a smaller one.
The F32 requirements reduce to four disjoint 32-column sets.

- 1002–1023 together with 0–9
- 234–265
- 490–521
- 746–777

F16 adds 468–499 and 980–1011. F32 needs at least four choices and
F16 two. To meet both with four columns choose one from each F32
set. The first and third choices must also lie in the intersections
with the F16 sets. That leaves exactly `10 × 32 × 10 × 32 = 102400`
minimal joint solutions. The lexicographically first sorted example
is **234, 490, 746, 1002**.

| Probe set | Columns | Historical classes F32 / F16 | Extended classes F32 / F16 |
|---|---:|---:|---:|
| Previous device panel | 16 | 5 / 4 | 21 / 12 |
| Column 1002 | 1 | 5 / 5 | 9 / 13 |
| Joint minimum on extended set | 4 | 5 / 5 | 21 / 21 |
| Previous panel plus 1002 | 17 | 5 / 5 | 21 / 21 |
| Range 42 to 1002 by 64 | 16 | 5 / 5 | 21 / 21 |
| All columns | 1,024 | 5 / 5 | 21 / 21 |

## Uniform sampling without replacement

Draw one k-subset of the 1,024 columns for both precisions. Success
requires distinguishing every pair whose weights differ, separately
within each precision. For each subfamily of required supports, let
u be the size of its union. The number of k-subsets missing that
whole subfamily is `choose(1024 − u, k)`. Alternating the signs by
subfamily size, including the empty family, gives the exact success
count by inclusion-exclusion. Divide by `choose(1024,k)`.
The independent checker groups columns by which required supports
they cover. It counts ways to select j columns per group using binomial
multiplicities, keeping total count and covered supports as the state.

| Scope | Exact probability at 16, rounded | Successful 16-column trials of 1,024 | First k at 95% |
|---|---:|---:|---:|
| Historical F32 | 64.6726% | 645 | 46 |
| Historical F16 | 40.0584% | 418 | 91 |
| Historical joint | 29.0379% | 295 | 92 |
| Extended F32 | 2.0151% | 12 | 129 |
| Extended F16 | 15.4441% | 167 | 110 |
| Extended joint | 0.5276% | 4 | 140 |

The illustrative draws use Python Random with seed 284 and retain
the first 16 distinct integer coordinates per trial. Each coordinate
is floor of 1,024 times the next uniform draw. The exact probabilities
are independent of that sequence.

## What carries over to future updates

For each of the 1,024 starting positions in the first row, compare
32 consecutive old and replacement values from matrix 0. Allow the
window to cross into the next row. Each F32 window changes 32 stored
values. At F16, 992 windows change 32 and 32 windows change 31.
Both precisions give the same detection counts below.

| Selection | Start positions observed out of 1,024 |
|---|---:|
| Original 16 | 404 |
| Joint four | 128 |
| Original plus 1002 | 425 |
| 16 columns at stride 64 | 512 |
| 32 columns at stride 32 | 1,024 |
| 64 columns at stride 16 | 1,024 |

Each column occurs in 32 possible windows, so 16 columns can cover
at most 512 starting positions. The replacement 16 attain that bound.
The empirical 32-column result requires care. If at least d of the
32 consecutive values differ after rounding, a guarantee for every
such window needs exactly **32 × (33 − d) columns**. Each window
must contain at least 33 − d observed coordinates. Partitioning the
row into 32 disjoint windows gives the lower bound. Selecting any
33 − d residue classes modulo 32 attains it for every start, including
row crossings. Thus d = 32 requires 32 probes, d = 31 requires 64,
and an unrestricted single numerical change requires all 1,024.
Full byte equality remains a separate criterion, especially for
representations that compare equal numerically.
