# Node initialization successor v2 (source-only dual publication)

This producer advances the actual Git parent `7854f0dbd84a5686aee80c04cf535d1bccc64949` without altering the historical v1 producer or its report/review. It binds all six exact v1 output blobs, the v1 evidence and the 2,485-source map to the parent tree and checks both archives and generated Rust bindings before accepting a reviewed source delta.

The external review uses `trnm.node-initialization.successor-review.v2` with exact `base_commit`, `modified` before/after byte identities and `added` identities. The compiler caller census must be exactly the prior map plus that delta; protected machine inputs, old publication records, aliases, missing/extra paths, stale pins and generated-output self-reference are refused. The prior PQ corpus remains historical: successor current pins are an explicit exact transition with nonqualification flags. The existing registry must append independent foundations and the plan must append to the exact prior bytes.

Use distinct exact-parent actual and historical checkouts. Materialize the full prior census in both, copy the reviewed delta only into the actual checkout, keep the external review and output outside both, and invoke:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$actual" python3 "$actual/hia/platform/node_initialization_successor_v2/rebind.py" --root "$actual" --history-root "$history" --output-dir "$new_output" --compiler "$pinned_compiler" --reviewed-delta "$external_review" --reviewed-delta-sha256 "$review_sha256" --install
```

Both real builders run on actual current sources; the retained v1 validators read back emitted objects, receipts, nine initialization and two directory members. Both machine archives must be byte-identical to the retained v1 publications. New manifest and source binding bytes reflect the reviewed current caller roster. Emission and installation do not execute Node/Cargo/native entries, confer cross-target or production authority, or retire Rust. Installation is individually atomic per file, not six-file transactional.
