# Fresh authored Q24 Cell-head numeric replay

Scope: data-only unsigned, signed-dual and signed-dual unique-profile numeric
replay with new authored fixtures. Original donor production arithmetic,
wire codec and binding are retained. This patch imports neither the original
historical producer fixtures nor their historical test includes. Their branch
remains unmerged and its original qualification is separate.

Rebuild the new deterministic fixture bytes in a fresh, nonexistent directory:

```sh
python3 scripts/generate_hepta_cell_head_fresh_current_fixture.py /fresh/scratch/directory
```

Compare the resulting 36 JSON files byte-for-byte with
`trillionnium/crates/trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1`.
The fresh Rust integration test covers 12 independent positive/refusal controls:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test hepta_cell_head_fresh_current
```

The Python oracle independently computes integer products plus bias and exact
toward-zero Q24 rounding. The signed profiles include negative coordinates;
the unique-profile raw replay also demonstrates a tie. This module reports
logits and metadata, not action projection or winner selection. The separate
unique-maximum owner remains outside this coverage. All fixtures are synthetic
authored inputs. No model-source authenticity, producer history, actual
training outcome, execution authority, useful work or settlement is asserted.
