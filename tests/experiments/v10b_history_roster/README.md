# Require both current history attribution tests

On the [pinned V10b PR head](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c) the serial history import library emitted 44 successful test terminals and the retained ignored process fixture. The old primary and secondary rosters each list 42 required successes and the same child. The two additional names belong to the original admission attribution module. Both lists need to grow together.

[PR head job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51984232740/job/160729797434) and [prospective merge job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/51984232740/job/160729797468) failed at completion accounting. The extra names, ignore reason, serial terminals, order and filtered counts match between both jobs. The original strict parser stops at the first additional name. The secondary roster mismatch was reproduced separately, after the point of the hosted stop.

[history.patch](history.patch) is a proposed three-file CI-only change for the pinned source. It extends both exact lists, adds the source file to both independent source comparisons and checks that historical counts cannot satisfy the new list. It leaves the parser, original child exception, native code, workload, command, and authority unchanged. No name is dropped. The candidate's test modules passed 6 and 23 cases in an isolated copy. Both parsers accepted both original decoded excerpts, with the old versions first required to reject them. No hosted rerun or merge is claimed. A changed CI file can require a separate reviewed qualification update.

## Replay

Run the following from this folder. The source option creates a separate temporary tree without modifying the checkout. Use a clean, trusted V10b source with scripts, .github/workflows and trillionnium available.

```sh
python3 -B verify.py
python3 -B verify.py --source "$V10B"
```

The first command checks only the retained projected records. The second applies the patch to the temporary files, checks the before and after digests, tests both gates and runs the original two test modules with the proposed fixture registration.

[runs.json](runs.json) keeps just the harness fields consumed by the roster checks. Inline JSON diagnostics become a marker. Multi-line progress and other diagnostics are omitted. To repeat the full excerpt check, pass an additional `--logs excerpts.json`. For each linked GitHub job decode the log, remove the leading Actions timestamp and one space from each line, retain the inclusive lines from `running 45 tests` through the summary beginning `test result: ok. 44 passed;`, and join using LF with one final LF. Store a JSON object mapping the decimal job ID string to this text. Each LF-normalized excerpt is digest checked and projected before either native gate is invoked. These are retained observations from one revision, not a newly executed Rust workload.
