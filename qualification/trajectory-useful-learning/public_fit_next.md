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
