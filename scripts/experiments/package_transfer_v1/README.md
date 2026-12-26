# Held-out package transfer v1: frozen research source

This finite public-file classification experiment is preserved at commit
`981349d35344e634872d94e9421b74a4f1170342`. Its exact preregistered
[design](design.json) specifies 159 whole Rust files across seven packages,
12 overlapping package-held-out folds, controls and a frozen choice rule.
The original [corpus builder](corpus.py), [training](fit.py),
[scoring](score.py), [corpus tests](test_corpus.py) and
[score tests](test_score.py) are retained byte-for-byte.

The original source subtree pin is
`a60131473c1c9e2780703eec8b4c58e192b174ce`.
The original results report and observation file `transfer.jsonl` remain
in the ancestor instead of being copied into the current checkout.
For original replay, check out the exact ancestor with its pinned
source, inventory and formal reference; execute the original commands
described there. The scripts intentionally refuse different source
trees and absent original data. No fabricated data or changed source pin
is used to make them pass on the maintained tree.

Independent exact-source replay of the 159 tracked public Rust file
bytes and original pinned reference inputs ran the six corpus tests
(raw output SHA-256
`fe086297734553c5de1e20ae2ef773266416fa361e19ae351408baa70df2eff1`),
recomputed all 12 folds and compared the complete score record to the
unchanged original observation bytes (raw output SHA-256
`6742442db5c17b52050904a4322e4be72e0aae98dc775fde51779cd3189f0c4c`),
and passed the eight score tests (raw output SHA-256
`d51e44bfe0aadb456cd4bbd17327aea9a218715ba8451e167fe67bcd3ed556af`).
The adverse original result remains: the selected rule had 185 correct
predictions in 844 repeated outer appearances, versus 197 for the
parent and 276 for ridge. The folds share observations; these counts
are not independent trials.

This is an offline retrospective experiment using only public source,
not live model evaluation, remote training or proof of learning gain,
and it grants no admission, installation, reward or settlement authority.
