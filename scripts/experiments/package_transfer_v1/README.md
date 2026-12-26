# Held-out package transfer, evaluation protocol v1

This experiment tests a narrow premise behind [Cell composition](../native_fork_cell_v1/README.md).
Does a local update chosen on files from known packages also improve classification on files
from unseen packages? All observations are public Rust source from one project. No live
admission, private inputs, network finality or independent learning claim is involved.

The frozen [design](design.json) specifies both training sets, the selection threshold,
controls and the reporting population before fitting. The label is the package's owning
module in the tracked inventory. Use the repository [feature extractor and optimizer](../../../formal/pon-nakamoto-v1/experiments/model_loop.py).
Path strings select the folds and supply no explicit feature. Identifiers, imports and
test code can reveal module membership. Each whole file is one observation.

| Module | Packages, file counts | Outer appearances per file |
| --- | --- | ---: |
| M00 | protocol 36, types 40 | 6 |
| M04 | peer-lease 25, transport 3 | 6 |
| M10 | research-protocol 11, task-kernel 13, worker-agent 31 | 4 |

All 159 files have distinct raw bytes, normalized text and feature vectors.
The 12 folds reuse packages. Each fit can use only the other four packages.
In six folds the only in-scope M04 package has three files, leaving just one each
for initial training, additional training and review. Report the complete fold table
even when the local rule declines every update. Report mean macro recall across
folds, the difference from keeping the parent, and the gap to a descriptive
better-of-two oracle that can see test labels. Do not treat folds as independent
replications or allow the oracle to select a deployed model.

From a clean checkout with the pinned source subtree, Python 3, NumPy and Git, run

```sh
bash scripts/project-preflight.sh
d=scripts/experiments/package_transfer_v1
python3 -OB "$d/test_corpus.py"
python3 -OB "$d/corpus.py"
```

[Tests](test_corpus.py) pin the normalized rows and all split indices.
[Collection](corpus.py) requires the original subtree, tracked blobs, inventory, code and
design. The index is recomputed with lazy fetching disabled. No benchmark corpus needs
to be downloaded. A new source universe requires a new evaluation snapshot.

[Results and communication accounting](RESULTS.md) include all 12 decisions and controls.
