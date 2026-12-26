# PFT selected-readout research CLI / PFT 选择读回研究 CLI

This is the original explicitly pinned research entry point. It does not embed
historical weights or fixtures, and the test below supplies only the already
independently authored fresh current PFT JSON. The executable's actual bytes
are pinned into a newly generated temporary research document. A selected
local adoption store and verified content chunks exist only in that isolated
temporary state.

原例程仅接收明确钉扎的研究输入，不嵌入历史权重或原件。以下验证仅使用
已独立生成的新鲜 PFT JSON，实际二进制哈希钉入新建临时研究文档，选择状态
和验证内容块只存在于隔离临时目录中。

From the repository root:

```sh
cargo rustc --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node \
  --example pft_historical_selected_readout -- -C strip=debuginfo
python3 scripts/test_pft_historical_selected_readout_fresh.py \
  trillionnium/target/debug/examples/pft_historical_selected_readout \
  trillionnium/crates/trnm-pon-node/tests/fixtures/pft-fresh-current-v1 -v
```

Use the actual Cargo target directory if configured differently. The test
constructs new synthetic content chunks and exact wire bytes from the
independently authored JSON, creates the owner, then runs cold prediction,
repeat and resident modes with the actual external floor and independent
numeric oracle. Altered expectations, executable, version, feature, chunk,
floor and repeat bound must refuse.

验证用新生成内容块和 wire，创建临时 owner，随后真实执行 cold、repeat、
resident，核验外部 floor、独立数值结果和所有权限 false；七种被篡改的
pin/输入或次数上限必须拒绝。不代表历史资格、真实用户、FinalUse、host
authentication、runtime closure、付款、共识信用或生产激活。
