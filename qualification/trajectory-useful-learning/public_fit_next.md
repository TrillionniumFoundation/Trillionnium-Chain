# Second follow-up on independent fit material

The [331-head inventory](public_fit_heads_331.json) contains 329 distinct commits, 329 roots and 190 crate trees. Main is still `660e56ddb933c9a30740599d86ea932d07dc6f5e`. All heads carry the same versions of the official model evidence, task windows and manifest as in the [311-head inventory](public_fit_heads_311.json).

The [full-tree join](public_fit_next.json) spans 263,614 and 277,475 distinct path and blob pairs. Twenty heads appeared and three changed. The eligible Rust candidate set relative to the fixed source is unchanged, with 35 paths and 49 pairs. With one use per new path and previously unseen blob, even a union across branches gives at most 31 matches. Compared with all files in the 311-head observation **zero** candidate pairs have both a fresh path and a fresh blob. This leaves at least 29 of 60 positions unfilled even before semantic review. No candidate contents were opened. No assumptions about label validity, independence, model quality or payout follow from this metadata.

Run from this directory with the original bare observations and inventory manifests. Both head digests must match, so a new live clone may legitimately fail.

```sh
python -B public_fit_overlap_inventory.py "$HEADS331" "$MANIFESTS" | cmp - public_fit_heads_331.json
python -B public_fit_aliases.py "$HEADS311" "$HEADS331" "$MANIFESTS" --through-331 | cmp - public_fit_next.json
python -B -m unittest test_public_fit_aliases test_public_fit_next
```

## Third follow-up across 345 heads

The [next inventory](public_fit_heads_345.json) and [cross-snapshot join](public_fit_345.json) find an additional version of an existing candidate path. Among the 14 new heads and two updated heads, no additional eligible path is available. All 345 heads (343 root trees, 200 crate trees) still carry the same three official evidence object identities. The union now has 50 pairs but only 35 paths. The optimistic path and content matching bound remains 31. This is a second observation with no increase in that bound. Extra versions are useful for a separate same-file comparison, but counting them as independent files would change the sampling unit.

```sh
python -B public_fit_overlap_inventory.py "$HEADS345" "$MANIFESTS" | cmp - public_fit_heads_345.json
python -B public_fit_aliases.py "$HEADS331" "$HEADS345" "$MANIFESTS" --through-345 | cmp - public_fit_345.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
```

## Fourth follow-up across 354 heads

At 03:29 UTC on December 26 the [354 visible heads](public_fit_heads_354.json) held 352 distinct roots and 206 crate trees. Main remained at 660e56dd. The [location graph](public_fit_354.json) expanded from 277,580 to 277,632 distinct path and blob pairs. Nine added and three changed heads produced no additional classified pairs, even counting new versions at the same path. Each official evidence object remained identical across the 354 heads.

The original 60-file panel therefore still lacks at least 29 positions before considering labels. Repeated branch growth alone has supplied no evidence for reducing that deficit. A separately scored same-file or cross-domain study must keep a distinct denominator. This join reads directory metadata and its frozen manifests only.

```sh
python -B public_fit_overlap_inventory.py "$HEADS354" "$MANIFESTS" | cmp - public_fit_heads_354.json
python -B public_fit_aliases.py "$HEADS345" "$HEADS354" "$MANIFESTS" --through-354 | cmp - public_fit_354.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
```

## Fifth observation at 04:07 UTC on 26 December

The [367-head inventory](public_fit_heads_367.json) covers 365 distinct commits and roots, including 210 distinct crate trees. The [directory join](public_fit_367.json) records 13 added heads and three changes since the 354-head observation. The number of distinct path and content pairs across all files grew by 52. None of that growth changed the set for the frozen Rust task. All 367 heads still reference the same three official evidence objects. The maximum of 31 distinct assignments leaves at least 29 of 60 missing before semantic checks. Candidate bodies stayed closed. No model, deployment or credit state changed.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS367" "$MANIFESTS" | cmp - public_fit_heads_367.json
python -B public_fit_aliases.py "$HEADS354" "$HEADS367" "$MANIFESTS" --through-367 | cmp - public_fit_367.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## Sixth follow-up across 387 heads

At 04:51 UTC on December 26 the [updated inventory](public_fit_heads_387.json) contains 385 distinct commits and 216 crate trees. The [join](public_fit_387.json) covers 277,684 previous and 277,815 current distinct path and blob pairs. Twenty branches appeared, three changed and none disappeared. Main remained at 660e56dd. The 50 classified candidate pairs are unchanged. Against the old source, maximum matching is still 31, at least 29 short of 60 before checking labels or independence. With the 367-head snapshot also excluded, all 387 heads have matching zero. No candidate bodies were opened to establish this metadata bound.

~~~bash
python -B public_fit_overlap_inventory.py "$HEADS387" "$MANIFESTS" | cmp - public_fit_heads_387.json
python -B public_fit_aliases.py "$HEADS367" "$HEADS387" "$MANIFESTS" --through-387 | cmp - public_fit_387.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_capacity
~~~

## Seventh follow-up across 403 heads

The 05:31 UTC December 26 [observation](public_fit_heads_403.json) contains 401 tips, 399 root trees and 219 crate trees. Compared with 387 heads, 16 branches appeared and two changed. Main remained at 660e56dd. The [full-tree comparison](public_fit_403.json) grew from 277,815 to 293,902 distinct path and blob pairs. No classified pair was added or removed. All 403 branches have a zero match after excluding the earlier inventory. Counting even previously observed candidates relative to the original source permits at most 31 distinct matches, still at least 29 short of the required 60. The three official evidence object identities did not change. This bound examines names and file identities only and verifies no independent training file. A new version of an existing path can change behavior without increasing this bound.

~~~bash
python -B public_fit_overlap_inventory.py "$HEADS403" "$MANIFESTS" | cmp - public_fit_heads_403.json
python -B public_fit_aliases.py "$HEADS387" "$HEADS403" "$MANIFESTS" --through-403 | cmp - public_fit_403.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_capacity
~~~

## Follow-up across 421 heads

At 06:11 UTC on December 26, [421 branches](public_fit_heads_421.json) covered 419 commits, 417 root trees and 222 crate trees. Compared with the 403-head snapshot, eighteen heads appeared, two changed and none disappeared. The three official inputs and the main revision remain identical. The [full path and object join](public_fit_421.json) grew by 97 distinct pairs, to 293,999. All 50 candidate pairs were already present. The optimistic matching bound remains 31 under the fixed source exclusion, leaving at least 29 of the 60 requested positions without eligible material. Counting a branch as an additional independent example has no support in this snapshot. No candidate text, permission, deployment or payment was inferred.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS421" "$MANIFESTS" | cmp - public_fit_heads_421.json
python -B public_fit_aliases.py "$HEADS403" "$HEADS421" "$MANIFESTS" --through-421 | cmp - public_fit_421.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## Six more branches, unchanged independent coverage

The 06:51 UTC [December 26 snapshot](public_fit_heads_427.json) covers 427 branches, 425 distinct commits, 423 root trees and 223 crate trees. The [new join](public_fit_427.json) spans 294,033 distinct path and object pairs, 34 more than at 06:11. Six branches appeared and two moved. The set of 50 classified pairs and all three official inputs remain unchanged. The optimistic bound still covers at most 31 of the 60 required positions. None of the 427 heads supplies a classified pair with both a fresh path and fresh content relative to the full earlier snapshot. No file contents were judged as new independent observations.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS427" "$MANIFESTS" | cmp - public_fit_heads_427.json
python -B public_fit_aliases.py "$HEADS421" "$HEADS427" "$MANIFESTS" --through-427 | cmp - public_fit_427.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## Same count with a different set of tips at 07:37 UTC

[The second 427-head snapshot](public_fit_heads_427b.json) has three changed tips, one more distinct crate tree (224), and the same 425 commits and 423 distinct roots. The [path and content join](public_fit_427b.json) finds 294,066 distinct pairs instead of 294,033. All 33 net additions together leave the eligible classes unchanged. Relative to the earlier 427 heads, zero files qualify as independent. Relative to the original source, the upper bound is still 31 of 60 before examining any new labels. A count alone can no longer select this snapshot. The program requires both the recorded digest and the correct count.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS427B" "$MANIFESTS" | cmp - public_fit_heads_427b.json
python -B public_fit_aliases.py "$HEADS427" "$HEADS427B" "$MANIFESTS" --through-427b | cmp - public_fit_427b.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## Observation at 08:19 UTC on 26 December

The [428 heads](public_fit_heads_428.json) represent 426 commits and 224 crate trees. One branch was added and three changed since the second 427-head observation. The [metadata join](public_fit_428.json) grew from 294,066 to 295,756 path and content pairs. One more classified version occurred at a previously seen path. Across 51 classified pairs at 35 paths the optimistic matching bound remains 31 of 60. None of the 428 branches contributes a candidate with both a path and object absent from the previous observation and original source. These are upper bounds before qualification. No independent labels were added.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS428" "$MANIFESTS" | cmp - public_fit_heads_428.json
python -B public_fit_aliases.py "$HEADS427B" "$HEADS428" "$MANIFESTS" --through-428 | cmp - public_fit_428.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## Observation at 09:00 UTC on 26 December

Both updates since [08:19](public_fit_heads_428.json) occurred on research branches. The [new 428-head snapshot](public_fit_heads_428b.json) still represents 426 commits and 224 crate trees. The [join](public_fit_428b.json) finds 295,778 path and content pairs, 22 more than before. There is no addition or removal among classified candidates. The path and blob matching bound remains 31 of 60, even before label review. No independent file and no payment qualification were added.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS428B" "$MANIFESTS" | cmp - public_fit_heads_428b.json
python -B public_fit_aliases.py "$HEADS428" "$HEADS428B" "$MANIFESTS" --through-428b | cmp - public_fit_428b.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 09:37 UTC

One new branch and two updates. The [429-head sweep](public_fit_heads_429.json) covers 427 commits, 425 roots and 225 distinct crate trees. The new branch tip 21bae55ba7da08f79ac015caa4fdc52ea333d55c changes two JSON records from its immediate parent 9fb38d0fe5f0d7c860158397906c9e3be6475b2b. That parent comparison alone cannot measure novelty against all prior heads.

The [full join](public_fit_429.json) increases the number of path and blob pairs from 295,778 to 295,793. No pair enters or leaves the fixed candidate classification. The upper bound against the starting source remains 31 distinct matches for 60 places. Against the preceding snapshot there are zero eligible new pairs. These checks neither establish independent origin nor assess the new branch's security claims.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS429" "$MANIFESTS" | cmp - public_fit_heads_429.json
python -B public_fit_aliases.py "$HEADS428B" "$HEADS429" "$MANIFESTS" --through-429 | cmp - public_fit_429.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 10:13 UTC

The [next 429 heads](public_fit_heads_429b.json) have the same numbers of commits, roots and crate trees. Three tips changed. The [cross-snapshot check](public_fit_429b.json) sees 295,810 distinct path and object pairs, up 17. The same 51 pairs on 35 paths enter the frozen classification. No new pair clears both history and source exclusions. The original capacity remains at most 31 of 60. Zero file bodies were vouched for as independently useful by this count.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS429B" "$MANIFESTS" | cmp - public_fit_heads_429b.json
python -B public_fit_aliases.py "$HEADS429" "$HEADS429B" "$MANIFESTS" --through-429b | cmp - public_fit_429b.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 10:47 UTC

[431 branch tips](public_fit_heads_431.json) include two new branches and two updated tips. The main commit remains 660e56ddb933c9a30740599d86ea932d07dc6f5e. There are 429 commits, 427 root trees and 225 distinct crate trees. A new routing report at 43e334ae6c0b496b0ed9b8f181393a398e1dc893 adds nine records over main. The other new head, 6684db5d, differs from main on 84,757 additions, 1,785 deletions and 5,142 modifications. These are tree comparisons with main, independent of the branch point.

The [set join](public_fit_431.json) adds a net 9,112 distinct path and object pairs across all branches, now 304,922. None of those additional pairs clear the predeclared classification and both historical exclusions. The three official evidence objects remain identical across all heads. The 51 candidate pairs still cover at most 31 of 60 places. This check does not grant authority, attribute work or prove consumption.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS431" "$MANIFESTS" | cmp - public_fit_heads_431.json
python -B public_fit_aliases.py "$HEADS429B" "$HEADS431" "$MANIFESTS" --through-431 | cmp - public_fit_431.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 11:15 UTC

The next [431 heads](public_fit_heads_431b.json) include four changed tips and no additions or removals. There are 429 commits, 427 distinct roots and 225 crate trees. All three official materials have one object each across all 431 heads. The [join](public_fit_431b.json) grew by 18 distinct path and object pairs to 304,940. No classified pairs were added or removed. The same 51 candidates still support at most 31 of the required 60 independent positions, even before checking labels. This is a bound from the tree metadata. It conveys no evidence of model adoption or payment.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS431B" "$MANIFESTS" | cmp - public_fit_heads_431b.json
python -B public_fit_aliases.py "$HEADS431" "$HEADS431B" "$MANIFESTS" --through-431b | cmp - public_fit_431b.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 11:46 UTC

Three of the [431 references](public_fit_heads_431c.json) moved in place. Their 429 commits, 427 distinct roots and 225 crate trees preserve the same unique official data objects across all heads. The [new comparison](public_fit_431c.json) counts 304,960 distinct path and object pairs with zero changes to the classified pairs. Even the optimistic 31-position match still leaves a deficit of 29. The audits of price, recovery and stopping conditions leave that historical panel unchanged.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS431C" "$MANIFESTS" | cmp - public_fit_heads_431c.json
python -B public_fit_aliases.py "$HEADS431B" "$HEADS431C" "$MANIFESTS" --through-431c | cmp - public_fit_431c.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 12:11 UTC

Four of the [431 references](public_fit_heads_431d.json) moved in place. Their 429 commits, 427 distinct roots and 225 crate trees preserve the same unique official data objects across all heads. The [new comparison](public_fit_431d.json) counts 304,988 distinct path and object pairs with zero changes to the classified pairs. Even the optimistic 31-position match still leaves a deficit of 29. Changing error prices and matching supplier reports leave the historical sample requirement unchanged.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS431D" "$MANIFESTS" | cmp - public_fit_heads_431d.json
python -B public_fit_aliases.py "$HEADS431C" "$HEADS431D" "$MANIFESTS" --through-431d | cmp - public_fit_431d.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 13:04 UTC

One new branch and three moved tips since the last published comparison bring the
[public snapshot](public_fit_heads_432.json) to 432 references, 430 commits and
428 distinct root trees. The new release capacity calculation evaluates scheduling
given a supplied descriptor. It adds no new historical evaluation observations.
All 225 crate tree versions were included in the inventory. The
[comparison](public_fit_432.json) covers 305,020 path and object pairs.
Across 51 classified pairs, 47 are eligible for the optimistic match and only
31 distinct positions can be matched. At least 29 more independent observations
would still be required to reach 60 even if every matched position were valid.
No new pair qualified relative to the prior snapshot. No authority or payment
was inferred from the scan.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS432" "$MANIFESTS" | cmp - public_fit_heads_432.json
python -B public_fit_aliases.py "$HEADS431D" "$HEADS432" "$MANIFESTS" --through-432 | cmp - public_fit_432.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 13:38 UTC

All four moved tips were included in the [432 reference inventory](public_fit_heads_432b.json).
The number of distinct path and object pairs increased from 305,020 to 305,100 across
428 unique root trees. The [source comparison](public_fit_432b.json) still places the
independent position ceiling at 31 out of the 60 required for this study. None of the
80 new pairs entered the classified set. The ceiling is optimistic because it ignores
content validity and real independence. Risk calculations, retrospective choices and
release simulations can improve a decision without supplying an independent new outcome.
No observation was accepted for payment.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS432B" "$MANIFESTS" | cmp - public_fit_heads_432b.json
python -B public_fit_aliases.py "$HEADS432" "$HEADS432B" "$MANIFESTS" --through-432b | cmp - public_fit_432b.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 14:10 UTC

All four moved tips were included in the [432 reference inventory](public_fit_heads_432c.json).
The number of distinct path and object pairs increased from 305,100 to 305,144 across
428 unique root trees. The [source comparison](public_fit_432c.json) still places the
independent position ceiling at 31 out of the 60 required for this study. None of the
44 new pairs entered the classified set. The ceiling is optimistic because it ignores
content validity and real independence. Retention analyses and selection costs
do not establish independent observation of new outcomes.
No observation was accepted for payment.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS432C" "$MANIFESTS" | cmp - public_fit_heads_432c.json
python -B public_fit_aliases.py "$HEADS432B" "$HEADS432C" "$MANIFESTS" --through-432c | cmp - public_fit_432c.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 14:45 UTC

Two new branches and three moved tips appear in [434 reference heads](public_fit_heads_434.json).
The 430 distinct root trees now include 226 crate trees. The number of distinct path
and object pairs grew from 305,144 to 325,763. Of the 20,619 added pairs one is
a new classified object at an old path. It provides no additional independent
position. The [cross-snapshot check](public_fit_434.json) still bounds a matching
by 31 out of 60 before checking content or independence. No payment is authorized.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434" "$MANIFESTS" | cmp - public_fit_heads_434.json
python -B public_fit_aliases.py "$HEADS432C" "$HEADS434" "$MANIFESTS" --through-434 | cmp - public_fit_434.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 15:20 UTC

Of [434 branches](public_fit_heads_434b.json), four advanced. There were no additions
or removals. The inventory has 430 root trees and 226 crate trees. The union now
contains 325,962 path and object pairs, up by 199. The [adjacent comparison](public_fit_434b.json)
finds the identical classified set. The source-relative maximum remains 31 of 60
before independent qualification.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434B" "$MANIFESTS" | cmp - public_fit_heads_434b.json
python -B public_fit_aliases.py "$HEADS434" "$HEADS434B" "$MANIFESTS" --through-434b | cmp - public_fit_434b.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 16:12 UTC

Three of [434 heads](public_fit_heads_434c.json) moved. The [cross-snapshot check](public_fit_434c.json)
finds 326,107 path and object pairs, up by 145. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434C" "$MANIFESTS" | cmp - public_fit_heads_434c.json
python -B public_fit_aliases.py "$HEADS434B" "$HEADS434C" "$MANIFESTS" --through-434c | cmp - public_fit_434c.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 16:53 UTC

Four of [434 heads](public_fit_heads_434d.json) moved. The [cross-snapshot check](public_fit_434d.json)
finds 326,204 path and object pairs, up by 97. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434D" "$MANIFESTS" | cmp - public_fit_heads_434d.json
python -B public_fit_aliases.py "$HEADS434C" "$HEADS434D" "$MANIFESTS" --through-434d | cmp - public_fit_434d.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 17:39 UTC

Four of [434 heads](public_fit_heads_434e.json) moved. The [cross-snapshot check](public_fit_434e.json)
finds 326,410 path and object pairs, up by 206. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434E" "$MANIFESTS" | cmp - public_fit_heads_434e.json
python -B public_fit_aliases.py "$HEADS434D" "$HEADS434E" "$MANIFESTS" --through-434e | cmp - public_fit_434e.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 18:18 UTC

Five of [434 heads](public_fit_heads_434f.json) moved. The [cross-snapshot check](public_fit_434f.json)
finds 326,603 path and object pairs, up by 193. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434F" "$MANIFESTS" | cmp - public_fit_heads_434f.json
python -B public_fit_aliases.py "$HEADS434E" "$HEADS434F" "$MANIFESTS" --through-434f | cmp - public_fit_434f.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 18:51 UTC

Three of [434 heads](public_fit_heads_434g.json) moved. The [cross-snapshot check](public_fit_434g.json)
finds 326,722 path and object pairs, up by 119. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434G" "$MANIFESTS" | cmp - public_fit_heads_434g.json
python -B public_fit_aliases.py "$HEADS434F" "$HEADS434G" "$MANIFESTS" --through-434g | cmp - public_fit_434g.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 19:19 UTC

Four of [434 heads](public_fit_heads_434h.json) moved. The [cross-snapshot check](public_fit_434h.json)
finds 326,880 path and object pairs, up by 158. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434H" "$MANIFESTS" | cmp - public_fit_heads_434h.json
python -B public_fit_aliases.py "$HEADS434G" "$HEADS434H" "$MANIFESTS" --through-434h | cmp - public_fit_434h.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~

## 26 December 19:54 UTC

Four of [434 heads](public_fit_heads_434i.json) moved. The [cross-snapshot check](public_fit_434i.json)
finds 327,016 path and object pairs, up by 136. The 430 root trees and 226 crate
trees still yield the same 52 classified pairs on 35 paths. Exactly 48 pairs
survive source object exclusion. Their maximum distinct path and object matching
remains 31 of the required 60. All 434 heads contribute zero new matches after
also excluding the preceding snapshot. This metadata bound grants no task credit.

~~~sh
python -B public_fit_overlap_inventory.py "$HEADS434I" "$MANIFESTS" | cmp - public_fit_heads_434i.json
python -B public_fit_aliases.py "$HEADS434H" "$HEADS434I" "$MANIFESTS" --through-434i | cmp - public_fit_434i.json
python -B -m unittest test_public_fit_aliases test_public_fit_next test_public_fit_heads test_public_fit_capacity
~~~
