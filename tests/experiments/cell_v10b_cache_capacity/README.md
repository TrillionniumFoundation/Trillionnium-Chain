# How much storage buys a predictable version update?

For the published two-version sizes, **161,295 bytes across three sites** suffice to cover cold acquisition of both versions and a complete cached parent with any one site unavailable. The minimum rises to **237,585 bytes** when a reader can have an arbitrary partial cache of either physical representation and must always finish that representation with the fewest additional pieces. A fixed choice of cached positions gives three intermediate designs.

This is an offline integer optimization over fixed sizes. All results below are deductions or finite enumerations. The smaller layouts assume a reader may decode one representation of equal raw content and reuse it under the other version. They cannot satisfy a requirement to preserve every original physical binding.

## Inputs and assumptions

The [split metadata sizes](../cell_v10b_split_metadata/README.md) give one 22,890-byte record plus four length bytes. The model stores three equal 11,447-byte lanes and requires any two distinct lanes. The [parent and child sizes](../cell_v10b_warm_successor/README.md) give the following groups.

| Binding numbers | Raw length per group, B | Piece length, B | Number of groups |
| --- | ---: | ---: | ---: |
| 0 and 1 | 59 | 96 | 1 |
| 2 and 8 | 27 | 88 | 1 |
| 3 | 34 | 90 | 1 |
| 4 and 9, each separate | 16,384 | 4,177 | 2 |
| 5 and 10, 6 and 11, 7 and 12 | 16,384 | 4,177 | 3 |

The eight raw groups have thirteen physical bindings. The two versions differ in the raw groups numbered 4 and 9. Five other groups have two distinct representations of the same decoded bytes. Group 3 is common to both under the same binding.

Each binding has six labeled pieces of length 81 + ceil(raw length / 4). A decoder needs four different labels **within one binding**. Sites may repeat labels. A fetched piece adds the 35-byte selector from the size example. Stored pieces carry no selector. The model counts unwrapped control lanes plus individual raw piece extents and selectors. It excludes whole-file envelopes, advertisements, indexing, local copies, compression of piece streams, queueing and elapsed time. In particular, the split metadata example also reports compressed complete bundles with a different cost basis. Combining these two size conventions for selective retrieval is a new analytical assumption.

## Exact additional bytes

Let U be the available sites and H the cached control lane labels. Every site carries its own lane. If fewer than two labels occur in U union H, acquisition is infeasible. Otherwise the extra cost is 11,447 times max(0, 2 − |H|).

For each required group already cached in raw form, charge zero. For each other group consider each binding b separately. Let C be its cached labels and S its labels offered by the available sites. Discard b if |C union S| < 4. Otherwise its cost is max(0, 4 − |C|) times (piece length + 35). Take the smallest cost among surviving bindings, or report infeasible when none survives. Sum over groups and add control cost. This is exact because every successful choice needs that many new distinct labels and every missing label in a feasible choice can be fetched separately. There is no shared charge or coupled limit in this objective.

| Requested result | Zero lanes cached | One lane cached | Two lanes cached |
| --- | ---: | ---: | ---: |
| Both versions starting empty | 108,650 | 97,203 | 85,756 |
| Parent alone starting empty | 91,802 | 80,355 | 68,908 |
| Add the child to a raw parent | 39,742 | 28,295 | 16,848 |
| Add the parent to a raw child | 39,742 | 28,295 | 16,848 |
| Both versions already in the raw cache | 22,894 | 11,447 | 0 |

These rows use the minimum cold layout. They include the requirement to assemble the controls even with a complete raw cache. Advancing from a parent requires four pieces of binding 9. Returning from a child requires four of binding 4. When the complete pair is cached, both selections need no extra data pieces.

## A storage guarantee for partial caches

Every profile covers cold loading with any one site unavailable. A stronger profile promises the following for each of the five dual-binding groups. A reader may have k of the six labels from either binding and no other labels for this group. It must finish with at most q = 4 − k additional pieces. Under the fixed profile those k labels are the first k positions of the selected binding. The arbitrary profile allows any k positions. These are guarantees over the stated sets of requests. The fixed rows are separate designs, each optimized for its declared k.

| Profile | Required pieces per surviving pair per dual group | Minimum pieces per dual group across all sites | Minimum total B | Minimum largest site B | Additional pull B under that profile |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cold only, k = 0 | 4 | 6 | 161,295 | 53,765 | 108,650 |
| Fixed k = 1 | 7 | 11 | 224,870 | 75,018 | 95,760 |
| Fixed k = 2 | 6 | 9 | 199,440 | 66,480 | 82,870 |
| Fixed k = 3 | 5 | 8 | 186,725 | 62,303 | 69,980 |
| Arbitrary k = 1, 2 or 3 | 8 | 12 | 237,585 | 79,195 | Same as the fixed row for that k |

The pull column assumes neither control lane is cached, the three single-binding groups are empty and each dual group has the specified cache. For each fixed profile the script checks all 32 choices of cached binding across the five groups times all three available pairs. An arbitrary cache may still cause an expensive fallback under a fixed layout. In the supplied k = 3 layout, a reader holding labels 0, 1, 2 of binding 0 needs 131 more bytes. A reader holding labels 3, 4, 5 of that binding needs 524 bytes through binding 1. The latter reader has the same number of cached pieces.

### Lower bounds and construction

Let h denote the required number of pieces across any surviving pair for a group. For cold coverage one binding must have four distinct labels. Thus h = 4 for every single-binding group and for the cold-only profile. With k positive, a q-piece completion must use the cached binding because q < 4. Under a fixed cache, each pair must therefore also provide q labels outside the prefix on whichever binding does not supply the cold four. Hence h = 4 + q. Under an arbitrary cache, a pair offering fewer than four distinct labels on a binding cannot suffice. Choose the cached k labels to overlap the offered set as much as possible. Their union then has at most three labels. Thus both bindings individually require four, giving h = 8.

Each stored copy occurs in exactly two of the three pair sums. Adding the three inequalities proves the lower bound ceil(3h / 2) copies for that group. Summing with the published widths gives the table. Control storage is fixed at 34,341 bytes, also the minimum under the stated two-lane rule. The base case has 126,954 stored data bytes for 84,636 bytes of four-piece decoding input. The difference is 42,318 bytes of data redundancy plus 11,447 bytes of control redundancy. The raw decoded content length is a separate quantity.

For unequal capacities, the componentwise minimal integer count triples satisfying the pair inequalities are exactly permutations of (t, h−t, h−t), where 0 ≤ t ≤ floor(h/2). Sort the counts. If the smallest count t is at most floor(h/2), both others must reach h−t. Otherwise reducing the smallest to floor(h/2) still leaves the pair inequalities true. Every minimal triple is achievable with the original six labels.

To see this, split h into 4 and h−4. Give the smallest site r = min(t, 2) pieces on the first binding and t−r on the second. For either binding let d be its share of h and x its count on the smallest site. Skip a zero share. Within a label list use half-open intervals [0,x), [x,d), [2x,d+x) on the three sites in that order. Each pair covers d distinct labels. This uses d+x labels, at most d+2. On the second binding the list begins after the fixed prefix, leaving d+2 labels available. For h = 8 both lists start at zero. The function `realize` constructs these masks. This also shows that the count inequalities suffice for any joint set of three capacity ceilings after choosing one triple for each group.

The largest-site bound allows unequal assignments even when they use more than the minimum total. The five 4,177-byte groups need at least 12 + 3 ceil(3h / 2) pieces in total. This is divisible by three. Any assignment that puts more than one third of this lower bound on one site already exceeds the displayed peak because all remaining small-group bytes at the optimum fit within one large piece. Otherwise each site must have exactly that third. For the remaining widths 96, 88 and 90 the checker minimizes the largest weighted sum over the three sets of minimal triples with thresholds h, h and 4. The explicit placements in [report.json](report.json) attain both lower bounds simultaneously. A bit set at position i means piece i is stored at the corresponding site.

## Independent finite checks

Run with Python 3.11 or later in this directory.

```sh
python3 -B capacity.py
python3 -B verify.py
python3 -B verify.py --profile 3 --budgets 62119 62303 62303
python3 -B verify.py --profile 3 --budgets 62119 62302 62304
```

The last two examples have identical total storage. The first is feasible. Moving one byte between the two larger sites makes the second infeasible. Profiles 0, 1, 2, 3 cover cold and fixed prefixes. Profiles any1, any2 and any3 cover arbitrary positions.

The checker enumerates all 2¹⁸ assignments of six labels to three sites, including repeated and absent pieces. For one binding it records exactly which site pairs support cold decoding, whether all the requested cache cases complete and the three per-site counts. It combines two bindings by taking the union of their cold pair coverage and requiring each separate partial-cache promise. It discards dominated vectors only within equivalent coverage classes. This exhausts both bindings without iterating their full Cartesian product. The resulting count frontiers equal the integer triples proved above. A second dynamic program adds the weighted frontiers for all eight groups and checks the three capacity ceilings. It can therefore evaluate asymmetric budgets as well as balanced ones.

For the pull rule the checker independently enumerates all 4,096 cached and offered label-set combinations on one binding and 4,096 small two-binding combinations with incompatible positions. It tests available subsets directly. The results establish size and feasibility bounds for this model only. They do not measure delivery performance or permit discarding any physical copy where the original storage specification requires it.
