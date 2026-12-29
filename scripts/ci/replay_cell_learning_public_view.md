# Opt-in replay of the public completion samples

Run from the repository root with Python 3.11 or later and all 32 files in the historical native-readbacks fixture directory.

    python3 -B scripts/replay_cell_learning_public_view.py

Zero means that the 13 inherited reader methods and 10 projection controls passed for this public view. The summary always keeps the production decision at HOLD_NO_GO. An error, a skipped test or an incomplete roster prevents success. The separate [historical diagnostic](diagnose_completion_fixture.md) still returns 3 for the public log. The unmodified [original test entry](../test_cell_learning_completion_join.py) still requires original stdout and therefore reports a setup error on that same log. Do not substitute this opt-in command for either existing gate.

The [runner](../replay_cell_learning_public_view.py) checks the seven source digests from the [pinned reader contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b5a8c4b0008c5edbda7e9388089b24716eccae2d/config/pon/cell-learning-private-current-requalification-v1.json) plus the two projection modules. The [view](../cell_learning_completion_redacted_view.py) and [controls](../test_cell_learning_completion_redacted_view.py) are unmodified Git blobs 0963c9b903154b690dc54166eb4db89308859e7a and b9992da4caf030e1462822597ed20f299dffe31a from that same commit. No original module, fixture, digest or offset is rewritten.

The subclass changes only fixture setup. It verifies the exact redacted bytes, original manifest, all member digests, and the bytes and lengths of ten tagged captures. It provides an in-memory index of the public positions for the inherited capture test. The index is scoped to the public view and cannot be used as the original manifest. The [original capture code](../capture_cell_learning_completion.py) consumes the same native source identifier. The tests run in the load context of the public subclass. This run cannot qualify the original log, a private capture, independent custody, an actor rerun, actual training, final use or payment.
